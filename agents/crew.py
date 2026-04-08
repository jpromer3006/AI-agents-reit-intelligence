"""
crew.py — CrewAI assembly and orchestration for the Finance Research Crew.

Assembles 4 agents (Research, Macro, Analyst, Risk) in sequential process:
    ResearchAgent → MacroAgent → AnalystAgent → RiskAgent

After crew completes, SpikeDetector decides whether to trigger the
expensive RAG memo (Anthropic API call) or return summary with memo=None.

Data flow:
    FinanceResearchCrew.run(ticker)
        → Sequential crew tasks (sentiment → macro → fundamentals → risk)
        → SpikeDetector.check_spike()
        → If triggered_rag: MemoGenerator.generate()
        → Return FinancialSummary dataclass
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import yaml
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

from data.tickers import UNIVERSE
from data.fred_client import FREDClient
from data.sentiment_client import SentimentClient
from tools.spike_detector import SpikeDetector, SpikeResult

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Output dataclass
# ---------------------------------------------------------------------------

@dataclass
class FinancialSummary:
    """
    Complete 5-layer output from the Finance Research Crew pipeline.

    This is the core data structure that flows through the system:
    sentiment → macro → fundamentals → risk → spike check → optional RAG memo.
    """
    ticker: str
    sentiment_signal: dict
    macro_signal: dict
    fundamental_score: str
    risk_flags: list[str]
    spike_result: SpikeResult
    rag_memo: Optional[str] = None
    satellite_signal: Optional[str] = None
    generated_at: datetime = field(default_factory=datetime.utcnow)

    def to_dict(self) -> dict:
        """Serialize for JSON export / Streamlit rendering."""
        return {
            "ticker": self.ticker,
            "sentiment_signal": self.sentiment_signal,
            "macro_signal": self.macro_signal,
            "fundamental_score": self.fundamental_score,
            "risk_flags": self.risk_flags,
            "spike_result": {
                "is_spike": self.spike_result.is_spike,
                "spike_type": self.spike_result.spike_type,
                "bull_prob": self.spike_result.bull_prob,
                "sentiment_compound": self.spike_result.sentiment_compound,
                "triggered_rag": self.spike_result.triggered_rag,
                "reason": self.spike_result.reason,
            },
            "rag_memo": self.rag_memo,
            "satellite_signal": self.satellite_signal,
            "generated_at": self.generated_at.isoformat(),
        }


# ---------------------------------------------------------------------------
# Crew class
# ---------------------------------------------------------------------------

# Path to results.json for appending task outputs
_RESULTS_PATH = Path(__file__).parent.parent / "experiments" / "results.json"
_AGENTS_DIR = Path(__file__).parent


def _load_agent_config(name: str) -> dict:
    """Load a YAML agent config file."""
    path = _AGENTS_DIR / f"{name}.yaml"
    with open(path) as f:
        return yaml.safe_load(f)


class FinanceResearchCrew:
    """
    Orchestrates the 4-agent sequential research pipeline and gates
    expensive RAG memo generation behind the SpikeDetector.

    Usage
    -----
        crew = FinanceResearchCrew()
        summary = crew.run("PWR")
        print(summary.rag_memo or "No memo — below spike threshold.")
    """

    def __init__(self):
        self._fred = FREDClient()
        self._sentiment = SentimentClient()
        self._spike_detector = SpikeDetector()
        self._agent_configs = {
            "research": _load_agent_config("research_agent"),
            "macro": _load_agent_config("macro_agent"),
            "analyst": _load_agent_config("analyst_agent"),
            "risk": _load_agent_config("risk_agent"),
        }
        logger.info("FinanceResearchCrew initialized with 4 agents.")

    def run(self, ticker: str) -> FinancialSummary:
        """
        Run the full sequential crew pipeline on a single ticker.

        Sequence:
            1. ResearchAgent — sentiment fetch + scoring
            2. MacroAgent — FRED construction spending signal
            3. AnalystAgent — XLS fundamental metrics
            4. RiskAgent — risk flag synthesis
            5. SpikeDetector — gate RAG memo
            6. (conditional) MemoGenerator — Anthropic API call

        Parameters
        ----------
        ticker : str
            Must be in the 20-ticker UNIVERSE.

        Returns
        -------
        FinancialSummary
        """
        meta = UNIVERSE.get(ticker)
        is_custom = meta is None
        company_name = meta.company_name if meta else ticker
        logger.info(f"=== Running crew for {ticker} ({company_name}){' [custom]' if is_custom else ''} ===")

        # ── Step 1: Research Agent — Sentiment ──────────────────────────
        logger.info(f"[1/4] Research Agent: fetching sentiment for {ticker}")
        sentiment = self._sentiment.full_signal(ticker)
        sentiment_signal = {
            "tone": sentiment["tone"],
            "compound": sentiment["compound"],
            "bull_ratio": sentiment["bull_ratio"],
            "headline_count": sentiment["headline_count"],
            "pos": sentiment["pos"],
            "neg": sentiment["neg"],
        }

        # ── Step 2: Macro Agent — FRED ──────────────────────────────────
        logger.info(f"[2/4] Macro Agent: fetching FRED signal for {ticker}")
        macro_signal = self._fred.get_macro_signal(ticker)

        # ── Step 3: Analyst Agent — Fundamentals ────────────────────────
        logger.info(f"[3/4] Analyst Agent: loading fundamentals for {ticker}")
        from rag.knowledge_base import FinancialKnowledgeBase
        kb = FinancialKnowledgeBase()
        fundamental_context = kb.get_context(ticker)
        fundamental_score = fundamental_context or "No XLS data available — fundamental score skipped."

        # ── Step 4: Risk Agent — Synthesis ──────────────────────────────
        logger.info(f"[4/4] Risk Agent: identifying risk flags for {ticker}")
        risk_flags = self._identify_risk_flags(
            ticker, sentiment_signal, macro_signal, fundamental_score
        )

        # ── Satellite signal ────────────────────────────────────────────
        satellite_signal = None
        if meta and meta.satellite_eligible:
            try:
                from data.copernicus_client import CopernicusClient
                sat_client = CopernicusClient()
                satellite_signal = sat_client.get_ndvi_signal(ticker)
            except Exception as exc:
                logger.warning(f"Satellite fetch failed for {ticker}: {exc}")
                satellite_signal = "Satellite data unavailable — API error."
        else:
            satellite_signal = (
                "N/A — mobile EPC footprint, signal too diffuse. "
                "FRED macro signal used instead."
            )

        # ── Step 5: Spike Detection ─────────────────────────────────────
        logger.info(f"Spike check for {ticker}...")
        spike_result = self._spike_detector.check_spike(
            ticker, sentiment_compound=sentiment["compound"]
        )

        # ── Build summary ───────────────────────────────────────────────
        summary = FinancialSummary(
            ticker=ticker,
            sentiment_signal=sentiment_signal,
            macro_signal=macro_signal,
            fundamental_score=fundamental_score,
            risk_flags=risk_flags,
            spike_result=spike_result,
            satellite_signal=satellite_signal,
        )

        # ── Step 6: Conditional RAG memo ────────────────────────────────
        if spike_result.triggered_rag:
            logger.info(f"Spike triggered RAG memo for {ticker}!")
            try:
                from rag.memo_generator import MemoGenerator
                gen = MemoGenerator()
                summary.rag_memo = gen.generate(ticker, summary)
            except Exception as exc:
                logger.error(f"Memo generation failed for {ticker}: {exc}")
                summary.rag_memo = f"[Memo generation failed: {exc}]"
        else:
            logger.info(f"No spike for {ticker} — memo skipped.")

        # ── Log task output ─────────────────────────────────────────────
        self._append_results(summary)
        return summary

    def _identify_risk_flags(
        self,
        ticker: str,
        sentiment: dict,
        macro: dict,
        fundamentals: str,
    ) -> list[str]:
        """
        Synthesize risk flags from the 3 signal layers. Uses rule-based
        logic to identify divergences and red flags.
        """
        flags = []

        # Sentiment-macro divergence (the KBR pattern)
        if sentiment["tone"] == "BULL" and macro["signal_direction"] == "HEADWIND":
            flags.append(
                f"Sentiment-macro divergence: BULL sentiment (compound={sentiment['compound']:.2f}) "
                f"but HEADWIND macro ({macro['yoy_pct']:+.2f}% YoY {macro['series_id']})"
            )
        elif sentiment["tone"] == "BEAR" and macro["signal_direction"] == "TAILWIND":
            flags.append(
                f"Contrarian signal: BEAR sentiment (compound={sentiment['compound']:.2f}) "
                f"despite TAILWIND macro ({macro['yoy_pct']:+.2f}% YoY)"
            )

        # Strong headwind
        if macro["signal_direction"] == "HEADWIND" and macro["yoy_pct"] < -5.0:
            flags.append(
                f"Severe macro headwind: {macro['series_id']} down {macro['yoy_pct']:.1f}% YoY — "
                f"historically leads to backlog compression within 3-6 months"
            )

        # Low bull_prob from RF model
        bull_prob = self._spike_detector._bull_probs.get(ticker, 0.5)
        if bull_prob < 0.40:
            flags.append(
                f"Low RF conviction: bull_prob={bull_prob:.2f} — model sees weak "
                f"forward return probability despite current signal stack"
            )

        # High sentiment but low conviction
        if sentiment["bull_ratio"] > 0.6 and bull_prob < 0.55:
            flags.append(
                f"Narrative-model gap: {sentiment['bull_ratio']:.0%} bullish headlines "
                f"but RF bull_prob only {bull_prob:.2f} — possible sentiment trap"
            )

        # No fundamentals available
        if "No XLS data" in fundamentals:
            flags.append(
                "Fundamental data unavailable — risk assessment incomplete, "
                "relying on sentiment and macro signals only"
            )

        return flags if flags else ["No material risk flags identified at current signal levels."]

    def _append_results(self, summary: FinancialSummary) -> None:
        """Append task output to experiments/results.json."""
        try:
            with open(_RESULTS_PATH) as f:
                data = json.load(f)

            data.setdefault("task_outputs", []).append(summary.to_dict())

            with open(_RESULTS_PATH, "w") as f:
                json.dump(data, f, indent=2, default=str)

            logger.info(f"Appended {summary.ticker} result to results.json")
        except Exception as exc:
            logger.warning(f"Failed to append results: {exc}")


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import json
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    crew = FinanceResearchCrew()

    print("=" * 60)
    print("Running full crew for PWR...")
    print("=" * 60)
    summary = crew.run("PWR")

    print(f"\n{'='*60}")
    print(f"FINANCIAL SUMMARY: {summary.ticker}")
    print(f"{'='*60}")
    print(f"  Sentiment: {summary.sentiment_signal['tone']} (compound={summary.sentiment_signal['compound']:.3f})")
    print(f"  Macro:     {summary.macro_signal['signal_direction']} ({summary.macro_signal['yoy_pct']:+.2f}% YoY)")
    print(f"  Fundamentals: {summary.fundamental_score[:60]}...")
    print(f"  Risk flags: {len(summary.risk_flags)}")
    for flag in summary.risk_flags:
        print(f"    - {flag}")
    print(f"  Spike: {summary.spike_result.spike_type} (bull_prob={summary.spike_result.bull_prob:.2f})")
    print(f"  RAG memo: {'YES — generated' if summary.rag_memo else 'None — not triggered'}")
    print(f"  Satellite: {summary.satellite_signal[:60] if summary.satellite_signal else 'N/A'}...")
    print(f"  Generated: {summary.generated_at.isoformat()}")

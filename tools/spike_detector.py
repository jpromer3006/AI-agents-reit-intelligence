"""
spike_detector.py — Pre-crew spike router for the Infrastructure/EPC research system.

The SpikeDetector is NOT a CrewAI tool. It is a standalone Python router that
runs BEFORE the crew and decides whether a ticker warrants a full RAG memo
(expensive LLM call) or a lightweight summary (no memo).

Logic:
    BULL spike  → bull_prob >= threshold AND sentiment_compound >= sentiment_threshold
    BEAR spike  → bull_prob <= (1 - threshold) AND sentiment_compound <= -sentiment_threshold
    No spike    → memo skipped, cheaper path taken

The bull_prob values are pre-computed by the Random Forest ablation experiment
and stored in experiments/results.json. This keeps the spike check instant —
no model inference at runtime.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Path to pre-computed RF results
# ---------------------------------------------------------------------------
_RESULTS_PATH = Path(__file__).parent.parent / "experiments" / "results.json"


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------
@dataclass
class SpikeResult:
    """
    Output of SpikeDetector.check_spike().

    Attributes
    ----------
    ticker : str
        The equity ticker checked.
    is_spike : bool
        True if either BULL or BEAR spike threshold was crossed.
    spike_type : str
        'BULL', 'BEAR', or 'NONE'.
    bull_prob : float
        Pre-computed RF probability that the ticker has a 90-day bull move.
    sentiment_compound : float
        VADER compound score from the most recent news fetch.
    triggered_rag : bool
        True if the spike warrants a full RAG memo generation.
    checked_at : str
        ISO timestamp of this check.
    reason : str
        Human-readable explanation of why spike was/wasn't triggered.
    """
    ticker: str
    is_spike: bool
    spike_type: str                  # 'BULL' | 'BEAR' | 'NONE'
    bull_prob: float
    sentiment_compound: float
    triggered_rag: bool
    checked_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    reason: str = ""


# ---------------------------------------------------------------------------
# Detector class
# ---------------------------------------------------------------------------
class SpikeDetector:
    """
    Standalone spike router that gates whether a ticker triggers a RAG memo.

    Loads pre-computed bull_prob from experiments/results.json at instantiation.
    Can be called independently of CrewAI — no crew required.

    Usage
    -----
        detector = SpikeDetector()
        result = detector.check_spike("MTZ", sentiment_compound=0.18)
        if result.triggered_rag:
            memo = memo_generator.generate(ticker, summary)
    """

    def __init__(self, results_path: Optional[Path] = None):
        path = results_path or _RESULTS_PATH
        if not path.exists():
            raise FileNotFoundError(
                f"RF results not found at {path}. "
                "Run experiments/ablation_experiment.py first, or seed results.json manually."
            )
        with open(path) as f:
            data = json.load(f)

        self._bull_probs: dict[str, float] = data.get("bull_probabilities", {})
        self._monitoring_queue: list[dict] = []
        logger.info(f"SpikeDetector loaded bull_probs for {len(self._bull_probs)} tickers.")

    # ------------------------------------------------------------------
    # Core check
    # ------------------------------------------------------------------

    def check_spike(
        self,
        ticker: str,
        sentiment_compound: float = 0.0,
        bull_prob_threshold: float = 0.90,
        sentiment_threshold: float = 0.15,
    ) -> SpikeResult:
        """
        Evaluate whether a ticker crosses either the BULL or BEAR spike threshold.

        Parameters
        ----------
        ticker : str
            Equity ticker symbol.
        sentiment_compound : float
            VADER compound score from SentimentClient (range -1 to +1).
        bull_prob_threshold : float
            Minimum RF bull probability for a BULL spike. Default 0.90.
        sentiment_threshold : float
            Minimum absolute compound score for sentiment confirmation. Default 0.15.

        Returns
        -------
        SpikeResult
            Dataclass with is_spike, spike_type, triggered_rag, and audit fields.
        """
        if ticker not in self._bull_probs:
            logger.warning(f"No bull_prob for {ticker} — defaulting to 0.5 (NONE)")
            bull_prob = 0.5
        else:
            bull_prob = self._bull_probs[ticker]

        bear_prob_threshold = 1.0 - bull_prob_threshold  # symmetric bear threshold

        # ── BULL spike: high RF prob AND bullish sentiment ──────────────
        if bull_prob >= bull_prob_threshold and sentiment_compound >= sentiment_threshold:
            result = SpikeResult(
                ticker=ticker,
                is_spike=True,
                spike_type="BULL",
                bull_prob=bull_prob,
                sentiment_compound=sentiment_compound,
                triggered_rag=True,
                reason=(
                    f"BULL spike: bull_prob={bull_prob:.2f} >= {bull_prob_threshold} "
                    f"AND sentiment={sentiment_compound:.3f} >= {sentiment_threshold}"
                ),
            )
            logger.info(f"[SPIKE] {ticker}: {result.reason}")
            return result

        # ── BEAR spike: low RF prob AND bearish sentiment ───────────────
        if bull_prob <= bear_prob_threshold and sentiment_compound <= -sentiment_threshold:
            result = SpikeResult(
                ticker=ticker,
                is_spike=True,
                spike_type="BEAR",
                bull_prob=bull_prob,
                sentiment_compound=sentiment_compound,
                triggered_rag=True,
                reason=(
                    f"BEAR spike: bull_prob={bull_prob:.2f} <= {bear_prob_threshold} "
                    f"AND sentiment={sentiment_compound:.3f} <= -{sentiment_threshold}"
                ),
            )
            logger.info(f"[SPIKE] {ticker}: {result.reason}")
            return result

        # ── No spike ────────────────────────────────────────────────────
        reason = (
            f"No spike: bull_prob={bull_prob:.2f} (threshold={bull_prob_threshold}), "
            f"sentiment={sentiment_compound:.3f} (threshold=±{sentiment_threshold})"
        )
        result = SpikeResult(
            ticker=ticker,
            is_spike=False,
            spike_type="NONE",
            bull_prob=bull_prob,
            sentiment_compound=sentiment_compound,
            triggered_rag=False,
            reason=reason,
        )
        self._log_to_monitoring(result)
        return result

    # ------------------------------------------------------------------
    # Monitoring queue
    # ------------------------------------------------------------------

    def _log_to_monitoring(self, result: SpikeResult) -> None:
        """Append non-spike results to the in-memory monitoring queue."""
        self._monitoring_queue.append({
            "ticker": result.ticker,
            "spike_type": result.spike_type,
            "bull_prob": result.bull_prob,
            "sentiment_compound": result.sentiment_compound,
            "checked_at": result.checked_at,
        })

    def get_monitoring_queue(self) -> list[dict]:
        """Return all non-spike results logged this session."""
        return list(self._monitoring_queue)

    # ------------------------------------------------------------------
    # Convenience: bulk check
    # ------------------------------------------------------------------

    def check_all(
        self,
        sentiment_map: dict[str, float],
        bull_prob_threshold: float = 0.90,
        sentiment_threshold: float = 0.15,
    ) -> dict[str, SpikeResult]:
        """
        Run check_spike for all tickers in sentiment_map.

        Parameters
        ----------
        sentiment_map : dict[str, float]
            Mapping of ticker → VADER compound score.

        Returns
        -------
        dict[str, SpikeResult]
        """
        return {
            ticker: self.check_spike(
                ticker,
                sentiment_compound=compound,
                bull_prob_threshold=bull_prob_threshold,
                sentiment_threshold=sentiment_threshold,
            )
            for ticker, compound in sentiment_map.items()
        }


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    detector = SpikeDetector()

    test_cases = [
        # ticker, sentiment_compound, expected_spike_type
        ("MTZ",  0.20,  "BULL"),   # bull_prob=0.91, sentiment=0.20 → BULL spike
        ("SLND", -0.18, "BEAR"),   # bull_prob=0.23 (→ bear=0.77), sentiment=-0.18 → BEAR spike
        ("KBR",  0.12,  "NONE"),   # bull_prob=0.44, not enough for BULL spike
        ("PWR",  0.08,  "NONE"),   # bull_prob=0.78, below 0.90 threshold
        ("AGX",  0.22,  "NONE"),   # bull_prob=0.83, below 0.90 threshold → NONE (correct)
    ]

    print(f"{'Ticker':<6}  {'bull_prob':>9}  {'sentiment':>9}  {'spike_type':<6}  {'triggered_rag':<13}  Reason")
    print("-" * 95)
    for ticker, sentiment, expected in test_cases:
        r = detector.check_spike(ticker, sentiment_compound=sentiment)
        match = "✓" if r.spike_type == expected else f"✗ (expected {expected})"
        print(f"{ticker:<6}  {r.bull_prob:>9.2f}  {r.sentiment_compound:>9.3f}  {r.spike_type:<6}  {str(r.triggered_rag):<13}  {match}")

    print(f"\nMonitoring queue size: {len(detector.get_monitoring_queue())} non-spike events")

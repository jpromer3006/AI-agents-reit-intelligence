"""
memo_generator.py — LLM-powered structured research memo generator.

Uses the Anthropic API (Claude Sonnet) to produce a 4-section equity
research memo from the 5-layer FinancialSummary. This is the most
expensive step in the pipeline — only triggered when SpikeDetector
fires (triggered_rag=True).

Memo format (enforced):
    ## Signal Summary
    ## Fundamental Context
    ## Risk Flags
    ## Analyst Take

Reads ANTHROPIC_API_KEY from Mac Keychain first, then falls back to
.env / environment variable.
"""

from __future__ import annotations

import logging
import os
import subprocess
from typing import TYPE_CHECKING

from dotenv import load_dotenv

if TYPE_CHECKING:
    from agents.crew import FinancialSummary

logger = logging.getLogger(__name__)

load_dotenv()

# ---------------------------------------------------------------------------
# Required sections in the memo output
# ---------------------------------------------------------------------------
REQUIRED_SECTIONS = [
    "## Signal Summary",
    "## Fundamental Context",
    "## Risk Flags",
    "## Analyst Take",
]

SYSTEM_PROMPT = (
    "You are a senior equity research analyst at a top-tier investment bank, "
    "covering the Infrastructure & EPC sector (utility contractors, power plant "
    "EPC, road/civil infrastructure, geothermal). You produce concise, "
    "data-driven research memos that institutional buy-side clients rely on "
    "for actionable intelligence. Every claim must reference a specific number "
    "from the data provided. No filler — every sentence must carry signal."
)

USER_PROMPT_TEMPLATE = """\
Generate a structured equity research memo for **{ticker}** ({company_name}).

### Input Data (5-Layer Signal Stack)

**1. Sentiment Signal:**
{sentiment_signal}

**2. Macro Signal (FRED):**
{macro_signal}

**3. Fundamental Score:**
{fundamental_score}

**4. Risk Flags:**
{risk_flags}

**5. Spike Detection:**
{spike_result}

**6. Satellite Signal:**
{satellite_signal}

---

### Output Format (MANDATORY — exactly these 4 sections)

## Signal Summary
One paragraph synthesizing all 5 signal layers into a single directional view (BULL / BEAR / MIXED). Reference specific numbers.

## Fundamental Context
Key financial metrics with 3-5 year trend. Highlight inflection points. Compare to sector averages where relevant.

## Risk Flags
Numbered list of top 2-3 specific, data-backed risks. Each must reference an actual number or divergence.

## Analyst Take
2-3 sentence actionable conclusion. Include a specific catalyst or timeline.
"""


class MemoGenerationError(Exception):
    """Raised when the LLM memo does not contain all 4 required sections."""


def _get_api_key() -> str:
    """
    Retrieve ANTHROPIC_API_KEY with priority:
        1. Mac Keychain (security find-generic-password)
        2. Environment variable / .env file
    """
    # Try Mac Keychain first
    try:
        result = subprocess.run(
            ["security", "find-generic-password", "-s", "ANTHROPIC_API_KEY", "-w"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            logger.info("ANTHROPIC_API_KEY loaded from Mac Keychain.")
            return result.stdout.strip()
    except (subprocess.TimeoutExpired, FileNotFoundError):
        pass

    # Fallback to environment
    key = os.environ.get("ANTHROPIC_API_KEY", "")
    if key:
        logger.info("ANTHROPIC_API_KEY loaded from environment.")
        return key

    raise MemoGenerationError(
        "ANTHROPIC_API_KEY not found. Set it via:\n"
        "  Mac Keychain: security add-generic-password -a \"$USER\" -s \"ANTHROPIC_API_KEY\" -w \"sk-ant-...\"\n"
        "  Or .env file: ANTHROPIC_API_KEY=sk-ant-..."
    )


class MemoGenerator:
    """
    Generates structured 4-section equity research memos using the Anthropic API.

    Only called when SpikeDetector.triggered_rag is True — this is the
    most expensive step in the pipeline ($0.003-$0.01 per memo).
    """

    def __init__(self, model: str = "claude-sonnet-4-20250514", max_tokens: int = 1000):
        self._model = model
        self._max_tokens = max_tokens
        self._api_key = _get_api_key()

    def generate(self, ticker: str, financial_summary: "FinancialSummary") -> str:
        """
        Generate a structured memo from a FinancialSummary.

        Parameters
        ----------
        ticker : str
        financial_summary : FinancialSummary
            Populated dataclass from FinanceResearchCrew.run().

        Returns
        -------
        str
            4-section markdown memo.

        Raises
        ------
        MemoGenerationError
            If the LLM response is missing any required section.
        """
        import anthropic

        from data.tickers import UNIVERSE

        meta = UNIVERSE.get(ticker)
        company_name = meta.company_name if meta else ticker

        user_prompt = USER_PROMPT_TEMPLATE.format(
            ticker=ticker,
            company_name=company_name,
            sentiment_signal=str(financial_summary.sentiment_signal),
            macro_signal=str(financial_summary.macro_signal),
            fundamental_score=str(financial_summary.fundamental_score),
            risk_flags="\n".join(f"  - {f}" for f in financial_summary.risk_flags) if financial_summary.risk_flags else "None identified",
            spike_result=str(financial_summary.spike_result),
            satellite_signal=financial_summary.satellite_signal or "N/A",
        )

        client = anthropic.Anthropic(api_key=self._api_key)

        try:
            response = client.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
        except Exception as exc:
            raise MemoGenerationError(f"Anthropic API call failed: {exc}") from exc

        memo = response.content[0].text

        # Validate all 4 sections are present
        missing = [s for s in REQUIRED_SECTIONS if s not in memo]
        if missing:
            raise MemoGenerationError(
                f"Memo missing required sections: {missing}\n"
                f"Full response:\n{memo}"
            )

        return memo


if __name__ == "__main__":
    # Quick test with a mock FinancialSummary
    from dataclasses import dataclass, field
    from datetime import datetime
    from typing import Optional

    @dataclass
    class MockSummary:
        ticker: str = "PWR"
        sentiment_signal: dict = field(default_factory=lambda: {
            "tone": "BULL", "compound": 0.20, "bull_ratio": 0.60, "headline_count": 10
        })
        macro_signal: dict = field(default_factory=lambda: {
            "driver_name": "Private Non-Residential Construction Spending",
            "yoy_pct": -3.04, "signal_direction": "HEADWIND", "latest_value_B": 728241.0
        })
        fundamental_score: str = "No XLS data available — fundamental score skipped."
        risk_flags: list = field(default_factory=lambda: [
            "Sentiment-macro divergence: BULL sentiment but HEADWIND macro (-3.04% YoY)",
            "Private non-residential spending declining for 2 consecutive months",
        ])
        spike_result: str = "No spike — bull_prob=0.78, below 0.90 threshold"
        rag_memo: Optional[str] = None
        satellite_signal: Optional[str] = None
        generated_at: datetime = field(default_factory=datetime.utcnow)

    print("Generating test memo for PWR (mock data)...")
    gen = MemoGenerator()
    memo = gen.generate("PWR", MockSummary())
    print(memo)

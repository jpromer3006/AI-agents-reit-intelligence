"""
signal_eval.py — Evaluate RAG memo quality vs ground truth signals.

Compares the structured memo output against the raw signal stack to check
for hallucination, omission, and numerical accuracy. Used as a post-hoc
quality gate on memo generation.

Evaluation criteria:
    1. Section completeness — all 4 sections present
    2. Number anchoring — key metrics (YoY%, compound, bull_prob) appear in memo
    3. Signal alignment — memo directional call matches signal stack consensus
    4. Risk coverage — risk flags from FinancialSummary appear in memo
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from agents.crew import FinancialSummary

REQUIRED_SECTIONS = [
    "## Signal Summary",
    "## Fundamental Context",
    "## Risk Flags",
    "## Analyst Take",
]


@dataclass
class EvalResult:
    """Result of evaluating a single memo against its source signals."""
    ticker: str
    section_completeness: float        # 0.0–1.0 (fraction of 4 sections present)
    number_anchoring_score: float      # 0.0–1.0 (fraction of key numbers found)
    signal_alignment: bool             # True if directional call matches
    risk_coverage: float               # 0.0–1.0 (fraction of risk flags mentioned)
    overall_score: float               # Weighted average
    notes: list[str]                   # Audit trail


def evaluate_memo(summary: "FinancialSummary") -> EvalResult:
    """
    Evaluate a FinancialSummary's RAG memo against its signal stack.

    Parameters
    ----------
    summary : FinancialSummary
        Must have rag_memo populated (not None).

    Returns
    -------
    EvalResult
    """
    notes: list[str] = []
    memo = summary.rag_memo or ""

    # 1. Section completeness
    sections_found = sum(1 for s in REQUIRED_SECTIONS if s in memo)
    section_completeness = sections_found / len(REQUIRED_SECTIONS)
    if section_completeness < 1.0:
        missing = [s for s in REQUIRED_SECTIONS if s not in memo]
        notes.append(f"Missing sections: {missing}")

    # 2. Number anchoring — check that key metrics appear in memo text
    key_numbers = []
    yoy = summary.macro_signal.get("yoy_pct")
    if yoy is not None:
        key_numbers.append(str(abs(round(yoy, 1))))  # e.g., "3.0"
    compound = summary.sentiment_signal.get("compound")
    if compound is not None:
        key_numbers.append(str(round(abs(compound), 2)))
    bp = summary.spike_result.bull_prob
    key_numbers.append(str(round(bp, 2)))

    numbers_found = sum(1 for n in key_numbers if n in memo) if key_numbers else 0
    number_anchoring = numbers_found / len(key_numbers) if key_numbers else 1.0
    if number_anchoring < 0.5:
        notes.append(f"Low number anchoring: only {numbers_found}/{len(key_numbers)} key metrics referenced")

    # 3. Signal alignment — does the memo agree with the consensus direction?
    signals = []
    if summary.sentiment_signal.get("tone") == "BULL":
        signals.append(1)
    elif summary.sentiment_signal.get("tone") == "BEAR":
        signals.append(-1)
    else:
        signals.append(0)

    macro_dir = summary.macro_signal.get("signal_direction", "NEUTRAL")
    if macro_dir == "TAILWIND":
        signals.append(1)
    elif macro_dir == "HEADWIND":
        signals.append(-1)
    else:
        signals.append(0)

    consensus = sum(signals)
    memo_lower = memo.lower()
    if consensus > 0:
        signal_alignment = "bull" in memo_lower or "positive" in memo_lower
    elif consensus < 0:
        signal_alignment = "bear" in memo_lower or "headwind" in memo_lower or "caution" in memo_lower or "hold" in memo_lower
    else:
        signal_alignment = "mixed" in memo_lower or "neutral" in memo_lower

    if not signal_alignment:
        notes.append("Memo directional call may not match signal consensus")

    # 4. Risk coverage — are risk flags mentioned?
    risk_mentioned = 0
    for flag in summary.risk_flags:
        # Check if key words from each flag appear in memo
        flag_words = set(re.findall(r'\b\w{4,}\b', flag.lower()))
        memo_words = set(re.findall(r'\b\w{4,}\b', memo_lower))
        overlap = flag_words & memo_words
        if len(overlap) >= 2:
            risk_mentioned += 1

    risk_coverage = risk_mentioned / len(summary.risk_flags) if summary.risk_flags else 1.0

    # Overall weighted score
    overall = (
        section_completeness * 0.30
        + number_anchoring * 0.25
        + (1.0 if signal_alignment else 0.0) * 0.25
        + risk_coverage * 0.20
    )

    return EvalResult(
        ticker=summary.ticker,
        section_completeness=round(section_completeness, 2),
        number_anchoring_score=round(number_anchoring, 2),
        signal_alignment=signal_alignment,
        risk_coverage=round(risk_coverage, 2),
        overall_score=round(overall, 2),
        notes=notes,
    )


if __name__ == "__main__":
    print("signal_eval.py — Run via: PYTHONPATH=. python3 experiments/signal_eval.py")
    print("Requires a FinancialSummary with rag_memo populated.")
    print("Example: evaluate_memo(summary) after crew.run() triggers a spike.")

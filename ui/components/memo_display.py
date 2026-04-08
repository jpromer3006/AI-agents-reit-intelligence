"""
memo_display.py — 4-section research memo renderer.

Parses and renders the structured memo output from MemoGenerator with
appropriate formatting per section. Also handles the case where no memo
was generated (spike not triggered).
"""

from __future__ import annotations

import streamlit as st


SECTION_ICONS = {
    "Signal Summary": "📊",
    "Fundamental Context": "📈",
    "Risk Flags": "⚠️",
    "Analyst Take": "🎯",
}


def render_memo(memo: str | None, ticker: str = "") -> None:
    """
    Render a 4-section research memo in Streamlit with section headers
    and visual separators.

    Parameters
    ----------
    memo : str or None
        Markdown memo from MemoGenerator. None if spike not triggered.
    ticker : str
        Ticker symbol for display context.
    """
    if memo is None:
        st.info(
            f"No research memo generated for {ticker}. "
            "The spike detector did not trigger — memo generation is gated "
            "behind the bull_prob >= 0.90 AND sentiment >= 0.15 threshold."
        )
        return

    st.markdown(f"### Research Memo: {ticker}")
    st.divider()

    # Split by ## headers and render each section
    sections = memo.split("## ")
    for section in sections:
        if not section.strip():
            continue

        # Extract section title (first line)
        lines = section.strip().split("\n", 1)
        title = lines[0].strip()
        body = lines[1].strip() if len(lines) > 1 else ""

        icon = SECTION_ICONS.get(title, "📝")
        st.markdown(f"#### {icon} {title}")
        st.markdown(body)
        st.divider()

"""
ticker_grid.py — Sidebar watchlist for the 20-ticker universe.

Compact vertical list with bull_prob bars, sentiment dots, and spike badges.
Clicking a ticker selects it in the main search view.
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from data.tickers import UNIVERSE

_RESULTS_PATH = Path(__file__).parent.parent.parent / "experiments" / "results.json"

_TONE_DOT = {"BULL": "🟢", "BEAR": "🔴", "NEUTRAL": "🟡"}
_SPIKE_BADGE = {"BULL": "⚡", "BEAR": "🔻"}


def _load_bull_probs() -> dict[str, float]:
    try:
        with open(_RESULTS_PATH) as f:
            return json.load(f).get("bull_probabilities", {})
    except Exception:
        return {}


def render_watchlist(summaries: dict) -> str | None:
    """
    Render the 20-ticker universe as a compact sidebar watchlist.

    Returns the ticker symbol if user clicks one, else None.
    """
    bull_probs = _load_bull_probs()
    selected = None

    for ticker, meta in UNIVERSE.items():
        bp = bull_probs.get(ticker, 0.5)

        # Pull live data from cached summaries if available
        cached = summaries.get(ticker)
        if cached:
            tone = cached.sentiment_signal.get("tone", "NEUTRAL")
            spike = cached.spike_result.spike_type
        else:
            tone = "NEUTRAL"
            spike = "NONE"

        dot = _TONE_DOT.get(tone, "⚪")
        badge = _SPIKE_BADGE.get(spike, "")
        label = f"{dot} **{ticker}** — {meta.company_name[:18]}  `{bp:.0%}`{' ' + badge if badge else ''}"

        if st.button(label, key=f"wl_{ticker}", use_container_width=True):
            selected = ticker

    return selected

"""
app.py — Streamlit dashboard for the Infrastructure EPC Equity Research Agent.

Launch: python3 -m streamlit run ui/app.py  (from project root)

Layout:
    Top        — single search bar for any ticker
    Sidebar    — 20-ticker watchlist + spike thresholds + quick actions
    Main tabs  — [ML Signals] [Financials] [Full Analysis]
"""

from __future__ import annotations

import sys
from pathlib import Path

_PROJECT_ROOT = Path(__file__).parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import streamlit as st

from data.tickers import UNIVERSE
from agents.crew import FinanceResearchCrew

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Infrastructure EPC Equity Research Agent",
    page_icon="🏗️",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Session state
# ---------------------------------------------------------------------------
if "crew" not in st.session_state:
    st.session_state.crew = FinanceResearchCrew()
if "summaries" not in st.session_state:
    st.session_state.summaries = {}
if "selected_ticker" not in st.session_state:
    st.session_state.selected_ticker = None

# ---------------------------------------------------------------------------
# Sidebar — Watchlist + Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Watchlist")
    st.caption("20-ticker Infrastructure & EPC universe")

    from ui.components.ticker_grid import render_watchlist
    watchlist_pick = render_watchlist(st.session_state.summaries)
    if watchlist_pick:
        st.session_state.selected_ticker = watchlist_pick
        st.rerun()

    st.divider()
    st.subheader("Spike Thresholds")
    bull_prob_threshold = st.slider(
        "Bull prob threshold", 0.50, 0.99, 0.90, 0.01,
        help="RF bull probability must exceed this to trigger BULL spike.",
    )
    sentiment_threshold = st.slider(
        "Sentiment threshold", 0.01, 0.50, 0.15, 0.01,
        help="Absolute VADER compound must exceed this to confirm spike.",
    )

    st.divider()
    if st.button("Clear cache", use_container_width=True):
        st.session_state.summaries = {}
        st.session_state.selected_ticker = None
        st.rerun()

# ---------------------------------------------------------------------------
# Main area — Search bar
# ---------------------------------------------------------------------------
st.title("🏗️ Infrastructure EPC Equity Research Agent")

search_col, btn_col = st.columns([5, 1])
with search_col:
    search_input = st.text_input(
        "Ticker",
        value=st.session_state.selected_ticker or "",
        placeholder="Enter any ticker symbol (e.g. PWR, AAPL, CAT, TSLA...)",
        label_visibility="collapsed",
    )
with btn_col:
    run_clicked = st.button("Analyze", type="primary", use_container_width=True)

# Resolve which ticker to show
ticker = None
if run_clicked and search_input.strip():
    ticker = search_input.strip().upper()
    st.session_state.selected_ticker = ticker
elif st.session_state.selected_ticker:
    ticker = st.session_state.selected_ticker

# ---------------------------------------------------------------------------
# No ticker selected — landing state
# ---------------------------------------------------------------------------
if not ticker:
    st.info("Type any ticker symbol above and click **Analyze** to start.")
    st.stop()

# ---------------------------------------------------------------------------
# Run crew if not cached
# ---------------------------------------------------------------------------
if ticker not in st.session_state.summaries:
    with st.spinner(f"Running research crew for {ticker}..."):
        try:
            summary = st.session_state.crew.run(ticker)
            st.session_state.summaries[ticker] = summary
        except Exception as exc:
            st.error(f"Analysis failed for {ticker}: {exc}")
            st.stop()

summary = st.session_state.summaries[ticker]

# ---------------------------------------------------------------------------
# Header — ticker name + spike banner
# ---------------------------------------------------------------------------
from data.tickers import UNIVERSE as _U
meta = _U.get(ticker)
company = meta.company_name if meta else ticker
in_universe = "Universe" if meta else "Custom"

st.markdown(f"## {ticker} — {company} &nbsp; `{in_universe}`")

if summary.spike_result.is_spike:
    color = "#d32f2f" if summary.spike_result.spike_type == "BEAR" else "#2e7d32"
    icon = "🔻" if summary.spike_result.spike_type == "BEAR" else "⚡"
    st.markdown(
        f"<div style='background:{color};color:white;padding:10px 16px;"
        f"border-radius:6px;text-align:center;font-weight:600;margin-bottom:12px'>"
        f"{icon} {summary.spike_result.spike_type} SPIKE — "
        f"bull_prob={summary.spike_result.bull_prob:.2f}, "
        f"sentiment={summary.spike_result.sentiment_compound:+.3f}"
        f"</div>",
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------------
# Three tabs
# ---------------------------------------------------------------------------
tab_ml, tab_fin, tab_full = st.tabs(["ML Signals", "Financials", "Full Analysis"])

# ═══════════════════════════════════════════════════════════════════════════
# Tab 1: ML Signals — spike detector, bull_prob, sentiment charts
# ═══════════════════════════════════════════════════════════════════════════
with tab_ml:
    from ui.components.ml_signals import render_ml_signals
    render_ml_signals(summary)

# ═══════════════════════════════════════════════════════════════════════════
# Tab 2: Financials — price chart, yfinance fundamentals, key stats
# ═══════════════════════════════════════════════════════════════════════════
with tab_fin:
    from ui.components.financials import render_financials
    render_financials(summary)

# ═══════════════════════════════════════════════════════════════════════════
# Tab 3: Full Analysis — FRED macro + sentiment + satellite + RAG memo
# ═══════════════════════════════════════════════════════════════════════════
with tab_full:
    from ui.components.full_analysis import render_full_analysis
    render_full_analysis(summary)

# ---------------------------------------------------------------------------
# Export bar
# ---------------------------------------------------------------------------
st.divider()
col1, col2 = st.columns([1, 3])
with col1:
    if summary.rag_memo:
        st.download_button(
            "📄 Download Memo",
            data=summary.rag_memo,
            file_name=f"{ticker}_memo.md",
            mime="text/markdown",
            use_container_width=True,
        )
    else:
        st.button("📄 Memo N/A", disabled=True, use_container_width=True)
with col2:
    st.caption(f"Generated: {summary.generated_at.strftime('%Y-%m-%d %H:%M UTC')}")

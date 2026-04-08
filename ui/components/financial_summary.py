"""
financial_summary.py — Unified 5-layer summary card component.

Renders a FinancialSummary as a Streamlit layout with 5 panels:
    [Fundamentals] [Sentiment] [FRED Macro] [Satellite or N/A] [RAG Memo]

Includes:
    - FRED time-series line chart in the Macro tab
    - Price return chart in the Fundamentals tab
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd
import streamlit as st

if TYPE_CHECKING:
    from agents.crew import FinancialSummary


def _render_fred_chart(series_id: str) -> None:
    """Render a FRED time-series line chart for the last 36 months."""
    try:
        from data.fred_client import FREDClient
        client = FREDClient()
        df = client.get_series(series_id, months=36)
        if df.empty:
            st.caption("No FRED data available for chart.")
            return
        chart_df = df[["date", "value"]].set_index("date")
        chart_df.columns = [series_id]
        st.line_chart(chart_df, use_container_width=True)
    except Exception as exc:
        st.caption(f"Chart unavailable: {exc}")


def _render_price_chart(ticker: str) -> None:
    """Render a 1-year closing price chart via yfinance."""
    try:
        from data.price_client import PriceClient
        client = PriceClient()
        hist = client.get_history(ticker, period="1y")
        if hist is None or hist.empty:
            st.caption("No price data available for chart.")
            return
        chart_df = hist[["Close"]].copy()
        chart_df.columns = [f"{ticker} Close"]
        st.line_chart(chart_df, use_container_width=True)

        # Show return metrics below chart
        ret_1y = client.get_return_1y(ticker)
        mom_3m = client.get_momentum_3m(ticker)
        price = client.get_current_price(ticker)
        col1, col2, col3 = st.columns(3)
        col1.metric("Current Price", f"${price:,.2f}" if price else "—")
        col2.metric("1Y Return", f"{ret_1y:+.1%}" if ret_1y is not None else "—")
        col3.metric("3M Momentum", f"{mom_3m:+.1%}" if mom_3m is not None else "—")
    except Exception as exc:
        st.caption(f"Price chart unavailable: {exc}")


def render_summary_card(summary: "FinancialSummary") -> None:
    """
    Render a complete FinancialSummary as a multi-panel Streamlit card.

    The 5 panels map to the 5 signal layers in the research pipeline:
    sentiment, macro (FRED), fundamentals (XLS), satellite (Copernicus),
    and the optional RAG-generated research memo.
    """
    from data.tickers import UNIVERSE

    meta = UNIVERSE.get(summary.ticker)
    company = meta.company_name if meta else summary.ticker

    st.header(f"{summary.ticker} — {company}")
    st.caption(f"Generated: {summary.generated_at.strftime('%Y-%m-%d %H:%M UTC')}")

    # ── Spike banner ────────────────────────────────────────────────
    if summary.spike_result.is_spike:
        color = "red" if summary.spike_result.spike_type == "BEAR" else "green"
        st.markdown(
            f"<div style='background:{color};color:white;padding:8px;border-radius:4px;"
            f"text-align:center;font-weight:bold;'>"
            f"{'⚡' if summary.spike_result.spike_type == 'BULL' else '🔻'} "
            f"{summary.spike_result.spike_type} SPIKE DETECTED — "
            f"bull_prob={summary.spike_result.bull_prob:.2f}, "
            f"sentiment={summary.spike_result.sentiment_compound:+.3f}"
            f"</div>",
            unsafe_allow_html=True,
        )

    # ── 5-panel layout ──────────────────────────────────────────────
    tab_fund, tab_sent, tab_macro, tab_sat, tab_memo = st.tabs(
        ["Fundamentals", "Sentiment", "FRED Macro", "Satellite", "RAG Memo"]
    )

    # Panel 1: Fundamentals + Price Chart
    with tab_fund:
        st.subheader("Fundamental Analysis")
        if "No XLS data" in summary.fundamental_score:
            st.info(summary.fundamental_score)
        else:
            st.text(summary.fundamental_score)

        st.subheader("Price Returns")
        _render_price_chart(summary.ticker)

    # Panel 2: Sentiment
    with tab_sent:
        st.subheader("News Sentiment")
        sent = summary.sentiment_signal
        col1, col2, col3 = st.columns(3)
        col1.metric("Tone", sent["tone"])
        col2.metric("Compound", f"{sent['compound']:+.3f}")
        col3.metric("Bull Ratio", f"{sent['bull_ratio']:.0%}")
        st.caption(f"Based on {sent['headline_count']} headlines")

    # Panel 3: FRED Macro + Time-Series Chart
    with tab_macro:
        st.subheader("Macro Environment")
        macro = summary.macro_signal
        col1, col2, col3 = st.columns(3)
        col1.metric("Signal", macro["signal_direction"])
        col2.metric("YoY Change", f"{macro['yoy_pct']:+.2f}%")
        col3.metric("Latest Value", f"{macro['latest_value_B']:,.0f}")
        st.caption(f"Series: {macro['driver_name']} ({macro['series_id']})")
        st.caption(f"As of: {macro['latest_date']}")

        st.subheader(f"{macro['series_id']} — 36-Month Trend")
        _render_fred_chart(macro["series_id"])

    # Panel 4: Satellite
    with tab_sat:
        st.subheader("Satellite Signal (Copernicus NDVI)")
        if summary.satellite_signal and "N/A" in summary.satellite_signal:
            st.info(summary.satellite_signal)
        elif summary.satellite_signal:
            st.text(summary.satellite_signal)
        else:
            st.info("No satellite data available for this ticker.")

    # Panel 5: RAG Memo
    with tab_memo:
        st.subheader("AI Research Memo")
        if summary.rag_memo:
            st.markdown(summary.rag_memo)
        else:
            st.info(
                "No memo generated — spike threshold not crossed. "
                f"(bull_prob={summary.spike_result.bull_prob:.2f}, "
                f"threshold=0.90)"
            )

    # ── Risk Flags ──────────────────────────────────────────────────
    st.subheader("Risk Flags")
    for flag in summary.risk_flags:
        st.warning(flag)

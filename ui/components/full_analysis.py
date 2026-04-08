"""
full_analysis.py — Full Analysis tab: FRED macro chart + metrics,
sentiment detail, satellite signal, risk flags, and RAG research memo.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd
import streamlit as st

if TYPE_CHECKING:
    from agents.crew import FinancialSummary


def _render_fred_chart(series_id: str) -> None:
    """Render a FRED 36-month line chart."""
    try:
        from data.fred_client import FREDClient
        client = FREDClient()
        df = client.get_series(series_id, months=36)
        if df.empty:
            st.caption("No FRED data available.")
            return
        chart_df = df[["date", "value"]].set_index("date")
        chart_df.columns = [series_id]
        st.line_chart(chart_df, use_container_width=True)
    except Exception as exc:
        st.caption(f"FRED chart unavailable: {exc}")


def render_full_analysis(summary: "FinancialSummary") -> None:
    """Render the Full Analysis tab — FRED, sentiment, satellite, risk, memo."""
    macro = summary.macro_signal
    sent = summary.sentiment_signal

    # ═══════════════════════════════════════════════════════════════
    # Section 1: FRED Macro
    # ═══════════════════════════════════════════════════════════════
    st.subheader("FRED Macro Environment")

    c1, c2, c3 = st.columns(3)
    c1.metric("Signal", macro["signal_direction"])
    c2.metric("YoY Change", f"{macro['yoy_pct']:+.2f}%")
    c3.metric("Latest Value", f"{macro['latest_value_B']:,.0f}")

    st.caption(f"Series: {macro['driver_name']} (`{macro['series_id']}`)")
    st.caption(f"As of: {macro['latest_date']}")

    st.markdown(f"**{macro['series_id']} — 36-Month Trend**")
    _render_fred_chart(macro["series_id"])

    # ═══════════════════════════════════════════════════════════════
    # Section 2: Sentiment Detail
    # ═══════════════════════════════════════════════════════════════
    st.divider()
    st.subheader("News Sentiment")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tone", sent["tone"])
    c2.metric("Compound", f"{sent['compound']:+.4f}")
    c3.metric("Bull Ratio", f"{sent['bull_ratio']:.0%}")
    c4.metric("Headlines", str(sent["headline_count"]))

    # Sentiment bar breakdown
    if sent.get("pos") is not None:
        bar_data = pd.DataFrame({
            "Positive": [sent["pos"]],
            "Negative": [sent.get("neg", 0)],
            "Neutral": [1 - sent["pos"] - sent.get("neg", 0)],
        })
        st.bar_chart(bar_data.T.rename(columns={0: "Score"}), use_container_width=True)

    # ═══════════════════════════════════════════════════════════════
    # Section 3: Satellite Signal
    # ═══════════════════════════════════════════════════════════════
    st.divider()
    st.subheader("Satellite Signal (Copernicus NDVI)")

    if summary.satellite_signal:
        if "N/A" in summary.satellite_signal:
            st.info(summary.satellite_signal)
        else:
            st.text(summary.satellite_signal)
    else:
        st.info("No satellite data for this ticker.")

    # ═══════════════════════════════════════════════════════════════
    # Section 4: Risk Flags
    # ═══════════════════════════════════════════════════════════════
    st.divider()
    st.subheader("Risk Flags")

    if summary.risk_flags:
        for i, flag in enumerate(summary.risk_flags, 1):
            st.warning(f"**{i}.** {flag}")
    else:
        st.success("No material risk flags identified.")

    # ═══════════════════════════════════════════════════════════════
    # Section 5: RAG Research Memo
    # ═══════════════════════════════════════════════════════════════
    st.divider()
    st.subheader("AI Research Memo")

    if summary.rag_memo:
        st.markdown(summary.rag_memo)
    else:
        st.info(
            f"No memo generated — spike threshold not crossed. "
            f"(bull_prob={summary.spike_result.bull_prob:.2f}, threshold=0.90)"
        )
        if st.button("Force Generate Memo", key="force_memo"):
            with st.spinner("Generating memo via Anthropic API..."):
                try:
                    from rag.memo_generator import MemoGenerator
                    gen = MemoGenerator()
                    summary.rag_memo = gen.generate(summary.ticker, summary)
                    st.rerun()
                except Exception as exc:
                    st.error(f"Memo generation failed: {exc}")

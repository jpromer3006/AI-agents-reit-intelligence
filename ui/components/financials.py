"""
financials.py — Financials tab: price chart, yfinance key stats,
volume chart, and XLS fundamental data if available.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd
import streamlit as st
import yfinance as yf

if TYPE_CHECKING:
    from agents.crew import FinancialSummary


def _get_yfinance_info(ticker: str) -> dict:
    """Fetch key stats from yfinance .info dict (cached in session)."""
    cache_key = f"_yf_info_{ticker}"
    if cache_key in st.session_state:
        return st.session_state[cache_key]
    try:
        info = yf.Ticker(ticker).info or {}
    except Exception:
        info = {}
    st.session_state[cache_key] = info
    return info


def _get_history(ticker: str, period: str = "1y") -> pd.DataFrame | None:
    """Fetch price history (cached in session)."""
    cache_key = f"_yf_hist_{ticker}_{period}"
    if cache_key in st.session_state:
        return st.session_state[cache_key]
    try:
        hist = yf.Ticker(ticker).history(period=period)
        if hist.empty:
            return None
        st.session_state[cache_key] = hist
        return hist
    except Exception:
        return None


def render_financials(summary: "FinancialSummary") -> None:
    """Render the Financials tab with price charts and public yfinance data."""
    ticker = summary.ticker
    info = _get_yfinance_info(ticker)

    # ── Header metrics ──────────────────────────────────────────────
    c1, c2, c3, c4, c5 = st.columns(5)
    price = info.get("currentPrice") or info.get("regularMarketPrice")
    c1.metric("Price", f"${price:,.2f}" if price else "—")

    mkt_cap = info.get("marketCap")
    if mkt_cap:
        if mkt_cap >= 1e9:
            c2.metric("Market Cap", f"${mkt_cap/1e9:.1f}B")
        else:
            c2.metric("Market Cap", f"${mkt_cap/1e6:.0f}M")
    else:
        c2.metric("Market Cap", "—")

    pe = info.get("trailingPE")
    c3.metric("P/E (TTM)", f"{pe:.1f}" if pe else "—")

    div_yield = info.get("dividendYield")
    c4.metric("Div Yield", f"{div_yield:.2f}%" if div_yield else "—")

    beta = info.get("beta")
    c5.metric("Beta", f"{beta:.2f}" if beta else "—")

    # ── Price chart ─────────────────────────────────────────────────
    st.subheader("Price — 1 Year")
    hist = _get_history(ticker, "1y")
    if hist is not None and not hist.empty:
        chart_df = hist[["Close"]].copy()
        chart_df.columns = [f"{ticker}"]
        st.line_chart(chart_df, use_container_width=True)

        # Return metrics
        from data.price_client import PriceClient
        pc = PriceClient()
        # Inject cached history to avoid duplicate fetch
        pc._cache[ticker] = hist[["Close"]]
        r1, r2, r3 = st.columns(3)
        ret_1y = pc.get_return_1y(ticker)
        mom_3m = pc.get_momentum_3m(ticker)
        r1.metric("Current Close", f"${hist['Close'].iloc[-1]:,.2f}")
        r2.metric("1Y Return", f"{ret_1y:+.1%}" if ret_1y is not None else "—")
        r3.metric("3M Momentum", f"{mom_3m:+.1%}" if mom_3m is not None else "—")
    else:
        st.info("Price data unavailable.")

    # ── Volume chart ────────────────────────────────────────────────
    if hist is not None and "Volume" in hist.columns:
        st.subheader("Volume — 1 Year")
        vol_df = hist[["Volume"]].copy()
        vol_df.columns = ["Volume"]
        st.bar_chart(vol_df, use_container_width=True)

    # ── Key financials table ────────────────────────────────────────
    st.divider()
    st.subheader("Key Financial Data")

    fin_left, fin_right = st.columns(2)

    with fin_left:
        st.markdown("**Income & Margins**")
        rows = [
            ("Revenue", _fmt_big(info.get("totalRevenue"))),
            ("Gross Margin", _fmt_pct(info.get("grossMargins"))),
            ("Operating Margin", _fmt_pct(info.get("operatingMargins"))),
            ("Profit Margin", _fmt_pct(info.get("profitMargins"))),
            ("EBITDA", _fmt_big(info.get("ebitda"))),
            ("EPS (TTM)", f"${info['trailingEps']:.2f}" if info.get("trailingEps") else "—"),
        ]
        st.table(pd.DataFrame(rows, columns=["Metric", "Value"]).set_index("Metric"))

    with fin_right:
        st.markdown("**Balance Sheet & Valuation**")
        rows = [
            ("Total Debt", _fmt_big(info.get("totalDebt"))),
            ("Total Cash", _fmt_big(info.get("totalCash"))),
            ("D/E Ratio", f"{info['debtToEquity'] / 100:.2f}x" if info.get("debtToEquity") else "—"),
            ("Book Value", f"${info['bookValue']:.2f}" if info.get("bookValue") else "—"),
            ("P/B Ratio", f"{info['priceToBook']:.2f}" if info.get("priceToBook") else "—"),
            ("EV/EBITDA", f"{info['enterpriseToEbitda']:.1f}" if info.get("enterpriseToEbitda") else "—"),
        ]
        st.table(pd.DataFrame(rows, columns=["Metric", "Value"]).set_index("Metric"))

    # ── XLS Knowledge Base ──────────────────────────────────────────
    if summary.fundamental_score and "No XLS data" not in summary.fundamental_score:
        st.divider()
        st.subheader("S&P Capital IQ Data (Knowledge Base)")
        st.text(summary.fundamental_score)


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _fmt_big(val) -> str:
    if val is None:
        return "—"
    v = float(val)
    if abs(v) >= 1e9:
        return f"${v/1e9:.2f}B"
    if abs(v) >= 1e6:
        return f"${v/1e6:.0f}M"
    return f"${v:,.0f}"


def _fmt_pct(val) -> str:
    if val is None:
        return "—"
    return f"{float(val):.1%}"

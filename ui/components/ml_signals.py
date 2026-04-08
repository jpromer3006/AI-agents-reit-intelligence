"""
ml_signals.py — ML Signals tab: Bloomberg-style visual cards.

Three visual panels:
    1. Bull probability arc gauge (plotly)
    2. Sentiment horizontal bar chart (plotly)
    3. FRED macro driver 24-month line chart (plotly)

No tables, no JSON, no raw data dumps.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import plotly.graph_objects as go
import streamlit as st

if TYPE_CHECKING:
    from agents.crew import FinancialSummary

# ---------------------------------------------------------------------------
# Dark theme colours (Bloomberg-inspired)
# ---------------------------------------------------------------------------
_BG = "#0e1117"
_CARD_BG = "#161b22"
_GREEN = "#00c853"
_RED = "#ff1744"
_AMBER = "#ffc107"
_GREY = "#8b949e"
_WHITE = "#e6edf3"

_PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font_color=_WHITE,
    font_size=13,
    margin=dict(l=0, r=0, t=30, b=0),
)


def _bull_prob_gauge(bull_prob: float, spike_type: str) -> go.Figure:
    """Semicircular gauge for RF bull probability."""
    if spike_type == "BULL":
        bar_color = _GREEN
    elif spike_type == "BEAR":
        bar_color = _RED
    else:
        bar_color = _AMBER if bull_prob >= 0.6 else _GREY

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=bull_prob * 100,
        number={"suffix": "%", "font": {"size": 48, "color": _WHITE}},
        title={"text": "Bull Probability", "font": {"size": 16, "color": _GREY}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 0, "tickcolor": _GREY,
                     "tickfont": {"size": 11, "color": _GREY}},
            "bar": {"color": bar_color, "thickness": 0.75},
            "bgcolor": "#21262d",
            "borderwidth": 0,
            "steps": [
                {"range": [0, 35], "color": "rgba(255,23,68,0.12)"},
                {"range": [35, 65], "color": "rgba(255,193,7,0.08)"},
                {"range": [65, 100], "color": "rgba(0,200,83,0.12)"},
            ],
            "threshold": {
                "line": {"color": _WHITE, "width": 2},
                "thickness": 0.8,
                "value": 90,  # spike threshold
            },
        },
    ))
    fig.update_layout(**_PLOTLY_LAYOUT, height=260)
    return fig


def _sentiment_bars(sent: dict) -> go.Figure:
    """Horizontal bar chart showing positive / negative / neutral split."""
    pos = sent.get("pos", 0)
    neg = sent.get("neg", 0)
    neu = max(0, 1 - pos - neg)

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=["Sentiment"],
        x=[pos], name="Positive", orientation="h",
        marker_color=_GREEN, text=f"{pos:.0%}", textposition="inside",
        textfont=dict(size=14, color="white"),
    ))
    fig.add_trace(go.Bar(
        y=["Sentiment"],
        x=[neg], name="Negative", orientation="h",
        marker_color=_RED, text=f"{neg:.0%}", textposition="inside",
        textfont=dict(size=14, color="white"),
    ))
    fig.add_trace(go.Bar(
        y=["Sentiment"],
        x=[neu], name="Neutral", orientation="h",
        marker_color="#30363d", text=f"{neu:.0%}", textposition="inside",
        textfont=dict(size=14, color=_GREY),
    ))
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font_color=_WHITE,
        font_size=13,
        barmode="stack",
        height=80,
        showlegend=False,
        xaxis=dict(visible=False, range=[0, 1]),
        yaxis=dict(visible=False),
        margin=dict(l=0, r=0, t=0, b=0),
    )
    return fig


def _fred_line_chart(series_id: str, driver_name: str) -> go.Figure | None:
    """24-month FRED time-series line chart with area fill."""
    try:
        from data.fred_client import FREDClient
        client = FREDClient()
        df = client.get_series(series_id, months=24)
        if df.empty:
            return None
    except Exception:
        return None

    dates = df["date"]
    values = df["value"]

    # Determine trend colour from first vs last value
    trend_color = _GREEN if values.iloc[-1] >= values.iloc[0] else _RED

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=dates, y=values,
        mode="lines",
        line=dict(color=trend_color, width=2.5),
        fill="tozeroy",
        fillcolor=trend_color.replace(")", ",0.08)").replace("rgb", "rgba") if "rgb" in trend_color else
                  f"rgba({int(trend_color[1:3],16)},{int(trend_color[3:5],16)},{int(trend_color[5:7],16)},0.08)",
        hovertemplate="%{x|%b %Y}<br>%{y:,.0f}<extra></extra>",
    ))
    fig.update_layout(
        **_PLOTLY_LAYOUT,
        height=280,
        title=dict(text=driver_name, font=dict(size=14, color=_GREY)),
        xaxis=dict(
            showgrid=False, gridcolor="#21262d",
            tickfont=dict(size=11, color=_GREY),
        ),
        yaxis=dict(
            showgrid=True, gridcolor="#21262d",
            tickfont=dict(size=11, color=_GREY),
            tickformat=",",
        ),
    )
    return fig


# ---------------------------------------------------------------------------
# Main render
# ---------------------------------------------------------------------------

def render_ml_signals(summary: "FinancialSummary") -> None:
    """Render the ML Signals tab as Bloomberg-style visual cards."""
    spike = summary.spike_result
    sent = summary.sentiment_signal
    macro = summary.macro_signal

    # ── Row 1: Gauge + Sentiment side-by-side ───────────────────────
    left, right = st.columns([1, 1])

    with left:
        st.plotly_chart(
            _bull_prob_gauge(spike.bull_prob, spike.spike_type),
            use_container_width=True, key="gauge",
        )
        # Signal badges below gauge
        c1, c2, c3 = st.columns(3)
        _badge(c1, "SPIKE", spike.spike_type,
               _GREEN if spike.spike_type == "BULL" else _RED if spike.spike_type == "BEAR" else _GREY)
        _badge(c2, "RAG MEMO", "ON" if spike.triggered_rag else "OFF",
               _GREEN if spike.triggered_rag else _GREY)
        _badge(c3, "MACRO", macro["signal_direction"],
               _GREEN if macro["signal_direction"] == "TAILWIND" else _RED if macro["signal_direction"] == "HEADWIND" else _AMBER)

    with right:
        # Sentiment header
        tone_color = _GREEN if sent["tone"] == "BULL" else _RED if sent["tone"] == "BEAR" else _AMBER
        st.markdown(
            f"<div style='text-align:center;margin-bottom:4px'>"
            f"<span style='font-size:42px;font-weight:700;color:{tone_color}'>"
            f"{sent['compound']:+.3f}</span>"
            f"<br><span style='color:{_GREY};font-size:14px'>VADER Compound — "
            f"{sent['headline_count']} headlines</span></div>",
            unsafe_allow_html=True,
        )
        st.plotly_chart(
            _sentiment_bars(sent),
            use_container_width=True, key="sent_bars",
        )
        # Bull ratio bar
        st.markdown(
            f"<div style='margin-top:8px'>"
            f"<span style='color:{_GREY};font-size:13px'>Bull Ratio</span></div>",
            unsafe_allow_html=True,
        )
        st.progress(sent["bull_ratio"])

        # Tone label
        st.markdown(
            f"<div style='text-align:center;margin-top:12px'>"
            f"<span style='background:{tone_color};color:#000;padding:4px 16px;"
            f"border-radius:4px;font-weight:600;font-size:15px'>"
            f"{sent['tone']}</span></div>",
            unsafe_allow_html=True,
        )

    # ── Row 2: FRED line chart full-width ───────────────────────────
    st.markdown("---")
    fred_fig = _fred_line_chart(macro["series_id"], macro["driver_name"])
    if fred_fig:
        mc1, mc2, mc3 = st.columns(3)
        _badge(mc1, macro["series_id"], f"{macro['yoy_pct']:+.1f}% YoY",
               _GREEN if macro["signal_direction"] == "TAILWIND" else _RED if macro["signal_direction"] == "HEADWIND" else _AMBER)
        _badge(mc2, "LATEST", f"{macro['latest_value_B']:,.0f}", _WHITE)
        _badge(mc3, "AS OF", macro["latest_date"], _GREY)

        st.plotly_chart(fred_fig, use_container_width=True, key="fred_chart")
    else:
        st.info("FRED data unavailable.")


# ---------------------------------------------------------------------------
# Badge helper
# ---------------------------------------------------------------------------

def _badge(col, label: str, value: str, color: str) -> None:
    """Render a small label + value badge in a column."""
    col.markdown(
        f"<div style='text-align:center;padding:6px 0'>"
        f"<div style='color:{_GREY};font-size:11px;text-transform:uppercase;letter-spacing:1px'>{label}</div>"
        f"<div style='color:{color};font-size:18px;font-weight:600'>{value}</div>"
        f"</div>",
        unsafe_allow_html=True,
    )

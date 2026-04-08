"""
fred_tool.py — CrewAI tool wrapper around FREDClient.

Exposes macro construction spending signal as a @tool. The macro_agent
uses this to classify the spending environment as TAILWIND/HEADWIND/NEUTRAL
and estimate revenue implications for EPC/infrastructure names.
"""

from crewai.tools import tool
from data.fred_client import FREDClient

_client = FREDClient()


@tool("fred_tool")
def fred_tool(ticker: str) -> str:
    """
    Pull the relevant FRED macroeconomic construction spending series for a
    given infrastructure or EPC ticker, compute the year-over-year percentage
    change, and classify the spending environment as TAILWIND, HEADWIND, or
    NEUTRAL. TAILWIND means spending is growing >+2% YoY, HEADWIND means
    contracting >-2% YoY. Use this when you need to assess whether macro
    construction trends support or pressure a company's revenue outlook.
    Input: ticker symbol as a string (e.g. 'PWR', 'GVA', 'MTZ').
    """
    signal = _client.get_macro_signal(ticker)
    return (
        f"FRED macro signal for {signal['ticker']}:\n"
        f"  Driver series: {signal['driver_name']}\n"
        f"  Series ID:     {signal['series_id']}\n"
        f"  Latest value:  {signal['latest_value_B']:,.1f} (as of {signal['latest_date']})\n"
        f"  YoY change:    {signal['yoy_pct']:+.2f}%\n"
        f"  Signal:        {signal['signal_direction']}\n"
        f"  Implication:   {'Spending tailwinds support backlog growth over next 3-6 months.' if signal['signal_direction'] == 'TAILWIND' else 'Spending contraction may pressure new awards and backlog.' if signal['signal_direction'] == 'HEADWIND' else 'Spending trend is flat; limited directional macro catalyst.'}"
    )

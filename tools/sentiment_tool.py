"""
sentiment_tool.py — CrewAI tool wrapper around SentimentClient.

Exposes news fetch + VADER scoring as a single @tool that CrewAI agents
can invoke by name. The description string is what CrewAI uses to decide
when to call this tool.
"""

from crewai.tools import tool
from data.sentiment_client import SentimentClient

_client = SentimentClient()


@tool("sentiment_tool")
def sentiment_tool(ticker: str) -> str:
    """
    Fetch recent news headlines for a stock ticker and score them with VADER
    sentiment analysis. Returns a structured signal: BULL, BEAR, or NEUTRAL,
    with compound score, bull_ratio, and headline count. Use this tool
    whenever you need to assess current market sentiment for a given ticker.
    Input: ticker symbol as a string (e.g. 'PWR', 'MTZ').
    """
    result = _client.full_signal(ticker)
    headlines_preview = "\n".join(f"  - {h}" for h in result["headlines"][:5])
    return (
        f"Sentiment signal for {ticker}:\n"
        f"  Tone:     {result['tone']}\n"
        f"  Compound: {result['compound']:.4f}\n"
        f"  Bull ratio: {result['bull_ratio']:.2%}\n"
        f"  Headlines scored: {result['headline_count']}\n"
        f"  Top headlines:\n{headlines_preview}"
    )

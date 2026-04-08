"""
fundamentals_tool.py — CrewAI tool wrapper around FinancialKnowledgeBase.

Retrieves key financial metrics for a ticker from the XLS knowledge base
and formats them for analyst agent consumption. Falls back gracefully when
no XLS file is available for a ticker.
"""

from crewai.tools import tool
from rag.knowledge_base import FinancialKnowledgeBase

_kb = FinancialKnowledgeBase()


@tool("fundamentals_tool")
def fundamentals_tool(ticker: str) -> str:
    """
    Retrieve key financial metrics for a given ticker from the S&P Capital IQ
    XLS knowledge base. Returns revenue growth, EBITDA margin, net income,
    D/E ratio, and operating margin for the last available years. Use this
    tool when you need to assess the financial health or fundamental quality
    of an infrastructure or EPC company. Returns 'N/A' if no XLS file is
    available for the ticker.
    Input: ticker symbol as a string (e.g. 'PWR', 'AGX').
    """
    context = _kb.get_context(ticker)
    if context is None:
        return (
            f"Fundamentals for {ticker}: No XLS data available in knowledge base. "
            f"Fundamental score cannot be computed — use sentiment and macro signals only."
        )
    return f"Fundamentals for {ticker}:\n{context}"

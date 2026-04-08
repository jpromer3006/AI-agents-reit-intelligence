"""
knowledge_base.py — Load and chunk XLS financial data for the RAG pipeline.

Reads S&P Capital IQ XLS exports for each ticker in the universe, extracts
key financial rows (Revenue, EBITDA, Net Income, D/E Ratio, Operating Margin),
and stores the last 5 years of data per metric. Produces formatted context
strings ready for injection into LLM prompts.

If no XLS file exists for a ticker, returns None gracefully so downstream
layers can skip the fundamental signal.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

import pandas as pd

from data.tickers import UNIVERSE

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# XLS file mapping — each ticker maps to its Capital IQ export filename.
# Files expected in the project data directory (configurable via env var).
# ---------------------------------------------------------------------------
XLS_DIR = Path(os.environ.get("XLS_DATA_DIR", Path(__file__).parent.parent / "data" / "xls"))

# Key financial rows to extract (case-insensitive partial match)
TARGET_METRICS = [
    "Revenue",
    "EBITDA",
    "Net Income",
    "D/E Ratio",
    "Operating Margin",
]


class FinancialKnowledgeBase:
    """
    Loads and caches financial data from XLS exports for the 20-ticker
    infrastructure/EPC universe.

    The knowledge base is the primary data source for the analyst_agent
    (via fundamentals_tool) and for RAG memo generation. All data is
    read-only — no writes to the XLS files.
    """

    def __init__(self, xls_dir: Optional[Path] = None):
        self._xls_dir = xls_dir or XLS_DIR
        self._cache: dict[str, Optional[pd.DataFrame]] = {}
        logger.info(f"FinancialKnowledgeBase: XLS dir = {self._xls_dir}")

    def _find_xls_file(self, ticker: str) -> Optional[Path]:
        """
        Locate the XLS file for a ticker by checking the universe metadata
        filename, then falling back to common naming patterns.
        """
        meta = UNIVERSE.get(ticker)
        if meta is None:
            return None

        # Primary: use filename from universe metadata
        if meta.xls_filename:
            path = self._xls_dir / meta.xls_filename
            if path.exists():
                return path

        # Fallback patterns
        for pattern in [
            f"{ticker}_financials.xlsx",
            f"{ticker}_financials.xls",
            f"{ticker}.xlsx",
            f"{ticker}.xls",
        ]:
            path = self._xls_dir / pattern
            if path.exists():
                return path

        return None

    def load_ticker(self, ticker: str) -> Optional[pd.DataFrame]:
        """
        Load the XLS file for a ticker and extract key financial metrics.

        Returns None if no XLS file is found (graceful degradation).
        The analyst agent will skip the fundamental signal layer for
        tickers without XLS data.

        Parameters
        ----------
        ticker : str

        Returns
        -------
        pd.DataFrame or None
            DataFrame with columns: metric, year_1, year_2, ..., year_5
            (most recent 5 years). None if file not found.
        """
        if ticker in self._cache:
            return self._cache[ticker]

        xls_path = self._find_xls_file(ticker)
        if xls_path is None:
            logger.info(f"No XLS file found for {ticker} in {self._xls_dir}")
            self._cache[ticker] = None
            return None

        try:
            df = pd.read_excel(xls_path, engine="openpyxl")
        except Exception as exc:
            logger.warning(f"Failed to read XLS for {ticker}: {exc}")
            self._cache[ticker] = None
            return None

        # Extract rows matching target metrics
        extracted_rows = []
        for _, row in df.iterrows():
            row_label = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ""
            for metric in TARGET_METRICS:
                if metric.lower() in row_label.lower():
                    # Take last 5 numeric columns as year values
                    numeric_vals = [
                        v for v in row.iloc[1:] if pd.notna(v) and _is_numeric(v)
                    ]
                    last_5 = numeric_vals[-5:] if len(numeric_vals) >= 5 else numeric_vals
                    extracted_rows.append({"metric": metric, "values": last_5})
                    break

        if not extracted_rows:
            logger.warning(f"No target metrics found in XLS for {ticker}")
            self._cache[ticker] = None
            return None

        # Build a clean DataFrame
        max_years = max(len(r["values"]) for r in extracted_rows)
        cols = ["metric"] + [f"year_{i+1}" for i in range(max_years)]
        data = []
        for r in extracted_rows:
            padded = [None] * (max_years - len(r["values"])) + r["values"]
            data.append([r["metric"]] + padded)

        result = pd.DataFrame(data, columns=cols)
        self._cache[ticker] = result
        return result

    def get_context(self, ticker: str) -> Optional[str]:
        """
        Return a formatted string of financial metrics ready for LLM prompt
        injection.

        Returns None if no data available for the ticker.

        Parameters
        ----------
        ticker : str

        Returns
        -------
        str or None
            Multi-line formatted financial context string.
        """
        df = self.load_ticker(ticker)
        if df is None:
            return None

        meta = UNIVERSE.get(ticker)
        company = meta.company_name if meta else ticker
        lines = [f"Financial Summary — {company} ({ticker})", "=" * 50]

        for _, row in df.iterrows():
            metric = row["metric"]
            values = [row[c] for c in df.columns[1:] if pd.notna(row[c])]
            formatted = [_format_value(metric, v) for v in values]
            years_str = " → ".join(formatted)
            lines.append(f"  {metric}: {years_str}")

        lines.append(f"\n  Data source: S&P Capital IQ XLS export")
        lines.append(f"  Note: Values are last {len(df.columns) - 1} available fiscal years.")
        return "\n".join(lines)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_numeric(val) -> bool:
    """Check if a value can be interpreted as a number."""
    try:
        float(val)
        return True
    except (ValueError, TypeError):
        return False


def _format_value(metric: str, val) -> str:
    """Format a financial value based on metric type."""
    try:
        v = float(val)
    except (ValueError, TypeError):
        return str(val)

    if "margin" in metric.lower() or "ratio" in metric.lower():
        return f"{v:.2f}"
    elif abs(v) >= 1e9:
        return f"${v / 1e9:.2f}B"
    elif abs(v) >= 1e6:
        return f"${v / 1e6:.1f}M"
    else:
        return f"${v:,.0f}"


# ---------------------------------------------------------------------------
# Smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    kb = FinancialKnowledgeBase()
    for ticker in ["PWR", "AGX", "MTZ"]:
        print(f"\n--- {ticker} ---")
        ctx = kb.get_context(ticker)
        if ctx:
            print(ctx)
        else:
            print(f"  No XLS data available (expected if {XLS_DIR} is empty)")

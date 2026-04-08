"""
price_client.py — Price and return data for the Infrastructure/EPC universe.

Wraps yfinance to provide standardized 1-year returns and 3-month momentum
for all 20 tickers. Used by the Streamlit UI ticker grid and by the spike
detector feature set.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)


class PriceClient:
    """
    Fetches historical price data and computes return metrics for the
    Infrastructure/EPC universe via yfinance.

    Results are cached in-memory per session to avoid redundant API calls
    when the Streamlit UI renders the 20-ticker grid.
    """

    def __init__(self):
        self._cache: dict[str, pd.DataFrame] = {}

    def get_history(self, ticker: str, period: str = "13mo") -> Optional[pd.DataFrame]:
        """
        Fetch adjusted close price history for a ticker.

        Parameters
        ----------
        ticker : str
        period : str
            yfinance period string. Default '13mo' to support 1Y return + buffer.

        Returns
        -------
        pd.DataFrame or None
            Columns: Date (index), Close. None on fetch failure.
        """
        if ticker in self._cache:
            return self._cache[ticker]

        try:
            stock = yf.Ticker(ticker)
            hist = stock.history(period=period)[["Close"]]
            if hist.empty:
                logger.warning(f"Empty price history for {ticker}")
                return None
            self._cache[ticker] = hist
            return hist
        except Exception as exc:
            logger.warning(f"Price fetch failed for {ticker}: {exc}")
            return None

    def get_return_1y(self, ticker: str) -> Optional[float]:
        """
        Compute 1-year total return (price only, not total return).

        Returns
        -------
        float or None
            Return as a decimal (e.g., 0.25 = +25%). None if insufficient data.
        """
        hist = self.get_history(ticker)
        if hist is None or len(hist) < 252:
            return None
        latest = hist["Close"].iloc[-1]
        year_ago = hist["Close"].iloc[-252]
        if year_ago == 0:
            return None
        return round((latest - year_ago) / year_ago, 4)

    def get_momentum_3m(self, ticker: str) -> Optional[float]:
        """
        Compute 3-month price momentum (63 trading days).

        Returns
        -------
        float or None
        """
        hist = self.get_history(ticker)
        if hist is None or len(hist) < 63:
            return None
        latest = hist["Close"].iloc[-1]
        three_mo = hist["Close"].iloc[-63]
        if three_mo == 0:
            return None
        return round((latest - three_mo) / three_mo, 4)

    def get_current_price(self, ticker: str) -> Optional[float]:
        """Return the most recent closing price."""
        hist = self.get_history(ticker)
        if hist is None or hist.empty:
            return None
        return round(float(hist["Close"].iloc[-1]), 2)

    def get_price_summary(self, ticker: str) -> dict:
        """
        Return a combined price summary dict for UI rendering.

        Returns
        -------
        dict
            Keys: ticker, current_price, return_1y, momentum_3m, data_available
        """
        return {
            "ticker": ticker,
            "current_price": self.get_current_price(ticker),
            "return_1y": self.get_return_1y(ticker),
            "momentum_3m": self.get_momentum_3m(ticker),
            "data_available": self.get_history(ticker) is not None,
        }


if __name__ == "__main__":
    client = PriceClient()
    for ticker in ["PWR", "MTZ", "AGX"]:
        s = client.get_price_summary(ticker)
        r1y = f"{s['return_1y']:+.1%}" if s["return_1y"] is not None else "N/A"
        m3m = f"{s['momentum_3m']:+.1%}" if s["momentum_3m"] is not None else "N/A"
        print(f"{ticker}: ${s['current_price']}  1Y={r1y}  3M={m3m}")

"""
fred_client.py — FRED macroeconomic data client for the Infrastructure/EPC universe.

Uses the public FRED CSV endpoint (no API key required) to pull construction
spending and industrial production series. Classifies each ticker's macro
environment as TAILWIND, HEADWIND, or NEUTRAL based on year-over-year change.

Data flow:
    FREDClient.get_macro_signal(ticker)
        → looks up ticker's FRED driver in tickers.UNIVERSE
        → calls get_series() (cached in memory)
        → calls get_yoy_change()
        → returns signal dict for downstream agents
"""

from __future__ import annotations

import io
import logging
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
import requests

from data.tickers import FRED_SERIES, UNIVERSE

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
TAILWIND_THRESHOLD = 2.0   # YoY % above this → TAILWIND
HEADWIND_THRESHOLD = -2.0  # YoY % below this → HEADWIND


class FREDClient:
    """
    Lightweight FRED client that pulls time-series data via the public CSV
    endpoint and computes macroeconomic signals for the EPC/infrastructure
    equity universe.

    All responses are cached in-memory for the session to avoid redundant
    network calls when multiple tickers share the same FRED driver.
    """

    def __init__(self, timeout: int = 15):
        self._cache: dict[str, pd.DataFrame] = {}
        self._timeout = timeout

    # ------------------------------------------------------------------
    # Core data fetch
    # ------------------------------------------------------------------

    def get_series(self, series_id: str, months: int = 36) -> pd.DataFrame:
        """
        Fetch a FRED time series and return a tidy DataFrame.

        Parameters
        ----------
        series_id : str
            FRED series identifier (e.g., 'PNRESCONS').
        months : int
            Number of most-recent months to return. Default 36.

        Returns
        -------
        pd.DataFrame
            Columns: date (datetime), value (float), series_id (str),
            series_name (str). Rows sorted oldest-first.
        """
        if series_id in self._cache:
            df = self._cache[series_id].copy()
        else:
            url = FRED_CSV_URL.format(series_id=series_id)
            logger.info(f"FRED fetch: {url}")
            try:
                resp = requests.get(url, timeout=self._timeout)
                resp.raise_for_status()
            except requests.RequestException as exc:
                raise FREDClientError(f"Failed to fetch FRED series '{series_id}': {exc}") from exc

            df = pd.read_csv(io.StringIO(resp.text))
            df.columns = ["date", "value"]
            df["date"] = pd.to_datetime(df["date"])
            # FRED uses '.' for missing — coerce to NaN
            df["value"] = pd.to_numeric(df["value"], errors="coerce")
            df = df.dropna(subset=["value"]).sort_values("date").reset_index(drop=True)
            df["series_id"] = series_id
            df["series_name"] = FRED_SERIES.get(series_id, series_id)
            self._cache[series_id] = df.copy()

        # Trim to requested window
        cutoff = df["date"].max() - pd.DateOffset(months=months)
        return df[df["date"] >= cutoff].reset_index(drop=True)

    # ------------------------------------------------------------------
    # Derived signals
    # ------------------------------------------------------------------

    def get_yoy_change(self, series_id: str) -> float:
        """
        Compute year-over-year percentage change from the latest available
        data point versus the same month one year prior.

        Returns
        -------
        float
            YoY percentage change. Returns 0.0 if insufficient history.
        """
        df = self.get_series(series_id, months=15)  # need ~13 months
        if len(df) < 13:
            logger.warning(f"Insufficient data for YoY on {series_id} ({len(df)} rows)")
            return 0.0

        latest_val = df.iloc[-1]["value"]
        prior_val = df.iloc[-13]["value"]  # ~12 months ago

        if prior_val == 0 or pd.isna(prior_val):
            return 0.0

        return round(((latest_val - prior_val) / abs(prior_val)) * 100, 2)

    def get_macro_signal(self, ticker: str) -> dict:
        """
        Produce a structured macro signal dict for a given ticker.

        Looks up the ticker's FRED driver, fetches the series, and
        classifies the environment as TAILWIND / HEADWIND / NEUTRAL.
        For tickers outside the 20-stock universe, defaults to PNRESCONS.

        Parameters
        ----------
        ticker : str
            Ticker symbol. Universe tickers use their mapped FRED driver;
            non-universe tickers default to PNRESCONS.

        Returns
        -------
        dict
            Keys:
                ticker          — the requested ticker
                series_id       — FRED series used
                driver_name     — human-readable series name
                latest_value_B  — most recent level (raw FRED units, typically $B SAAR)
                latest_date     — date of most recent observation
                yoy_pct         — year-over-year % change
                signal_direction — 'TAILWIND' | 'HEADWIND' | 'NEUTRAL'
        """
        meta = UNIVERSE.get(ticker)
        series_id = meta.fred_driver if meta else "PNRESCONS"
        df = self.get_series(series_id, months=36)
        yoy = self.get_yoy_change(series_id)

        latest_row = df.iloc[-1]
        latest_val = float(latest_row["value"])
        latest_date = latest_row["date"]

        if yoy > TAILWIND_THRESHOLD:
            direction = "TAILWIND"
        elif yoy < HEADWIND_THRESHOLD:
            direction = "HEADWIND"
        else:
            direction = "NEUTRAL"

        return {
            "ticker": ticker,
            "series_id": series_id,
            "driver_name": FRED_SERIES.get(series_id, series_id),
            "latest_value_B": round(latest_val, 2),
            "latest_date": latest_date.strftime("%Y-%m-%d"),
            "yoy_pct": yoy,
            "signal_direction": direction,
        }


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------

class FREDClientError(Exception):
    """Raised when the FRED CSV endpoint cannot be reached or parsed."""


# ---------------------------------------------------------------------------
# Quick smoke test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import json
    client = FREDClient()

    print("=== FRED Macro Signal: PWR ===")
    signal = client.get_macro_signal("PWR")
    print(json.dumps(signal, indent=2))

    print("\n=== FRED Macro Signal: MTZ (Oil & Gas driver) ===")
    signal_mtz = client.get_macro_signal("MTZ")
    print(json.dumps(signal_mtz, indent=2))

    print("\n=== FRED Macro Signal: GVA (Public spending driver) ===")
    signal_gva = client.get_macro_signal("GVA")
    print(json.dumps(signal_gva, indent=2))

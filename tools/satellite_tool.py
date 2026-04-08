"""
satellite_tool.py — CrewAI tool wrapper for Copernicus NDVI signal.

Only meaningful for fixed-site tickers AGX (Argan power plant construction)
and ORA (Ormat geothermal plants). For all other tickers in this EPC/
infrastructure universe, FRED macro data is the correct signal — satellite
coverage is too diffuse for mobile project-based contractors.

Before any API call, checks satellite_eligible from tickers.py.
"""

from crewai.tools import tool
from data.tickers import UNIVERSE
from data.copernicus_client import CopernicusClient

_client = CopernicusClient()

_DIFFUSE_MSG = (
    "N/A — mobile EPC footprint, signal too diffuse. "
    "FRED macro signal used instead. "
    "Satellite NDVI is only meaningful for fixed-site operations "
    "(power plant pads, geothermal fields) where ground disturbance "
    "is detectable from orbit. This ticker's projects are geographically "
    "dispersed and change quarterly, making NDVI uninformative."
)


@tool("satellite_tool")
def satellite_tool(ticker: str) -> str:
    """
    Retrieve a Copernicus Sentinel-2 NDVI (Normalized Difference Vegetation
    Index) signal for a fixed-site infrastructure ticker. NDVI detects ground
    disturbance at construction sites — a proxy for active project work.
    Only applicable to AGX (Argan power plants) and ORA (Ormat geothermal).
    For all other tickers in this universe, returns a standardized N/A message
    explaining why satellite data is not used. Input: ticker symbol as a string.
    """
    meta = UNIVERSE.get(ticker)
    if meta is None:
        return f"Ticker '{ticker}' not in universe. Cannot retrieve satellite signal."

    if not meta.satellite_eligible:
        return _DIFFUSE_MSG

    return _client.get_ndvi_signal(ticker)

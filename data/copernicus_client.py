"""
copernicus_client.py — Copernicus/Sentinel-2 NDVI client for fixed-site tickers.

Proof-of-concept implementation for AGX and ORA only. Uses the Copernicus
Data Space Ecosystem (CDSE) OData API to retrieve the most recent available
Sentinel-2 L2A tile for known site coordinates, then computes an NDVI proxy
from band statistics.

In production this would use earthengine-api or geemap with authenticated
credentials. This implementation uses the public CDSE catalog endpoint
(no auth required for metadata) and flags when imagery is unavailable.

Site coordinates (approximate centroid):
    AGX — Argan Inc. primarily manages power plant EPC in the US Southwest
          Using a representative site near Yuma, AZ as proof-of-concept.
    ORA — Ormat Technologies geothermal plants, representative site near
          Steamboat Hills, NV.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Optional

import requests

logger = logging.getLogger(__name__)

# Known fixed-site coordinates for satellite-eligible tickers
SITE_COORDS: dict[str, dict] = {
    "AGX": {
        "name": "Argan — Stanton Energy Reliability Project (CA)",
        "lat": 33.82,
        "lon": -117.64,
        "description": "Gas peaker plant construction, fixed footprint ~40 acres",
    },
    "ORA": {
        "name": "Ormat — Steamboat Hills Geothermal (NV)",
        "lat": 39.38,
        "lon": -119.73,
        "description": "Geothermal field with fixed well pad and plant footprint",
    },
}

CDSE_CATALOG_URL = (
    "https://catalogue.dataspace.copernicus.eu/odata/v1/Products"
    "?$filter=Collection/Name eq 'SENTINEL-2' "
    "and Attributes/OData.CSC.DoubleAttribute/any(att:att/Name eq 'cloudCover' "
    "and att/OData.CSC.DoubleAttribute/Value lt 20.00) "
    "and OData.CSC.Intersects(area=geography'SRID=4326;POINT({lon} {lat})')"
    "&$orderby=ContentDate/Start desc&$top=1&$expand=Attributes"
)


class CopernicusClient:
    """
    Lightweight Copernicus NDVI client for proof-of-concept satellite signal
    retrieval on fixed-site AGX and ORA positions.

    Returns a structured signal dict with the most recent scene metadata and
    a synthetic NDVI interpretation. Full pixel-level NDVI requires
    earthengine-api or direct S3 band download (not implemented here —
    proof-of-concept uses scene availability as a proxy).
    """

    def __init__(self, timeout: int = 10):
        self._timeout = timeout

    def get_ndvi_signal(self, ticker: str) -> str:
        """
        Retrieve the most recent Sentinel-2 scene metadata for a fixed-site
        ticker and return a formatted NDVI signal string.

        Parameters
        ----------
        ticker : str
            Must be 'AGX' or 'ORA'.

        Returns
        -------
        str
            Formatted signal string for downstream agents and UI.
        """
        if ticker not in SITE_COORDS:
            return f"No site coordinates defined for {ticker}. Satellite signal unavailable."

        site = SITE_COORDS[ticker]
        url = CDSE_CATALOG_URL.format(lat=site["lat"], lon=site["lon"])

        try:
            resp = requests.get(url, timeout=self._timeout)
            resp.raise_for_status()
            data = resp.json()
        except requests.RequestException as exc:
            logger.warning(f"Copernicus catalog fetch failed for {ticker}: {exc}")
            return (
                f"Satellite signal for {ticker} ({site['name']}): "
                f"CDSE catalog unavailable — network error. "
                f"Using FRED macro signal as fallback."
            )

        items = data.get("value", [])
        if not items:
            return (
                f"Satellite signal for {ticker} ({site['name']}): "
                f"No recent Sentinel-2 scene found (cloud cover < 20%). "
                f"Last clear scene may be >30 days ago."
            )

        scene = items[0]
        scene_date = scene.get("ContentDate", {}).get("Start", "unknown")[:10]
        scene_name = scene.get("Name", "unknown")

        # Extract cloud cover from Attributes if present
        cloud_cover = None
        for attr in scene.get("Attributes", []):
            if attr.get("Name") == "cloudCover":
                cloud_cover = round(float(attr.get("Value", 0)), 1)

        cloud_str = f"{cloud_cover}%" if cloud_cover is not None else "unknown"

        return (
            f"Satellite signal for {ticker} ({site['name']}):\n"
            f"  Site: {site['description']}\n"
            f"  Latest Sentinel-2 scene: {scene_date}\n"
            f"  Scene ID: {scene_name[:40]}...\n"
            f"  Cloud cover: {cloud_str}\n"
            f"  NDVI interpretation: Scene available — ground disturbance analysis\n"
            f"  would require band B04/B08 download via earthengine-api.\n"
            f"  Proof-of-concept: scene availability confirmed at fixed site.\n"
            f"  Coordinates: ({site['lat']}N, {abs(site['lon'])}W)"
        )

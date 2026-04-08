"""
tickers.py — Universe definition and metadata for the 20-ticker
Infrastructure & EPC equity research system.

Each entry defines sector classification, fixed-site status,
satellite eligibility, and the FRED macroeconomic driver series
most relevant to that company's revenue cycle.
"""

from dataclasses import dataclass, field
from typing import Optional


# ---------------------------------------------------------------------------
# FRED series IDs and human-readable names
# ---------------------------------------------------------------------------
FRED_SERIES = {
    "PNRESCONS":   "Private Non-Residential Construction Spending (SAAR, $B)",
    "TLPBLCONS":   "Total Public Construction Spending (SAAR, $B)",
    "IPN213111N":  "Oil & Gas Well Drilling Production Index",
}

# ---------------------------------------------------------------------------
# Sector sub-categories
# ---------------------------------------------------------------------------
SECTOR_SUBS = {
    "utility_contractor":       "Utility Contractor",
    "power_plant_epc":          "Power Plant EPC",
    "geothermal":               "Geothermal",
    "road_infra":               "Road Infrastructure",
    "telecom_infra":            "Telecom Infrastructure",
    "marine_civil":             "Marine & Civil",
    "aggregate":                "Aggregates & Materials",
    "mechanical_electrical":    "Mechanical & Electrical",
}


# ---------------------------------------------------------------------------
# Ticker dataclass
# ---------------------------------------------------------------------------
@dataclass
class TickerMeta:
    """Metadata for a single equity in the infrastructure/EPC universe."""
    ticker: str
    company_name: str
    sector_sub: str                     # key from SECTOR_SUBS
    fixed_site: bool                    # True if operations are geographically fixed
    satellite_eligible: bool            # True if Copernicus/NDVI signal is meaningful
    fred_driver: str                    # FRED series ID driving revenue
    xls_filename: Optional[str] = None  # Filename of S&P Capital IQ XLS export

    @property
    def fred_series_name(self) -> str:
        return FRED_SERIES.get(self.fred_driver, self.fred_driver)


# ---------------------------------------------------------------------------
# Universe — 20 tickers
# ---------------------------------------------------------------------------
UNIVERSE: dict[str, TickerMeta] = {

    # ── Power Plant EPC / Large-cap EPC ──────────────────────────────────
    "PWR": TickerMeta(
        ticker="PWR",
        company_name="Quanta Services",
        sector_sub="utility_contractor",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="PWR_financials.xlsx",
    ),
    "EME": TickerMeta(
        ticker="EME",
        company_name="EMCOR Group",
        sector_sub="mechanical_electrical",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="EME_financials.xlsx",
    ),
    "FLR": TickerMeta(
        ticker="FLR",
        company_name="Fluor Corporation",
        sector_sub="power_plant_epc",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="FLR_financials.xlsx",
    ),
    "KBR": TickerMeta(
        ticker="KBR",
        company_name="KBR Inc.",
        sector_sub="power_plant_epc",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="KBR_financials.xlsx",
    ),

    # ── Utility / T&D Contractors ────────────────────────────────────────
    "DY": TickerMeta(
        ticker="DY",
        company_name="Dycom Industries",
        sector_sub="telecom_infra",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="DY_financials.xlsx",
    ),
    "AMRC": TickerMeta(
        ticker="AMRC",
        company_name="Ameresco",
        sector_sub="utility_contractor",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="AMRC_financials.xlsx",
    ),
    "APG": TickerMeta(
        ticker="APG",
        company_name="API Group",
        sector_sub="mechanical_electrical",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="APG_financials.xlsx",
    ),
    "PRIM": TickerMeta(
        ticker="PRIM",
        company_name="Primoris Services",
        sector_sub="utility_contractor",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="PRIM_financials.xlsx",
    ),

    # ── Road / Civil Infrastructure ──────────────────────────────────────
    "GVA": TickerMeta(
        ticker="GVA",
        company_name="Granite Construction",
        sector_sub="road_infra",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="TLPBLCONS",
        xls_filename="GVA_financials.xlsx",
    ),
    "TPC": TickerMeta(
        ticker="TPC",
        company_name="Tutor Perini",
        sector_sub="marine_civil",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="TLPBLCONS",
        xls_filename="TPC_financials.xlsx",
    ),
    "SLND": TickerMeta(
        ticker="SLND",
        company_name="Southland Holdings",
        sector_sub="marine_civil",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="TLPBLCONS",
        xls_filename="SLND_financials.xlsx",
    ),
    "ORN": TickerMeta(
        ticker="ORN",
        company_name="Orion Group Holdings",
        sector_sub="marine_civil",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="TLPBLCONS",
        xls_filename="ORN_financials.xlsx",
    ),
    "KNF": TickerMeta(
        ticker="KNF",
        company_name="Knife River Corporation",
        sector_sub="road_infra",
        fixed_site=True,   # quarry/aggregate operations are geographically fixed
        satellite_eligible=False,
        fred_driver="TLPBLCONS",
        xls_filename="KNF_financials.xlsx",
    ),
    "CTRI": TickerMeta(
        ticker="CTRI",
        company_name="Centuri Holdings",
        sector_sub="utility_contractor",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="TLPBLCONS",
        xls_filename="CTRI_financials.xlsx",
    ),
    "MDU": TickerMeta(
        ticker="MDU",
        company_name="MDU Resources",
        sector_sub="road_infra",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="TLPBLCONS",
        xls_filename="MDU_financials.xlsx",
    ),

    # ── Oil & Gas / Pipeline EPC ─────────────────────────────────────────
    "MTZ": TickerMeta(
        ticker="MTZ",
        company_name="MasTec",
        sector_sub="utility_contractor",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="IPN213111N",
        xls_filename="MTZ_financials.xlsx",
    ),
    "WTTR": TickerMeta(
        ticker="WTTR",
        company_name="Select Water Solutions",
        sector_sub="mechanical_electrical",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="IPN213111N",
        xls_filename="WTTR_financials.xlsx",
    ),

    # ── Fixed-site / Satellite-eligible ──────────────────────────────────
    "AGX": TickerMeta(
        ticker="AGX",
        company_name="Argan Inc.",
        sector_sub="power_plant_epc",
        fixed_site=True,
        satellite_eligible=True,   # power plant construction sites trackable via NDVI
        fred_driver="PNRESCONS",
        xls_filename="AGX_financials.xlsx",
    ),
    "ORA": TickerMeta(
        ticker="ORA",
        company_name="Ormat Technologies",
        sector_sub="geothermal",
        fixed_site=True,
        satellite_eligible=True,   # geothermal plant footprints are fixed and detectable
        fred_driver="PNRESCONS",
        xls_filename="ORA_financials.xlsx",
    ),

    # ── Specialty / Other ────────────────────────────────────────────────
    "ALTG": TickerMeta(
        ticker="ALTG",
        company_name="Alta Equipment Group",
        sector_sub="mechanical_electrical",
        fixed_site=False,
        satellite_eligible=False,
        fred_driver="PNRESCONS",
        xls_filename="ALTG_financials.xlsx",
    ),
}

# ---------------------------------------------------------------------------
# Convenience helpers
# ---------------------------------------------------------------------------

def get_ticker(ticker: str) -> TickerMeta:
    """Return TickerMeta for a given ticker symbol. Raises KeyError if unknown."""
    if ticker not in UNIVERSE:
        raise KeyError(f"Ticker '{ticker}' not in universe. Valid tickers: {list(UNIVERSE)}")
    return UNIVERSE[ticker]


def satellite_eligible_tickers() -> list[str]:
    """Return list of tickers where Copernicus NDVI signal is applicable."""
    return [t for t, m in UNIVERSE.items() if m.satellite_eligible]


def tickers_by_fred_driver(series_id: str) -> list[str]:
    """Return all tickers mapped to a given FRED series."""
    return [t for t, m in UNIVERSE.items() if m.fred_driver == series_id]


if __name__ == "__main__":
    print(f"Universe size: {len(UNIVERSE)} tickers\n")
    for ticker, meta in UNIVERSE.items():
        sat = "SAT" if meta.satellite_eligible else "   "
        fix = "FIXED" if meta.fixed_site else "     "
        print(f"  {ticker:<6} {sat} {fix}  FRED={meta.fred_driver:<12}  {meta.company_name}")

    print(f"\nSatellite-eligible: {satellite_eligible_tickers()}")
    print(f"FRED PNRESCONS group: {tickers_by_fred_driver('PNRESCONS')}")
    print(f"FRED TLPBLCONS group: {tickers_by_fred_driver('TLPBLCONS')}")
    print(f"FRED IPN213111N group: {tickers_by_fred_driver('IPN213111N')}")

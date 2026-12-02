"""Annual multi-country series from the Jorda-Schularick-Taylor Macrohistory Database.

This is the international and cash layer of the panel: annual equity, long bond
and bill total returns plus CPI for 17 advanced economies, 1870 onward.

Two facts about this source drive design decisions downstream:

1. It is ANNUAL. Any track that wants monthly resolution is a US-only track.
   Track 8 (international diversification) is therefore an annual study with
   roughly 145 observations per country, not a monthly one.
2. It contains real wartime and hyperinflation history. German bondholders lose
   essentially everything in 1923; several countries have gaps around the world
   wars. Those are not parsing errors and are not winsorized here. They are
   listed in NOTICE and surfaced by the validation report.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..registry import fetch
from ..schema import AssetClass, Frequency, make_panel, validate_panel

SOURCE_ID = "jst"

# JST ships ISO-2-ish codes in its `iso` column; map to ISO-3 for the panel.
ISO3 = {
    "AUS": "AUS",
    "BEL": "BEL",
    "CAN": "CAN",
    "CHE": "CHE",
    "DEU": "DEU",
    "DNK": "DNK",
    "ESP": "ESP",
    "FIN": "FIN",
    "FRA": "FRA",
    "GBR": "GBR",
    "ITA": "ITA",
    "JPN": "JPN",
    "NLD": "NLD",
    "NOR": "NOR",
    "PRT": "PRT",
    "SWE": "SWE",
    "USA": "USA",
}

_RETURN_COLUMNS = {
    "eq_tr": AssetClass.EQUITY,
    "bond_tr": AssetClass.LONG_BOND,
    "bill_rate": AssetClass.BILLS,
}


def load_raw(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    path = path or fetch("jst", cache_dir=cache_dir)
    raw = pd.read_excel(path, sheet_name="Data")
    needed = ["year", "country", "iso", "cpi", "eq_tr", "bond_tr", "bill_rate"]
    missing = [c for c in needed if c not in raw.columns]
    if missing:
        raise ValueError(f"JST sheet is missing expected columns: {missing}")
    df = raw[needed].copy()
    df["year"] = df["year"].astype(int)
    return df


def build(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    """Return the annual multi-country slice of the shared panel."""
    df = load_raw(path, cache_dir=cache_dir)
    df = df.sort_values(["iso", "year"]).reset_index(drop=True)
    df["inflation"] = df.groupby("iso")["cpi"].pct_change()

    frames = []
    for iso, g in df.groupby("iso", sort=True):
        country = ISO3.get(str(iso))
        if country is None:
            raise ValueError(f"unmapped JST country code {iso!r}")
        for col, asset in _RETURN_COLUMNS.items():
            sub = g[["year", col, "inflation"]].dropna()
            if sub.empty:
                # e.g. Canada carries no equity total return in release 4.
                continue
            dates = pd.to_datetime(dict(year=sub["year"], month=1, day=1))
            frames.append(
                make_panel(
                    dates,
                    country,
                    asset,
                    Frequency.ANNUAL,
                    sub[col].to_numpy(dtype=float),
                    sub["inflation"].to_numpy(dtype=float),
                    SOURCE_ID,
                )
            )
    if not frames:
        raise ValueError("JST parser produced no series")
    return validate_panel(pd.concat(frames, ignore_index=True))


def missing_series(panel: pd.DataFrame) -> pd.DataFrame:
    """Country/asset combinations absent from the JST layer.

    Reported rather than silently ignored: a downstream track that assumes all
    17 countries have equity data would otherwise quietly drop Canada.
    """
    have = panel[panel["source"] == SOURCE_ID]
    countries = sorted(set(ISO3.values()))
    rows = []
    for c in countries:
        for asset in (AssetClass.EQUITY, AssetClass.LONG_BOND, AssetClass.BILLS):
            n = len(have[(have["country"] == c) & (have["asset_class"] == asset.value)])
            if n == 0:
                rows.append({"country": c, "asset_class": asset.value, "n_periods": 0})
    return pd.DataFrame(rows, columns=["country", "asset_class", "n_periods"])


def worst_years(panel: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """The most extreme real losses in the annual layer, for eyeballing in review."""
    sub = panel[panel["frequency"] == Frequency.ANNUAL.value]
    out = sub.nsmallest(n, "real_return")[
        ["date", "country", "asset_class", "real_return", "inflation"]
    ].copy()
    out["year"] = out["date"].dt.year
    return out[["year", "country", "asset_class", "real_return", "inflation"]].reset_index(drop=True)


def annual_real_matrix(panel: pd.DataFrame, asset_class: AssetClass | str) -> pd.DataFrame:
    """Wide year-by-country matrix of real returns for one asset class."""
    asset = AssetClass(asset_class).value
    sub = panel[
        (panel["asset_class"] == asset) & (panel["frequency"] == Frequency.ANNUAL.value)
    ].copy()
    sub["year"] = sub["date"].dt.year
    return sub.pivot_table(index="year", columns="country", values="real_return")


def coverage_after(panel: pd.DataFrame, year: int) -> pd.Series:
    """Count of usable country-years per asset class after a cutoff year."""
    sub = panel[panel["date"].dt.year >= year]
    return sub.groupby("asset_class")["real_return"].count().astype(int)


def load_fx_gdp(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    """Exchange rate, output and inflation by country-year, for track 8.

    Not part of the panel, which holds returns. ``xrusd`` is local currency per
    US dollar, chained across currency reforms by JST (the euro countries carry
    legacy-currency units). ``ppp_gdp`` is real GDP per head in Maddison's
    common international dollars times population, so it is comparable across
    countries. JST's own nominal ``gdp`` is not: its units differ by country by
    factors of a thousand or more, so ``gdp / xrusd`` gives nonsense weights.
    ``inflation`` is the CPI change the panel uses.
    """
    path = path or fetch("jst", cache_dir=cache_dir)
    raw = pd.read_excel(path, sheet_name="Data")
    needed = ["year", "iso", "cpi", "xrusd", "rgdpmad", "pop"]
    missing = [c for c in needed if c not in raw.columns]
    if missing:
        raise ValueError(f"JST sheet is missing expected columns: {missing}")
    df = raw[needed].copy()
    df["year"] = df["year"].astype(int)
    df["country"] = df["iso"].map(ISO3)
    df = df.sort_values(["country", "year"]).reset_index(drop=True)
    df["inflation"] = df.groupby("country")["cpi"].pct_change()
    df["ppp_gdp"] = df["rgdpmad"] * df["pop"]
    return df[["year", "country", "xrusd", "ppp_gdp", "inflation"]]


__all__ = [
    "SOURCE_ID",
    "load_fx_gdp",
    "ISO3",
    "load_raw",
    "build",
    "missing_series",
    "worst_years",
    "annual_real_matrix",
    "coverage_after",
]

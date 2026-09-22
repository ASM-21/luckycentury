"""Rate of Return on Everything (Jorda et al., QJE 2019) replication data.

Loaded for one purpose: checking the JST layer against a second construction of
the same underlying country series.

Important caveat, stated here so nobody downstream mistakes this for an
independent confirmation: RORE and JST share authors, country sources and much
of their methodology. Agreement between them rules out transcription and
alignment mistakes on our side. It does not validate the underlying historical
return estimates, and no track should claim it does.

RORE also ships no price index, so real returns cannot be derived from it alone.
Comparisons are therefore made on nominal total returns.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..registry import fetch

SOURCE_ID = "rore"

COUNTRY_TO_ISO3 = {
    "Australia": "AUS",
    "Belgium": "BEL",
    "Denmark": "DNK",
    "Finland": "FIN",
    "France": "FRA",
    "Germany": "DEU",
    "Italy": "ITA",
    "Japan": "JPN",
    "Netherlands": "NLD",
    "Norway": "NOR",
    "Portugal": "PRT",
    "Spain": "ESP",
    "Sweden": "SWE",
    "Switzerland": "CHE",
    "UK": "GBR",
    "USA": "USA",
}

_ASSET_COLUMNS = {"eq_tr": "equity", "bond_tr": "long_bond", "bill_rate": "bills"}


def load_raw(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    path = path or fetch("rore", cache_dir=cache_dir)
    df = pd.read_parquet(path)
    needed = ["year", "country", *_ASSET_COLUMNS]
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise ValueError(f"RORE file is missing expected columns: {missing}")
    out = df[needed].copy()
    out["year"] = pd.to_datetime(out["year"]).dt.year.astype(int)
    out["country"] = out["country"].astype(str).map(COUNTRY_TO_ISO3)
    if out["country"].isna().any():
        bad = sorted(df.loc[out["country"].isna(), "country"].unique())
        raise ValueError(f"unmapped RORE country names: {bad}")
    return out


def nominal_long(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    """Long-format nominal returns: year, country, asset_class, nominal_return."""
    raw = load_raw(path, cache_dir=cache_dir)
    frames = []
    for col, asset in _ASSET_COLUMNS.items():
        sub = raw[["year", "country", col]].dropna().rename(columns={col: "nominal_return"})
        sub["asset_class"] = asset
        frames.append(sub)
    return pd.concat(frames, ignore_index=True)[
        ["year", "country", "asset_class", "nominal_return"]
    ]

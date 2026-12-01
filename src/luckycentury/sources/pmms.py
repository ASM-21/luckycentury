"""Freddie Mac 30-year fixed mortgage rate (FRED series MORTGAGE30US).

Not part of the shared panel, which holds returns. A mortgage rate is a price
for a loan, and only track 6 uses it.

The survey is weekly. Track 6 works in months, so the weekly rates are averaged
within each calendar month. A loan is priced at the average rate of the month
it starts in, which is what a borrower locking at a random week of that month
would have faced on average.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ..registry import fetch

SOURCE_ID = "mortgage30us"


def load_weekly(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.Series:
    """Weekly rate as a decimal annual rate, indexed by survey date."""
    path = path or fetch(SOURCE_ID, cache_dir=cache_dir)
    raw = pd.read_csv(path)
    if raw.shape[1] != 2:
        raise ValueError(f"expected two columns in {path}, got {list(raw.columns)}")
    raw.columns = ["date", "rate"]
    raw["date"] = pd.to_datetime(raw["date"])
    raw["rate"] = pd.to_numeric(raw["rate"], errors="coerce")
    out = raw.dropna().set_index("date")["rate"].sort_index() / 100.0
    if not out.between(0.0, 0.25).all():
        raise ValueError("mortgage rate outside 0% to 25%")
    return out.rename("mortgage30")


def monthly(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.Series:
    """Monthly average of the weekly rate, indexed by the first of the month."""
    w = load_weekly(path, cache_dir=cache_dir)
    m = w.groupby(w.index.to_period("M")).mean()
    m.index = m.index.to_timestamp()
    return m.rename("mortgage30")

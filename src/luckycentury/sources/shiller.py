"""Monthly US series from Robert Shiller's long-run dataset.

Produces two panel series for country ``USA`` at monthly frequency:

* ``equity``    S&P composite total return, price change plus dividends
* ``long_bond`` constant-maturity 10-year Treasury total return, constructed
                from the GS10 yield (Shiller publishes a yield, not a return)

Both are dated backward per :mod:`luckycentury.schema`.

Known property of this source that matters downstream: Shiller's price column
is the MONTHLY AVERAGE of daily closes, not the month-end close. Sharp crashes
are therefore smeared across adjacent months. The worst month in this series is
November 1929, not September 1931, even though September 1931 is the worst month
on a close-to-close basis. Any track keyed on drawdown timing or on a drawdown
trigger (track 7) inherits that smoothing and must say so.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..registry import fetch
from ..returns import constant_maturity_bond_returns
from ..schema import AssetClass, Frequency, make_panel

SOURCE_ID = "shiller"

_COLUMN_MAP = {
    "Date": "date",
    "SP500": "price",
    "Dividend": "dividend",
    "Earnings": "earnings",
    "Consumer Price Index": "cpi",
    "Long Interest Rate": "gs10",
}


def load_raw(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    """Read the monthly CSV and return tidy raw columns, truncated to full rows.

    The upstream mirror extends the price series past the end of Shiller's own
    file using FRED, zero-filling dividend, CPI and yield for those months. A
    zero CPI is not a CPI. We truncate at the last month where every field this
    package needs is actually populated, and record that date so the validation
    report can state the true coverage rather than the file's nominal length.
    """
    path = path or fetch("shiller_csv", cache_dir=cache_dir)
    raw = pd.read_csv(path)
    missing = [c for c in _COLUMN_MAP if c not in raw.columns]
    if missing:
        raise ValueError(f"shiller csv is missing expected columns: {missing}")

    df = raw[list(_COLUMN_MAP)].rename(columns=_COLUMN_MAP)
    df["date"] = pd.to_datetime(df["date"])
    for col in ("price", "dividend", "earnings", "cpi", "gs10"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    populated = (df["dividend"] > 0) & (df["cpi"] > 0) & (df["gs10"] > 0) & (df["price"] > 0)
    if not populated.any():
        raise ValueError("no fully populated rows found in shiller csv")
    last_full = df.loc[populated, "date"].max()
    df = df[df["date"] <= last_full].reset_index(drop=True)

    gaps = df["date"].diff().dt.days.dropna()
    if (gaps > 40).any():
        bad = df.loc[1:, "date"][gaps.to_numpy() > 40].head(3).tolist()
        raise ValueError(f"gap in monthly shiller series near {bad}")
    return df


def build(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    """Return the monthly USA slice of the shared panel."""
    df = load_raw(path, cache_dir=cache_dir)

    price = df["price"].to_numpy()
    dividend = df["dividend"].to_numpy()
    cpi = df["cpi"].to_numpy()
    yields = df["gs10"].to_numpy() / 100.0

    # Shiller's dividend column is the trailing twelve-month dividend at an
    # annual rate, so one month of income is D/12 paid on the prior month's
    # holding. Using D[t] rather than D[t-1] leaks one month of look-ahead.
    equity = np.full(len(df), np.nan)
    equity[1:] = (price[1:] + dividend[:-1] / 12.0) / price[:-1] - 1.0

    inflation = np.full(len(df), np.nan)
    inflation[1:] = cpi[1:] / cpi[:-1] - 1.0

    bond = constant_maturity_bond_returns(yields, maturity_years=10.0, periods_per_year=12)

    keep = slice(1, None)
    dates = df["date"].to_numpy()[keep]

    eq_panel = make_panel(
        dates,
        "USA",
        AssetClass.EQUITY,
        Frequency.MONTHLY,
        equity[keep],
        inflation[keep],
        SOURCE_ID,
        provenance="constructed",
    )
    bond_panel = make_panel(
        dates,
        "USA",
        AssetClass.LONG_BOND,
        Frequency.MONTHLY,
        bond[keep],
        inflation[keep],
        SOURCE_ID,
        provenance="constructed",
    )
    return pd.concat([eq_panel, bond_panel], ignore_index=True)


def load_reference_xls(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    """Read Shiller's own ie_data.xls, used only to check our constructions.

    Returns columns ``date``, ``cpi``, ``gs10``, ``shiller_bond_return`` where
    the bond return is Shiller's published monthly factor converted to a simple
    return and left on HIS dating convention (forward: the value on row t is the
    return earned from t to t+1).
    """
    path = path or fetch("shiller_xls", cache_dir=cache_dir)
    raw = pd.read_excel(path, sheet_name="Data", header=7)
    df = raw.iloc[:, [0, 4, 6, 17]].copy()
    df.columns = ["date_frac", "cpi", "gs10", "bond_factor"]
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df[df["gs10"].notna()].reset_index(drop=True)
    year = df["date_frac"].astype(float).astype(int)
    month = (df["date_frac"].astype(float) * 100).round().astype(int) % 100
    df["date"] = pd.to_datetime(dict(year=year, month=month, day=1))
    df["shiller_bond_return"] = df["bond_factor"] - 1.0
    return df[["date", "cpi", "gs10", "shiller_bond_return"]]

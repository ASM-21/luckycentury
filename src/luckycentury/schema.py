"""Shared data model for luckycentury.

Every track in this repo consumes exactly one table: a tidy long-format panel of
periodic asset returns. Track 1 exists to build that panel and to prove it is
right. Nothing downstream should parse a source file directly.

Panel columns
-------------
date            period-end date (pandas Timestamp, normalized to month start for
                monthly data and Jan 1 for annual data)
country         ISO-3 country code ("USA", "GBR", ...)
asset_class     member of :class:`AssetClass`
frequency       "monthly" or "annual"
nominal_return  simple return over the period, decimal (0.01 == 1%)
inflation       simple change in the price index over the same period
real_return     (1 + nominal) / (1 + inflation) - 1
source          short identifier of the source dataset, e.g. "shiller"
provenance      "observed" when the return series is taken as published, or
                "constructed" when this repo built it from a non-return input
                (the 10-year bond return from a yield, the S&P total return
                from price and dividend). Never "synthetic": the panel refuses
                simulated or resampled data outright, so nothing generated can
                reach a track through the shared layer.

Conventions that matter and are enforced
----------------------------------------
1. BACKWARD DATING. The return reported on row ``t`` is the return *earned over
   the period ending at* ``t``. Shiller's own spreadsheet uses the opposite
   (forward) convention for his bond column; :mod:`luckycentury.sources.shiller` converts
   it, and ``tests/test_cross_source.py`` pins that conversion. Mixing the two
   silently shifts every backtest in this repo by one period.
2. SIMPLE RETURNS, NOT LOG RETURNS. Compounding is multiplicative everywhere.
3. REAL RETURNS ARE DERIVED, NEVER INGESTED. A source's own "real return"
   column is only ever used to check ours.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd


class AssetClass(str, Enum):
    """Asset classes carried by the shared panel."""

    EQUITY = "equity"
    LONG_BOND = "long_bond"
    BILLS = "bills"

    @classmethod
    def values(cls) -> list[str]:
        return [m.value for m in cls]


class Frequency(str, Enum):
    MONTHLY = "monthly"
    ANNUAL = "annual"

    @property
    def periods_per_year(self) -> int:
        return 12 if self is Frequency.MONTHLY else 1

    @classmethod
    def values(cls) -> list[str]:
        return [m.value for m in cls]


PANEL_COLUMNS = [
    "date",
    "country",
    "asset_class",
    "frequency",
    "nominal_return",
    "inflation",
    "real_return",
    "source",
    "provenance",
]

#: Allowed values of the provenance field. "synthetic" and "resampled" are
#: deliberately absent: they exist in track outputs (see luckycentury.results), never in
#: the panel.
PANEL_PROVENANCE = ("observed", "constructed")

KEY_COLUMNS = ["date", "country", "asset_class", "frequency"]

# Sanity bounds. These are deliberately loose: they are here to catch a units
# error (a percent left as 5.32 instead of 0.0532) or a parsing shift, not to
# censor real history. German bondholders really did lose 100% in 1923 and that
# row must survive ingestion.
#
# The caps are applied to REAL returns only. Nominal returns are unbounded above
# because hyperinflation makes them legitimately enormous: German nominal equity
# returned about 2.6 billion percent in 1923. A units error is still caught,
# because dividing by 100 wrongly moves the real return too. The one extra
# guard is that a nominal return above the cap must be accompanied by inflation
# above HYPERINFLATION_THRESHOLD, otherwise it is a units error after all.
MAX_PLAUSIBLE_MONTHLY_REAL_RETURN = 1.0
MAX_PLAUSIBLE_ANNUAL_REAL_RETURN = 5.0
MIN_PLAUSIBLE_RETURN = -1.0
HYPERINFLATION_THRESHOLD = 1.0

REAL_RETURN_TOLERANCE = 1e-9


class SchemaError(ValueError):
    """Raised when a panel violates the shared data model."""


@dataclass(frozen=True)
class PanelCoverage:
    """Summary of what a panel actually contains, used in reports and tests."""

    country: str
    asset_class: str
    frequency: str
    start: pd.Timestamp
    end: pd.Timestamp
    n_periods: int
    source: str


def empty_panel() -> pd.DataFrame:
    """An empty frame with the right columns and dtypes."""
    return pd.DataFrame(
        {
            "date": pd.Series(dtype="datetime64[ns]"),
            "country": pd.Series(dtype="object"),
            "asset_class": pd.Series(dtype="object"),
            "frequency": pd.Series(dtype="object"),
            "nominal_return": pd.Series(dtype="float64"),
            "inflation": pd.Series(dtype="float64"),
            "real_return": pd.Series(dtype="float64"),
            "source": pd.Series(dtype="object"),
            "provenance": pd.Series(dtype="object"),
        }
    )


def make_panel(
    dates,
    country: str,
    asset_class: AssetClass | str,
    frequency: Frequency | str,
    nominal_return,
    inflation,
    source: str,
    provenance: str = "observed",
) -> pd.DataFrame:
    """Build a validated single-series slice of the panel.

    ``real_return`` is always computed here from ``nominal_return`` and
    ``inflation``; there is no way to inject one from outside.
    """
    asset_class = AssetClass(asset_class).value
    frequency = Frequency(frequency).value
    nominal = np.asarray(nominal_return, dtype=float)
    infl = np.asarray(inflation, dtype=float)
    if nominal.shape != infl.shape:
        raise SchemaError(
            f"nominal_return and inflation lengths differ: {nominal.shape} vs {infl.shape}"
        )
    df = pd.DataFrame(
        {
            "date": pd.to_datetime(pd.Series(list(dates))),
            "country": country,
            "asset_class": asset_class,
            "frequency": frequency,
            "nominal_return": nominal,
            "inflation": infl,
            "real_return": real_from_nominal(nominal, infl),
            "source": source,
            "provenance": provenance,
        }
    )
    return validate_panel(df)


def real_from_nominal(nominal, inflation):
    """Fisher-exact real return. Not the ``nominal - inflation`` approximation.

    The approximation is off by ~30 bps at 1970s inflation levels, which
    compounds into a materially wrong answer over a 30-year retirement.
    """
    nominal = np.asarray(nominal, dtype=float)
    inflation = np.asarray(inflation, dtype=float)
    return (1.0 + nominal) / (1.0 + inflation) - 1.0


def validate_panel(df: pd.DataFrame, *, strict_bounds: bool = True) -> pd.DataFrame:
    """Check a panel against the shared data model and return it sorted.

    Raises :class:`SchemaError` on any violation. Every source parser ends with
    a call to this function, so an unnoticed units or alignment change fails at
    ingestion rather than silently three tracks downstream.
    """
    missing = [c for c in PANEL_COLUMNS if c not in df.columns]
    if missing:
        raise SchemaError(f"panel missing required columns: {missing}")

    extra = [c for c in df.columns if c not in PANEL_COLUMNS]
    if extra:
        raise SchemaError(f"panel has unexpected columns: {extra}")

    if not pd.api.types.is_datetime64_any_dtype(df["date"]):
        raise SchemaError("date column must be datetime64")

    bad_asset = set(df["asset_class"].unique()) - set(AssetClass.values())
    if bad_asset:
        raise SchemaError(f"unknown asset_class values: {sorted(bad_asset)}")

    bad_prov = set(df["provenance"].unique()) - set(PANEL_PROVENANCE)
    if bad_prov:
        raise SchemaError(
            f"provenance {sorted(bad_prov)} is not allowed in the shared panel; only "
            f"{list(PANEL_PROVENANCE)} are. Generated data belongs in track results."
        )

    bad_freq = set(df["frequency"].unique()) - set(Frequency.values())
    if bad_freq:
        raise SchemaError(f"unknown frequency values: {sorted(bad_freq)}")

    if df["country"].isna().any() or (df["country"].astype(str).str.len() != 3).any():
        raise SchemaError("country must be a 3-letter ISO code on every row")

    dupes = df.duplicated(subset=KEY_COLUMNS)
    if dupes.any():
        example = df.loc[dupes, KEY_COLUMNS].head(3).to_dict("records")
        raise SchemaError(f"duplicate keys in panel, e.g. {example}")

    for col in ("nominal_return", "inflation", "real_return"):
        if df[col].isna().any():
            n = int(df[col].isna().sum())
            raise SchemaError(
                f"{col} has {n} NaN values; drop incomplete periods at ingestion "
                "rather than carrying them into the panel"
            )

    if strict_bounds:
        _check_bounds(df)

    implied = real_from_nominal(df["nominal_return"].to_numpy(), df["inflation"].to_numpy())
    drift = np.abs(implied - df["real_return"].to_numpy())
    if np.nanmax(drift, initial=0.0) > REAL_RETURN_TOLERANCE:
        raise SchemaError(
            "real_return is not consistent with nominal_return and inflation "
            f"(max drift {np.nanmax(drift):.3e})"
        )

    return df[PANEL_COLUMNS].sort_values(KEY_COLUMNS).reset_index(drop=True)


def _check_bounds(df: pd.DataFrame) -> None:
    for col in ("nominal_return", "real_return"):
        lo = df[col].min()
        if lo < MIN_PLAUSIBLE_RETURN:
            raise SchemaError(
                f"{col} of {lo:.4f} is below -100%, which is impossible for an "
                "unlevered long position"
            )

    for freq, cap in (
        (Frequency.MONTHLY.value, MAX_PLAUSIBLE_MONTHLY_REAL_RETURN),
        (Frequency.ANNUAL.value, MAX_PLAUSIBLE_ANNUAL_REAL_RETURN),
    ):
        sub = df[df["frequency"] == freq]
        if sub.empty:
            continue
        hi = sub["real_return"].max()
        if hi > cap:
            raise SchemaError(
                f"real_return of {hi:.3f} at {freq} frequency exceeds plausibility cap "
                f"{cap}; this usually means a percent was not divided by 100"
            )
        extreme = sub[sub["nominal_return"] > cap]
        calm = extreme[extreme["inflation"] <= HYPERINFLATION_THRESHOLD]
        if not calm.empty:
            row = calm.iloc[0]
            raise SchemaError(
                f"nominal_return of {row['nominal_return']:.3f} at {freq} frequency with "
                f"inflation of only {row['inflation']:.3f} "
                f"({row['country']}, {row['date'].date()}) is not explainable by "
                "hyperinflation and is almost certainly a units error"
            )


def coverage(df: pd.DataFrame) -> list[PanelCoverage]:
    """Per-series coverage summary, sorted for stable reporting."""
    out: list[PanelCoverage] = []
    for (country, asset, freq), g in df.groupby(
        ["country", "asset_class", "frequency"], sort=True
    ):
        out.append(
            PanelCoverage(
                country=country,
                asset_class=asset,
                frequency=freq,
                start=g["date"].min(),
                end=g["date"].max(),
                n_periods=len(g),
                source=",".join(sorted(g["source"].unique())),
            )
        )
    return out


def coverage_frame(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame([c.__dict__ for c in coverage(df)])

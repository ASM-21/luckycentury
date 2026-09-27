"""Test the headline on your own data: ``luckycentury replicate your_returns.csv``.

The international result rests on one dataset, the Jorda-Schularick-Taylor
Macrohistory Database, release 4. The most valuable thing anyone can do with
this repository is run the same test on a different one: Dimson-Marsh-Staunton,
a newer JST release, a country JST does not cover, or a private series.

Input: a CSV with one row per country-year and these columns

    country       any label, e.g. "CAN"
    year          integer calendar year
    equity_real   real equity total return that year, decimal (0.05 == 5%)
    bond_real     real bond (or bill) total return that year, decimal

Real means after inflation. If your data is nominal, deflate it first:
``(1 + nominal) / (1 + inflation) - 1``, not ``nominal - inflation``.

Output: each country's worst 30-year safe withdrawal rate at 60/40 with annual
withdrawals, whether 4% failed, and the number of independent windows behind
the verdict. A country with fewer than two non-overlapping windows is REFUSED
rather than scored, because a verdict resting on a single retirement is not a
verdict. Missing years split a country's history rather than being bridged.

Nothing here reads the repository's own data, so it runs without ``fetch``.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import portfolio_returns, sweep_max_sustainable_withdrawal
from .robustness import MIN_INDEPENDENT_WINDOWS

REQUIRED = ("country", "year", "equity_real", "bond_real")


class ReplicationInputError(ValueError):
    pass


def load(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ReplicationInputError(f"{path} is missing columns {missing}; need {list(REQUIRED)}")
    df = df[list(REQUIRED)].dropna()
    df["year"] = df["year"].astype(int)
    if df.duplicated(["country", "year"]).any():
        raise ReplicationInputError("duplicate country-year rows")
    for col in ("equity_real", "bond_real"):
        if (df[col] <= -1).any():
            raise ReplicationInputError(f"{col} has a return at or below -100%")
        if df[col].abs().max() > 5:
            raise ReplicationInputError(
                f"{col} has a value above 500%; returns must be decimals, not percents"
            )
    return df


def score(
    df: pd.DataFrame, *, horizon: int = 30, equity_weight: float = 0.60, threshold: float = 0.04
) -> pd.DataFrame:
    rows = []
    for country, g in df.sort_values("year").groupby("country"):
        years = g["year"].to_numpy()
        breaks = np.where(np.diff(years) > 1)[0] + 1
        rates, independent = [], 0
        for a, b in zip(np.r_[0, breaks], np.r_[breaks, len(g)]):
            seg = g.iloc[a:b]
            if len(seg) < horizon:
                continue
            blended = portfolio_returns(
                seg["equity_real"].to_numpy(), seg["bond_real"].to_numpy(), equity_weight
            )
            rates.append(sweep_max_sustainable_withdrawal(blended, horizon))
            independent += len(seg) // horizon
        if independent < MIN_INDEPENDENT_WINDOWS:
            rows.append(
                {
                    "country": country,
                    "status": "refused",
                    "reason": f"{independent} independent {horizon}-year window(s); need {MIN_INDEPENDENT_WINDOWS}",
                    "worst": np.nan,
                    "fails": np.nan,
                    "n_independent": independent,
                }
            )
            continue
        worst = float(np.concatenate(rates).min())
        rows.append(
            {
                "country": country,
                "status": "scored",
                "reason": "",
                "worst": worst,
                "fails": worst < threshold,
                "n_independent": independent,
            }
        )
    return pd.DataFrame(rows)


def is_synthetic(path: Path) -> bool:
    """A ``provenance`` column marked synthetic turns the run into a format check."""
    raw = pd.read_csv(path)
    return "provenance" in raw.columns and (raw["provenance"] == "synthetic").any()


def main(path: Path, *, horizon: int = 30, equity_weight: float = 0.60) -> int:
    try:
        df = load(path)
    except ReplicationInputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if is_synthetic(path):
        print(
            "SYNTHETIC INPUT: rows are marked provenance=synthetic. This run checks the "
            "file format and the pipeline. It is not evidence about any market.\n"
        )
    out = score(df, horizon=horizon, equity_weight=equity_weight)
    scored = out[out["status"] == "scored"]
    shown = out.assign(worst=(out["worst"] * 100).round(2))
    print(shown.to_string(index=False))
    if scored.empty:
        print("\nno country had enough independent windows to score", file=sys.stderr)
        return 1
    n_fail = int(scored["fails"].sum())
    print(
        f"\n4% failed at least once in {n_fail} of {len(scored)} scored countries "
        f"({equity_weight:.0%} equity, {horizon}-year horizon). "
        f"The repository's own result on JST release 4 is 15 of 16."
    )
    return 0

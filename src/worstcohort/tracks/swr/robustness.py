"""Attack on the headline: "a 4% withdrawal failed at least once in 15 of 16 countries".

This module was promised in an earlier docstring and never written. It is the
adversarial re-run of the result the README leads with, and it exists because
that result rests on analyst choices that were each made once:

* the allocation (60/40),
* the horizon (30 years),
* the failure threshold (4%),
* the fixed-income sleeve (long government bonds rather than bills),
* how windows that span a hole in the data are handled (dropped),
* and "failed at least once", which is a statement about the single worst
  window, the least stable statistic a bootstrap can be asked about.

Every combination is run and every outcome is recorded, whether or not the
headline survives it. Two further attacks:

INDEPENDENT UNITS. "15 of 16 countries" counts countries, but each country's
verdict comes from overlapping 30-year windows. A country is only allowed into
the count if its contiguous history holds at least ``MIN_INDEPENDENT_WINDOWS``
non-overlapping windows at the horizon being tested. Otherwise the analysis
refuses to score it rather than report a verdict resting on one retirement.

RESAMPLING. A per-country stationary block bootstrap of the annual series asks
how often a resampled history of the same length contains a failing window.

The gap-handling sweep has a limit that is stated rather than hidden: for a
country with no missing years, the rule cannot change anything, so that part of
the sweep is VACUOUS for that country and is labelled as such, not counted as
evidence of robustness.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ...schema import Frequency
from . import portfolio_returns, sweep_max_sustainable_withdrawal

EQUITY_WEIGHTS = (1.00, 0.75, 0.60, 0.50, 0.25)
HORIZONS = (20, 25, 30, 35, 40)
THRESHOLDS = (0.030, 0.035, 0.040, 0.045)
FIXED_INCOME = ("long_bond", "bills")
GAP_RULES = ("drop", "bridge_zero")
MIN_INDEPENDENT_WINDOWS = 2

BASELINE = dict(equity_weight=0.60, horizon=30, threshold=0.040, fixed_income="long_bond", gap_rule="drop")


def _country_series(panel: pd.DataFrame, country: str, fixed_income: str) -> pd.DataFrame:
    sub = panel[(panel["country"] == country) & (panel["frequency"] == Frequency.ANNUAL.value)]
    parts = {}
    for asset, name in (("equity", "equity"), (fixed_income, "fixed")):
        a = sub[sub["asset_class"] == asset]
        parts[name] = pd.Series(a["real_return"].to_numpy(), index=a["date"].dt.year)
    return pd.concat(parts, axis=1).dropna().sort_index()


def _segments(frame: pd.DataFrame, gap_rule: str) -> list[pd.DataFrame]:
    """Contiguous runs of years.

    ``drop``: split at every missing year, so no window spans a gap.
    ``bridge_zero``: fill missing years with a zero real return on both sleeves
    and treat the history as one run. This is NEUTRAL, not pessimistic: the
    missing years are mostly wars and currency reforms, so bridging with zero is
    still kinder than the truth. It tests whether dropping windows biased the
    count, not what the missing years really did.
    """
    if frame.empty:
        return []
    if gap_rule == "bridge_zero":
        full = range(int(frame.index.min()), int(frame.index.max()) + 1)
        return [frame.reindex(full).fillna(0.0)]
    if gap_rule != "drop":
        raise ValueError(f"unknown gap rule {gap_rule!r}")
    years = frame.index.to_numpy()
    breaks = np.where(np.diff(years) > 1)[0] + 1
    return [frame.iloc[a:b] for a, b in zip(np.r_[0, breaks], np.r_[breaks, len(frame)])]


def _has_gaps(frame: pd.DataFrame) -> bool:
    years = frame.index.to_numpy()
    return bool(len(years) > 1 and np.any(np.diff(years) > 1))


def country_floor(
    panel: pd.DataFrame,
    country: str,
    *,
    equity_weight: float,
    horizon: int,
    fixed_income: str,
    gap_rule: str,
) -> dict:
    """Safe withdrawal rates for every usable window in one country, plus the
    number of independent windows behind them."""
    frame = _country_series(panel, country, fixed_income)
    rates, independent = [], 0
    for seg in _segments(frame, gap_rule):
        if len(seg) < horizon:
            continue
        blended = portfolio_returns(seg["equity"].to_numpy(), seg["fixed"].to_numpy(), equity_weight)
        rates.append(sweep_max_sustainable_withdrawal(blended, horizon))
        independent += len(seg) // horizon
    arr = np.concatenate(rates) if rates else np.array([])
    return {
        "country": country,
        "rates": arr,
        "n_windows": int(len(arr)),
        "n_independent": int(independent),
        "has_gaps": _has_gaps(frame),
    }


def sweep(panel: pd.DataFrame) -> pd.DataFrame:
    """Every configuration of the grid. One row per configuration."""
    countries = sorted(
        panel.loc[panel["frequency"] == Frequency.ANNUAL.value, "country"].unique()
    )
    rows = []
    for w, h, fi, gap in itertools.product(EQUITY_WEIGHTS, HORIZONS, FIXED_INCOME, GAP_RULES):
        floors = [
            country_floor(panel, c, equity_weight=w, horizon=h, fixed_income=fi, gap_rule=gap)
            for c in countries
        ]
        eligible = [f for f in floors if f["n_independent"] >= MIN_INDEPENDENT_WINDOWS]
        refused = [f["country"] for f in floors if f["n_windows"] and f["n_independent"] < MIN_INDEPENDENT_WINDOWS]
        worst = {f["country"]: float(f["rates"].min()) for f in eligible}
        ranked = sorted(worst, key=worst.get, reverse=True)
        gap_vacuous = all(not f["has_gaps"] for f in eligible)
        for t in THRESHOLDS:
            n_fail = sum(1 for v in worst.values() if v < t)
            rows.append(
                {
                    "equity_weight": w,
                    "horizon": h,
                    "fixed_income": fi,
                    "gap_rule": gap,
                    "threshold": t,
                    "n_eligible": len(eligible),
                    "n_fail": n_fail,
                    "share_fail": n_fail / len(eligible) if eligible else np.nan,
                    "us_fails": bool(worst.get("USA", np.inf) < t),
                    "us_rank": (ranked.index("USA") + 1) if "USA" in ranked else np.nan,
                    "median_floor": float(np.median(list(worst.values()))) if worst else np.nan,
                    "refused": ",".join(refused),
                    "gap_rule_vacuous": gap_vacuous,
                }
            )
    return pd.DataFrame(rows)


def baseline_row(grid: pd.DataFrame) -> pd.Series:
    b = BASELINE
    m = (
        (grid["equity_weight"] == b["equity_weight"])
        & (grid["horizon"] == b["horizon"])
        & (grid["threshold"] == b["threshold"])
        & (grid["fixed_income"] == b["fixed_income"])
        & (grid["gap_rule"] == b["gap_rule"])
    )
    return grid[m].iloc[0]


def one_at_a_time(grid: pd.DataFrame) -> pd.DataFrame:
    """Vary each analyst choice alone, holding the others at baseline."""
    rows = []
    for dim, values in (
        ("equity_weight", EQUITY_WEIGHTS),
        ("horizon", HORIZONS),
        ("threshold", THRESHOLDS),
        ("fixed_income", FIXED_INCOME),
        ("gap_rule", GAP_RULES),
    ):
        for v in values:
            cfg = {**BASELINE, dim: v}
            m = np.ones(len(grid), dtype=bool)
            for k, val in cfg.items():
                m &= grid[k].to_numpy() == val
            r = grid[m].iloc[0]
            rows.append(
                {
                    "choice": dim,
                    "value": v,
                    "is_baseline": v == BASELINE[dim],
                    "n_fail": int(r["n_fail"]),
                    "n_eligible": int(r["n_eligible"]),
                    "us_fails": bool(r["us_fails"]),
                    "us_rank": r["us_rank"],
                    "median_floor": r["median_floor"],
                }
            )
    return pd.DataFrame(rows)


@dataclass
class GridSummary:
    n_configs: int
    share_majority_fail: float
    min_share_fail: float
    max_share_fail: float
    share_us_fails: float
    us_rank_min: int
    us_rank_max: int
    share_us_top_quartile: float


def summarize_grid(grid: pd.DataFrame) -> GridSummary:
    g = grid.dropna(subset=["share_fail"])
    ranks = g["us_rank"].dropna()
    quartile = np.ceil(g["n_eligible"] / 4)
    return GridSummary(
        n_configs=len(g),
        share_majority_fail=float((g["share_fail"] > 0.5).mean()),
        min_share_fail=float(g["share_fail"].min()),
        max_share_fail=float(g["share_fail"].max()),
        share_us_fails=float(g["us_fails"].mean()),
        us_rank_min=int(ranks.min()),
        us_rank_max=int(ranks.max()),
        share_us_top_quartile=float((g["us_rank"] <= quartile).mean()),
    )


def _stationary_indices(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    p = 1.0 / block
    idx = np.empty(n, dtype=np.int64)
    cur = rng.integers(0, n)
    for t in range(n):
        idx[t] = cur
        cur = rng.integers(0, n) if rng.random() < p else (cur + 1) % n
    return idx


def bootstrap_failure(
    panel: pd.DataFrame,
    *,
    replicates: int = 300,
    seed: int = 0,
    threshold: float = 0.04,
    equity_weight: float = 0.60,
    horizon: int = 30,
) -> pd.DataFrame:
    """Per country: how often does a resampled history contain a failing window?

    Resamples each country's longest contiguous run with a stationary block
    bootstrap (mean block ``round(n ** (1/3))`` years). Countries are resampled
    independently, which ignores cross-country correlation in world events and
    so understates how often many countries fail together; stated here because
    it matters for reading the total.
    """
    rng = np.random.default_rng(seed)
    countries = sorted(panel.loc[panel["frequency"] == Frequency.ANNUAL.value, "country"].unique())
    rows = []
    for c in countries:
        frame = _country_series(panel, c, "long_bond")
        segs = [s for s in _segments(frame, "drop") if len(s) >= horizon]
        if not segs:
            continue
        seg = max(segs, key=len)
        if len(seg) // horizon < MIN_INDEPENDENT_WINDOWS:
            continue
        blended = portfolio_returns(seg["equity"].to_numpy(), seg["fixed"].to_numpy(), equity_weight)
        n = len(blended)
        block = max(1, int(round(n ** (1 / 3))))
        observed = float(sweep_max_sustainable_withdrawal(blended, horizon).min())
        hits = 0
        floors = []
        for _ in range(replicates):
            r = blended[_stationary_indices(n, block, rng)]
            f = float(sweep_max_sustainable_withdrawal(r, horizon).min())
            floors.append(f)
            hits += f < threshold
        rows.append(
            {
                "country": c,
                "years": n,
                "block": block,
                "observed_floor": observed,
                "observed_fails": observed < threshold,
                "p_fail": hits / replicates,
                "floor_ci_low": float(np.quantile(floors, 0.025)),
                "floor_ci_high": float(np.quantile(floors, 0.975)),
            }
        )
    return pd.DataFrame(rows)


def expected_failures(boot: pd.DataFrame, *, replicates: int = 4000, seed: int = 1) -> dict:
    """Distribution of the number of failing countries, treating each country's
    bootstrap failure probability as an independent Bernoulli draw."""
    rng = np.random.default_rng(seed)
    p = boot["p_fail"].to_numpy()
    counts = (rng.random((replicates, len(p))) < p).sum(axis=1)
    return {
        "n_countries": int(len(p)),
        "expected": float(p.sum()),
        "ci_low": int(np.quantile(counts, 0.025)),
        "ci_high": int(np.quantile(counts, 0.975)),
        "p_majority": float((counts > len(p) / 2).mean()),
    }

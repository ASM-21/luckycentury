"""Track 5: is there a rebalancing bonus?

QUESTION: does periodic rebalancing between stocks and bonds add measurable
excess return over buy-and-hold drift, and how sensitive is the effect to
frequency, allocation and transaction costs?

Why the naive comparison is confounded
--------------------------------------
A 60/40 portfolio left alone for thirty years does not end as a 60/40
portfolio. Equities compound faster, so it ends closer to 80/20. Comparing its
terminal value against a rebalanced 60/40 therefore compares two portfolios with
different risk, and part of any difference is simply compensation for the extra
equity exposure the drift portfolio accumulated. Most published versions of this
comparison skip that.

This track reports three numbers side by side:

  raw bonus        rebalanced CAGR minus drift CAGR at the same starting weight
  matched-risk     rebalanced CAGR minus the CAGR of a drift portfolio whose
                   STARTING weight was chosen so its realized volatility over
                   the window equals the rebalanced portfolio's
  after costs      raw bonus net of a round-trip trading cost on turnover

The headline is the smallest of the three, because a bonus that survives only
the most flattering framing is not a bonus.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ...panel import independent_window_count, overlap_ratio, series
from ...returns import annualized_volatility, cagr
from ...schema import Frequency

MONTHS_PER_YEAR = 12
DEFAULT_HORIZON_YEARS = 30
DEFAULT_ALLOCATIONS = (0.80, 0.60, 0.50, 0.40, 0.20)
RULES = ("never", "monthly", "quarterly", "annual", "threshold_5", "threshold_10")
DEFAULT_COST_BPS = 20.0


@dataclass(frozen=True)
class Result:
    """Outcome of one simulated portfolio over one window."""

    returns: np.ndarray
    turnover: np.ndarray
    final_weight: float

    @property
    def cagr(self) -> float:
        return cagr(self.returns, MONTHS_PER_YEAR)

    @property
    def volatility(self) -> float:
        return annualized_volatility(self.returns, MONTHS_PER_YEAR)

    @property
    def total_turnover(self) -> float:
        return float(self.turnover.sum())


def _rebalance_months(rule: str, n: int) -> np.ndarray:
    """Boolean mask of months on which a calendar rule rebalances."""
    mask = np.zeros(n, dtype=bool)
    if rule == "monthly":
        mask[:] = True
    elif rule == "quarterly":
        mask[2::3] = True
    elif rule == "annual":
        mask[11::12] = True
    elif rule in ("never", "threshold_5", "threshold_10"):
        pass
    else:
        raise ValueError(f"unknown rebalancing rule {rule!r}")
    return mask


def _threshold(rule: str) -> float | None:
    if rule == "threshold_5":
        return 0.05
    if rule == "threshold_10":
        return 0.10
    return None


def simulate(
    equity: np.ndarray,
    bond: np.ndarray,
    target_weight: float,
    rule: str = "monthly",
    *,
    cost_bps: float = 0.0,
) -> Result:
    """Run one portfolio over one window under one rebalancing rule.

    Rebalancing happens at the END of a month, after that month's returns land.
    Turnover is recorded as the one-way traded fraction of the portfolio, so a
    move from 65% equity back to 60% is 5% turnover, and ``cost_bps`` is charged
    against it.
    """
    equity = np.asarray(equity, dtype=float)
    bond = np.asarray(bond, dtype=float)
    if equity.shape != bond.shape:
        raise ValueError("equity and bond series must be the same length")
    if not 0.0 <= target_weight <= 1.0:
        raise ValueError(f"target_weight must be in [0, 1], got {target_weight}")

    if rule == "never":
        return _drift(equity, bond, target_weight)

    n = len(equity)
    calendar = _rebalance_months(rule, n)
    band = _threshold(rule)
    cost = cost_bps / 10_000.0

    returns = np.empty(n)
    turnover = np.zeros(n)
    w = target_weight

    for t in range(n):
        gross = w * equity[t] + (1.0 - w) * bond[t]
        denom = 1.0 + gross
        w_drifted = (w * (1.0 + equity[t]) / denom) if denom > 0 else 0.0
        w_drifted = min(max(w_drifted, 0.0), 1.0)

        trade = 0.0
        if calendar[t] or (band is not None and abs(w_drifted - target_weight) > band):
            trade = abs(w_drifted - target_weight)
            w_drifted = target_weight

        turnover[t] = trade
        returns[t] = gross - trade * cost
        w = w_drifted

    return Result(returns=returns, turnover=turnover, final_weight=float(w))


def _drift(equity: np.ndarray, bond: np.ndarray, weight: float) -> Result:
    """Closed-form buy-and-hold path.

    Each sleeve just compounds on its own, so the portfolio value is a fixed
    combination of two cumulative products and no loop is needed. This is worth
    the special case: the matched-risk bisection evaluates a drift portfolio
    dozens of times per window, and it is the whole cost of this track.
    """
    ge = np.cumprod(1.0 + equity)
    gb = np.cumprod(1.0 + bond)
    value = weight * ge + (1.0 - weight) * gb
    prev = np.concatenate(([1.0], value[:-1]))
    returns = value / prev - 1.0
    final = float(weight * ge[-1] / value[-1]) if value[-1] > 0 else 0.0
    return Result(returns=returns, turnover=np.zeros(len(equity)), final_weight=final)


def matched_risk_weight(
    equity: np.ndarray,
    bond: np.ndarray,
    target_volatility: float,
    *,
    tol: float = 1e-6,
    max_iter: int = 60,
) -> float:
    """Starting weight for a never-rebalanced portfolio that realizes a given
    volatility over this window.

    Bisection on the starting weight. Realized volatility of a drift portfolio
    is monotone in its starting equity weight over any window where equities are
    the more volatile sleeve, which holds for every window in this panel.
    """
    lo, hi = 0.0, 1.0
    vol_lo = simulate(equity, bond, lo, "never").volatility
    vol_hi = simulate(equity, bond, hi, "never").volatility
    if target_volatility <= vol_lo:
        return lo
    if target_volatility >= vol_hi:
        return hi
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        if simulate(equity, bond, mid, "never").volatility < target_volatility:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


def compare_window(
    equity: np.ndarray,
    bond: np.ndarray,
    target_weight: float,
    rule: str,
    *,
    cost_bps: float = DEFAULT_COST_BPS,
) -> dict[str, float]:
    """All three bonus definitions for one window."""
    rebalanced = simulate(equity, bond, target_weight, rule)
    rebalanced_net = simulate(equity, bond, target_weight, rule, cost_bps=cost_bps)
    drift = simulate(equity, bond, target_weight, "never")

    if rule == "never":
        # a drift portfolio matched against itself; short-circuit so the
        # bisection tolerance cannot manufacture a spurious bonus
        matched_w = target_weight
        matched = drift
    else:
        matched_w = matched_risk_weight(equity, bond, rebalanced.volatility)
        matched = simulate(equity, bond, matched_w, "never")

    return {
        "rebalanced_cagr": rebalanced.cagr,
        "drift_cagr": drift.cagr,
        "matched_cagr": matched.cagr,
        "raw_bonus": rebalanced.cagr - drift.cagr,
        "matched_risk_bonus": rebalanced.cagr - matched.cagr,
        "net_of_cost_bonus": rebalanced_net.cagr - drift.cagr,
        "rebalanced_vol": rebalanced.volatility,
        "drift_vol": drift.volatility,
        "matched_vol": matched.volatility,
        "vol_reduction": drift.volatility - rebalanced.volatility,
        "drift_final_weight": drift.final_weight,
        "matched_start_weight": matched_w,
        "annual_turnover": rebalanced.total_turnover * MONTHS_PER_YEAR / len(equity),
    }


def sweep(
    panel: pd.DataFrame,
    *,
    allocations=DEFAULT_ALLOCATIONS,
    rules=("annual",),
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    cost_bps: float = DEFAULT_COST_BPS,
    step_months: int = 1,
    start: str | None = None,
    end: str | None = None,
) -> pd.DataFrame:
    """Run the comparison from every historical start month.

    ``step_months`` subsamples start dates. It does NOT reduce the dependence
    between windows, which is governed by the horizon, and it is here only to
    keep the matched-risk bisection affordable. The independent-window count
    reported by :func:`summarize` is computed from the horizon, not from the
    number of rows.
    """
    equity = series(panel, "USA", "equity", Frequency.MONTHLY, start=start, end=end)
    bond = series(panel, "USA", "long_bond", Frequency.MONTHLY, start=start, end=end)
    aligned = pd.concat([equity.rename("equity"), bond.rename("bond")], axis=1).dropna()
    h = horizon_years * MONTHS_PER_YEAR
    if len(aligned) < h:
        raise ValueError(f"need at least {h} months, have {len(aligned)}")

    eq = aligned["equity"].to_numpy()
    bd = aligned["bond"].to_numpy()
    dates = aligned.index

    rows = []
    for weight in allocations:
        for rule in rules:
            for i in range(0, len(aligned) - h + 1, step_months):
                stats = compare_window(
                    eq[i : i + h], bd[i : i + h], weight, rule, cost_bps=cost_bps
                )
                stats.update(
                    start_date=dates[i],
                    allocation=f"{int(round(weight * 100))}/{int(round((1 - weight) * 100))}",
                    equity_weight=weight,
                    rule=rule,
                    horizon_years=horizon_years,
                    n_months=len(aligned),
                )
                rows.append(stats)
    return pd.DataFrame(rows)


def summarize(sweep_df: pd.DataFrame) -> pd.DataFrame:
    """Median bonus under each definition, per allocation and rule."""
    rows = []
    for (allocation, weight, rule), g in sweep_df.groupby(
        ["allocation", "equity_weight", "rule"], sort=False
    ):
        h = int(g["horizon_years"].iloc[0]) * MONTHS_PER_YEAR
        n_months = int(g["n_months"].iloc[0])
        rows.append(
            {
                "allocation": allocation,
                "equity_weight": weight,
                "rule": rule,
                "raw_bonus": g["raw_bonus"].median(),
                "matched_risk_bonus": g["matched_risk_bonus"].median(),
                "net_of_cost_bonus": g["net_of_cost_bonus"].median(),
                "raw_bonus_positive_share": float((g["raw_bonus"] > 0).mean()),
                "matched_bonus_positive_share": float((g["matched_risk_bonus"] > 0).mean()),
                "vol_reduction": g["vol_reduction"].median(),
                "drift_final_weight": g["drift_final_weight"].median(),
                "annual_turnover": g["annual_turnover"].median(),
                "n_windows": len(g),
                "n_independent_windows": independent_window_count(n_months, h),
                "overlap_ratio": overlap_ratio(n_months, h),
            }
        )
    return pd.DataFrame(rows)


def headline(sweep_df: pd.DataFrame, allocation: str = "60/40", rule: str = "annual") -> dict:
    """The three numbers the track exists to produce, plus the honest one."""
    g = sweep_df[(sweep_df["allocation"] == allocation) & (sweep_df["rule"] == rule)]
    if g.empty:
        raise ValueError(f"no rows for allocation={allocation!r} rule={rule!r}")
    candidates = {
        "raw": float(g["raw_bonus"].median()),
        "matched_risk": float(g["matched_risk_bonus"].median()),
        "net_of_cost": float(g["net_of_cost_bonus"].median()),
    }
    return {
        **candidates,
        "smallest": min(candidates.values()),
        "smallest_definition": min(candidates, key=candidates.get),
        "vol_reduction": float(g["vol_reduction"].median()),
        "drift_final_weight": float(g["drift_final_weight"].median()),
        "matched_start_weight": float(g["matched_start_weight"].median()),
        "share_raw_positive": float((g["raw_bonus"] > 0).mean()),
        "share_matched_positive": float((g["matched_risk_bonus"] > 0).mean()),
        "share_vol_reduced": float((g["vol_reduction"] > 0).mean()),
    }


from . import report  # noqa: E402,F401  (imported last: it depends on the names above)

__all__ = [
    "DEFAULT_ALLOCATIONS",
    "DEFAULT_COST_BPS",
    "RULES",
    "Result",
    "compare_window",
    "headline",
    "matched_risk_weight",
    "report",
    "simulate",
    "summarize",
    "sweep",
]

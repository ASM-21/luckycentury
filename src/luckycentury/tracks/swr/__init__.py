"""Track 2: safe withdrawal rate stress test.

QUESTION: does the "4% rule" hold across every historical 30-year retirement
start date, or only the favorable ones, and what is the actual worst case?

The headline result of this track is not a number. It is a distribution, and a
statement about how few independent observations that distribution rests on.

Conventions, all of which change the answer and none of which are neutral
----------------------------------------------------------------------------
* Withdrawals are monthly, taken at the START of the month, before that month's
  returns. Studies that withdraw the whole year at once report systematically
  LOWER rates, because the money spends less time invested. That is a modelling
  choice, not a finding, and :func:`sweep_allocations` takes ``withdraw_every=12``
  so the size of the choice can be measured rather than argued about.
* Withdrawals are a fixed REAL dollar amount, held constant for the whole
  retirement. The panel carries real returns, so no separate inflation
  adjustment is applied. No spending flexibility, no floor-and-ceiling rules.
* Withdrawals are taken PRO RATA from both sleeves, so the equity weight is
  unaffected by the withdrawal itself. This is what makes the exact solver below
  valid; a "sell bonds first" rule would break it.
* Zero fees and zero taxes. Every result here is therefore an upper bound on
  what a real retiree could have withdrawn.
* "Survives" means the balance never goes negative during the horizon. Ending
  with one dollar counts as success. This is the standard definition and it is a
  low bar.

The exact solver
----------------
Because withdrawals are pro rata and the amount is fixed, the sequence of
portfolio returns does not depend on the withdrawal amount. The balance is then
LINEAR in the withdrawal, which means the maximum sustainable withdrawal has a
closed form rather than needing a bisection search:

    B_t = G_{t-1} - W * A_t          (balance after the withdrawal in month t)
    G_t = G_{t-1} * (1 + r_t),  G_0 = 1
    A_t = 1 + (1 + r_{t-1}) * A_{t-1},  A_1 = 1

    SWR = min over t of  G_{t-1} / A_t

This is exact to floating point, roughly 400x faster than bisection, and
:func:`max_sustainable_withdrawal_bruteforce` exists so a test can confirm the
two agree.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ...panel import independent_window_count, overlap_ratio, series
from ...schema import Frequency

MONTHS_PER_YEAR = 12
DEFAULT_HORIZON_YEARS = 30
DEFAULT_ALLOCATIONS = (1.00, 0.75, 0.60, 0.50, 0.25, 0.00)
REBALANCE_FREQUENCIES = ("monthly", "annual", "never")


@dataclass(frozen=True)
class SWRConfig:
    equity_weight: float
    horizon_years: int = DEFAULT_HORIZON_YEARS
    rebalance: str = "monthly"
    withdraw_every: int = 1

    def __post_init__(self) -> None:
        if not 0.0 <= self.equity_weight <= 1.0:
            raise ValueError(f"equity_weight must be in [0, 1], got {self.equity_weight}")
        if self.horizon_years <= 0:
            raise ValueError("horizon_years must be positive")
        if self.rebalance not in REBALANCE_FREQUENCIES:
            raise ValueError(
                f"rebalance must be one of {REBALANCE_FREQUENCIES}, got {self.rebalance!r}"
            )
        if self.withdraw_every not in (1, 12):
            raise ValueError("withdraw_every must be 1 (monthly) or 12 (annual)")

    @property
    def horizon_months(self) -> int:
        return self.horizon_years * MONTHS_PER_YEAR

    @property
    def label(self) -> str:
        return f"{int(round(self.equity_weight * 100))}/{int(round((1 - self.equity_weight) * 100))}"


def portfolio_returns(
    equity: np.ndarray,
    bond: np.ndarray,
    equity_weight: float,
    *,
    rebalance: str = "monthly",
) -> np.ndarray:
    """Blended portfolio return series for a given allocation and rebalancing rule.

    Independent of the withdrawal amount, because withdrawals are pro rata. That
    independence is the assumption the exact solver rests on, and
    ``test_swr.py`` checks it against a simulator that tracks both sleeves
    separately.
    """
    equity = np.asarray(equity, dtype=float)
    bond = np.asarray(bond, dtype=float)
    if equity.shape != bond.shape:
        raise ValueError("equity and bond series must be the same length")
    if rebalance == "monthly":
        return equity_weight * equity + (1.0 - equity_weight) * bond

    if rebalance not in ("annual", "never"):
        raise ValueError(f"unknown rebalance rule {rebalance!r}")

    out = np.empty_like(equity)
    w = equity_weight
    for t in range(len(equity)):
        r = w * equity[t] + (1.0 - w) * bond[t]
        out[t] = r
        denom = 1.0 + r
        w = w * (1.0 + equity[t]) / denom if denom > 0 else 0.0
        w = min(max(w, 0.0), 1.0)
        if rebalance == "annual" and (t + 1) % MONTHS_PER_YEAR == 0:
            w = equity_weight
    return out


def max_sustainable_withdrawal(returns: np.ndarray, *, withdraw_every: int = 1) -> float:
    """Largest constant real withdrawal PER WITHDRAWAL EVENT, as a fraction of
    the initial balance, that survives the whole return path.

    ``withdraw_every=1`` withdraws monthly, ``12`` withdraws once a year at the
    start of the year. Use :func:`annualize_withdrawal` to convert the result to
    the annual percentage that studies normally quote.
    """
    r = np.asarray(returns, dtype=float)
    if len(r) == 0:
        raise ValueError("empty return path")
    if withdraw_every < 1:
        raise ValueError("withdraw_every must be at least 1")
    if not np.isfinite(r).all():
        raise ValueError("return path contains non-finite values")

    growth = 1.0    # G_t: balance before withdrawals, per unit of starting capital
    annuity = 0.0   # A_t: sensitivity of the balance to the withdrawal amount
    best = np.inf
    for t in range(len(r)):
        if t % withdraw_every == 0:
            annuity += 1.0
        if annuity > 0:
            best = min(best, growth / annuity)
        growth *= 1.0 + r[t]
        annuity *= 1.0 + r[t]
    return float(best)


def annualize_withdrawal(per_event: float, withdraw_every: int) -> float:
    """Convert a per-event withdrawal into the annual rate normally quoted."""
    return per_event * (MONTHS_PER_YEAR / withdraw_every)


def sweep_max_sustainable_withdrawal(
    returns: np.ndarray, horizon: int, *, withdraw_every: int = 1
) -> np.ndarray:
    """Safe withdrawal rate from every start index of one return series, at once.

    Same answer as calling :func:`max_sustainable_withdrawal` on each window, to
    within about 1e-12 relative, and several thousand times faster. That speed is
    what makes the bootstrap in track 9 runnable at all: the loop version needs
    roughly 0.3 seconds per replicate, which is a day of compute for the
    replicate counts a confidence interval needs.

    Derivation
    ----------
    Write ``C[m] = prod_{s<m} (1 + r_s)`` for the cumulative growth prefix. For
    a window starting at ``i``, the balance constraint at step ``t`` is

        W <= 1 / ( C[i] * sum_{j <= t, j is a withdrawal step} 1 / C[i+j] )

    because the ``C[i+t]`` factor that appears in both the numerator and the
    denominator of the balance expression cancels. The bracketed sum is strictly
    increasing in ``t``, so the binding constraint is ALWAYS the last withdrawal,
    never an interior one. That is the same thing as saying the optimal plan
    spends the portfolio to exactly zero on the final withdrawal, which is
    obvious in hindsight and is what collapses a minimum over ``t`` into a single
    prefix-sum difference.

    For monthly withdrawals the inner sum is a plain prefix sum; for annual it is
    a strided one.
    """
    r = np.asarray(returns, dtype=float)
    n = len(r)
    if horizon <= 0:
        raise ValueError("horizon must be positive")
    if n < horizon:
        raise ValueError(f"need at least {horizon} observations, have {n}")
    if withdraw_every < 1:
        raise ValueError("withdraw_every must be at least 1")
    if not np.isfinite(r).all():
        raise ValueError("return path contains non-finite values")

    growth = np.concatenate([[1.0], np.cumprod(1.0 + r)])
    if not np.all(growth > 0):
        raise ValueError("cumulative growth reached zero; a return of -100% makes this ill-posed")
    reciprocal = 1.0 / growth
    n_windows = n - horizon + 1

    if withdraw_every == 1:
        prefix = np.concatenate([[0.0], np.cumsum(reciprocal)])
        annuity = prefix[horizon : horizon + n_windows] - prefix[:n_windows]
    else:
        annuity = np.zeros(n_windows)
        for j in range(0, horizon, withdraw_every):
            annuity += reciprocal[j : j + n_windows]

    return 1.0 / (growth[:n_windows] * annuity)


def max_sustainable_withdrawal_bruteforce(
    returns: np.ndarray, *, withdraw_every: int = 1, tol: float = 1e-12, max_iter: int = 200
) -> float:
    """Bisection reference implementation. Exists only to validate the exact solver."""
    r = np.asarray(returns, dtype=float)

    def survives(w: float) -> bool:
        balance = 1.0
        for t, ret in enumerate(r):
            if t % withdraw_every == 0:
                balance -= w
            if balance < 0:
                return False
            balance *= 1.0 + ret
        return True

    lo, hi = 0.0, float(withdraw_every)
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        if survives(mid):
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return lo


def simulate_path(
    equity: np.ndarray,
    bond: np.ndarray,
    equity_weight: float,
    annual_withdrawal_rate: float,
    *,
    rebalance: str = "monthly",
) -> pd.DataFrame:
    """Month-by-month balance for one retirement, tracking sleeves separately.

    Slower than the solver and used for inspection and for testing the pro-rata
    assumption, not for the sweep.
    """
    equity = np.asarray(equity, dtype=float)
    bond = np.asarray(bond, dtype=float)
    w = annual_withdrawal_rate / MONTHS_PER_YEAR
    eq_bal = equity_weight
    bd_bal = 1.0 - equity_weight
    rows = []
    for t in range(len(equity)):
        total = eq_bal + bd_bal
        if total <= 0:
            rows.append({"month": t, "balance": 0.0, "equity_weight": np.nan, "ruined": True})
            continue
        share = min(w / total, 1.0) if total > 0 else 1.0
        eq_bal -= eq_bal * share
        bd_bal -= bd_bal * share
        ruined = (total - w) < -1e-12
        eq_bal *= 1.0 + equity[t]
        bd_bal *= 1.0 + bond[t]
        if rebalance == "monthly" or (
            rebalance == "annual" and (t + 1) % MONTHS_PER_YEAR == 0
        ):
            tot = eq_bal + bd_bal
            eq_bal, bd_bal = equity_weight * tot, (1.0 - equity_weight) * tot
        rows.append(
            {
                "month": t,
                "balance": eq_bal + bd_bal,
                "equity_weight": (eq_bal / (eq_bal + bd_bal)) if (eq_bal + bd_bal) > 0 else np.nan,
                "ruined": ruined,
            }
        )
    return pd.DataFrame(rows)


def sweep_start_dates(
    panel: pd.DataFrame,
    config: SWRConfig,
    *,
    start: str | None = None,
    end: str | None = None,
) -> pd.DataFrame:
    """Solve the safe withdrawal rate from every historical start month.

    Only start dates with a complete horizon of subsequent data are included.
    Truncating a 30-year horizon at the end of the sample would flatter the last
    cohorts, which are the ones a reader is most tempted to look at.
    """
    equity = series(panel, "USA", "equity", Frequency.MONTHLY, start=start, end=end)
    bond = series(panel, "USA", "long_bond", Frequency.MONTHLY, start=start, end=end)
    aligned = pd.concat([equity.rename("equity"), bond.rename("bond")], axis=1).dropna()
    if len(aligned) < config.horizon_months:
        raise ValueError(
            f"need at least {config.horizon_months} months for a "
            f"{config.horizon_years}-year horizon, have {len(aligned)}"
        )

    eq = aligned["equity"].to_numpy()
    bd = aligned["bond"].to_numpy()
    dates = aligned.index
    h = config.horizon_months

    rows = []
    # Under monthly rebalancing the portfolio return in month t does not depend
    # on when the window started, so one blended series covers every window and
    # the vectorized solver applies. Under annual or no rebalancing the weight
    # drift is anchored to the window's own start date, so each window needs its
    # own path and the loop is unavoidable.
    if config.rebalance == "monthly":
        blended = portfolio_returns(eq, bd, config.equity_weight, rebalance="monthly")
        per_event_all = sweep_max_sustainable_withdrawal(
            blended, h, withdraw_every=config.withdraw_every
        )
    else:
        per_event_all = None

    for i in range(len(aligned) - h + 1):
        if per_event_all is not None:
            per_event = float(per_event_all[i])
        else:
            path = portfolio_returns(
                eq[i : i + h], bd[i : i + h], config.equity_weight, rebalance=config.rebalance
            )
            per_event = max_sustainable_withdrawal(path, withdraw_every=config.withdraw_every)
        rows.append(
            {
                "start_date": dates[i],
                "end_date": dates[i + h - 1],
                "allocation": config.label,
                "equity_weight": config.equity_weight,
                "rebalance": config.rebalance,
                "withdraw_every": config.withdraw_every,
                "horizon_years": config.horizon_years,
                "swr_annual": annualize_withdrawal(per_event, config.withdraw_every),
            }
        )
    return pd.DataFrame(rows)


def sweep_allocations(
    panel: pd.DataFrame,
    *,
    allocations=DEFAULT_ALLOCATIONS,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    rebalance: str = "monthly",
    withdraw_every: int = 1,
    start: str | None = None,
    end: str | None = None,
) -> pd.DataFrame:
    frames = [
        sweep_start_dates(
            panel,
            SWRConfig(
                w,
                horizon_years=horizon_years,
                rebalance=rebalance,
                withdraw_every=withdraw_every,
            ),
            start=start,
            end=end,
        )
        for w in allocations
    ]
    return pd.concat(frames, ignore_index=True)


def summarize(sweep: pd.DataFrame) -> pd.DataFrame:
    """Distribution of the safe withdrawal rate per allocation.

    The independent-window count is carried in every row on purpose. Any table
    of this shape that omits it invites the reader to treat 1,470 overlapping
    windows as 1,470 independent observations.
    """
    rows = []
    for (label, weight), g in sweep.groupby(["allocation", "equity_weight"], sort=False):
        n_windows = len(g)
        h_months = int(g["horizon_years"].iloc[0]) * MONTHS_PER_YEAR
        n_months = n_windows + h_months - 1
        rows.append(
            {
                "allocation": label,
                "equity_weight": weight,
                "worst": g["swr_annual"].min(),
                "p5": g["swr_annual"].quantile(0.05),
                "median": g["swr_annual"].median(),
                "p95": g["swr_annual"].quantile(0.95),
                "best": g["swr_annual"].max(),
                "share_below_4pct": float((g["swr_annual"] < 0.04).mean()),
                "worst_start": g.loc[g["swr_annual"].idxmin(), "start_date"],
                "n_overlapping_windows": n_windows,
                "n_independent_windows": independent_window_count(n_months, h_months),
                "overlap_ratio": overlap_ratio(n_months, h_months),
            }
        )
    return pd.DataFrame(rows).sort_values("equity_weight", ascending=False).reset_index(drop=True)


def worst_cohorts(sweep: pd.DataFrame, n: int = 10, allocation: str = "60/40") -> pd.DataFrame:
    """The worst start dates for one allocation.

    Reported by decade as well as by month, because adjacent months are the same
    retirement shifted by thirty days and listing ten of them as ten findings
    would be double counting.
    """
    g = sweep[sweep["allocation"] == allocation].copy()
    if g.empty:
        raise ValueError(f"allocation {allocation!r} not in sweep")
    g["decade"] = (g["start_date"].dt.year // 10) * 10
    by_decade = (
        g.groupby("decade")["swr_annual"].min().sort_values().head(n).reset_index()
    )
    by_decade.columns = ["decade", "worst_swr_in_decade"]
    return by_decade


def four_percent_failure_rate(sweep: pd.DataFrame) -> pd.DataFrame:
    """Share of historical start dates where a 4% withdrawal would have failed."""
    return (
        sweep.assign(failed=sweep["swr_annual"] < 0.04)
        .groupby(["allocation", "equity_weight"], sort=False)["failed"]
        .agg(["mean", "sum", "count"])
        .rename(columns={"mean": "failure_share", "sum": "n_failed", "count": "n_windows"})
        .sort_values("equity_weight", ascending=False, key=lambda s: s)
        .reset_index()
    )


from . import attack, international, replicate, report, robustness  # noqa: E402,F401  (imported last: they depend on the names above)

__all__ = [
    "SWRConfig",
    "DEFAULT_ALLOCATIONS",
    "MONTHS_PER_YEAR",
    "annualize_withdrawal",
    "four_percent_failure_rate",
    "max_sustainable_withdrawal",
    "max_sustainable_withdrawal_bruteforce",
    "sweep_max_sustainable_withdrawal",
    "portfolio_returns",
    "international",
    "report",
    "simulate_path",
    "summarize",
    "sweep_allocations",
    "sweep_start_dates",
    "worst_cohorts",
]

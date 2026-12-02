"""Track 4: sequence-of-returns risk.

QUESTION: how much does the ORDER of returns, especially in the first 5 to 10
years of retirement, change the outcome, holding the long-run average fixed?

How the average is held fixed
-----------------------------
Two constructions, both required by the spec, and they are built so that each
one holds the average EXACTLY constant rather than approximately.

(a) Within-window reshuffling. Take one historical 30-year path of monthly
    portfolio returns and reorder it. A permutation leaves the arithmetic mean,
    the geometric mean, the volatility and the terminal value of an untouched
    portfolio all unchanged, so any change in the safe withdrawal rate comes
    from ordering and nothing else. Reversing the path is the special case used
    for the figure.

(b) Mean-matched block bootstrap. Draw 30-year paths from the whole record
    with the stationary bootstrap, then shift each path's log returns by a
    constant so its mean log return equals the full-sample mean. Every path
    then has the same geometric average and the same terminal value with no
    withdrawals. Paths still differ in volatility; :func:`matched_bootstrap`
    can also rescale each path to the full-sample volatility, and the report
    shows that doing so changes almost nothing.

What each null assumes
----------------------
The trap the spec warns about is real and is the finding. A plain shuffle
(``block=1``) treats the 360 months of a window as EXCHANGEABLE: it assumes no
serial correlation at all. Actual returns have some, both short-term momentum
and longer-horizon clustering of good and bad years, and that structure is part
of what makes a bad first decade bad. So the iid shuffle is not a neutral
baseline. It is the answer to "how much would ordering matter if returns had
no memory?". The 12-month block versions keep each year's internal ordering
and so keep within-year dependence; they still destroy dependence across
years. Comparing the two, and comparing both with the orderings history
actually produced, measures how much of sequence risk the serial correlation
itself contributes.

Conventions
-----------
* Portfolio: US equities and 10-year bonds (Shiller real total returns),
  rebalanced monthly. 60/40 is the headline; other mixes are reported.
* Withdrawals: fixed real amount, monthly, at the start of the month, before
  returns, as in track 2. The statistic is the safe withdrawal rate, the
  largest such rate that survives the full 30 years, quoted as an annual
  percentage of the starting balance.
* Real returns throughout. No fees or taxes.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ...panel import independent_window_count, overlap_ratio
from ..falsification import _paired_series, stationary_bootstrap_indices

MONTHS_PER_YEAR = 12
DEFAULT_HORIZON_YEARS = 30
HEADLINE_WEIGHT = 0.60
DEFAULT_WEIGHTS = (1.00, 0.60, 0.25)
DEFAULT_SHUFFLES = 400
DEFAULT_BOOTSTRAP_PATHS = 3000
EARLY_YEARS = (5, 10, 15)
RUIN_RATE = 0.04


# ------------------------------------------------------------ core statistic


def safe_withdrawal_rows(paths: np.ndarray) -> np.ndarray:
    """Annual safe withdrawal rate for every row of a matrix of monthly returns.

    Monthly withdrawals at the start of each month. Track 2 shows the binding
    constraint is always the final withdrawal, so the rate is
    ``12 / sum_t 1 / G_t`` where ``G_t`` is cumulative growth BEFORE month
    ``t``'s return. The test suite checks this against track 2's solver.
    """
    m = np.atleast_2d(np.asarray(paths, dtype=float))
    growth = np.cumprod(1.0 + m, axis=1)
    before = np.concatenate([np.ones((m.shape[0], 1)), growth[:, :-1]], axis=1)
    if not np.all(before > 0):
        raise ValueError("cumulative growth reached zero")
    return MONTHS_PER_YEAR / np.sum(1.0 / before, axis=1)


def portfolio_series(panel: pd.DataFrame, equity_weight: float = HEADLINE_WEIGHT):
    """Monthly real portfolio returns with their dates, rebalanced monthly."""
    if not 0.0 <= equity_weight <= 1.0:
        raise ValueError(f"equity_weight must be in [0, 1], got {equity_weight}")
    from ...panel import series
    from ...schema import Frequency

    eq = series(panel, "USA", "equity", Frequency.MONTHLY)
    bd = series(panel, "USA", "long_bond", Frequency.MONTHLY)
    both = pd.concat([eq.rename("e"), bd.rename("b")], axis=1).dropna()
    r = equity_weight * both["e"] + (1.0 - equity_weight) * both["b"]
    return r.rename("portfolio")


def windows(returns, horizon: int) -> np.ndarray:
    r = np.asarray(returns, dtype=float)
    if len(r) < horizon:
        raise ValueError(f"need at least {horizon} periods, have {len(r)}")
    return np.lib.stride_tricks.sliding_window_view(r, horizon)


# --------------------------------------------------------- (a) reshuffling


def reshuffle(paths: np.ndarray, rng: np.random.Generator, *, block: int = 1) -> np.ndarray:
    """Reorder every row of ``paths`` independently.

    ``block=1`` permutes single months. ``block=12`` permutes whole 12-month
    blocks and keeps the order of months inside each block. Either way each row
    keeps exactly the same multiset of returns, so its mean, volatility and
    no-withdrawal terminal value are unchanged.
    """
    m = np.atleast_2d(np.asarray(paths, dtype=float))
    n_rows, horizon = m.shape
    if block < 1 or horizon % block:
        raise ValueError(f"block must divide the horizon ({horizon}), got {block}")
    n_blocks = horizon // block
    order = np.argsort(rng.random((n_rows, n_blocks)), axis=1)
    idx = (order[:, :, None] * block + np.arange(block)).reshape(n_rows, horizon)
    return np.take_along_axis(m, idx, axis=1)


def reshuffle_distribution(
    paths: np.ndarray,
    *,
    n_shuffles: int = DEFAULT_SHUFFLES,
    block: int = 1,
    seed: int = 0,
) -> np.ndarray:
    """Safe withdrawal rate of ``n_shuffles`` reorderings of each row.

    Returns an array of shape ``(n_rows, n_shuffles)``.
    """
    rng = np.random.default_rng(seed)
    m = np.atleast_2d(paths)
    out = np.empty((m.shape[0], n_shuffles))
    for k in range(n_shuffles):
        out[:, k] = safe_withdrawal_rows(reshuffle(m, rng, block=block))
    return out


def decompose(actual: np.ndarray, shuffled: np.ndarray) -> dict[str, float]:
    """Split the spread of historical safe withdrawal rates into what a window's
    returns imply on average and what their particular order added.

    ``median`` is each window's median over reorderings: the rate its returns
    support in a typical order. ``actual - median`` is what history's order
    added or took away. ``within_sd`` is the spread a shuffle produces around
    the median, which is how big the ordering effect would be if the months of
    a window were exchangeable.
    """
    actual = np.asarray(actual, dtype=float)
    med = np.median(shuffled, axis=1)
    dev = actual - med
    lo = np.percentile(shuffled, 5, axis=1)
    hi = np.percentile(shuffled, 95, axis=1)
    pit = (shuffled < actual[:, None]).mean(axis=1)
    var_actual = float(np.var(actual))
    return {
        "sd_actual": float(np.std(actual)),
        "sd_median": float(np.std(med)),
        "sd_ordering": float(np.std(dev)),
        "within_sd": float(np.sqrt(np.mean(np.var(shuffled, axis=1)))),
        "within_width_90": float(np.mean(hi - lo)),
        "ordering_variance_share": float(np.var(dev) / var_actual) if var_actual > 0 else np.nan,
        "mean_ordering_effect": float(np.mean(dev)),
        "share_below_p5": float(np.mean(pit < 0.05)),
        "share_above_p95": float(np.mean(pit > 0.95)),
        "ruin_actual": float(np.mean(actual < RUIN_RATE)),
        "ruin_shuffled": float(np.mean(shuffled < RUIN_RATE)),
    }


def early_return_r2(paths: np.ndarray, ordering_effect: np.ndarray, years: int) -> float:
    """How much of the ordering effect the first ``years`` explain.

    The regressor is the first ``years``' mean log return minus the whole
    window's mean log return: how much better or worse the start was than the
    window's own average. Returns the squared correlation with the ordering
    effect (``actual - median``).
    """
    logs = np.log1p(np.atleast_2d(paths))
    early = logs[:, : years * MONTHS_PER_YEAR].mean(axis=1) - logs.mean(axis=1)
    c = np.corrcoef(early, ordering_effect)[0, 1]
    return float(c * c)


# ----------------------------------------------- (b) mean-matched bootstrap


def matched_bootstrap(
    equity: np.ndarray,
    bond: np.ndarray,
    *,
    equity_weight: float = HEADLINE_WEIGHT,
    horizon: int = DEFAULT_HORIZON_YEARS * MONTHS_PER_YEAR,
    n_paths: int = DEFAULT_BOOTSTRAP_PATHS,
    mean_block: int = 12,
    match_volatility: bool = False,
    match_mean: bool = True,
    seed: int = 0,
) -> np.ndarray:
    """Safe withdrawal rates of bootstrap paths whose averages are held fixed.

    Paths are drawn with the stationary bootstrap, equity and bond months
    resampled together. With ``match_mean`` each path's log returns are
    shifted so their mean equals the full-sample mean of the portfolio's log
    returns: every path then has the same geometric average return. With
    ``match_volatility`` they are also rescaled to the full-sample volatility
    of log returns. ``mean_block=1`` is the iid version.
    """
    e = np.asarray(equity, dtype=float)
    b = np.asarray(bond, dtype=float)
    full = np.log1p(equity_weight * e + (1.0 - equity_weight) * b)
    mu, sigma = full.mean(), full.std()
    rng = np.random.default_rng(seed)
    n = len(e)
    paths = np.empty((n_paths, horizon))
    for k in range(n_paths):
        idx = stationary_bootstrap_indices(n, mean_block, rng)[:horizon]
        paths[k] = equity_weight * e[idx] + (1.0 - equity_weight) * b[idx]
    if not (match_mean or match_volatility):
        return safe_withdrawal_rows(paths)
    logs = np.log1p(paths)
    centred = logs - logs.mean(axis=1, keepdims=True)
    if match_volatility:
        centred = centred / centred.std(axis=1, keepdims=True) * sigma
    level = mu if match_mean else logs.mean(axis=1, keepdims=True)
    return safe_withdrawal_rows(np.expm1(centred + level))


# --------------------------------------------- is history's order unusual?


def ordering_excess_null(
    equity: np.ndarray,
    bond: np.ndarray,
    *,
    equity_weight: float = HEADLINE_WEIGHT,
    horizon: int = DEFAULT_HORIZON_YEARS * MONTHS_PER_YEAR,
    mean_block: int = 1,
    replicates: int = 100,
    n_shuffles: int = 40,
    seed: int = 0,
) -> np.ndarray:
    """Null distribution of ``sd_ordering`` for a whole synthetic record.

    Each replicate resamples the full record (stationary bootstrap with
    ``mean_block``), then measures how far its 30-year windows' actual orders
    sit from their own shuffle medians, exactly as for the real record. With
    ``mean_block=1`` the synthetic record has no memory, so this is the spread
    the observed statistic would have if history's orderings were as random as
    a shuffle. Overlapping windows make the statistic noisy, which this null
    accounts for because the synthetic records overlap in the same way.
    """
    e = np.asarray(equity, dtype=float)
    b = np.asarray(bond, dtype=float)
    rng = np.random.default_rng(seed)
    n = len(e)
    out = np.empty(replicates)
    for i in range(replicates):
        idx = stationary_bootstrap_indices(n, mean_block, rng)
        w = windows(equity_weight * e[idx] + (1.0 - equity_weight) * b[idx], horizon)
        actual = safe_withdrawal_rows(w)
        shuffled = reshuffle_distribution(
            w, n_shuffles=n_shuffles, seed=int(rng.integers(2**31))
        )
        out[i] = np.std(actual - np.median(shuffled, axis=1))
    return out


# ---------------------------------------------------------------- the sweep


def analyse(
    panel: pd.DataFrame,
    *,
    equity_weight: float = HEADLINE_WEIGHT,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    start: str | None = None,
    n_shuffles: int = DEFAULT_SHUFFLES,
    seed: int = 0,
) -> dict:
    """Every historical window at one allocation, with both reshuffle nulls."""
    r = portfolio_series(panel, equity_weight)
    if start is not None:
        r = r[r.index >= pd.Timestamp(start)]
    h = horizon_years * MONTHS_PER_YEAR
    w = windows(r.to_numpy(), h)
    actual = safe_withdrawal_rows(w)
    iid = reshuffle_distribution(w, n_shuffles=n_shuffles, block=1, seed=seed)
    yearly = reshuffle_distribution(
        w, n_shuffles=n_shuffles, block=MONTHS_PER_YEAR, seed=seed + 1
    )
    dev = actual - np.median(iid, axis=1)
    reversed_ = safe_withdrawal_rows(w[:, ::-1])
    worst = int(np.argmin(actual))
    return {
        "equity_weight": equity_weight,
        "starts": r.index[: len(actual)],
        "n_months": len(r),
        "horizon": h,
        "n_windows": len(actual),
        "n_independent": independent_window_count(len(r), h),
        "overlap_ratio": overlap_ratio(len(r), h),
        "actual": actual,
        "reversed": reversed_,
        "iid": decompose(actual, iid),
        "yearly": decompose(actual, yearly),
        "iid_median": np.median(iid, axis=1),
        "iid_p5": np.percentile(iid, 5, axis=1),
        "iid_p95": np.percentile(iid, 95, axis=1),
        "early_r2": {y: early_return_r2(w, dev, y) for y in EARLY_YEARS},
        "worst_index": worst,
        "worst_start": r.index[worst],
        "worst_actual": float(actual[worst]),
        "worst_reversed": float(reversed_[worst]),
        "worst_median": float(np.median(iid[worst])),
        "worst_p95": float(np.percentile(iid[worst], 95)),
        "worst_path": w[worst].copy(),
    }


__all__ = [
    "DEFAULT_HORIZON_YEARS",
    "HEADLINE_WEIGHT",
    "analyse",
    "decompose",
    "early_return_r2",
    "matched_bootstrap",
    "ordering_excess_null",
    "portfolio_series",
    "reshuffle",
    "reshuffle_distribution",
    "safe_withdrawal_rows",
    "windows",
]

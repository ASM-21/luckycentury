"""Track 3: dollar-cost averaging versus investing a lump sum.

QUESTION: does spreading a lump sum over N months beat investing it at once, or
does it just feel safer while underperforming on average?

The two answers are one result
------------------------------
DCA holds cash for part of the horizon, so it holds less equity on average, so
it has a lower mean outcome AND a narrower spread of outcomes. Those are not two
competing findings; they are the same fact seen twice. This track therefore
reports win rate, the size of the gap in each direction, and the dispersion of
outcomes under each strategy together, and then asks the question the usual
framing skips:

    Is DCA a GOOD way to buy that lower risk?

The matched-dispersion arm answers it. It finds the single fixed equity/cash
mix, invested as a lump sum on day one and rebalanced monthly, whose spread of
10-year outcomes across all historical start months equals DCA's, and compares
the two means. If DCA loses to that arm, DCA is a costly way to hold less
equity; whatever it is for, it is not efficient risk reduction.

Conventions, every one of which is a named parameter
----------------------------------------------------
* All money is invested in US equities (Shiller real total return). The target
  is one asset on purpose: the question is about entry timing, not allocation.
* The DCA arm moves money into equities at the START of each month, before that
  month's return. Each installment is the remaining cash divided by the months
  left, so the last installment empties the account. With zero interest that is
  exactly 1/N per month; with interest it also deploys what the cash earned, and
  it can never overdraw when real bill returns are negative.
* Idle cash earns the real bill return (``idle_cash="bills"``), through the
  helper shared with track 7. ``idle_cash="zero"`` reproduces the common error.
* Outcomes are compared at a fixed horizon (10 years by default) measured from
  the day the lump sum would have been invested, so both arms have the same
  money for the same length of time.
* Real returns throughout. Zero fees and taxes.

The panel's monthly bill series comes from Goyal-Welch (``Rfree``), so the
de-annualized JST rate the original spec called for is no longer needed. See
``sources/goyal_welch.py`` for why.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ...panel import independent_window_count, overlap_ratio, series
from ...schema import Frequency
from ..cash import DEFAULT_IDLE_CASH, idle_cash_returns, window_matrix

MONTHS_PER_YEAR = 12
DEFAULT_HORIZON_YEARS = 10
DEFAULT_DCA_MONTHS = (6, 12, 24, 36)
HEADLINE_DCA_MONTHS = 12


# ------------------------------------------------------------ the two arms


def lump_sum_terminal(equity_windows: np.ndarray) -> np.ndarray:
    """Real terminal value of 1 invested at the start of each window."""
    return np.prod(1.0 + equity_windows, axis=1)


def dca_terminal(
    equity_windows: np.ndarray,
    cash_windows: np.ndarray,
    dca_months: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Real terminal value of 1 phased into equities over ``dca_months``.

    Returns ``(terminal, average_equity_share)``. The second array is the share
    of the account held in equities, averaged over the months of the horizon,
    which is what DCA actually changes.

    Every window is simulated at once, one column (month) at a time.
    """
    if equity_windows.shape != cash_windows.shape:
        raise ValueError("equity and cash windows must have the same shape")
    n_windows, horizon = equity_windows.shape
    if not 1 <= dca_months <= horizon:
        raise ValueError(f"dca_months must be between 1 and the horizon ({horizon})")

    invested = np.zeros(n_windows)
    cash = np.ones(n_windows)
    share_sum = np.zeros(n_windows)
    for t in range(horizon):
        if t < dca_months:
            installment = cash / (dca_months - t)
            cash = cash - installment
            invested = invested + installment
        total = invested + cash
        share_sum += np.divide(invested, total, out=np.zeros(n_windows), where=total > 0)
        invested = invested * (1.0 + equity_windows[:, t])
        cash = cash * (1.0 + cash_windows[:, t])
    return invested + cash, share_sum / horizon


def dca_terminal_scalar(equity: np.ndarray, cash: np.ndarray, dca_months: int) -> float:
    """One window, written as plainly as possible. Exists so a test can check
    the vectorized version against it."""
    invested, idle = 0.0, 1.0
    for t in range(len(equity)):
        if t < dca_months:
            step = idle / (dca_months - t)
            idle -= step
            invested += step
        invested *= 1.0 + equity[t]
        idle *= 1.0 + cash[t]
    return invested + idle


def static_mix_terminal(
    equity_windows: np.ndarray, cash_windows: np.ndarray, weight: float
) -> np.ndarray:
    """Lump sum into a fixed equity/cash mix, rebalanced monthly."""
    if not 0.0 <= weight <= 1.0:
        raise ValueError(f"weight must be in [0, 1], got {weight}")
    return np.prod(1.0 + weight * equity_windows + (1.0 - weight) * cash_windows, axis=1)


def matched_dispersion_weight(
    equity_windows: np.ndarray,
    cash_windows: np.ndarray,
    target_std: float,
    *,
    tol: float = 1e-6,
    max_iter: int = 60,
) -> float:
    """Equity weight of the static mix whose spread of terminal values across
    all windows equals ``target_std``.

    Bisection. The cross-window standard deviation of a monthly-rebalanced
    equity/cash mix rises monotonically with the equity weight in this panel,
    which a test checks rather than assumes.
    """

    def spread(w: float) -> float:
        return float(np.std(static_mix_terminal(equity_windows, cash_windows, w), ddof=1))

    lo, hi = 0.0, 1.0
    if target_std <= spread(lo):
        return lo
    if target_std >= spread(hi):
        return hi
    for _ in range(max_iter):
        mid = 0.5 * (lo + hi)
        if spread(mid) < target_std:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


# ------------------------------------------------------------- comparison


def compare(
    equity: np.ndarray,
    bills: np.ndarray,
    dca_months: int,
    *,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    idle_cash: str = DEFAULT_IDLE_CASH,
    matched: bool = True,
) -> dict[str, float]:
    """Lump sum against DCA from every start month of one return history."""
    h = horizon_years * MONTHS_PER_YEAR
    eq_w = window_matrix(equity, h)
    cash_w = window_matrix(idle_cash_returns(bills, idle_cash), h)

    lump = lump_sum_terminal(eq_w)
    dca, avg_share = dca_terminal(eq_w, cash_w, dca_months)
    rel = lump / dca - 1.0
    ls_wins = lump > dca
    years = horizon_years

    out = {
        "dca_months": float(dca_months),
        "ls_win_rate": float(ls_wins.mean()),
        "mean_gap": float(rel.mean()),
        "median_gap": float(np.median(rel)),
        "median_gap_annualized": float(np.median((lump / dca) ** (1.0 / years) - 1.0)),
        "ls_margin_when_ls_wins": float(rel[ls_wins].mean()) if ls_wins.any() else float("nan"),
        "dca_margin_when_dca_wins": float((dca / lump - 1.0)[~ls_wins].mean())
        if (~ls_wins).any()
        else float("nan"),
        "worst_ls_shortfall": float((lump / dca - 1.0).min()),
        "best_ls_excess": float(rel.max()),
        "ls_mean": float(lump.mean()),
        "dca_mean": float(dca.mean()),
        "ls_std": float(np.std(lump, ddof=1)),
        "dca_std": float(np.std(dca, ddof=1)),
        "ls_p5": float(np.quantile(lump, 0.05)),
        "dca_p5": float(np.quantile(dca, 0.05)),
        "ls_worst": float(lump.min()),
        "dca_worst": float(dca.min()),
        "dca_avg_equity_share": float(avg_share.mean()),
        "n_windows": float(len(lump)),
    }
    out["std_reduction"] = 1.0 - out["dca_std"] / out["ls_std"]
    out["mean_reduction"] = 1.0 - out["dca_mean"] / out["ls_mean"]

    if matched:
        w = matched_dispersion_weight(eq_w, cash_w, out["dca_std"])
        static = static_mix_terminal(eq_w, cash_w, w)
        out["matched_weight"] = w
        out["matched_mean"] = float(static.mean())
        out["matched_std"] = float(np.std(static, ddof=1))
        out["dca_vs_matched_mean_gap"] = out["dca_mean"] / out["matched_mean"] - 1.0
        out["dca_beats_matched_rate"] = float((dca > static).mean())
    return out


def aligned(panel: pd.DataFrame, *, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """US monthly real equity and real bills on common dates."""
    equity = series(panel, "USA", "equity", Frequency.MONTHLY, start=start, end=end)
    bills = series(panel, "USA", "bills", Frequency.MONTHLY, start=start, end=end)
    both = pd.concat([equity.rename("equity"), bills.rename("bills")], axis=1).dropna()
    if both.empty:
        raise ValueError("no overlapping equity and bill months")
    return both


def sweep(
    panel: pd.DataFrame,
    *,
    dca_months=DEFAULT_DCA_MONTHS,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    idle_cash_modes=("bills", "zero"),
    start: str | None = None,
    end: str | None = None,
    label: str = "full record",
) -> pd.DataFrame:
    """Every DCA length under every cash assumption, one row each."""
    both = aligned(panel, start=start, end=end)
    h = horizon_years * MONTHS_PER_YEAR
    n = len(both)
    rows = []
    for mode in idle_cash_modes:
        for m in dca_months:
            stats = compare(
                both["equity"].to_numpy(),
                both["bills"].to_numpy(),
                m,
                horizon_years=horizon_years,
                idle_cash=mode,
                matched=(mode == "bills"),
            )
            stats.update(
                idle_cash=mode,
                sample=label,
                first_start=both.index[0],
                last_start=both.index[n - h],
                horizon_years=horizon_years,
                n_months=n,
                n_independent_windows=independent_window_count(n, h),
                overlap_ratio=overlap_ratio(n, h),
            )
            rows.append(stats)
    return pd.DataFrame(rows)


def cash_credit_effect(sweep_df: pd.DataFrame) -> pd.DataFrame:
    """How much crediting the idle cash changes the answer, per DCA length.

    Positive ``mean_gap_shift`` means assuming zero would have overstated the
    lump sum's advantage by that much.
    """
    b = sweep_df[sweep_df["idle_cash"] == "bills"].set_index("dca_months")
    z = sweep_df[sweep_df["idle_cash"] == "zero"].set_index("dca_months")
    return pd.DataFrame(
        {
            "mean_gap_bills": b["mean_gap"],
            "mean_gap_zero": z["mean_gap"],
            "mean_gap_shift": z["mean_gap"] - b["mean_gap"],
            "ls_win_rate_bills": b["ls_win_rate"],
            "ls_win_rate_zero": z["ls_win_rate"],
        }
    ).reset_index()


def headline_statistics(
    equity: np.ndarray,
    bills: np.ndarray,
    *,
    dca_months: int = HEADLINE_DCA_MONTHS,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
) -> dict[str, float]:
    """The numbers track 9 attacks, on an arbitrary return history.

    The matched-dispersion arm is included because it carries the track's main
    interpretive claim, and an interpretive claim needs an interval as much as
    a win rate does.
    """
    s = compare(equity, bills, dca_months, horizon_years=horizon_years)
    return {
        "ls_win_rate": s["ls_win_rate"],
        "mean_gap": s["mean_gap"],
        "median_gap": s["median_gap"],
        "std_reduction": s["std_reduction"],
        "dca_vs_matched_mean_gap": s["dca_vs_matched_mean_gap"],
    }


from . import report  # noqa: E402,F401  (imported last: it depends on the names above)

__all__ = [
    "DEFAULT_DCA_MONTHS",
    "DEFAULT_HORIZON_YEARS",
    "HEADLINE_DCA_MONTHS",
    "aligned",
    "cash_credit_effect",
    "compare",
    "dca_terminal",
    "dca_terminal_scalar",
    "headline_statistics",
    "lump_sum_terminal",
    "matched_dispersion_weight",
    "report",
    "static_mix_terminal",
    "sweep",
]

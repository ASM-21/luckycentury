"""Track 7: buy the dip versus stay the course.

QUESTION: does holding back part of each contribution as a cash reserve, and
deploying it after a market drawdown, beat simply investing every contribution
on schedule, once the reserve's cost is charged correctly?

The two investors
-----------------
Both contribute 1 real dollar at the start of every month of a fixed horizon
(20 years by default), so both put in exactly the same total capital.

* **Stay the course** invests each contribution immediately in US equities.
* **Buy the dip** invests ``1 - reserve_fraction`` of each contribution
  immediately and moves the rest into a cash reserve. At the start of any month
  in which the market closed the previous month at least ``trigger`` below its
  running all-time high, the whole reserve, plus that month's contribution, is
  invested. Cash left undeployed at the end of the horizon is counted at its
  value; it is still the investor's money.

Charging the cash correctly
---------------------------
The reserve earns the real bill return through ``idle_cash``, the helper
shared with track 3. Its true cost is therefore the equity return foregone
MINUS the bill return earned. Assuming the reserve earns nothing, which is
common, overcharges the dip-buyer; ``idle_cash="zero"`` reproduces that so the
size of the assumption is reported rather than buried.

The smoothing artifact
----------------------
Shiller's equity series is built from MONTHLY AVERAGES of daily closes. That
smooths drawdowns: a 20% trigger on these data fires later, and less often,
than a 20% trigger on daily or month-end closes would. The direction of the
resulting bias on this comparison is not known in advance: later firing can
mean buying lower (helping the dip-buyer) or buying after the rebound has
begun (hurting it). So this track does three things instead of asserting it
does not matter:

1. reports every result at triggers 5 percentage points looser and tighter;
2. re-runs the comparison on the CRSP month-end panel over the same 1926+
   months, so any difference is construction rather than period;
3. reports how often each trigger condition held on each basis.

The trigger basis
-----------------
Drawdowns are measured on the NOMINAL total-return index (``trigger_basis=
"nominal"``), because that is the closest series in the panel to the price
index an investor watches. The panel carries returns, not a price-only index,
so dividends are included and drawdowns are somewhat shallower than price
drawdowns; that is one more reason for the trigger sensitivity. The running
peak is the all-time high from the start of the series, never one that uses a
later price. ``trigger_basis="real"`` is reported as a sensitivity.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ...panel import independent_window_count, overlap_ratio, series
from ...schema import Frequency
from ..cash import DEFAULT_IDLE_CASH, idle_cash_returns, window_matrix

MONTHS_PER_YEAR = 12
DEFAULT_HORIZON_YEARS = 20
DEFAULT_TRIGGERS = (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35)
SPEC_TRIGGERS = (0.10, 0.20, 0.30)
DEFAULT_RESERVE_FRACTIONS = (0.25, 0.50, 1.00)
HEADLINE_TRIGGER = 0.20
HEADLINE_RESERVE = 0.50
TRIGGER_BASES = ("nominal", "real")


def drawdown(returns: np.ndarray) -> np.ndarray:
    """Drawdown from the running all-time high at the END of each period.

    Zero at a new high, negative below it. Uses only data up to and including
    the period, so it can be fed to a decision rule without look-ahead as long
    as the rule reads the PREVIOUS period's value.
    """
    level = np.cumprod(1.0 + np.asarray(returns, dtype=float))
    peak = np.maximum.accumulate(np.maximum(level, 1.0))
    return level / peak - 1.0


def trigger_signal(trigger_returns: np.ndarray, trigger: float) -> np.ndarray:
    """True in month ``t`` when month ``t-1`` closed at least ``trigger`` below
    the running high. Month 0 has no history and is never a signal.

    This one-month lag is what keeps the rule honest: the decision to deploy at
    the start of a month uses only prices that were known then.
    """
    if not 0.0 < trigger < 1.0:
        raise ValueError(f"trigger must be in (0, 1), got {trigger}")
    dd = drawdown(trigger_returns)
    sig = np.zeros(len(dd), dtype=bool)
    sig[1:] = dd[:-1] <= -trigger
    return sig


def simulate(
    equity_windows: np.ndarray,
    cash_windows: np.ndarray,
    signal_windows: np.ndarray,
    reserve_fraction: float,
) -> dict[str, np.ndarray]:
    """Both investors over every window at once.

    Returns terminal wealth for each, the dip-buyer's average share of wealth
    held in cash, how many months it deployed, and the share of its total
    contributions still in cash at the end.
    """
    if not 0.0 < reserve_fraction <= 1.0:
        raise ValueError(f"reserve_fraction must be in (0, 1], got {reserve_fraction}")
    if not (equity_windows.shape == cash_windows.shape == signal_windows.shape):
        raise ValueError("equity, cash and signal windows must have the same shape")
    n_windows, horizon = equity_windows.shape

    stay = np.zeros(n_windows)
    invested = np.zeros(n_windows)
    reserve = np.zeros(n_windows)
    cash_share_sum = np.zeros(n_windows)
    deployments = np.zeros(n_windows)

    for t in range(horizon):
        fire = signal_windows[:, t]
        stay = stay + 1.0
        deployed = np.where(fire, reserve + 1.0, 1.0 - reserve_fraction)
        deployments += fire & (reserve > 0)
        reserve = np.where(fire, 0.0, reserve + reserve_fraction)
        invested = invested + deployed
        total = invested + reserve
        cash_share_sum += reserve / total
        stay = stay * (1.0 + equity_windows[:, t])
        invested = invested * (1.0 + equity_windows[:, t])
        reserve = reserve * (1.0 + cash_windows[:, t])

    dip = invested + reserve
    return {
        "stay": stay,
        "dip": dip,
        "avg_cash_share": cash_share_sum / horizon,
        "deployments": deployments,
        "terminal_cash_share": reserve / dip,
    }


def simulate_scalar(
    equity: np.ndarray, cash: np.ndarray, signal: np.ndarray, reserve_fraction: float
) -> tuple[float, float]:
    """One window, as plainly as possible, for the test suite."""
    stay = inv = res = 0.0
    for t in range(len(equity)):
        stay += 1.0
        if signal[t]:
            inv += res + 1.0
            res = 0.0
        else:
            inv += 1.0 - reserve_fraction
            res += reserve_fraction
        stay *= 1.0 + equity[t]
        inv *= 1.0 + equity[t]
        res *= 1.0 + cash[t]
    return stay, inv + res


def compare(
    equity: np.ndarray,
    bills: np.ndarray,
    trigger_returns: np.ndarray,
    trigger: float,
    reserve_fraction: float,
    *,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    idle_cash: str = DEFAULT_IDLE_CASH,
) -> dict[str, float]:
    """Dip-buyer against stay-the-course from every start month of a history.

    ``trigger_returns`` is the series drawdowns are measured on. It is a
    separate argument so the basis (nominal or real, Shiller or CRSP) is a
    choice made in one visible place.
    """
    h = horizon_years * MONTHS_PER_YEAR
    sig = trigger_signal(trigger_returns, trigger)
    sim = simulate(
        window_matrix(equity, h),
        window_matrix(idle_cash_returns(bills, idle_cash), h),
        window_matrix(sig.astype(float), h).astype(bool),
        reserve_fraction,
    )
    stay, dip = sim["stay"], sim["dip"]
    rel = dip / stay - 1.0
    wins = dip > stay
    return {
        "trigger": trigger,
        "reserve_fraction": reserve_fraction,
        "dip_win_rate": float(wins.mean()),
        "mean_gap": float(rel.mean()),
        "median_gap": float(np.median(rel)),
        "dip_margin_when_wins": float(rel[wins].mean()) if wins.any() else float("nan"),
        "dip_shortfall_when_loses": float(rel[~wins].mean()) if (~wins).any() else float("nan"),
        "worst_gap": float(rel.min()),
        "best_gap": float(rel.max()),
        "avg_cash_share": float(sim["avg_cash_share"].mean()),
        "terminal_cash_share": float(sim["terminal_cash_share"].mean()),
        "share_never_deployed": float((sim["deployments"] == 0).mean()),
        "share_months_triggered": float(sig.mean()),
        "dip_std": float(np.std(dip, ddof=1)),
        "stay_std": float(np.std(stay, ddof=1)),
        "dip_p5": float(np.quantile(dip, 0.05)),
        "stay_p5": float(np.quantile(stay, 0.05)),
        "n_windows": float(len(rel)),
    }


def aligned(panel: pd.DataFrame, *, start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """Real equity, nominal equity and real bills on common months."""
    real = series(panel, "USA", "equity", Frequency.MONTHLY, start=start, end=end)
    nominal = series(panel, "USA", "equity", Frequency.MONTHLY, real=False, start=start, end=end)
    bills = series(panel, "USA", "bills", Frequency.MONTHLY, start=start, end=end)
    both = pd.concat(
        [real.rename("equity"), nominal.rename("equity_nominal"), bills.rename("bills")], axis=1
    ).dropna()
    if both.empty:
        raise ValueError("no overlapping equity and bill months")
    return both


def _trigger_series(frame: pd.DataFrame, basis: str) -> np.ndarray:
    if basis == "nominal":
        return frame["equity_nominal"].to_numpy()
    if basis == "real":
        return frame["equity"].to_numpy()
    raise ValueError(f"trigger_basis {basis!r} not in {TRIGGER_BASES}")


def sweep(
    panel: pd.DataFrame,
    *,
    triggers=DEFAULT_TRIGGERS,
    reserve_fractions=DEFAULT_RESERVE_FRACTIONS,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    idle_cash: str = DEFAULT_IDLE_CASH,
    trigger_basis: str = "nominal",
    start: str | None = None,
    end: str | None = None,
    label: str = "full record",
) -> pd.DataFrame:
    """Every trigger and reserve size, one row each."""
    frame = aligned(panel, start=start, end=end)
    h = horizon_years * MONTHS_PER_YEAR
    n = len(frame)
    eq = frame["equity"].to_numpy()
    bills = frame["bills"].to_numpy()
    trig = _trigger_series(frame, trigger_basis)
    rows = []
    for f in reserve_fractions:
        for d in triggers:
            stats = compare(eq, bills, trig, d, f, horizon_years=horizon_years, idle_cash=idle_cash)
            stats.update(
                sample=label,
                idle_cash=idle_cash,
                trigger_basis=trigger_basis,
                horizon_years=horizon_years,
                n_months=n,
                n_independent_windows=independent_window_count(n, h),
                overlap_ratio=overlap_ratio(n, h),
            )
            rows.append(stats)
    return pd.DataFrame(rows)


def headline_statistics(
    equity_stack: np.ndarray,
    bills: np.ndarray,
    *,
    trigger: float = HEADLINE_TRIGGER,
    reserve_fraction: float = HEADLINE_RESERVE,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
) -> dict[str, float]:
    """The numbers track 9 attacks, on an arbitrary return history.

    ``equity_stack`` has two columns, real and nominal equity returns, so the
    bootstrap resamples the investment return and the trigger basis with the
    same index sequence. Resampling them separately would let a drawdown fire
    in a month the investor's own holdings did not fall.
    """
    stack = np.asarray(equity_stack, dtype=float)
    if stack.ndim != 2 or stack.shape[1] != 2:
        raise ValueError("equity_stack must have two columns: real, nominal")
    s = compare(
        stack[:, 0],
        bills,
        stack[:, 1],
        trigger,
        reserve_fraction,
        horizon_years=horizon_years,
    )
    return {
        "dip_win_rate": s["dip_win_rate"],
        "mean_gap": s["mean_gap"],
        "median_gap": s["median_gap"],
    }


from . import report  # noqa: E402,F401  (imported last: it depends on the names above)

__all__ = [
    "DEFAULT_HORIZON_YEARS",
    "DEFAULT_RESERVE_FRACTIONS",
    "DEFAULT_TRIGGERS",
    "HEADLINE_RESERVE",
    "HEADLINE_TRIGGER",
    "aligned",
    "compare",
    "drawdown",
    "headline_statistics",
    "report",
    "simulate",
    "simulate_scalar",
    "sweep",
    "trigger_signal",
]

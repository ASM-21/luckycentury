"""Track 9: how much of tracks 2, 3, 5 and 7 survives?

Tracks 4, 6 and 8 were built after this track and are attacked in
:mod:`luckycentury.tracks.falsification.later` (``luckycentury falsify-later``),
with the same bootstrap and null.

This track's job is to attack the other tracks' results. It does not produce a
new rule of thumb and it is allowed to conclude that an earlier headline is not
supported.

The problem it exists for
-------------------------
Tracks 2, 3, 5 and 7 all report distributions over "every historical start date". The
monthly US record has 1,829 months, which yields 1,470 overlapping 30-year
windows drawn from **5** non-overlapping ones. Percentiles computed across those
1,470 windows describe the shape of one history. They are not a sampling
distribution, and no confidence interval can be read off them.

Four attacks
------------
1. **Block bootstrap.** Resample the monthly return series in blocks that
   preserve short-run serial dependence, rebuild the whole history, and re-run
   the track. The spread across resamples is an interval.

2. **IID null.** The same procedure with block length 1, which destroys serial
   correlation while keeping the marginal distribution of returns. If an effect
   is just as large here, it does not depend on any time-series structure and
   is mechanical rather than a fact about markets.

3. **Alternative data basis.** Re-run on the CRSP month-end panel instead of
   Shiller's monthly averages. Two independently constructed histories of the
   same market; a result that flips between them was measuring the construction.

4. **Positive control.** Inject a known effect into synthetic data and confirm
   the machinery detects it. A falsification track that never rejects anything
   might have no power, and this is how that gets ruled out.

A caveat this track applies to itself
-------------------------------------
The bootstrap is consistent for means and interior quantiles. It is NOT
consistent for extreme order statistics such as "the single worst 30-year window
in 152 years". The interval reported for the worst-case safe withdrawal rate is
therefore labelled indicative and the verdict leans on the interior quantiles
instead. Reporting a tight-looking interval for a minimum would be the same
mistake this track was built to catch.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ...panel import series
from ...returns import cagr
from ...schema import Frequency
from ..rebalancing import compare_window
from ..swr import portfolio_returns, sweep_max_sustainable_withdrawal

MONTHS_PER_YEAR = 12
DEFAULT_REPLICATES = 400
DEFAULT_HORIZON_YEARS = 30
HEADLINE_WEIGHT = 0.60


def optimal_block_length(n: int) -> int:
    """Mean block length for the stationary bootstrap.

    Uses the n^(1/3) rule, which is the standard rate for block length under
    weak dependence. For the 1,829-month US series this gives 12 months. The
    rule is stated here rather than tuned, because a block length chosen to make
    a result survive is not a robustness check.

    :func:`block_length_sensitivity` re-runs at half and double this value.
    """
    if n < 2:
        raise ValueError("need at least two observations")
    return max(1, int(round(n ** (1 / 3))))


def stationary_bootstrap_indices(
    n: int, mean_block: int, rng: np.random.Generator
) -> np.ndarray:
    """Politis-Romano stationary bootstrap index sequence.

    Blocks have geometrically distributed lengths with mean ``mean_block`` and
    wrap around the end of the series, which makes the resampled series
    stationary. ``mean_block=1`` reduces to iid resampling, which is how the
    null model in attack 2 is generated.
    """
    if mean_block < 1:
        raise ValueError("mean_block must be at least 1")
    p = 1.0 / mean_block
    idx = np.empty(n, dtype=np.int64)
    current = rng.integers(0, n)
    for t in range(n):
        idx[t] = current
        if rng.random() < p:
            current = rng.integers(0, n)
        else:
            current = (current + 1) % n
    return idx


def _paired_series(panel: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Equity and bond real returns, aligned. Resampled together so the
    cross-sectional correlation between sleeves is preserved."""
    equity = series(panel, "USA", "equity", Frequency.MONTHLY)
    bond = series(panel, "USA", "long_bond", Frequency.MONTHLY)
    both = pd.concat([equity.rename("e"), bond.rename("b")], axis=1).dropna()
    return both["e"].to_numpy(), both["b"].to_numpy()


def _equity_bills_series(panel: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Equity and bills for the two cash tracks, aligned.

    The equity side has two columns, real and nominal, because track 7 measures
    drawdowns on the nominal index and invests at the real return. All three
    series are resampled with ONE index sequence: the bootstrap indexes rows, so
    a two-column array keeps each month's real and nominal return together, and
    the shared index keeps each month's bill return beside them.
    """
    from ..dip import aligned

    frame = aligned(panel)
    return frame[["equity", "equity_nominal"]].to_numpy(), frame["bills"].to_numpy()


# --------------------------------------------------------------- statistics


def swr_statistics(
    equity: np.ndarray,
    bond: np.ndarray,
    *,
    weight: float = HEADLINE_WEIGHT,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    step: int = 1,
) -> dict[str, float]:
    """Track 2's headline numbers, computed on an arbitrary return history."""
    h = horizon_years * MONTHS_PER_YEAR
    if len(equity) < h:
        raise ValueError("history shorter than the horizon")
    blended = portfolio_returns(equity, bond, weight)
    arr = sweep_max_sustainable_withdrawal(blended, h)[::step] * MONTHS_PER_YEAR
    return {
        "worst": float(arr.min()),
        "p5": float(np.quantile(arr, 0.05)),
        "median": float(np.median(arr)),
        "share_below_4pct": float((arr < 0.04).mean()),
        "any_below_4pct": float(arr.min() < 0.04),
    }


def rebalancing_statistics(
    equity: np.ndarray,
    bond: np.ndarray,
    *,
    weight: float = HEADLINE_WEIGHT,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    rule: str = "annual",
    step: int = 12,
) -> dict[str, float]:
    """Track 5's headline numbers, computed on an arbitrary return history."""
    h = horizon_years * MONTHS_PER_YEAR
    if len(equity) < h:
        raise ValueError("history shorter than the horizon")
    raw, matched, vol = [], [], []
    for i in range(0, len(equity) - h + 1, step):
        stats = compare_window(equity[i : i + h], bond[i : i + h], weight, rule, cost_bps=0.0)
        raw.append(stats["raw_bonus"])
        matched.append(stats["matched_risk_bonus"])
        vol.append(stats["vol_reduction"])
    return {
        "raw_bonus": float(np.median(raw)),
        "matched_risk_bonus": float(np.median(matched)),
        "vol_reduction": float(np.median(vol)),
        "raw_bonus_positive_share": float(np.mean(np.asarray(raw) > 0)),
    }


def dca_statistics(equity_stack: np.ndarray, bills: np.ndarray, **kwargs) -> dict[str, float]:
    """Track 3's headline numbers on an arbitrary history (real equity column only)."""
    from ..dca import headline_statistics

    stack = np.asarray(equity_stack, dtype=float)
    real = stack[:, 0] if stack.ndim == 2 else stack
    return headline_statistics(real, bills, **kwargs)


def dip_statistics(equity_stack: np.ndarray, bills: np.ndarray, **kwargs) -> dict[str, float]:
    """Track 7's headline numbers on an arbitrary history."""
    from ..dip import headline_statistics

    return headline_statistics(equity_stack, bills, **kwargs)


# ---------------------------------------------------------------- bootstrap


@dataclass
class BootstrapResult:
    statistic: str
    observed: float
    replicates: np.ndarray
    mean_block: int
    label: str = "block bootstrap"

    @property
    def ci(self) -> tuple[float, float]:
        return (
            float(np.quantile(self.replicates, 0.025)),
            float(np.quantile(self.replicates, 0.975)),
        )

    @property
    def width(self) -> float:
        lo, hi = self.ci
        return hi - lo

    def contains(self, value: float) -> bool:
        lo, hi = self.ci
        return lo <= value <= hi

    @property
    def sign_is_stable(self) -> bool:
        lo, hi = self.ci
        return (lo > 0) or (hi < 0)


def bootstrap(
    equity: np.ndarray,
    bond: np.ndarray,
    statistic_fn,
    *,
    replicates: int = DEFAULT_REPLICATES,
    mean_block: int | None = None,
    seed: int = 0,
    label: str = "block bootstrap",
    **kwargs,
) -> dict[str, BootstrapResult]:
    """Resample the history and recompute a set of statistics on each resample.

    Equity and bond are resampled with the SAME index sequence, which preserves
    the contemporaneous correlation between them. Resampling them independently
    would destroy the stock/bond relationship that every result here depends on.
    """
    n = len(equity)
    block = optimal_block_length(n) if mean_block is None else mean_block
    rng = np.random.default_rng(seed)
    observed = statistic_fn(equity, bond, **kwargs)

    draws: dict[str, list[float]] = {k: [] for k in observed}
    for _ in range(replicates):
        idx = stationary_bootstrap_indices(n, block, rng)
        stats = statistic_fn(equity[idx], bond[idx], **kwargs)
        for k, v in stats.items():
            draws[k].append(v)

    return {
        k: BootstrapResult(
            statistic=k,
            observed=observed[k],
            replicates=np.asarray(v),
            mean_block=block,
            label=label,
        )
        for k, v in draws.items()
    }


def block_length_sensitivity(
    equity: np.ndarray,
    bond: np.ndarray,
    statistic_fn,
    key: str,
    *,
    replicates: int = 150,
    seed: int = 0,
    **kwargs,
) -> pd.DataFrame:
    """Same statistic under half, one and two times the rule-of-thumb block length."""
    base = optimal_block_length(len(equity))
    rows = []
    for factor, block in (("0.5x", max(1, base // 2)), ("1x", base), ("2x", base * 2)):
        res = bootstrap(
            equity,
            bond,
            statistic_fn,
            replicates=replicates,
            mean_block=block,
            seed=seed,
            **kwargs,
        )[key]
        lo, hi = res.ci
        rows.append(
            {"block_factor": factor, "mean_block": block, "ci_low": lo, "ci_high": hi, "width": hi - lo}
        )
    return pd.DataFrame(rows)


# ------------------------------------------------------------ positive control


def inject_mean_reversion(
    equity: np.ndarray,
    phi: float,
    rng: np.random.Generator,
    innovations: np.ndarray | None = None,
) -> np.ndarray:
    """Build a synthetic series with the same mean and roughly the same variance
    as the input, plus a known AR(1) coefficient.

    Negative ``phi`` is mean reversion, which is the mechanism a rebalancing
    bonus is usually attributed to. Feeding this through the same machinery is
    how we check that the machinery can see an effect when one is really there.

    Pass ``innovations`` (standardized, mean zero and unit variance) to build
    several series from the SAME shocks at different ``phi``. That is common
    random numbers, and it is what makes the positive control below able to see
    anything at all: without it, the difference between two arms is dominated by
    the difference between two independent draws rather than by ``phi``.
    """
    n = len(equity)
    mu = float(np.mean(equity))
    sigma = float(np.std(equity, ddof=1))
    innovation_sd = sigma * np.sqrt(max(1e-12, 1.0 - phi**2))
    if innovations is None:
        innovations = rng.standard_normal(n)
    innovations = np.asarray(innovations, dtype=float)
    if len(innovations) != n:
        raise ValueError("innovations must be the same length as the source series")
    out = np.empty(n)
    prev = 0.0
    for t in range(n):
        prev = phi * prev + innovation_sd * innovations[t]
        out[t] = mu + prev
    return out


def positive_control(
    equity: np.ndarray,
    bond: np.ndarray,
    *,
    phi: float = -0.25,
    seed: int = 0,
    step: int = 12,
    replicates: int = 30,
) -> dict[str, float]:
    """Can this harness detect a rebalancing effect that is really there?

    Design: draw one set of standardized shocks, build two synthetic equity
    series from THE SAME shocks at phi=0 and at the treated phi, and difference
    the rebalancing statistics. Common random numbers, which cuts the standard
    error about fivefold. Without them the difference between two arms is
    dominated by the difference between two independent draws and the control
    has no power at all, which is what an earlier single-draw version of this
    function was quietly hiding.

    The control reports a paired t statistic per rebalancing measure. A large
    magnitude means the harness responds to injected serial correlation; the
    SIGN says which way.

    The result is not the one the folk story predicts, and it is the most
    interesting thing in this track. See the report.
    """
    rng = np.random.default_rng(seed)
    n = len(equity)
    keys = ("raw_bonus", "matched_risk_bonus", "vol_reduction")
    diffs: dict[str, list[float]] = {k: [] for k in keys}

    for _ in range(replicates):
        shocks = rng.standard_normal(n)
        untreated = rebalancing_statistics(
            inject_mean_reversion(equity, 0.0, rng, shocks), bond, step=step
        )
        treated = rebalancing_statistics(
            inject_mean_reversion(equity, phi, rng, shocks), bond, step=step
        )
        for k in keys:
            diffs[k].append(treated[k] - untreated[k])

    out: dict[str, float] = {"phi": phi, "replicates": float(replicates)}
    for k in keys:
        arr = np.asarray(diffs[k])
        se = float(np.std(arr, ddof=1) / np.sqrt(len(arr)))
        out[f"{k}_effect"] = float(np.mean(arr))
        out[f"{k}_se"] = se
        out[f"{k}_t"] = float(np.mean(arr) / se) if se > 0 else 0.0

    out["has_power"] = bool(
        max(abs(out["raw_bonus_t"]), abs(out["matched_risk_bonus_t"])) > 3.0
    )
    out["sign_matches_folk_story"] = bool(out["matched_risk_bonus_effect"] > 0)
    return out


# ---------------------------------------------------------------- verdicts


@dataclass
class Verdict:
    claim: str
    track: str
    observed: float
    ci_low: float
    ci_high: float
    verdict: str
    note: str = ""


@dataclass
class FalsificationReport:
    verdicts: list[Verdict] = field(default_factory=list)
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    extras: dict = field(default_factory=dict)

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame([v.__dict__ for v in self.verdicts])

    def by_claim(self, claim: str) -> Verdict:
        for v in self.verdicts:
            if v.claim == claim:
                return v
        raise KeyError(claim)


from . import analysis  # noqa: E402,F401  (imported last: it depends on the names above)

__all__ = [
    "BootstrapResult",
    "DEFAULT_REPLICATES",
    "FalsificationReport",
    "Verdict",
    "analysis",
    "block_length_sensitivity",
    "bootstrap",
    "dca_statistics",
    "dip_statistics",
    "inject_mean_reversion",
    "optimal_block_length",
    "positive_control",
    "rebalancing_statistics",
    "stationary_bootstrap_indices",
    "swr_statistics",
]

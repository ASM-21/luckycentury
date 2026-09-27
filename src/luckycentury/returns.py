"""Return construction and summary statistics.

Two things live here that every downstream track depends on being right:
the constant-maturity bond total return construction, and the geometric
statistics used to report headline numbers.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def par_bond_price(coupon_rate: float, ytm: float, maturity_years: float, freq: int = 1) -> float:
    """Price (per unit face) of a bond issued at par with ``coupon_rate``, now
    discounted at ``ytm``.

    ``freq`` is coupons per year. With ``ytm == coupon_rate`` this returns
    exactly 1.0, which is the property the bond return construction leans on.
    """
    n = int(round(maturity_years * freq))
    if n <= 0:
        raise ValueError("maturity must be positive")
    c = coupon_rate / freq
    r = ytm / freq
    if abs(r) < 1e-12:
        return 1.0 + c * n
    annuity = (1.0 - (1.0 + r) ** -n) / r
    return c * annuity + (1.0 + r) ** -n


def constant_maturity_bond_returns(
    yields: np.ndarray,
    *,
    maturity_years: float = 10.0,
    periods_per_year: int = 12,
    coupon_freq: int = 1,
) -> np.ndarray:
    """Total return series for a constantly-rolled par bond.

    The standard construction, and the one Shiller uses for his own bond column:
    at the start of each period buy a par bond yielding ``y[t-1]``, accrue one
    period of coupon, then mark it at the new yield ``y[t]`` still assuming
    ``maturity_years`` remaining (the constant-maturity assumption, which is what
    a constant-maturity index fund approximates).

    Returns an array the same length as ``yields`` with ``np.nan`` in position 0,
    dated BACKWARD: element ``t`` is the return earned from ``t-1`` to ``t``.
    Shiller publishes the same numbers dated forward. Getting this backwards
    shifts every backtest in the repo by one period, so
    ``tests/test_cross_source.py`` pins the relationship explicitly.
    """
    y = np.asarray(yields, dtype=float)
    out = np.full(y.shape, np.nan)
    for t in range(1, len(y)):
        y0, y1 = y[t - 1], y[t]
        if not np.isfinite(y0) or not np.isfinite(y1):
            continue
        price = par_bond_price(y0, y1, maturity_years, coupon_freq)
        out[t] = y0 / periods_per_year + (price - 1.0)
    return out


def bill_returns_from_annual_rate(rates: np.ndarray, periods_per_year: int = 12) -> np.ndarray:
    """Convert an annualized short rate to a per-period holding return.

    Geometric de-annualization, not division. At 15% (1981) the difference is
    about 8 bps per month, which compounds noticeably over a multi-decade cash
    drag calculation, and cash drag is the entire point of track 7.
    """
    r = np.asarray(rates, dtype=float)
    if periods_per_year == 1:
        return r.copy()
    return (1.0 + r) ** (1.0 / periods_per_year) - 1.0


def growth(returns) -> np.ndarray:
    """Cumulative growth factor of a return series (starts at the first period)."""
    r = np.asarray(returns, dtype=float)
    return np.cumprod(1.0 + r)


def total_growth(returns) -> float:
    r = np.asarray(returns, dtype=float)
    return float(np.prod(1.0 + r))


def cagr(returns, periods_per_year: int = 12) -> float:
    """Geometric annualized return. The only 'average return' this repo reports.

    The arithmetic mean of periodic returns overstates the outcome an investor
    actually experiences, by roughly half the variance. Several of the rules of
    thumb these tracks examine look better than they are precisely because
    somebody used the arithmetic mean.
    """
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) == 0:
        return float("nan")
    return float(np.prod(1.0 + r) ** (periods_per_year / len(r)) - 1.0)


def annualized_volatility(returns, periods_per_year: int = 12) -> float:
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < 2:
        return float("nan")
    return float(np.std(r, ddof=1) * np.sqrt(periods_per_year))


def max_drawdown(returns) -> float:
    """Worst peak-to-trough decline of the cumulative growth path, as a negative number."""
    g = growth(returns)
    peak = np.maximum.accumulate(g)
    return float((g / peak - 1.0).min())


def compound_to_annual(df: pd.DataFrame, *, value_col: str = "nominal_return") -> pd.Series:
    """Compound a monthly series into calendar-year returns.

    Only complete calendar years (12 observations) are returned. Partial years
    are dropped rather than annualized, because an annualized stub year is a
    quietly fabricated observation and these tracks count observations.
    """
    s = df.set_index("date")[value_col]
    by_year = s.groupby(s.index.year)
    complete = by_year.count() == 12
    out = by_year.apply(lambda x: float(np.prod(1.0 + x.to_numpy()) - 1.0))
    return out[complete[out.index].to_numpy()]


def summary_stats(returns, periods_per_year: int = 12) -> dict[str, float]:
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    return {
        "n_periods": float(len(r)),
        "cagr": cagr(r, periods_per_year),
        "arithmetic_mean_annualized": float(np.mean(r) * periods_per_year) if len(r) else float("nan"),
        "annualized_volatility": annualized_volatility(r, periods_per_year),
        "max_drawdown": max_drawdown(r) if len(r) else float("nan"),
        "worst_period": float(np.min(r)) if len(r) else float("nan"),
        "best_period": float(np.max(r)) if len(r) else float("nan"),
    }

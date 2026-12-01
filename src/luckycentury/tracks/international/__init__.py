"""Track 8: international diversification.

QUESTION: has adding international equities to a US-only equity portfolio
improved real risk-adjusted returns, or has home-country bias been the better
bet, and has the answer changed across eras?

Data and its limits
-------------------
The annual layer: JST equity total returns for 15 countries outside the US
(Canada has none in release 4), 1872-2015, about 144 years. Annual, so a
20-year window holds 20 observations and the whole record holds 7
non-overlapping 20-year windows and 4 non-overlapping 30-year ones.

The investor is American
------------------------
A US investor holding foreign shares earns their local return AND the change
in the exchange rate. Each country's return is therefore converted to US
dollars and deflated by US inflation:

    1 + r_usd = (1 + r_local_real) * q,   q = (1 + pi_local) / (1 + pi_us) * x_{t-1} / x_t

where ``x`` is local currency per dollar and ``q`` is the change in the real
exchange rate. That is the UNHEDGED return. The local real return (``q = 1``)
is reported as a sensitivity; it approximates a fully hedged position when
purchasing power parity holds, and it is the number a local investor saw.

JST does not document whether its exchange rate is a year-end or a year-average
quote. In calm years the difference is small. In wars and hyperinflations it is
not, and a handful of converted country-years look implausible (Japan 1945,
Germany 1923 and 1949). They are kept, because dropping the worst years of the
two countries whose wars dominate the international record would be the
opposite of what the spec asks for; the ex-Germany-and-Japan variant shows how
much rests on them.

Weighting, which is not neutral
-------------------------------
* GDP weights use real GDP at purchasing power parity (Maddison GDP per head
  times population, both in JST), from the PREVIOUS year so no weight knows
  this year's outcome. This approximates a market-cap index without having
  market caps. It gives Britain about a quarter of the basket in 1900 and Japan
  about a quarter in 1990.
* Equal weights give Finland the same weight as Germany.
Each year's basket uses the countries with a return that year, reweighted to
sum to one. A country missing a year simply drops out of that year, which is
optimistic: the missing years are wars.

Risk-adjusted return
--------------------
Sharpe ratio of annual real returns in excess of the real US bill return
(JST), mean over standard deviation, within each window. Portfolios are
rebalanced annually.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ...panel import independent_window_count, overlap_ratio
from ...sources import jst
from ..falsification import stationary_bootstrap_indices

ERAS = ((1872, 1913), (1914, 1945), (1946, 1972), (1973, 1999), (2000, 2015))
ERA_NAMES = {
    (1872, 1913): "gold standard",
    (1914, 1945): "world wars",
    (1946, 1972): "Bretton Woods",
    (1973, 1999): "floating rates",
    (2000, 2015): "since 2000",
}
INTL_WEIGHTS = (0.0, 0.2, 0.4, 0.6, 1.0)
HEADLINE_INTL = 0.4
WINDOWS = (20, 30)
WAR_COUNTRIES = ("DEU", "JPN")
NO_EQUITY = ("CAN",)
HOME = "USA"


def country_returns(panel: pd.DataFrame, macro: pd.DataFrame, *, currency: str = "usd") -> pd.DataFrame:
    """Annual real equity returns by country, in US-dollar terms or local terms."""
    eq = jst.annual_real_matrix(panel, "equity")
    if currency == "local":
        return eq
    if currency != "usd":
        raise ValueError("currency must be 'usd' or 'local'")
    xr = macro.pivot(index="year", columns="country", values="xrusd")
    infl = macro.pivot(index="year", columns="country", values="inflation")
    q = (1.0 + infl).div(1.0 + infl[HOME], axis=0) * xr.shift(1) / xr
    q[HOME] = 1.0
    return ((1.0 + eq) * q.reindex_like(eq) - 1.0).reindex(columns=eq.columns)


def basket(returns: pd.DataFrame, weights: pd.DataFrame | None, *, exclude=()) -> pd.Series:
    """International basket return: every country but the US and those excluded.

    ``weights=None`` is equal weighting. Weights are renormalised each year over
    the countries that have a return that year.
    """
    drop = {HOME, *NO_EQUITY, *exclude}
    cols = [c for c in returns.columns if c not in drop]
    r = returns[cols]
    w = (r * 0 + 1.0) if weights is None else weights.reindex_like(r)
    w = w.where(r.notna())
    w = w.div(w.sum(axis=1), axis=0)
    return (r * w).sum(axis=1, min_count=1).rename("intl")


def gdp_weights(macro: pd.DataFrame) -> pd.DataFrame:
    """Previous year's PPP GDP, by country."""
    return macro.pivot(index="year", columns="country", values="ppp_gdp").shift(1)


def frame(panel: pd.DataFrame, macro: pd.DataFrame, *, weighting: str = "gdp",
          currency: str = "usd", exclude=()) -> pd.DataFrame:
    """US, international basket and US bills, one row per year with all three."""
    rets = country_returns(panel, macro, currency=currency)
    w = gdp_weights(macro) if weighting == "gdp" else None
    if weighting not in ("gdp", "equal"):
        raise ValueError("weighting must be 'gdp' or 'equal'")
    bills = jst.annual_real_matrix(panel, "bills")[HOME]
    return pd.concat(
        [rets[HOME].rename("us"), basket(rets, w, exclude=exclude), bills.rename("rf")], axis=1
    ).dropna()


def sharpe(r, rf) -> float:
    e = np.asarray(r, dtype=float) - np.asarray(rf, dtype=float)
    sd = e.std(ddof=1)
    return float(e.mean() / sd) if sd > 0 else np.nan


def geometric(r) -> float:
    return float(np.exp(np.mean(np.log1p(np.asarray(r, dtype=float)))) - 1.0)


def blend(f: pd.DataFrame, w_intl: float) -> pd.Series:
    return (1.0 - w_intl) * f["us"] + w_intl * f["intl"]


def era_table(f: pd.DataFrame, *, w_intl: float = HEADLINE_INTL) -> pd.DataFrame:
    rows = []
    for era in ERAS:
        x = f.loc[era[0]: era[1]]
        b = blend(x, w_intl)
        rows.append(
            {
                "era": f"{era[0]}-{era[1]}",
                "name": ERA_NAMES[era],
                "years": len(x),
                "us_geo": geometric(x["us"]),
                "intl_geo": geometric(x["intl"]),
                "us_sharpe": sharpe(x["us"], x["rf"]),
                "intl_sharpe": sharpe(x["intl"], x["rf"]),
                "blend_sharpe": sharpe(b, x["rf"]),
                "delta_sharpe": sharpe(b, x["rf"]) - sharpe(x["us"], x["rf"]),
                "us_sd": float(x["us"].std(ddof=1)),
                "blend_sd": float(b.std(ddof=1)),
                "correlation": float(x["us"].corr(x["intl"])),
            }
        )
    return pd.DataFrame(rows)


def rolling(f: pd.DataFrame, window: int, *, w_intl: float = HEADLINE_INTL) -> pd.DataFrame:
    """One row per rolling window, labelled by its last year."""
    rows = []
    for i in range(len(f) - window + 1):
        x = f.iloc[i: i + window]
        b = blend(x, w_intl)
        rows.append(
            {
                "start": int(x.index[0]),
                "end": int(x.index[-1]),
                "delta_sharpe": sharpe(b, x["rf"]) - sharpe(x["us"], x["rf"]),
                "home_won": geometric(x["us"]) > geometric(x["intl"]),
                "us_minus_intl": geometric(x["us"]) - geometric(x["intl"]),
                "vol_cut": float(x["us"].std(ddof=1) - b.std(ddof=1)),
            }
        )
    return pd.DataFrame(rows)


def rolling_summary(f: pd.DataFrame, window: int, *, w_intl: float = HEADLINE_INTL) -> dict:
    r = rolling(f, window, w_intl=w_intl)
    n = len(f)
    return {
        "window": window,
        "n_windows": len(r),
        "n_independent": independent_window_count(n, window),
        "overlap_ratio": overlap_ratio(n, window),
        "blend_better": float((r["delta_sharpe"] > 0).mean()),
        "median_delta": float(r["delta_sharpe"].median()),
        "home_won": float(r["home_won"].mean()),
        "vol_cut_share": float((r["vol_cut"] > 0).mean()),
    }


def era_interval(f: pd.DataFrame, era: tuple[int, int], *, w_intl: float = HEADLINE_INTL,
                 replicates: int = 1000, mean_block: int = 3, seed: int = 0) -> tuple[float, float]:
    """90% stationary-bootstrap interval for one era's Sharpe gain.

    Years are resampled together across the US, the basket and bills, so their
    correlation is kept. ``mean_block`` is the n^(1/3) rule on the era's length,
    rounded, as in track 9.
    """
    x = f.loc[era[0]: era[1]]
    rng = np.random.default_rng(seed)
    us, intl, rf = (x[c].to_numpy() for c in ("us", "intl", "rf"))
    out = np.empty(replicates)
    for k in range(replicates):
        idx = stationary_bootstrap_indices(len(x), mean_block, rng)
        b = (1.0 - w_intl) * us[idx] + w_intl * intl[idx]
        out[k] = sharpe(b, rf[idx]) - sharpe(us[idx], rf[idx])
    return float(np.nanpercentile(out, 5)), float(np.nanpercentile(out, 95))


__all__ = [
    "ERAS",
    "basket",
    "blend",
    "country_returns",
    "era_interval",
    "era_table",
    "frame",
    "gdp_weights",
    "geometric",
    "rolling",
    "rolling_summary",
    "sharpe",
]

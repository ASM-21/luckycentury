"""Track 6: pay down the mortgage early, or invest the difference?

QUESTION: across historical rate environments, would extra principal payments
or investing the same money have left a household better off, and how much does
the answer depend on when it bought?

The two arms are not comparable on expected value alone
-------------------------------------------------------
Every extra dollar of principal earns the mortgage rate, for certain, for as
long as the loan would otherwise have been outstanding. Every dollar invested
in a 60/40 portfolio earns whatever markets deliver. A comparison of averages
treats a guaranteed return and a risky one as interchangeable, and they are
not. This track therefore reports, beside the win rate and the average gap, the
two things the average hides: how badly the investing arm lost when it lost,
and what a RISKLESS alternative to paydown would have earned. The second is
the risk-adjusted answer. A household that wants the guaranteed return can only
get it elsewhere by buying Treasuries, and the 10-year Treasury yield sat below
the mortgage rate in every month of the sample.

Cash flows are matched, every month, to the end of a common horizon
-------------------------------------------------------------------
Both households spend the same amount each month: the scheduled payment plus
an extra amount. The investing household pays the schedule and invests the
extra. The paydown household sends all of it to the loan; once the loan is
gone, it invests the whole freed payment until the horizon. Leaving that freed
payment uninvested is the error that makes this comparison favour investing,
so the paydown arm here is never left holding idle cash. At the horizon each
household's net worth is its portfolio minus whatever it still owes. The house
is the same in both arms and drops out.

Conventions
-----------
* Loan: 30-year fixed, priced at the average Freddie Mac rate of the month it
  starts, no points, no refinancing. Loan balance normalised to 1.
* Extra payment: a fixed nominal amount, a stated share of the scheduled
  payment (20% in the headline).
* Investments: Shiller US equities and 10-year bonds, NOMINAL total returns,
  rebalanced monthly (60/40 in the headline). The mortgage is a nominal
  contract, so the comparison is made in nominal dollars and converted to real
  only for reporting. The sign of every gap is the same either way.
* Timing: payments and contributions at the end of each month, so a
  contribution earns nothing in the month it is made.
* Taxes: none in the base case. The decided sensitivity deducts mortgage
  interest at 24% (the refund invested, in both arms) and charges 15% long-term
  capital gains on each portfolio's gains at the horizon. Interest and
  dividends are not taxed along the way, which flatters the investing arm.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ...panel import independent_window_count, overlap_ratio, series
from ...schema import Frequency
from ...sources import pmms

MONTHS_PER_YEAR = 12
TERM_MONTHS = 360
HEADLINE_EXTRA = 0.20
DEFAULT_EXTRAS = (0.10, 0.20, 0.50)
HEADLINE_HORIZON_YEARS = 30
DEFAULT_HORIZONS_YEARS = (10, 20, 30)
HEADLINE_WEIGHT = 0.60
INTEREST_DEDUCTION_RATE = 0.24
CAPITAL_GAINS_RATE = 0.15


def scheduled_payment(annual_rate, term_months: int = TERM_MONTHS):
    """Level monthly payment that retires a loan of 1 over ``term_months``."""
    i = np.asarray(annual_rate, dtype=float) / MONTHS_PER_YEAR
    with np.errstate(divide="ignore", invalid="ignore"):
        pay = np.where(i > 0, i / (1.0 - (1.0 + i) ** -term_months), 1.0 / term_months)
    return pay


def simulate(
    annual_rate,
    portfolio_returns: np.ndarray,
    *,
    extra_share: float = HEADLINE_EXTRA,
    term_months: int = TERM_MONTHS,
    interest_deduction: float = 0.0,
    capital_gains: float = 0.0,
) -> dict[str, np.ndarray]:
    """Both households for every start month at once.

    ``annual_rate`` has one entry per start; ``portfolio_returns`` is
    ``(n_starts, horizon)`` nominal monthly returns. Returns terminal net worth
    for each arm and the bookkeeping the tests check.
    """
    rate = np.atleast_1d(np.asarray(annual_rate, dtype=float))
    r = np.atleast_2d(np.asarray(portfolio_returns, dtype=float))
    n, horizon = r.shape
    if rate.shape != (n,):
        raise ValueError("one rate per start month")
    if horizon > term_months:
        raise ValueError("horizon cannot exceed the loan term")
    if extra_share < 0:
        raise ValueError("extra_share must be non-negative")
    i = rate / MONTHS_PER_YEAR
    pay = scheduled_payment(rate, term_months)
    extra = extra_share * pay
    budget = pay + extra

    owe_inv, owe_pay = np.ones(n), np.ones(n)
    v_inv, v_pay = np.zeros(n), np.zeros(n)
    basis_inv, basis_pay = np.zeros(n), np.zeros(n)
    payoff_month = np.full(n, -1)
    for t in range(horizon):
        int_inv = owe_inv * i
        int_pay = owe_pay * i
        owe_inv = owe_inv + int_inv - pay
        to_loan = np.minimum(budget, owe_pay + int_pay)
        owe_pay = owe_pay + int_pay - to_loan
        just_paid = (owe_pay <= 1e-12) & (payoff_month < 0)
        payoff_month[just_paid] = t
        owe_pay = np.where(owe_pay <= 1e-12, 0.0, owe_pay)
        add_inv = extra + interest_deduction * int_inv
        add_pay = (budget - to_loan) + interest_deduction * int_pay
        v_inv = v_inv * (1.0 + r[:, t]) + add_inv
        v_pay = v_pay * (1.0 + r[:, t]) + add_pay
        basis_inv += add_inv
        basis_pay += add_pay
    owe_inv = np.where(np.abs(owe_inv) < 1e-9, 0.0, owe_inv)
    tax_inv = capital_gains * np.maximum(v_inv - basis_inv, 0.0)
    tax_pay = capital_gains * np.maximum(v_pay - basis_pay, 0.0)
    nw_inv = v_inv - tax_inv - owe_inv
    nw_pay = v_pay - tax_pay - owe_pay
    return {
        "net_worth_invest": nw_inv,
        "net_worth_paydown": nw_pay,
        "gap": nw_inv - nw_pay,
        "extra_paid": extra * horizon,
        "payment": pay,
        "payoff_month": payoff_month,
        "owed_invest": owe_inv,
        "owed_paydown": owe_pay,
    }


def simulate_scalar(rate: float, returns, *, extra_share: float = HEADLINE_EXTRA,
                    term_months: int = TERM_MONTHS) -> tuple[float, float]:
    """One start month, written out plainly, for the tests."""
    i = rate / MONTHS_PER_YEAR
    pay = float(scheduled_payment(rate, term_months))
    extra = extra_share * pay
    a_owe, a_v, b_owe, b_v = 1.0, 0.0, 1.0, 0.0
    for ret in returns:
        a_owe = a_owe * (1 + i) - pay
        a_v = a_v * (1 + ret) + extra
        due = b_owe * (1 + i)
        sent = min(pay + extra, due)
        b_owe = due - sent
        b_v = b_v * (1 + ret) + (pay + extra - sent)
    return a_v - a_owe, b_v - max(b_owe, 0.0)


# -------------------------------------------------------------------- data


def aligned(panel: pd.DataFrame, *, cache_dir=None, rates: pd.Series | None = None) -> pd.DataFrame:
    """Monthly nominal returns, inflation and the mortgage rate, on common dates."""
    rates = pmms.monthly(cache_dir=cache_dir) if rates is None else rates
    eq = series(panel, "USA", "equity", Frequency.MONTHLY, real=False)
    bd = series(panel, "USA", "long_bond", Frequency.MONTHLY, real=False)
    bills = series(panel, "USA", "bills", Frequency.MONTHLY, real=False)
    sub = panel[(panel["country"] == "USA") & (panel["asset_class"] == "equity")
                & (panel["frequency"] == Frequency.MONTHLY.value)]
    infl = sub.set_index("date")["inflation"].sort_index()
    frame = pd.concat(
        [eq.rename("equity"), bd.rename("bond"), bills.rename("bills"),
         infl.rename("inflation"), rates.rename("mortgage")], axis=1
    ).dropna()
    return frame


def _gs10(cache_dir=None) -> pd.Series:
    from ...sources import shiller

    raw = shiller.load_raw(cache_dir=cache_dir)
    return raw.set_index(raw["date"].dt.to_period("M").dt.to_timestamp())["gs10"] / 100.0


def portfolio(frame: pd.DataFrame, weight: float | str) -> np.ndarray:
    if weight == "bills":
        return frame["bills"].to_numpy()
    w = float(weight)
    return (w * frame["equity"] + (1.0 - w) * frame["bond"]).to_numpy()


def run(
    frame: pd.DataFrame,
    *,
    horizon_years: int = HEADLINE_HORIZON_YEARS,
    extra_share: float = HEADLINE_EXTRA,
    weight: float | str = HEADLINE_WEIGHT,
    taxed: bool = False,
) -> pd.DataFrame:
    """One row per start month with a full horizon of data."""
    h = horizon_years * MONTHS_PER_YEAR
    r = portfolio(frame, weight)
    n = len(r) - h + 1
    if n <= 0:
        raise ValueError(f"no start month has {horizon_years} years of data")
    idx = np.arange(n)[:, None] + np.arange(h)[None, :]
    out = simulate(
        frame["mortgage"].to_numpy()[:n], r[idx], extra_share=extra_share,
        interest_deduction=INTEREST_DEDUCTION_RATE if taxed else 0.0,
        capital_gains=CAPITAL_GAINS_RATE if taxed else 0.0,
    )
    infl = frame["inflation"].to_numpy()
    price = np.concatenate([[1.0], np.cumprod(1.0 + infl)])
    deflator = price[np.arange(n) + h] / price[np.arange(n)]
    port_growth = np.prod(1.0 + r[idx], axis=1) ** (MONTHS_PER_YEAR / h) - 1.0
    return pd.DataFrame(
        {
            "start": frame.index[:n],
            "rate": frame["mortgage"].to_numpy()[:n],
            "gap_per_extra": out["gap"] / out["extra_paid"],
            "gap_real": out["gap"] / deflator,
            "invest_wins": out["gap"] > 0,
            "payoff_years": np.where(out["payoff_month"] >= 0,
                                     (out["payoff_month"] + 1) / MONTHS_PER_YEAR, np.nan),
            "portfolio_return": port_growth,
            "return_minus_rate": port_growth - frame["mortgage"].to_numpy()[:n],
        }
    )


def summarise(rows: pd.DataFrame, horizon_years: int) -> dict:
    n = len(rows)
    lost = rows.loc[~rows["invest_wins"], "gap_per_extra"]
    return {
        "n_starts": n,
        "n_independent": independent_window_count(n + horizon_years * 12 - 1, horizon_years * 12),
        "overlap_ratio": overlap_ratio(n + horizon_years * 12 - 1, horizon_years * 12),
        "invest_win_rate": float(rows["invest_wins"].mean()),
        "median_gap": float(rows["gap_per_extra"].median()),
        "mean_gap": float(rows["gap_per_extra"].mean()),
        "worst_gap": float(rows["gap_per_extra"].min()),
        "worst_start": rows.loc[rows["gap_per_extra"].idxmin(), "start"],
        "best_gap": float(rows["gap_per_extra"].max()),
        "mean_loss_when_loses": float(lost.mean()) if len(lost) else 0.0,
        "first_start": rows["start"].iloc[0],
        "last_start": rows["start"].iloc[-1],
    }


def by_decade(rows: pd.DataFrame) -> pd.DataFrame:
    d = rows.assign(decade=(rows["start"].dt.year // 10) * 10)
    g = d.groupby("decade")
    return pd.DataFrame(
        {
            "starts": g.size(),
            "mean rate, %": g["rate"].mean() * 100,
            "investing ahead, %": (g["invest_wins"].mean() * 100).round(0),
            "median gap per extra $": g["gap_per_extra"].median(),
            "60/40 minus mortgage rate, pp/yr": g["return_minus_rate"].median() * 100,
        }
    ).reset_index()


def treasury_spread(frame: pd.DataFrame, *, cache_dir=None, gs10: pd.Series | None = None) -> pd.Series:
    """Mortgage rate minus the 10-year Treasury yield, by month."""
    gs10 = _gs10(cache_dir) if gs10 is None else gs10
    # sort=True keeps the date order the spread statistics rely on; pandas 4
    # stops sorting a concat of DatetimeIndexes by default.
    j = pd.concat([frame["mortgage"], gs10.rename("gs10")], axis=1, sort=True).dropna()
    return (j["mortgage"] - j["gs10"]).rename("spread")


__all__ = [
    "aligned",
    "by_decade",
    "run",
    "scheduled_payment",
    "simulate",
    "simulate_scalar",
    "summarise",
    "treasury_spread",
]

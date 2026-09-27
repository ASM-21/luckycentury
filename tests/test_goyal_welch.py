"""Tests for the Goyal-Welch layer added in the second build pass.

The point of this source is that it closes three specific gaps the roadmap
listed as open. Each of those closures gets a test here.
"""

import numpy as np
import pandas as pd
import pytest

from luckycentury.panel import series
from luckycentury.returns import cagr
from luckycentury.schema import Frequency
from luckycentury.sources import goyal_welch as gw


@pytest.fixture(scope="module")
def raw(goyal_welch_xlsx):
    return gw.load_raw(goyal_welch_xlsx)


@pytest.fixture(scope="module")
def reference(cache_dir):
    return gw.reference_frame(cache_dir=cache_dir)


@pytest.fixture(scope="module")
def smoothing(cache_dir):
    return gw.smoothing_comparison(cache_dir=cache_dir)


# ------------------------------------------------------------- gap 1: cash

def test_monthly_bills_are_now_in_the_panel(panel):
    """The roadmap's first open data item: tracks 3 and 7 no longer have to
    de-annualize an annual bill rate."""
    bills = series(panel, "USA", "bills", "monthly")
    assert len(bills) > 1800
    assert bills.index.min() == pd.Timestamp("1871-02-01")


def test_bills_align_exactly_with_equity_and_bonds(panel):
    eq = series(panel, "USA", "equity", "monthly")
    bd = series(panel, "USA", "long_bond", "monthly")
    bills = series(panel, "USA", "bills", "monthly")
    assert eq.index.equals(bills.index)
    assert bd.index.equals(bills.index)


def test_real_cash_return_is_small_and_positive(panel):
    bills = series(panel, "USA", "bills", "monthly")
    assert cagr(bills, 12) == pytest.approx(0.0141, abs=0.0015)


def test_risk_ladder_is_in_the_right_order(panel):
    eq = cagr(series(panel, "USA", "equity", "monthly"), 12)
    bd = cagr(series(panel, "USA", "long_bond", "monthly"), 12)
    bills = cagr(series(panel, "USA", "bills", "monthly"), 12)
    assert eq > bd > bills > 0


def test_cash_is_far_less_volatile_than_bonds(panel):
    from luckycentury.returns import annualized_volatility

    bills = annualized_volatility(series(panel, "USA", "bills", "monthly"), 12)
    bonds = annualized_volatility(series(panel, "USA", "long_bond", "monthly"), 12)
    assert bills < bonds


def test_nominal_cash_return_is_never_meaningfully_negative(panel):
    """A nominal risk-free return should be at or above zero, give or take the
    handful of basis points of negative bill yields in the historical record."""
    nominal = series(panel, "USA", "bills", "monthly", real=False)
    assert nominal.min() > -0.001


def test_real_cash_return_goes_deeply_negative_in_the_1940s(panel):
    """Cash is not safe in real terms, which is the fact tracks 3 and 7 need."""
    real = series(panel, "USA", "bills", "monthly", real=True)
    assert real.min() < -0.03
    worst_year = real.groupby(real.index.year).apply(lambda s: float(np.prod(1 + s) - 1)).idxmin()
    assert 1917 <= worst_year <= 1947


# ------------------------------- gap 2: a genuinely independent equity series

def test_inflation_agrees_with_shiller(reference):
    """Confirms the new source's monthly alignment before anything is built on it."""
    both = reference[["our_inflation", "gw_inflation"]].dropna()
    assert len(both) > 1300
    assert both["our_inflation"].corr(both["gw_inflation"]) > 0.999


def test_crsp_and_shiller_agree_on_the_long_run(smoothing):
    assert abs(smoothing["our_cagr"] - smoothing["crsp_cagr"]) < 0.005


def test_crsp_is_not_a_copy_of_shiller(smoothing):
    """Unlike RORE, which turned out byte-identical to JST.

    A genuinely independent construction should agree on the aggregate and
    differ in the details. If this correlation were 1.0 the source would be
    worthless as a check.
    """
    assert 0.5 < smoothing["monthly_correlation"] < 0.85


# ------------------------------------------ gap 3: the month-end price basis

def test_monthly_disagreement_is_much_larger_than_annual(smoothing):
    """Localizes the disagreement to within-year timing, which is precisely
    where a drawdown-triggered strategy study would live."""
    assert smoothing["annual_correlation"] > 0.97
    assert smoothing["annual_correlation"] - smoothing["monthly_correlation"] > 0.25


def test_the_worst_month_moves_between_the_two_bases(smoothing):
    """November 1929 on Shiller's averaged prices, September 1931 on month-end closes."""
    assert smoothing["our_worst_month_year"] == 1929
    assert smoothing["crsp_worst_month_year"] == 1931
    assert smoothing["crsp_worst_month_return"] < smoothing["our_worst_month_return"]


def test_averaging_suppresses_measured_volatility(smoothing):
    gap = smoothing["crsp_monthly_vol"] - smoothing["our_monthly_vol"]
    assert 0.02 < gap < 0.05


# ------------------------------------------------------- alternative panel

@pytest.fixture(scope="module")
def alternative(cache_dir):
    return gw.build_alternative_us(cache_dir=cache_dir)


def test_alternative_panel_has_all_three_asset_classes(alternative):
    assert set(alternative["asset_class"]) == {"equity", "long_bond", "bills"}
    assert set(alternative["country"]) == {"USA"}
    assert set(alternative["source"]) == {"goyal_welch"}


def test_alternative_panel_starts_in_1926(alternative):
    assert alternative["date"].min() == pd.Timestamp("1926-01-01")


def test_alternative_panel_series_are_all_the_same_length(alternative):
    counts = alternative.groupby("asset_class").size()
    assert counts.nunique() == 1


def test_alternative_panel_is_not_merged_into_the_main_one(panel):
    """It duplicates asset classes Shiller already supplies, so merging it would
    create a second equity series under the same key."""
    monthly = panel[panel["frequency"] == Frequency.MONTHLY.value]
    equity_sources = set(monthly.loc[monthly["asset_class"] == "equity", "source"])
    assert equity_sources == {"shiller"}


def test_alternative_panel_passes_the_shared_schema(alternative):
    from luckycentury.schema import validate_panel

    validate_panel(alternative)


# ---------------------------------------------------------------- parsing

def test_raw_covers_1871_to_2024(raw):
    assert raw["date"].min() == pd.Timestamp("1871-01-01")
    assert raw["date"].max() >= pd.Timestamp("2024-12-01")


def test_raw_series_start_where_expected(raw):
    """Each column has its own start date and pretending otherwise would
    silently shorten or fabricate a series."""
    starts = {c: raw.loc[raw[c].notna(), "date"].min().year for c in
              ("rf_return", "crsp_equity_return", "long_bond_return", "gw_inflation")}
    assert starts["rf_return"] == 1871
    assert starts["crsp_equity_return"] == 1926
    assert starts["long_bond_return"] == 1926
    assert starts["gw_inflation"] == 1913


def test_missing_columns_raise(tmp_path):
    path = tmp_path / "bad.xlsx"
    pd.DataFrame({"yyyymm": [187101], "Index": [4.44]}).to_excel(
        path, sheet_name="Monthly", index=False
    )
    with pytest.raises(ValueError, match="missing expected columns"):
        gw.load_raw(path)

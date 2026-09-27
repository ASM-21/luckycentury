import numpy as np
import pandas as pd
import pytest

from luckycentury.returns import (
    annualized_volatility,
    bill_returns_from_annual_rate,
    cagr,
    compound_to_annual,
    constant_maturity_bond_returns,
    growth,
    max_drawdown,
    par_bond_price,
    summary_stats,
    total_growth,
)


def test_par_bond_prices_at_par_when_yield_equals_coupon():
    for rate in (0.01, 0.0532, 0.15):
        assert par_bond_price(rate, rate, 10) == pytest.approx(1.0, abs=1e-12)


def test_par_bond_price_falls_when_yields_rise():
    assert par_bond_price(0.05, 0.06, 10) < 1.0
    assert par_bond_price(0.05, 0.04, 10) > 1.0


def test_par_bond_price_zero_yield_is_sum_of_cashflows():
    assert par_bond_price(0.03, 0.0, 10) == pytest.approx(1.0 + 0.03 * 10)


def test_longer_maturity_is_more_rate_sensitive():
    short = abs(par_bond_price(0.05, 0.06, 2) - 1.0)
    long = abs(par_bond_price(0.05, 0.06, 30) - 1.0)
    assert long > short


def test_par_bond_price_rejects_zero_maturity():
    with pytest.raises(ValueError):
        par_bond_price(0.05, 0.05, 0)


def test_bond_returns_first_element_is_nan():
    out = constant_maturity_bond_returns(np.array([0.05, 0.05, 0.05]))
    assert np.isnan(out[0])
    assert np.isfinite(out[1:]).all()


def test_flat_yields_give_coupon_only():
    y = np.full(13, 0.06)
    out = constant_maturity_bond_returns(y, periods_per_year=12)
    assert out[1:] == pytest.approx(np.full(12, 0.06 / 12))


def test_rising_yields_produce_capital_loss():
    out = constant_maturity_bond_returns(np.array([0.05, 0.08]), periods_per_year=12)
    assert out[1] < 0


def test_falling_yields_produce_capital_gain():
    out = constant_maturity_bond_returns(np.array([0.05, 0.02]), periods_per_year=12)
    assert out[1] > 0.05 / 12


def test_bond_returns_are_backward_dated():
    """Element t must reflect the move from t-1 to t, not t to t+1."""
    y = np.array([0.05, 0.05, 0.09])
    out = constant_maturity_bond_returns(y, periods_per_year=12)
    assert out[1] == pytest.approx(0.05 / 12)  # nothing happened yet
    assert out[2] < 0  # the shock lands here


def test_bond_returns_propagate_nan_without_crashing():
    y = np.array([0.05, np.nan, 0.05])
    out = constant_maturity_bond_returns(y)
    assert np.isnan(out[1]) and np.isnan(out[2])


def test_bill_returns_deannualize_geometrically():
    got = bill_returns_from_annual_rate(np.array([0.15]), 12)[0]
    assert got == pytest.approx(1.15 ** (1 / 12) - 1)
    # the naive rate/12 overstates the monthly return at high rates
    assert got < 0.15 / 12


def test_bill_returns_annual_frequency_is_identity():
    r = np.array([0.03, 0.15])
    assert bill_returns_from_annual_rate(r, 1) == pytest.approx(r)


def test_growth_and_total_growth_agree():
    r = np.array([0.1, -0.05, 0.2])
    assert growth(r)[-1] == pytest.approx(total_growth(r))


def test_cagr_recovers_a_constant_rate():
    r = np.full(120, 0.01)
    assert cagr(r, 12) == pytest.approx(1.01**12 - 1)


def test_cagr_is_below_arithmetic_mean_when_volatile():
    rng = np.random.default_rng(0)
    r = rng.normal(0.01, 0.05, 1200)
    stats = summary_stats(r, 12)
    assert stats["cagr"] < stats["arithmetic_mean_annualized"]


def test_cagr_ignores_nan():
    r = np.array([0.01, np.nan, 0.01])
    assert np.isfinite(cagr(r, 12))


def test_cagr_of_empty_is_nan():
    assert np.isnan(cagr(np.array([]), 12))


def test_annualized_volatility_scales_with_sqrt_periods():
    r = np.array([0.01, -0.01] * 60)
    monthly = annualized_volatility(r, 12)
    assert monthly == pytest.approx(np.std(r, ddof=1) * np.sqrt(12))


def test_max_drawdown_of_monotonic_growth_is_zero():
    assert max_drawdown(np.full(10, 0.01)) == pytest.approx(0.0)


def test_max_drawdown_matches_hand_calculation():
    r = np.array([0.5, -0.5, 0.0])
    # 1.0 -> 1.5 -> 0.75, worst drawdown is -50%
    assert max_drawdown(r) == pytest.approx(-0.5)


def test_compound_to_annual_drops_partial_years():
    dates = pd.date_range("1900-01-01", periods=18, freq="MS")
    df = pd.DataFrame({"date": dates, "nominal_return": np.full(18, 0.01)})
    out = compound_to_annual(df)
    assert list(out.index) == [1900]
    assert out.iloc[0] == pytest.approx(1.01**12 - 1)


def test_summary_stats_keys():
    stats = summary_stats(np.full(24, 0.01), 12)
    assert set(stats) == {
        "n_periods",
        "cagr",
        "arithmetic_mean_annualized",
        "annualized_volatility",
        "max_drawdown",
        "worst_period",
        "best_period",
    }
    assert stats["n_periods"] == 24

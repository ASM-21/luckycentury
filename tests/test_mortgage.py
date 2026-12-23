"""Track 6: prepay the mortgage or invest the difference."""

import numpy as np
import pandas as pd
import pytest

from luckycentury.sources import pmms
from luckycentury.tracks import mortgage as mg
from luckycentury.tracks.mortgage import report as mg_report


def test_scheduled_payment_retires_the_loan():
    for rate in (0.03, 0.07, 0.18):
        pay = float(mg.scheduled_payment(rate))
        owe = 1.0
        for _ in range(360):
            owe = owe * (1 + rate / 12) - pay
        assert abs(owe) < 1e-9


def test_vectorised_simulation_matches_the_plain_one():
    rng = np.random.default_rng(0)
    r = rng.normal(0.006, 0.03, (3, 360))
    rates = np.array([0.05, 0.09, 0.15])
    out = mg.simulate(rates, r)
    for k in range(3):
        a, b = mg.simulate_scalar(rates[k], r[k])
        assert out["net_worth_invest"][k] == pytest.approx(a, rel=1e-10)
        assert out["net_worth_paydown"][k] == pytest.approx(b, rel=1e-10)


def test_both_households_spend_the_same_every_month():
    """Matched cash flows: with a portfolio earning exactly the mortgage rate the
    two arms must end level, which only holds if the paydown arm invests its
    freed payment rather than leaving it idle."""
    rate = 0.06
    r = np.full((1, 360), rate / 12)
    out = mg.simulate([rate], r)
    assert out["payoff_month"][0] < 359
    assert out["gap"][0] == pytest.approx(0.0, abs=1e-9)


def test_portfolio_above_the_rate_favours_investing():
    rate = 0.06
    hi = mg.simulate([rate], np.full((1, 360), 0.08 / 12))
    lo = mg.simulate([rate], np.full((1, 360), 0.04 / 12))
    assert hi["gap"][0] > 0 > lo["gap"][0]


def test_interest_deduction_favours_keeping_the_loan():
    rate = 0.06
    r = np.full((1, 360), rate / 12)
    taxed = mg.simulate([rate], r, interest_deduction=0.24)
    assert taxed["gap"][0] > 0


def test_short_horizon_nets_off_what_is_still_owed():
    out = mg.simulate([0.07], np.zeros((1, 120)))
    assert out["owed_invest"][0] > out["owed_paydown"][0] > 0


def test_pmms_monthly_average(tmp_path):
    p = tmp_path / "m.csv"
    p.write_text("observation_date,MORTGAGE30US\n2020-01-02,3.72\n2020-01-09,3.64\n2020-02-06,3.45\n")
    m = pmms.monthly(p)
    assert m.loc["2020-01-01"] == pytest.approx(0.0368)
    assert m.loc["2020-02-01"] == pytest.approx(0.0345)


# ------------------------------------------------------------------ headline


@pytest.fixture(scope="module")
def results(panel, mortgage_csv, cache_dir):
    return mg_report.build_results(panel, cache_dir=cache_dir)


@pytest.fixture(scope="module")
def headline(results):
    return mg_report.headline(results)


def test_headline_ten_year(headline):
    assert headline["win_10y"] == pytest.approx(0.620, abs=0.002)
    assert headline["median_gap_10y"] == pytest.approx(0.138, abs=0.002)
    assert headline["worst_start_10y"] == pd.Timestamp("1981-10-01")
    assert headline["n_independent_10y"] == 5


def test_headline_full_term_and_taxes(headline):
    assert headline["win_30y"] == pytest.approx(0.384, abs=0.002)
    assert headline["win_30y_taxed"] == pytest.approx(0.552, abs=0.002)
    assert headline["n_independent_30y"] == 1
    assert headline["last_start_30y"] == pd.Timestamp("1993-07-01")


def test_headline_full_term_splits_at_1980(headline):
    assert headline["last_all_invest_year"] == 1978
    assert headline["first_all_prepay_year"] == 1980
    assert headline["prepay_years_contiguous"]


def test_contiguous_prepay_years_detects_a_gap():
    """A gap in the all-prepay years must read as not contiguous. Comparing the
    index with a range raised a broadcast ValueError instead whenever there was
    a gap, and pandas 4 will treat the range as a scalar."""
    years = pd.Index([2001, 2002, 2004])
    assert mg_report._contiguous_through(years, 2004) is False
    assert mg_report._contiguous_through(pd.Index([2002, 2001, 2003]), 2003) is True
    assert mg_report._contiguous_through(pd.Index([2001, 2002]), 2003) is False
    assert mg_report._contiguous_through(pd.Index([], dtype=int), 2003) is False


def test_treasury_spread_is_date_sorted_without_pandas4_warning():
    import warnings

    idx = pd.date_range("2000-01-01", periods=4, freq="MS")
    frame = pd.DataFrame({"mortgage": [8.0, 8.1, 8.2, 8.3]}, index=idx[::-1])
    gs10 = pd.Series([6.0, 6.1, 6.2, 6.3], index=idx)
    with warnings.catch_warnings():
        warnings.simplefilter("error", getattr(pd.errors, "Pandas4Warning", DeprecationWarning))
        spread = mg.treasury_spread(frame, gs10=gs10)
    assert spread.index.is_monotonic_increasing
    assert spread.loc[idx[0]] == pytest.approx(8.3 - 6.0)


def test_headline_riskless_alternative(headline):
    assert headline["min_spread"] > 0
    assert headline["last_bills_win_year"] == 1977


def test_committed_results_match(headline):
    from luckycentury import results as res

    r = res.load()
    assert r["track6.invest_win_rate_10y"].value == pytest.approx(headline["win_10y"], abs=1e-9)
    assert r["track6.invest_win_rate_30y"].value == pytest.approx(headline["win_30y"], abs=1e-9)

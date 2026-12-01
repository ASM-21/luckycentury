"""Track 8: international diversification."""

import numpy as np
import pandas as pd
import pytest

from luckycentury.tracks import international as intl
from luckycentury.tracks.international import report as intl_report


def test_basket_renormalises_over_available_countries():
    r = pd.DataFrame({"USA": [0.1, 0.1], "GBR": [0.2, 0.2], "FRA": [0.0, np.nan]}, index=[2000, 2001])
    w = pd.DataFrame({"USA": [1, 1], "GBR": [3, 3], "FRA": [1, 1]}, index=[2000, 2001])
    b = intl.basket(r, w)
    assert b.loc[2000] == pytest.approx(0.75 * 0.2)
    assert b.loc[2001] == pytest.approx(0.2)
    assert intl.basket(r, None).loc[2000] == pytest.approx(0.1)
    assert intl.basket(r, w, exclude=("GBR",)).loc[2000] == pytest.approx(0.0)


def test_dollar_conversion_uses_the_real_exchange_rate():
    years = [2000, 2001]
    macro = pd.DataFrame(
        {"year": years * 2, "country": ["USA", "USA", "GBR", "GBR"],
         "xrusd": [1.0, 1.0, 0.5, 0.55], "ppp_gdp": [1, 1, 1, 1],
         "inflation": [0.02, 0.02, 0.02, 0.02]}
    )
    rows = []
    for c in ("USA", "GBR"):
        for y in years:
            rows.append({"date": pd.Timestamp(f"{y}-01-01"), "country": c, "asset_class": "equity",
                         "frequency": "annual", "real_return": 0.1})
    panel = pd.DataFrame(rows)
    usd = intl.country_returns(panel, macro)
    # sterling fell 10% against the dollar with equal inflation
    assert usd.loc[2001, "GBR"] == pytest.approx(1.1 * 0.5 / 0.55 - 1)
    assert usd.loc[2001, "USA"] == pytest.approx(0.1)


def test_sharpe_and_geometric():
    assert intl.sharpe([0.1, 0.3], [0.0, 0.0]) == pytest.approx(0.2 / np.std([0.1, 0.3], ddof=1))
    assert intl.geometric([0.1, -0.1]) == pytest.approx(np.sqrt(1.1 * 0.9) - 1)


# ------------------------------------------------------------------ headline


@pytest.fixture(scope="module")
def results(panel, cache_dir):
    return intl_report.build_results(panel, cache_dir=cache_dir, replicates=200)


@pytest.fixture(scope="module")
def headline(results):
    return intl_report.headline(results)


def test_headline_rolling_windows(headline):
    assert headline["better_20"] == pytest.approx(0.824, abs=0.005)
    assert headline["better_30"] == pytest.approx(0.930, abs=0.01)
    assert headline["median_delta_20"] == pytest.approx(0.053, abs=0.002)
    assert headline["n_independent_20"] == 7
    assert headline["n_independent_30"] == 4


def test_headline_rests_on_germany_and_japan(headline):
    assert headline["better_20_ex"] == pytest.approx(0.60, abs=0.01)
    assert headline["median_delta_20_ex"] < headline["median_delta_20"]
    assert headline["home_won_20_ex"] > headline["home_won_20"]
    assert headline["bw_intl_geo"] > headline["bw_us_geo"] > headline["bw_intl_geo_ex"]


def test_headline_since_2000(headline):
    assert headline["corr_last"] == pytest.approx(0.86, abs=0.01)
    assert headline["n_positive"] == 5


def test_committed_results_match(headline):
    from luckycentury import results as res

    r = res.load()
    assert r["track8.blend_better_20y"].value == pytest.approx(headline["better_20"], abs=1e-9)
    assert r["track8.blend_better_20y_ex_deu_jpn"].value == pytest.approx(headline["better_20_ex"], abs=1e-9)

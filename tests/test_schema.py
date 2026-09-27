import numpy as np
import pandas as pd
import pytest

from luckycentury.schema import (
    AssetClass,
    Frequency,
    SchemaError,
    coverage_frame,
    empty_panel,
    make_panel,
    real_from_nominal,
    validate_panel,
)


def _panel(n=6, nominal=0.01, inflation=0.002, freq=Frequency.MONTHLY, country="USA"):
    dates = pd.date_range("1900-01-01", periods=n, freq="MS")
    return make_panel(
        dates,
        country,
        AssetClass.EQUITY,
        freq,
        np.full(n, nominal),
        np.full(n, inflation),
        "test",
    )


def test_make_panel_has_exact_columns_and_order():
    p = _panel()
    assert list(p.columns) == [
        "date",
        "country",
        "asset_class",
        "frequency",
        "nominal_return",
        "inflation",
        "real_return",
        "source",
        "provenance",
    ]


def test_real_return_is_fisher_exact_not_subtraction():
    p = _panel(nominal=0.10, inflation=0.08)
    expected = 1.10 / 1.08 - 1
    assert p["real_return"].iloc[0] == pytest.approx(expected, abs=1e-12)
    # the naive approximation would give 0.02, which is 15 bps off
    assert abs(p["real_return"].iloc[0] - 0.02) > 1e-3


def test_real_from_nominal_vectorized_matches_scalar():
    nom = np.array([0.05, -0.10, 0.0])
    inf = np.array([0.02, 0.03, 0.00])
    got = real_from_nominal(nom, inf)
    for i in range(3):
        assert got[i] == pytest.approx((1 + nom[i]) / (1 + inf[i]) - 1)


def test_empty_panel_validates():
    assert validate_panel(empty_panel()).empty


def test_duplicate_keys_rejected():
    p = pd.concat([_panel(2), _panel(2)], ignore_index=True)
    with pytest.raises(SchemaError, match="duplicate keys"):
        validate_panel(p)


def test_unknown_asset_class_rejected():
    p = _panel(2)
    p.loc[0, "asset_class"] = "crypto"
    with pytest.raises(SchemaError, match="unknown asset_class"):
        validate_panel(p)


def test_nan_returns_rejected():
    p = _panel(3)
    p.loc[1, "nominal_return"] = np.nan
    with pytest.raises(SchemaError, match="NaN"):
        validate_panel(p)


def test_non_iso3_country_rejected():
    with pytest.raises(SchemaError, match="3-letter ISO"):
        _panel(country="United States")


def test_percent_left_undivided_is_caught():
    """A yield of 5.32 left as a percent is the classic units error."""
    with pytest.raises(SchemaError, match="not divided by 100"):
        _panel(nominal=5.32, inflation=0.02)


def test_return_below_minus_one_rejected():
    with pytest.raises(SchemaError, match="below -100"):
        _panel(nominal=-1.5, inflation=0.0)


def test_total_wipeout_is_allowed():
    """German bondholders lost exactly 100% in 1923. That row must survive."""
    p = _panel(n=1, nominal=-1.0, inflation=0.5, freq=Frequency.ANNUAL)
    assert p["real_return"].iloc[0] == pytest.approx(-1.0)


def test_hyperinflation_nominal_return_allowed_when_inflation_is_extreme():
    dates = pd.to_datetime(["1923-01-01"])
    p = make_panel(dates, "DEU", AssetClass.EQUITY, Frequency.ANNUAL, [2.6e9], [3.0e9], "test")
    assert p["nominal_return"].iloc[0] > 1e9
    assert p["real_return"].iloc[0] < 1.0


def test_huge_nominal_without_inflation_is_rejected():
    """A billion-percent nominal return with 1% inflation is a units error."""
    dates = pd.to_datetime(["1923-01-01"])
    with pytest.raises(SchemaError, match="plausibility cap"):
        make_panel(dates, "DEU", AssetClass.EQUITY, Frequency.ANNUAL, [2.6e9], [0.01], "test")


def test_large_nominal_with_mild_inflation_hits_the_units_error_branch():
    """Real return stays inside the cap, so only the hyperinflation guard catches it."""
    dates = pd.to_datetime(["1923-01-01"])
    with pytest.raises(SchemaError, match="units error"):
        make_panel(dates, "DEU", AssetClass.EQUITY, Frequency.ANNUAL, [8.0], [0.9], "test")


def test_inconsistent_real_return_rejected():
    p = _panel(3)
    p.loc[0, "real_return"] = 0.5
    with pytest.raises(SchemaError, match="not consistent"):
        validate_panel(p)


def test_extra_columns_rejected():
    p = _panel(2)
    p["note"] = "hello"
    with pytest.raises(SchemaError, match="unexpected columns"):
        validate_panel(p)


def test_length_mismatch_rejected():
    dates = pd.date_range("1900-01-01", periods=3, freq="MS")
    with pytest.raises(SchemaError, match="lengths differ"):
        make_panel(dates, "USA", AssetClass.EQUITY, Frequency.MONTHLY, [0.1, 0.1, 0.1], [0.1], "t")


def test_frequency_periods_per_year():
    assert Frequency.MONTHLY.periods_per_year == 12
    assert Frequency.ANNUAL.periods_per_year == 1


def test_coverage_frame_shape():
    p = pd.concat([_panel(5), _panel(4, country="GBR")], ignore_index=True)
    cov = coverage_frame(validate_panel(p))
    assert len(cov) == 2
    assert set(cov["country"]) == {"USA", "GBR"}
    assert cov.loc[cov["country"] == "USA", "n_periods"].iloc[0] == 5


def test_validate_panel_sorts_output():
    p = _panel(4).sample(frac=1.0, random_state=0)
    out = validate_panel(p)
    assert out["date"].is_monotonic_increasing


def test_synthetic_provenance_is_refused_by_the_panel():
    """Generated data must never reach a track through the shared layer."""
    dates = pd.date_range("1900-01-01", periods=3, freq="MS")
    for bad in ("synthetic", "resampled", "modeled"):
        with pytest.raises(SchemaError, match="not allowed in the shared panel"):
            make_panel(
                dates, "USA", AssetClass.EQUITY, Frequency.MONTHLY,
                [0.01] * 3, [0.0] * 3, "test", provenance=bad,
            )


def test_constructed_provenance_is_allowed():
    dates = pd.date_range("1900-01-01", periods=3, freq="MS")
    p = make_panel(
        dates, "USA", AssetClass.LONG_BOND, Frequency.MONTHLY,
        [0.01] * 3, [0.0] * 3, "test", provenance="constructed",
    )
    assert set(p["provenance"]) == {"constructed"}

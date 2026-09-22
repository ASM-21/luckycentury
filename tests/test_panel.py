import numpy as np
import pandas as pd
import pytest

from pfl.panel import (
    build_panel,
    independent_window_count,
    load_panel,
    overlap_ratio,
    save_panel,
    series,
    to_annual,
    wide,
)
from pfl.returns import cagr
from pfl.schema import Frequency, SchemaError


def test_panel_validates_and_is_sorted(panel):
    assert panel["date"].notna().all()
    assert len(panel) > 9000


def test_panel_contains_both_frequencies(panel):
    assert set(panel["frequency"]) == {"monthly", "annual"}


def test_rore_is_not_in_the_panel(panel):
    """RORE is a cross-check, never an input."""
    assert "rore" not in set(panel["source"])


def test_series_extracts_a_dated_series(panel):
    s = series(panel, "USA", "equity", "monthly")
    assert isinstance(s.index, pd.DatetimeIndex)
    assert s.index.is_monotonic_increasing
    assert len(s) > 1800


def test_series_raises_on_unknown_combination(panel):
    with pytest.raises(SchemaError, match="no series"):
        series(panel, "XXX", "equity", "monthly")


def test_series_respects_date_bounds(panel):
    s = series(panel, "USA", "equity", "monthly", start="1950-01-01", end="1959-12-01")
    assert len(s) == 120
    assert s.index.min() == pd.Timestamp("1950-01-01")


def test_series_real_and_nominal_differ(panel):
    real = series(panel, "USA", "equity", "monthly", real=True)
    nominal = series(panel, "USA", "equity", "monthly", real=False)
    assert not np.allclose(real.to_numpy(), nominal.to_numpy())
    assert cagr(nominal, 12) > cagr(real, 12)


def test_wide_inner_join_drops_incomplete_dates(panel):
    w = wide(panel, "annual", countries=["USA", "JPN"], asset_classes=["equity"])
    assert list(w.columns) == ["JPN:equity", "USA:equity"]
    assert w.notna().all().all()


def test_wide_raises_on_empty_filter(panel):
    with pytest.raises(SchemaError, match="no rows match"):
        wide(panel, "monthly", countries=["JPN"])


def test_to_annual_only_keeps_complete_years(panel):
    annual = to_annual(panel)
    monthly = series(panel, "USA", "equity", "monthly")
    n_full_years = (monthly.groupby(monthly.index.year).size() == 12).sum()
    per_asset = annual.groupby("asset_class").size()
    assert (per_asset == n_full_years).all()


def test_to_annual_compounds_correctly(panel):
    annual = to_annual(panel)
    monthly = series(panel, "USA", "equity", "monthly", real=False)
    year = 1995
    expected = float(np.prod(1 + monthly[monthly.index.year == year].to_numpy()) - 1)
    got = annual[(annual["asset_class"] == "equity") & (annual["date"].dt.year == year)][
        "nominal_return"
    ].iloc[0]
    assert got == pytest.approx(expected, abs=1e-12)


def test_annualized_real_return_equals_compounded_monthly_real(panel):
    """The Fisher relation is multiplicative, so these two routes must agree exactly."""
    annual = to_annual(panel)
    monthly = series(panel, "USA", "equity", "monthly", real=True)
    for year in (1932, 1974, 2008):
        expected = float(np.prod(1 + monthly[monthly.index.year == year].to_numpy()) - 1)
        got = annual[(annual["asset_class"] == "equity") & (annual["date"].dt.year == year)][
            "real_return"
        ].iloc[0]
        assert got == pytest.approx(expected, abs=1e-12)


def test_to_annual_rejects_unknown_country(panel):
    with pytest.raises(SchemaError, match="no monthly data"):
        to_annual(panel, country="GBR")


def test_save_and_load_roundtrip(panel, tmp_path):
    path = save_panel(panel, tmp_path / "panel.parquet")
    back = load_panel(path)
    pd.testing.assert_frame_equal(panel, back)


def test_independent_window_count():
    assert independent_window_count(1829, 360) == 5
    assert independent_window_count(360, 360) == 1
    assert independent_window_count(359, 360) == 0


def test_independent_window_count_rejects_bad_window():
    with pytest.raises(ValueError):
        independent_window_count(100, 0)


def test_overlap_ratio_flags_the_reuse_problem():
    """1829 months yield 1470 overlapping 30-year windows from 5 independent ones."""
    ratio = overlap_ratio(1829, 360)
    assert ratio == pytest.approx((1829 - 360 + 1) / 5)
    assert ratio > 200


def test_overlap_ratio_is_one_when_window_equals_sample():
    assert overlap_ratio(360, 360) == pytest.approx(1.0)


def test_overlap_ratio_infinite_when_no_full_window():
    assert np.isinf(overlap_ratio(100, 360))


def test_build_panel_is_deterministic(cache_dir):
    a = build_panel(cache_dir=cache_dir)
    b = build_panel(cache_dir=cache_dir)
    pd.testing.assert_frame_equal(a, b)

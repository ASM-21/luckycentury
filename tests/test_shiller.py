import numpy as np
import pandas as pd
import pytest

from luckycentury.returns import cagr
from luckycentury.schema import Frequency
from luckycentury.sources import shiller


def test_raw_truncates_at_last_fully_populated_month(shiller_csv):
    raw = shiller.load_raw(shiller_csv)
    assert (raw["cpi"] > 0).all()
    assert (raw["dividend"] > 0).all()
    assert (raw["gs10"] > 0).all()
    # the upstream file extends price past this point with zero-filled CPI
    full = pd.read_csv(shiller_csv)
    assert len(raw) < len(full)


def test_raw_starts_in_1871(shiller_csv):
    raw = shiller.load_raw(shiller_csv)
    assert raw["date"].min() == pd.Timestamp("1871-01-01")


def test_raw_is_contiguous_monthly(shiller_csv):
    raw = shiller.load_raw(shiller_csv)
    gaps = raw["date"].diff().dt.days.dropna()
    assert gaps.max() <= 31
    assert gaps.min() >= 28


def test_build_produces_two_us_monthly_series(shiller_csv, cache_dir):
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    assert set(p["asset_class"]) == {"equity", "long_bond"}
    assert set(p["country"]) == {"USA"}
    assert set(p["frequency"]) == {Frequency.MONTHLY.value}


def test_build_drops_the_unusable_first_month(shiller_csv, cache_dir):
    raw = shiller.load_raw(shiller_csv)
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    per_series = len(p) // 2
    assert per_series == len(raw) - 1
    assert p["date"].min() > raw["date"].min()


def test_equity_return_uses_lagged_dividend(shiller_csv, cache_dir):
    """Using this month's trailing dividend would leak look-ahead information."""
    raw = shiller.load_raw(shiller_csv)
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    eq = p[p["asset_class"] == "equity"].sort_values("date").reset_index(drop=True)
    price = raw["price"].to_numpy()
    div = raw["dividend"].to_numpy()
    # pick an index where the trailing dividend actually moves, otherwise the
    # lagged and unlagged constructions coincide and the test proves nothing
    i = next(k for k in range(1, 60) if abs(div[k] - div[k - 1]) > 1e-6)
    expected = (price[i] + div[i - 1] / 12.0) / price[i - 1] - 1.0
    wrong = (price[i] + div[i] / 12.0) / price[i - 1] - 1.0
    assert abs(expected - wrong) > 1e-9
    got = eq["nominal_return"].iloc[i - 1]
    assert got == pytest.approx(expected, abs=1e-12)
    assert got != pytest.approx(wrong, abs=1e-12)


def test_inflation_matches_cpi_change(shiller_csv, cache_dir):
    raw = shiller.load_raw(shiller_csv)
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    eq = p[p["asset_class"] == "equity"].sort_values("date").reset_index(drop=True)
    cpi = raw["cpi"].to_numpy()
    assert eq["inflation"].iloc[0] == pytest.approx(cpi[1] / cpi[0] - 1.0, abs=1e-12)


def test_headline_us_real_equity_cagr_is_stable(shiller_csv, cache_dir):
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    eq = p[p["asset_class"] == "equity"].set_index("date")["real_return"]
    assert cagr(eq, 12) == pytest.approx(0.0690, abs=0.0015)


def test_headline_us_real_bond_cagr_is_stable(shiller_csv, cache_dir):
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    bond = p[p["asset_class"] == "long_bond"].set_index("date")["real_return"]
    assert cagr(bond, 12) == pytest.approx(0.0246, abs=0.0015)


def test_equity_and_bond_share_the_same_inflation_series(shiller_csv, cache_dir):
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    eq = p[p["asset_class"] == "equity"].set_index("date")["inflation"]
    bd = p[p["asset_class"] == "long_bond"].set_index("date")["inflation"]
    assert (eq - bd).abs().max() == pytest.approx(0.0, abs=1e-15)


def test_worst_month_is_november_1929(shiller_csv, cache_dir):
    """Pins the worst month in the US record. A parsing shift would move it.

    Note this is NOT September 1931, which is the worst month on a month-end
    close basis. Shiller's price series is the monthly average of daily closes,
    which smears sharp crashes across neighbouring months. Any track keyed on
    drawdown timing (track 7 especially) has to account for that; see NOTICE.
    """
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    eq = p[p["asset_class"] == "equity"].sort_values("real_return")
    worst = eq.iloc[0]
    assert (worst["date"].year, worst["date"].month) == (1929, 11)
    assert worst["real_return"] < -0.25


def test_monthly_averaging_smears_the_1931_crash(shiller_csv, cache_dir):
    """Documented artifact: Sept 1931 lost about 30% on a close-to-close basis
    but shows up far milder here, with the decline spread into adjacent months.
    """
    p = shiller.build(shiller_csv, cache_dir=cache_dir)
    eq = p[p["asset_class"] == "equity"].set_index("date")["real_return"]
    sept_1931 = eq[pd.Timestamp("1931-09-01")]
    assert -0.20 < sept_1931 < -0.05
    quarter = eq["1931-09-01":"1931-12-01"]
    assert float((1 + quarter).prod() - 1) < -0.30


def test_reference_xls_dates_parse(shiller_xls, cache_dir):
    ref = shiller.load_reference_xls(shiller_xls, cache_dir=cache_dir)
    assert ref["date"].min() == pd.Timestamp("1871-01-01")
    assert ref["date"].is_monotonic_increasing
    assert ref["date"].dt.month.between(1, 12).all()


def test_reference_xls_has_bond_returns(shiller_xls, cache_dir):
    ref = shiller.load_reference_xls(shiller_xls, cache_dir=cache_dir)
    assert ref["shiller_bond_return"].notna().sum() > 1500
    assert ref["shiller_bond_return"].abs().max() < 0.5


def test_missing_columns_raise(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("Date,SP500\n1871-01-01,4.44\n")
    with pytest.raises(ValueError, match="missing expected columns"):
        shiller.load_raw(bad)


def test_gap_in_monthly_series_raises(tmp_path, shiller_csv):
    raw = pd.read_csv(shiller_csv)
    dropped = pd.concat([raw.iloc[:10], raw.iloc[15:60]])
    path = tmp_path / "gappy.csv"
    dropped.to_csv(path, index=False)
    with pytest.raises(ValueError, match="gap in monthly"):
        shiller.load_raw(path)

import numpy as np
import pandas as pd
import pytest

from luckycentury.returns import cagr
from luckycentury.schema import Frequency
from luckycentury.sources import jst


def test_build_covers_the_expected_countries(panel):
    annual = panel[panel["frequency"] == Frequency.ANNUAL.value]
    countries = set(annual["country"])
    for expected in ("USA", "GBR", "JPN", "DEU", "FRA", "SWE", "AUS"):
        assert expected in countries
    assert len(countries) >= 15


def test_canada_is_absent_and_reported(panel):
    """JST release 4 carries no return series for Canada. Fail loudly, not quietly."""
    assert (panel["country"] == "CAN").sum() == 0
    missing = jst.missing_series(panel)
    assert set(missing["country"]) == {"CAN"}
    assert len(missing) == 3


def test_all_three_asset_classes_present(panel):
    annual = panel[panel["frequency"] == Frequency.ANNUAL.value]
    assert set(annual["asset_class"]) == {"equity", "long_bond", "bills"}


def test_annual_dates_are_january_first(panel):
    annual = panel[panel["frequency"] == Frequency.ANNUAL.value]
    assert (annual["date"].dt.month == 1).all()
    assert (annual["date"].dt.day == 1).all()


def test_us_annual_real_equity_cagr_is_stable(panel):
    s = panel[
        (panel["country"] == "USA")
        & (panel["asset_class"] == "equity")
        & (panel["frequency"] == Frequency.ANNUAL.value)
    ]["real_return"]
    assert cagr(s, 1) == pytest.approx(0.0671, abs=0.002)


def test_german_bondholders_lose_everything_in_1923(panel):
    """The single most important tail observation in the international layer."""
    row = panel[
        (panel["country"] == "DEU")
        & (panel["asset_class"] == "long_bond")
        & (panel["date"].dt.year == 1923)
    ]
    assert len(row) == 1
    assert row["real_return"].iloc[0] == pytest.approx(-1.0, abs=1e-6)


def test_worst_years_are_wars_and_hyperinflations(panel):
    worst = jst.worst_years(panel, n=10)
    assert (worst["real_return"] < -0.85).all()
    assert {"DEU", "JPN"} & set(worst["country"])


def test_extreme_losses_are_not_winsorized(panel):
    annual = panel[panel["frequency"] == Frequency.ANNUAL.value]
    assert annual["real_return"].min() <= -0.9


def test_inflation_is_computed_within_country(panel):
    """A groupby bug would make one country's inflation leak into the next."""
    annual = panel[
        (panel["frequency"] == Frequency.ANNUAL.value) & (panel["asset_class"] == "equity")
    ]
    first_rows = annual.sort_values("date").groupby("country").head(1)
    # every country's first surviving year differs; none should be 1870 for all
    assert first_rows["date"].dt.year.nunique() > 1


def test_annual_real_matrix_shape(panel):
    m = jst.annual_real_matrix(panel, "equity")
    assert m.index.name == "year"
    assert "USA" in m.columns
    assert m.index.min() <= 1875


def test_coverage_after_1970_counts(panel):
    counts = jst.coverage_after(panel, 1970)
    assert counts["equity"] > 500
    assert set(counts.index) >= {"equity", "long_bond", "bills"}


def test_iso_map_is_complete_for_the_file(jst_xlsx):
    raw = jst.load_raw(jst_xlsx)
    unmapped = set(raw["iso"].astype(str)) - set(jst.ISO3)
    assert not unmapped


def test_missing_columns_raise(tmp_path):
    path = tmp_path / "bad.xlsx"
    pd.DataFrame({"year": [1900], "country": ["USA"]}).to_excel(
        path, sheet_name="Data", index=False
    )
    with pytest.raises(ValueError, match="missing expected columns"):
        jst.load_raw(path)


def test_annual_layer_has_no_monthly_rows(panel):
    annual_countries = panel[panel["frequency"] == Frequency.ANNUAL.value]["country"].unique()
    monthly_countries = panel[panel["frequency"] == Frequency.MONTHLY.value]["country"].unique()
    assert set(monthly_countries) == {"USA"}
    assert len(annual_countries) > 1

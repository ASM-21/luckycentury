"""Pins for every number in the validation report.

If an upstream mirror refreshes its data, these fail. That is the point: the
headline numbers every downstream track depends on should not be able to move
without somebody noticing and deciding it was fine.
"""

import pytest

from luckycentury.registry import SOURCES, license_table
from luckycentury.validate import render_markdown, run


@pytest.fixture(scope="module")
def result(panel, cache_dir):
    return run(panel, cache_dir=cache_dir)


def test_all_checks_pass(result):
    failed = [c.name for c in result.checks if not c.passed]
    assert not failed, f"failed checks: {failed}"


def test_expected_check_names_present(result):
    names = {c.name for c in result.checks}
    expected = {
        "us_real_equity_cagr_monthly",
        "us_real_long_bond_cagr_monthly",
        "us_inflation_cagr_monthly",
        "us_equity_annualized_vol_monthly",
        "us_equity_premium_over_bonds",
        "fisher_identity_max_gap",
        "duplicate_keys",
        "max_monthly_gap_days",
        "bond_construction_corr_vs_shiller",
        "bond_construction_max_abs_diff",
        "bond_dating_misalignment_corr",
        "us_shiller_vs_jst_corr",
        "us_shiller_vs_jst_cagr_gap",
        "us_source_disagreement_pre1915",
        "us_source_disagreement_post1915",
        "jst_rore_overlap_rows",
        "jst_rore_max_abs_diff",
        "us_real_bills_cagr_monthly",
        "bond_premium_over_bills",
        "gw_vs_shiller_inflation_corr",
        "crsp_vs_shiller_equity_cagr_gap",
        "crsp_vs_shiller_monthly_corr",
        "crsp_vs_shiller_annual_corr",
        "shiller_monthly_vol_understated",
        "gw_long_bond_has_more_duration_than_ours",
        "independent_30y_windows",
        "overlap_ratio_30y",
    }
    assert expected <= names


@pytest.mark.parametrize(
    "name,expected,tol",
    [
        ("us_real_equity_cagr_monthly", 0.0690, 0.0015),
        ("us_real_long_bond_cagr_monthly", 0.0246, 0.0015),
        ("us_inflation_cagr_monthly", 0.0212, 0.0010),
        ("us_equity_annualized_vol_monthly", 0.1417, 0.0050),
        ("us_equity_premium_over_bonds", 0.0444, 0.0020),
        ("us_shiller_vs_jst_corr", 0.9702, 0.0050),
        ("us_source_disagreement_pre1915", 0.0539, 0.0050),
        ("us_source_disagreement_post1915", 0.0156, 0.0030),
        ("bond_construction_max_abs_diff", 0.0023, 0.0010),
        ("independent_30y_windows", 5.0, 0.0),
        ("us_real_bills_cagr_monthly", 0.0141, 0.0015),
        ("crsp_vs_shiller_monthly_corr", 0.6596, 0.0100),
        ("crsp_vs_shiller_annual_corr", 0.9901, 0.0050),
        ("shiller_monthly_vol_understated", 0.0331, 0.0050),
    ],
)
def test_headline_numbers_are_pinned(result, name, expected, tol):
    assert result.by_name(name).value == pytest.approx(expected, abs=tol)


def test_equity_beats_bonds_beats_inflation(result):
    eq = result.by_name("us_real_equity_cagr_monthly").value
    bond = result.by_name("us_real_long_bond_cagr_monthly").value
    assert eq > bond > 0


def test_rore_adds_no_independent_information(result):
    assert result.by_name("jst_rore_max_abs_diff").value == 0.0
    assert any("parser check" in n for n in result.notes)


def test_overlap_ratio_is_reported(result):
    ratio = result.by_name("overlap_ratio_30y").value
    assert 250 < ratio < 350


def test_coverage_table_lists_the_us_monthly_series(result):
    cov = result.tables["coverage"]
    us_monthly = cov[(cov["country"] == "USA") & (cov["frequency"] == "monthly")]
    assert set(us_monthly["asset_class"]) == {"equity", "long_bond", "bills"}
    assert us_monthly["n_periods"].min() > 1800


def test_all_three_us_monthly_series_span_the_same_months(result):
    """A portfolio backtest that silently compares different periods across
    sleeves is the failure mode adding a third asset class invites."""
    cov = result.tables["coverage"]
    us_monthly = cov[(cov["country"] == "USA") & (cov["frequency"] == "monthly")]
    assert us_monthly["start"].nunique() == 1
    assert us_monthly["end"].nunique() == 1
    assert us_monthly["n_periods"].nunique() == 1


def test_missing_table_reports_canada(result):
    missing = result.tables["missing"]
    assert set(missing["country"]) == {"CAN"}


def test_worst_years_table_is_sorted(result):
    worst = result.tables["worst_years"]
    assert len(worst) == 10
    assert worst["real_return"].is_monotonic_increasing


def test_report_renders_markdown(result):
    text = render_markdown(result)
    assert text.startswith("# Track 1 validation report")
    assert "| check | kind | value | expected | result |" in text
    assert "FAIL" not in text
    for key in SOURCES:
        assert f"`{key}`" in text


def test_license_table_marks_non_redistributable_sources():
    table = license_table()
    assert "CC-BY-NC-SA-4.0" in table
    assert table.count("| no |") >= 3


def test_result_frame_columns(result):
    frame = result.frame()
    assert set(frame.columns) == {
        "check",
        "kind",
        "value",
        "expected_low",
        "expected_high",
        "passed",
        "reference",
    }
    assert frame["passed"].all()

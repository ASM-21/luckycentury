"""The headline attack. Pins the rescoped claim and the guards around it."""

import numpy as np
import pandas as pd
import pytest

from luckycentury.tracks.swr import attack
from luckycentury.tracks.swr import robustness as R


@pytest.fixture(scope="module")
def grid(panel):
    return R.sweep(panel)


@pytest.fixture(scope="module")
def boot(panel):
    return R.bootstrap_failure(panel, replicates=150, seed=0)


def test_grid_covers_every_combination(grid):
    expected = (
        len(R.EQUITY_WEIGHTS) * len(R.HORIZONS) * len(R.THRESHOLDS)
        * len(R.FIXED_INCOME) * len(R.GAP_RULES)
    )
    assert len(grid) == expected == 400


def test_baseline_reproduces_the_published_count(grid):
    b = R.baseline_row(grid)
    assert (int(b["n_fail"]), int(b["n_eligible"])) == (15, 16)
    assert b["us_rank"] == 3


def test_a_majority_fails_in_almost_every_configuration(grid):
    s = R.summarize_grid(grid)
    assert s.share_majority_fail == pytest.approx(0.9525, abs=0.001)
    assert s.min_share_fail == pytest.approx(0.375)


def test_the_claim_breaks_only_for_short_horizons_at_low_thresholds(grid):
    """The scope condition stated in FINDINGS.md, pinned."""
    breaks = grid[grid["share_fail"] <= 0.5]
    assert len(breaks) > 0
    assert set(breaks["horizon"]) <= {20, 25}
    assert set(breaks["threshold"]) <= {0.030, 0.035}


def test_the_us_is_always_in_the_top_quartile(grid):
    s = R.summarize_grid(grid)
    assert s.share_us_top_quartile == 1.0
    assert s.us_rank_max == 4
    assert s.share_us_fails == pytest.approx(0.42, abs=0.01)


def test_stricter_thresholds_never_reduce_failures(grid):
    for _, g in grid.groupby(["equity_weight", "horizon", "fixed_income", "gap_rule"]):
        counts = g.sort_values("threshold")["n_fail"].to_numpy()
        assert np.all(np.diff(counts) >= 0)


def test_one_at_a_time_has_exactly_one_baseline_per_choice(grid):
    oat = R.one_at_a_time(grid)
    assert (oat.groupby("choice")["is_baseline"].sum() == 1).all()


def test_denmark_survives_by_under_half_a_basis_point(panel):
    f = R.country_floor(panel, "DNK", equity_weight=0.6, horizon=30, fixed_income="long_bond", gap_rule="drop")
    assert 0.0400 < f["rates"].min() < 0.04005


def test_denmarks_survival_is_not_an_artifact_of_its_gap(panel):
    """Bridging the 1915 gap recovers the dropped windows and leaves the floor unchanged."""
    kw = dict(equity_weight=0.6, horizon=30, fixed_income="long_bond")
    dropped = R.country_floor(panel, "DNK", gap_rule="drop", **kw)
    bridged = R.country_floor(panel, "DNK", gap_rule="bridge_zero", **kw)
    assert bridged["n_windows"] > dropped["n_windows"]
    assert bridged["rates"].min() == pytest.approx(dropped["rates"].min(), abs=1e-12)


def test_windows_never_span_a_gap_under_the_drop_rule(panel):
    frame = R._country_series(panel, "DEU", "long_bond")
    for seg in R._segments(frame, "drop"):
        years = seg.index.to_numpy()
        assert np.all(np.diff(years) == 1)


def test_bridging_fills_every_missing_year_with_zero(panel):
    frame = R._country_series(panel, "DEU", "long_bond")
    [seg] = R._segments(frame, "bridge_zero")
    assert np.all(np.diff(seg.index.to_numpy()) == 1)
    assert (seg.loc[1945] == 0.0).all()


def test_unknown_gap_rule_is_rejected(panel):
    with pytest.raises(ValueError, match="gap rule"):
        R._segments(R._country_series(panel, "USA", "long_bond"), "interpolate")


def test_the_gap_sweep_is_vacuous_for_continuous_countries(panel):
    """For a country with no missing years the gap rule cannot vary, so it is not evidence."""
    kw = dict(equity_weight=0.6, horizon=30, fixed_income="long_bond")
    a = R.country_floor(panel, "USA", gap_rule="drop", **kw)
    b = R.country_floor(panel, "USA", gap_rule="bridge_zero", **kw)
    assert not a["has_gaps"]
    assert np.array_equal(a["rates"], b["rates"])


def test_countries_short_of_independent_windows_are_refused(grid):
    """At 40 years, with gaps dropped, one country lacks two non-overlapping
    windows and is refused. Bridging its gap restores the second window."""
    forty_drop = grid[(grid["horizon"] == 40) & (grid["gap_rule"] == "drop")]
    assert (forty_drop["n_eligible"] == 15).all()
    assert (forty_drop["refused"] != "").all()
    forty_bridge = grid[(grid["horizon"] == 40) & (grid["gap_rule"] == "bridge_zero")]
    assert (forty_bridge["n_eligible"] == 16).all()


def test_bootstrap_covers_every_eligible_country(boot):
    assert len(boot) == 16
    assert boot["p_fail"].between(0, 1).all()
    assert (boot["floor_ci_low"] <= boot["floor_ci_high"]).all()


def test_bootstrap_count_range(boot):
    e = R.expected_failures(boot)
    assert 12 <= e["expected"] <= 16
    assert e["ci_low"] >= 10
    assert e["p_majority"] > 0.95


def test_bootstrap_is_deterministic(panel):
    a = R.bootstrap_failure(panel, replicates=20, seed=3)
    b = R.bootstrap_failure(panel, replicates=20, seed=3)
    pd.testing.assert_frame_equal(a, b)


def test_attack_report_and_results(panel, tmp_path):
    path = attack.write(tmp_path / "reports", panel, results_dir=tmp_path / "results")
    text = path.read_text()
    assert text.startswith("# The headline, attacked")
    assert "> Claim under attack" in text
    assert "vacuous" in text
    import json
    data = json.loads((tmp_path / "results" / "headline.json").read_text())
    assert data["headline.n_configs"]["value"] == 400
    assert data["headline.boot_fail_ci_low"]["provenance"] == "resampled"

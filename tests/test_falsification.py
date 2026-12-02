"""Tests for track 9.

A falsification track needs its own tests more than any other track in the repo,
because its output is a set of verdicts on other tracks and a silent bug here
would launder a broken result as a survived one.
"""

import numpy as np
import pandas as pd
import pytest

from luckycentury.tracks import falsification as fx
from luckycentury.tracks.swr import (
    max_sustainable_withdrawal,
    portfolio_returns,
    sweep_max_sustainable_withdrawal,
)


# --------------------------------------------------- the vectorized solver
# Track 9 is only runnable because the safe withdrawal sweep has a closed form.
# If that closed form is wrong, every number in the track is wrong.


@pytest.mark.parametrize("withdraw_every", [1, 12])
@pytest.mark.parametrize("seed", [0, 1, 2])
def test_vectorized_sweep_matches_the_scalar_solver(seed, withdraw_every):
    rng = np.random.default_rng(seed)
    r = rng.normal(0.004, 0.04, 600)
    horizon = 360
    fast = sweep_max_sustainable_withdrawal(r, horizon, withdraw_every=withdraw_every)
    slow = np.array(
        [
            max_sustainable_withdrawal(r[i : i + horizon], withdraw_every=withdraw_every)
            for i in range(len(r) - horizon + 1)
        ]
    )
    assert fast.shape == slow.shape
    assert np.max(np.abs(fast - slow) / slow) < 1e-9


def test_vectorized_sweep_matches_on_real_data(panel):
    from luckycentury.panel import series

    eq = series(panel, "USA", "equity", "monthly").to_numpy()
    bd = series(panel, "USA", "long_bond", "monthly").to_numpy()
    blended = portfolio_returns(eq, bd, 0.60)
    fast = sweep_max_sustainable_withdrawal(blended, 360)
    slow = np.array(
        [max_sustainable_withdrawal(blended[i : i + 360]) for i in range(len(blended) - 359)]
    )
    assert np.max(np.abs(fast - slow) / slow) < 1e-9


def test_vectorized_sweep_window_count():
    r = np.full(500, 0.001)
    assert len(sweep_max_sustainable_withdrawal(r, 360)) == 141


def test_vectorized_sweep_on_zero_returns():
    r = np.zeros(400)
    got = sweep_max_sustainable_withdrawal(r, 120)
    assert got == pytest.approx(np.full(len(got), 1 / 120), abs=1e-12)


def test_vectorized_sweep_validation():
    with pytest.raises(ValueError, match="horizon must be positive"):
        sweep_max_sustainable_withdrawal(np.zeros(10), 0)
    with pytest.raises(ValueError, match="need at least"):
        sweep_max_sustainable_withdrawal(np.zeros(10), 20)
    with pytest.raises(ValueError, match="withdraw_every"):
        sweep_max_sustainable_withdrawal(np.zeros(10), 5, withdraw_every=0)
    with pytest.raises(ValueError, match="non-finite"):
        sweep_max_sustainable_withdrawal(np.array([0.0, np.nan, 0.0, 0.0]), 2)


def test_total_loss_is_rejected_rather_than_returning_nonsense():
    r = np.array([-1.0, 0.1, 0.1, 0.1])
    with pytest.raises(ValueError, match="ill-posed"):
        sweep_max_sustainable_withdrawal(r, 2)


# ------------------------------------------------------------ block length


def test_block_length_follows_the_cube_root_rule():
    assert fx.optimal_block_length(1829) == 12
    assert fx.optimal_block_length(1000) == 10
    assert fx.optimal_block_length(8) == 2


def test_block_length_rejects_a_degenerate_sample():
    with pytest.raises(ValueError, match="at least two"):
        fx.optimal_block_length(1)


# -------------------------------------------------------- bootstrap indices


def test_bootstrap_indices_have_the_right_shape_and_range():
    rng = np.random.default_rng(0)
    idx = fx.stationary_bootstrap_indices(100, 10, rng)
    assert idx.shape == (100,)
    assert idx.min() >= 0
    assert idx.max() < 100


def test_block_one_is_iid_and_larger_blocks_are_not():
    """The whole iid-null attack depends on mean_block=1 destroying dependence."""
    rng = np.random.default_rng(1)
    consecutive_iid = np.mean(
        [
            np.mean(np.diff(fx.stationary_bootstrap_indices(500, 1, rng)) == 1)
            for _ in range(30)
        ]
    )
    consecutive_block = np.mean(
        [
            np.mean(np.diff(fx.stationary_bootstrap_indices(500, 20, rng)) == 1)
            for _ in range(30)
        ]
    )
    assert consecutive_iid < 0.05
    assert consecutive_block > 0.85


def test_bootstrap_indices_wrap_around():
    """Wrapping is what makes the stationary bootstrap stationary."""
    rng = np.random.default_rng(2)
    seen_wrap = False
    for _ in range(200):
        idx = fx.stationary_bootstrap_indices(50, 40, rng)
        if np.any((idx[:-1] == 49) & (idx[1:] == 0)):
            seen_wrap = True
            break
    assert seen_wrap


def test_bootstrap_indices_reject_a_bad_block():
    with pytest.raises(ValueError, match="mean_block"):
        fx.stationary_bootstrap_indices(10, 0, np.random.default_rng(0))


# --------------------------------------------------------------- statistics


def test_swr_statistics_reproduce_track_2s_headline(panel):
    """Track 9 must attack the same number track 2 published, not a near miss."""
    from luckycentury.tracks import swr

    equity, bond = fx._paired_series(panel)
    stats = fx.swr_statistics(equity, bond)
    track2 = swr.summarize(swr.sweep_allocations(panel)).set_index("allocation")
    assert stats["worst"] == pytest.approx(track2.loc["60/40", "worst"], abs=1e-9)
    assert stats["median"] == pytest.approx(track2.loc["60/40", "median"], abs=1e-9)


def test_swr_statistics_keys():
    rng = np.random.default_rng(0)
    stats = fx.swr_statistics(rng.normal(0.005, 0.04, 500), rng.normal(0.002, 0.015, 500))
    assert set(stats) == {"worst", "p5", "median", "share_below_4pct", "any_below_4pct"}
    assert stats["worst"] <= stats["p5"] <= stats["median"]


def test_statistics_reject_a_history_shorter_than_the_horizon():
    short = np.zeros(100)
    with pytest.raises(ValueError, match="shorter than the horizon"):
        fx.swr_statistics(short, short)
    with pytest.raises(ValueError, match="shorter than the horizon"):
        fx.rebalancing_statistics(short, short)


def test_rebalancing_statistics_keys(panel):
    equity, bond = fx._paired_series(panel)
    stats = fx.rebalancing_statistics(equity, bond)
    assert set(stats) == {
        "raw_bonus",
        "matched_risk_bonus",
        "vol_reduction",
        "raw_bonus_positive_share",
    }


# ---------------------------------------------------------------- bootstrap


@pytest.fixture(scope="module")
def small_boot(panel):
    equity, bond = fx._paired_series(panel)
    return fx.bootstrap(equity, bond, fx.swr_statistics, replicates=60, seed=0)


def test_bootstrap_returns_one_result_per_statistic(small_boot):
    assert set(small_boot) == {"worst", "p5", "median", "share_below_4pct", "any_below_4pct"}
    assert len(small_boot["median"].replicates) == 60


def test_bootstrap_observed_matches_the_unresampled_statistic(panel, small_boot):
    equity, bond = fx._paired_series(panel)
    assert small_boot["median"].observed == pytest.approx(
        fx.swr_statistics(equity, bond)["median"]
    )


def test_bootstrap_is_deterministic_given_a_seed(panel):
    equity, bond = fx._paired_series(panel)
    a = fx.bootstrap(equity, bond, fx.swr_statistics, replicates=25, seed=11)
    b = fx.bootstrap(equity, bond, fx.swr_statistics, replicates=25, seed=11)
    assert a["median"].replicates == pytest.approx(b["median"].replicates)


def test_different_seeds_give_different_replicates(panel):
    equity, bond = fx._paired_series(panel)
    a = fx.bootstrap(equity, bond, fx.swr_statistics, replicates=25, seed=11)
    b = fx.bootstrap(equity, bond, fx.swr_statistics, replicates=25, seed=12)
    assert not np.allclose(a["median"].replicates, b["median"].replicates)


def test_bootstrap_resamples_both_sleeves_together(panel):
    """Resampling equity and bond independently would destroy the stock/bond
    correlation that every portfolio result depends on. This checks the
    resampled cross-correlation stays near the historical one."""
    equity, bond = fx._paired_series(panel)
    historical = float(np.corrcoef(equity, bond)[0, 1])
    rng = np.random.default_rng(0)
    resampled = []
    for _ in range(40):
        idx = fx.stationary_bootstrap_indices(len(equity), 12, rng)
        resampled.append(float(np.corrcoef(equity[idx], bond[idx])[0, 1]))
    assert np.mean(resampled) == pytest.approx(historical, abs=0.05)


def test_bootstrap_result_interval_helpers():
    res = fx.BootstrapResult(
        statistic="x", observed=0.5, replicates=np.linspace(0, 1, 1001), mean_block=12
    )
    lo, hi = res.ci
    assert lo == pytest.approx(0.025, abs=0.002)
    assert hi == pytest.approx(0.975, abs=0.002)
    assert res.contains(0.5)
    assert not res.contains(1.5)
    assert res.width == pytest.approx(hi - lo)
    assert res.sign_is_stable  # the 2.5% quantile of a 0..1 grid is above zero


def test_sign_is_stable_only_when_the_interval_excludes_zero():
    positive = fx.BootstrapResult("x", 1.0, np.linspace(0.5, 1.5, 100), 12)
    straddling = fx.BootstrapResult("x", 0.0, np.linspace(-1.0, 1.0, 100), 12)
    assert positive.sign_is_stable
    assert not straddling.sign_is_stable


def test_block_length_sensitivity_covers_three_settings(panel):
    equity, bond = fx._paired_series(panel)
    table = fx.block_length_sensitivity(
        equity, bond, fx.swr_statistics, "median", replicates=40, seed=0
    )
    assert list(table["block_factor"]) == ["0.5x", "1x", "2x"]
    assert list(table["mean_block"]) == [6, 12, 24]
    assert (table["width"] > 0).all()


# --------------------------------------------------------- positive control


def test_injected_series_preserves_the_marginal_moments():
    rng = np.random.default_rng(0)
    source = rng.normal(0.005, 0.04, 4000)
    out = fx.inject_mean_reversion(source, -0.25, rng)
    assert np.mean(out) == pytest.approx(np.mean(source), abs=0.002)
    assert np.std(out, ddof=1) == pytest.approx(np.std(source, ddof=1), rel=0.08)


def test_injected_series_has_the_requested_autocorrelation():
    rng = np.random.default_rng(0)
    source = rng.normal(0.005, 0.04, 20000)
    for phi in (-0.25, 0.0, 0.3):
        out = fx.inject_mean_reversion(source, phi, rng)
        observed = float(np.corrcoef(out[:-1], out[1:])[0, 1])
        assert observed == pytest.approx(phi, abs=0.04)


@pytest.fixture(scope="module")
def control(panel):
    equity, bond = fx._paired_series(panel)
    return fx.positive_control(equity, bond, seed=4, replicates=20)


def test_positive_control_has_power(control):
    """If this fails, every null verdict in the track is uninterpretable."""
    assert control["has_power"]
    assert max(abs(control["raw_bonus_t"]), abs(control["matched_risk_bonus_t"])) > 3.0
    assert control["phi"] == -0.25


def test_zero_injected_phi_produces_exactly_zero_effect(panel):
    """Common random numbers make this an identity, which is the design's own check.

    Same shocks and same phi on both arms means the two synthetic series are
    literally identical, so every differenced statistic must be exactly zero. A
    non-zero result here would mean the shocks are not actually shared.
    """
    equity, bond = fx._paired_series(panel)
    zero = fx.positive_control(equity, bond, phi=0.0, seed=4, replicates=5)
    for key in ("raw_bonus", "matched_risk_bonus", "vol_reduction"):
        assert zero[f"{key}_effect"] == pytest.approx(0.0, abs=1e-15)


def test_injected_mean_reversion_moves_the_bonus_the_wrong_way(control):
    """The folk story says rebalancing harvests mean reversion. Injecting mean
    reversion into synthetic data makes the bonus smaller, not larger."""
    assert control["matched_risk_bonus_effect"] < 0
    assert control["raw_bonus_effect"] < 0
    assert not control["sign_matches_folk_story"]


def test_stronger_injection_produces_a_larger_effect(panel):
    """Dose response. Without it, the direction result could be an artifact."""
    equity, bond = fx._paired_series(panel)
    mild = fx.positive_control(equity, bond, phi=-0.25, seed=4, replicates=12)
    strong = fx.positive_control(equity, bond, phi=-0.5, seed=4, replicates=12)
    assert abs(strong["matched_risk_bonus_effect"]) > abs(mild["matched_risk_bonus_effect"])


def test_common_random_numbers_cut_the_standard_error(panel):
    """The whole reason the control works. Independent draws swamp the signal."""
    equity, bond = fx._paired_series(panel)
    rng = np.random.default_rng(0)
    n = len(equity)
    paired, independent = [], []
    for _ in range(12):
        shocks = rng.standard_normal(n)
        base = fx.rebalancing_statistics(
            fx.inject_mean_reversion(equity, 0.0, rng, shocks), bond, step=12
        )["matched_risk_bonus"]
        paired.append(
            fx.rebalancing_statistics(
                fx.inject_mean_reversion(equity, -0.25, rng, shocks), bond, step=12
            )["matched_risk_bonus"]
            - base
        )
        independent.append(
            fx.rebalancing_statistics(
                fx.inject_mean_reversion(equity, -0.25, rng), bond, step=12
            )["matched_risk_bonus"]
            - base
        )
    assert np.std(paired, ddof=1) < np.std(independent, ddof=1)


# ------------------------------------------------------------------ verdicts


@pytest.fixture(scope="module")
def report(panel):
    """Fewer replicates than the published run, enough to pin structure and signs."""
    return fx.analysis.run(panel, replicates=120, seed=0)


def test_report_covers_every_attacked_track(report):
    frame = report.frame()
    assert set(frame["track"]) == {"2", "3", "5", "7"}
    assert len(frame) == 13


def test_every_verdict_has_an_interval_containing_its_observation(report):
    for v in report.verdicts:
        assert v.ci_low <= v.ci_high
        assert v.note


def test_the_worst_case_interval_is_wide(report):
    """The finding that motivated this whole track."""
    v = report.by_claim("the worst 30-year US safe withdrawal rate is 3.73%")
    assert v.observed == pytest.approx(0.03727, abs=0.0001)
    assert (v.ci_high - v.ci_low) > 0.015
    assert v.ci_low < 0.030 < v.ci_high


def test_the_27_basis_point_framing_does_not_survive(report):
    """TRACKS.md set this as the explicit trigger for rewriting track 2."""
    v = report.by_claim("the worst 30-year US safe withdrawal rate is 3.73%")
    assert v.ci_low < 0.035
    assert v.ci_high > 0.040
    assert "wider" in v.verdict


def test_the_median_swr_verdict_survives(report):
    v = report.by_claim("the median 30-year US safe withdrawal rate is about 6.3%")
    assert v.verdict == "survives"
    assert v.ci_low > 0.040


def test_the_four_percent_failure_rate_is_not_supported(report):
    v = report.by_claim("a 4% withdrawal failed in about 3% of US start months")
    assert v.verdict == "not supported"
    assert v.ci_low <= 0.0


def test_the_volatility_reduction_survives(report):
    v = report.by_claim("rebalancing reduces portfolio volatility")
    assert v.verdict == "survives"
    assert v.ci_low > 0


def test_both_rebalancing_return_effects_are_mechanical(report):
    """They appear at the same size with all serial correlation destroyed."""
    observed = report.extras["reb_boot"]
    null = report.extras["reb_null"]
    for key in ("raw_bonus", "matched_risk_bonus"):
        # same statistic on the same unresampled history, by construction
        assert observed[key].observed == pytest.approx(null[key].observed, abs=1e-9)
        # the null reproduces the effect at nearly full size. Strict 95%
        # containment is a knife edge at low replicate counts, so the claim
        # tested is the substantive one: destroying serial correlation does not
        # shrink the effect toward zero.
        null_centre = float(np.median(null[key].replicates))
        assert abs(null_centre) > 0.5 * abs(observed[key].observed)
        assert np.sign(null_centre) == np.sign(observed[key].observed)


def test_the_iid_null_does_not_shrink_the_matched_risk_bonus(report):
    """If mean reversion were the mechanism, this would collapse toward zero."""
    null = report.extras["reb_null"]["matched_risk_bonus"]
    assert null.ci[0] > 0


def test_alternative_data_basis_agrees_on_every_sign(report):
    base_swr = report.extras["swr_boot"]
    alt_swr = report.extras["alt_swr"]
    alt_reb = report.extras["alt_reb"]
    assert alt_swr["worst"] == pytest.approx(base_swr["worst"].observed, abs=0.006)
    assert np.sign(alt_reb["raw_bonus"]) == np.sign(
        report.extras["reb_boot"]["raw_bonus"].observed
    )
    assert alt_reb["vol_reduction"] > 0


def test_alternative_basis_is_the_crsp_panel_and_starts_in_1926(report):
    assert 1150 < report.extras["alt_n_months"] < 1200


def test_report_carries_the_overlap_accounting(report):
    assert report.extras["n_independent_windows"] == 5
    assert report.extras["overlap_ratio"] == pytest.approx(294, abs=1)
    assert report.extras["mean_block"] == 12


def test_by_claim_raises_on_an_unknown_claim(report):
    with pytest.raises(KeyError):
        report.by_claim("something nobody claimed")


def test_run_is_deterministic(panel):
    a = fx.analysis.run(panel, replicates=30, seed=5).frame()
    b = fx.analysis.run(panel, replicates=30, seed=5).frame()
    pd.testing.assert_frame_equal(a, b)


# ------------------------------------------------------------------- report


def test_markdown_renders_with_every_section(report):
    text = fx.analysis.render_markdown(report)
    for heading in (
        "# Track 9",
        "## Verdicts",
        "## What broke",
        "## What held",
        "## What turned out to be mechanical",
        "## Attack 3",
        "## Attack 4",
        "## Method",
        "## Limits of this track",
    ):
        assert heading in text


def test_markdown_states_the_bootstrap_limitation(report):
    text = fx.analysis.render_markdown(report)
    assert "not consistent for extreme order statistics" in text


def test_markdown_reports_the_backwards_control_result(report):
    text = fx.analysis.render_markdown(report)
    assert "the sign is backwards" in text
    assert "not harvesting mean reversion" in text


def test_markdown_names_the_unbuilt_tracks(report):
    """The track must say how much of the repo it has not attacked."""
    text = fx.analysis.render_markdown(report)
    assert "not yet built" in text


def test_write_produces_a_file(panel, tmp_path):
    from pathlib import Path

    published = Path("results/track9.json").read_bytes()
    path = fx.analysis.write(tmp_path / "reports", panel, replicates=30)
    assert Path("results/track9.json").read_bytes() == published
    assert (tmp_path / "results" / "track9.json").exists()
    assert path.exists()
    assert path.read_text().startswith("# Track 9")


# ----------------------------------------------------- tracks 3 and 7


def test_cash_series_keep_real_nominal_and_bills_together(panel):
    eq, bills = fx._equity_bills_series(panel)
    assert eq.shape == (len(bills), 2)
    # nominal and real differ by inflation, so they are not the same column
    assert not np.allclose(eq[:, 0], eq[:, 1])


def test_dca_statistics_ignore_the_nominal_column(panel):
    eq, bills = fx._equity_bills_series(panel)
    scrambled = eq.copy()
    scrambled[:, 1] = 0.0
    assert fx.dca_statistics(eq, bills) == fx.dca_statistics(scrambled, bills)


def test_adding_the_cash_tracks_leaves_earlier_draws_unchanged(panel):
    """New seeds start at seed + 6, so tracks 2 and 5 resample exactly as before."""
    eq, bond = fx._paired_series(panel)
    alone = fx.bootstrap(eq, bond, fx.rebalancing_statistics, replicates=20, seed=1, step=12)
    report = fx.analysis.run(panel, replicates=20, seed=0)
    for key, res in alone.items():
        assert np.array_equal(res.replicates, report.extras["reb_boot"][key].replicates)


def test_lump_sum_advantage_is_mechanical(report):
    v = report.by_claim(fx.analysis.DCA_MEAN_CLAIM)
    assert v.observed == pytest.approx(0.0248, abs=0.0002)
    assert v.ci_low > 0
    assert v.verdict == fx.analysis.MECHANICAL


def test_dca_matched_gap_is_not_supported(report):
    v = report.by_claim(fx.analysis.DCA_MATCHED_CLAIM)
    assert v.ci_low < 0 < v.ci_high
    assert v.verdict == fx.analysis.NOT_SUPPORTED


def test_dca_spread_reduction_survives(report):
    v = report.by_claim(fx.analysis.DCA_SPREAD_CLAIM)
    assert v.ci_low > 0
    assert v.verdict == fx.analysis.SURVIVES


def test_dip_mean_gap_is_mechanical_and_inside_the_null(report):
    v = report.by_claim(fx.analysis.DIP_MEAN_CLAIM)
    assert v.observed == pytest.approx(-0.0593, abs=0.0005)
    assert v.ci_high < 0
    assert v.verdict == fx.analysis.MECHANICAL
    null = report.extras["dip_null"]["mean_gap"]
    pct = fx.analysis.null_percentile(v.observed, null)
    assert 0.05 < pct < 0.95


def test_dip_odds_are_not_supported(report):
    for claim in (fx.analysis.DIP_WIN_CLAIM, fx.analysis.DIP_MEDIAN_CLAIM):
        assert report.by_claim(claim).verdict == fx.analysis.NOT_SUPPORTED


def test_null_column_is_the_null_median_not_the_observation(report):
    """The null BootstrapResult's .observed is the unresampled statistic, so the
    table must report the centre of the null replicates instead."""
    table = report.tables["intervals"]
    assert "null_median" in table.columns and "null_observed" not in table.columns
    row = table[(table["track"] == "track 7") & (table["statistic"] == "mean_gap")].iloc[0]
    expected = float(np.median(report.extras["dip_null"]["mean_gap"].replicates))
    assert row["null_median"] == pytest.approx(expected)


def test_markdown_has_the_cash_section_and_no_withdrawn_reading(report):
    text = fx.analysis.render_markdown(report)
    assert "## Tracks 3 and 7" in text
    assert "tracks 2, 3, 5 and 7" in text
    assert "worse way to hold less equity" not in text


def test_new_result_records_are_resampled_or_observed(report):
    recs = {r.key: r for r in fx.analysis.result_records(report)}
    for key in (
        "track9.dca_matched_gap_ci_low",
        "track9.dca_matched_gap_ci_high",
        "track9.dip_mean_gap_ci_high",
        "track9.dip_null_percentile",
    ):
        assert recs[key].provenance == "resampled"
    assert recs["track9.alt_basis_dip_mean_gap"].provenance == "observed"

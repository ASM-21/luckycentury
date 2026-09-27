import numpy as np
import pandas as pd
import pytest

from luckycentury.tracks import rebalancing as rb


# ----------------------------------------------------------- simulation

def test_never_rebalancing_drifts_toward_the_faster_sleeve():
    eq = np.full(120, 0.01)
    bd = np.full(120, 0.0)
    result = rb.simulate(eq, bd, 0.5, "never")
    assert result.final_weight > 0.5
    assert result.total_turnover == 0.0


def test_monthly_rebalancing_holds_the_weight():
    rng = np.random.default_rng(0)
    eq = rng.normal(0.006, 0.045, 240)
    bd = rng.normal(0.002, 0.015, 240)
    result = rb.simulate(eq, bd, 0.6, "monthly")
    assert result.final_weight == pytest.approx(0.6)
    assert result.total_turnover > 0


def test_closed_form_drift_matches_the_loop():
    """The fast path is the entire performance budget of this track."""
    rng = np.random.default_rng(1)
    eq = rng.normal(0.006, 0.045, 360)
    bd = rng.normal(0.002, 0.015, 360)
    fast = rb._drift(eq, bd, 0.6)

    w, ref = 0.6, []
    for t in range(len(eq)):
        gross = w * eq[t] + (1 - w) * bd[t]
        ref.append(gross)
        w = w * (1 + eq[t]) / (1 + gross)
    assert fast.returns == pytest.approx(np.array(ref), abs=1e-12)
    assert fast.final_weight == pytest.approx(w, abs=1e-12)


def test_all_equity_and_all_bond_are_pass_throughs():
    eq = np.array([0.10, -0.05, 0.03])
    bd = np.array([0.01, 0.02, -0.01])
    for rule in rb.RULES:
        assert rb.simulate(eq, bd, 1.0, rule).returns == pytest.approx(eq)
        assert rb.simulate(eq, bd, 0.0, rule).returns == pytest.approx(bd)


def test_turnover_ordering_by_frequency():
    rng = np.random.default_rng(2)
    eq = rng.normal(0.006, 0.045, 360)
    bd = rng.normal(0.002, 0.015, 360)
    turnover = {
        rule: rb.simulate(eq, bd, 0.6, rule).total_turnover
        for rule in ("monthly", "quarterly", "annual", "threshold_10", "never")
    }
    assert turnover["monthly"] > turnover["quarterly"] > turnover["annual"]
    assert turnover["threshold_10"] < turnover["quarterly"]
    assert turnover["never"] == 0.0


def test_threshold_rule_only_trades_outside_the_band():
    eq = np.full(60, 0.001)
    bd = np.full(60, 0.001)  # identical returns, no drift at all
    result = rb.simulate(eq, bd, 0.6, "threshold_10")
    assert result.total_turnover == pytest.approx(0.0, abs=1e-12)


def test_costs_reduce_returns_and_only_when_trading():
    rng = np.random.default_rng(3)
    eq = rng.normal(0.006, 0.045, 240)
    bd = rng.normal(0.002, 0.015, 240)
    free = rb.simulate(eq, bd, 0.6, "annual", cost_bps=0)
    paid = rb.simulate(eq, bd, 0.6, "annual", cost_bps=100)
    assert paid.cagr < free.cagr
    drift_free = rb.simulate(eq, bd, 0.6, "never", cost_bps=0)
    drift_paid = rb.simulate(eq, bd, 0.6, "never", cost_bps=100)
    assert drift_paid.cagr == pytest.approx(drift_free.cagr)


def test_simulate_validates_inputs():
    with pytest.raises(ValueError, match="same length"):
        rb.simulate(np.zeros(3), np.zeros(4), 0.6)
    with pytest.raises(ValueError, match="target_weight"):
        rb.simulate(np.zeros(3), np.zeros(3), 1.5)
    with pytest.raises(ValueError, match="unknown rebalancing rule"):
        rb.simulate(np.zeros(3), np.zeros(3), 0.6, "fortnightly")


# ------------------------------------------------------ matched risk arm

def test_matched_risk_weight_reproduces_the_target_volatility():
    rng = np.random.default_rng(4)
    eq = rng.normal(0.006, 0.045, 360)
    bd = rng.normal(0.002, 0.015, 360)
    target = rb.simulate(eq, bd, 0.6, "annual").volatility
    w = rb.matched_risk_weight(eq, bd, target)
    assert rb.simulate(eq, bd, w, "never").volatility == pytest.approx(target, abs=1e-4)


def test_matched_risk_weight_is_below_the_target_weight():
    """The confound in one number: a drift portfolio needs to start with less
    equity to end up as risky as a rebalanced one."""
    rng = np.random.default_rng(5)
    eq = rng.normal(0.008, 0.045, 360)
    bd = rng.normal(0.002, 0.015, 360)
    target = rb.simulate(eq, bd, 0.6, "annual").volatility
    assert rb.matched_risk_weight(eq, bd, target) < 0.6


def test_matched_risk_weight_clamps_at_the_ends():
    rng = np.random.default_rng(6)
    eq = rng.normal(0.006, 0.045, 120)
    bd = rng.normal(0.002, 0.015, 120)
    assert rb.matched_risk_weight(eq, bd, 0.0) == 0.0
    assert rb.matched_risk_weight(eq, bd, 10.0) == 1.0


def test_never_rule_has_exactly_zero_bonus_under_all_three_definitions():
    """Guards the bisection tolerance from manufacturing a spurious bonus."""
    rng = np.random.default_rng(7)
    eq = rng.normal(0.006, 0.045, 360)
    bd = rng.normal(0.002, 0.015, 360)
    stats = rb.compare_window(eq, bd, 0.6, "never")
    assert stats["raw_bonus"] == 0.0
    assert stats["matched_risk_bonus"] == 0.0
    assert stats["net_of_cost_bonus"] == 0.0


# ---------------------------------------------------------------- sweep

@pytest.fixture(scope="module")
def results(panel):
    return rb.report.build_results(panel, step_months=6)


@pytest.fixture(scope="module")
def summary(results):
    return results["summary"]


@pytest.fixture(scope="module")
def head(results):
    return results["headline"]


def test_sweep_reports_independent_window_count(summary):
    assert (summary["n_independent_windows"] == 5).all()
    assert summary["overlap_ratio"].min() > 200


def test_sweep_rejects_a_horizon_longer_than_the_data(panel):
    with pytest.raises(ValueError, match="need at least"):
        rb.sweep(panel, horizon_years=200)


def test_headline_rejects_an_unknown_combination(results):
    with pytest.raises(ValueError, match="no rows for"):
        rb.headline(results["sweep"], allocation="99/1")


def test_the_raw_bonus_is_negative(head):
    """The headline finding. Rebalancing cost return historically."""
    assert head["raw"] < 0
    assert head["raw"] == pytest.approx(-0.0006, abs=0.0004)


def test_the_raw_bonus_loses_more_often_than_it_wins(head):
    assert head["share_raw_positive"] < 0.5


def test_the_matched_risk_bonus_is_positive(head):
    assert head["matched_risk"] > 0
    assert head["matched_risk"] == pytest.approx(0.0043, abs=0.0010)


def test_the_matched_risk_bonus_wins_most_of_the_time(head):
    assert head["share_matched_positive"] > 0.80


def test_the_two_definitions_disagree_on_the_sign(head):
    """The point of the track: the comparison decides the answer."""
    assert head["raw"] < 0 < head["matched_risk"]


def test_volatility_reduction_is_real_and_reliable(head):
    assert head["vol_reduction"] > 0.01
    assert head["share_vol_reduced"] > 0.90


def test_the_drift_portfolio_ends_far_from_its_target(head):
    assert head["drift_final_weight"] > 0.75
    assert head["matched_start_weight"] < 0.55


def test_costs_are_not_what_kills_the_bonus(head):
    """A common explanation that the data does not support."""
    assert head["net_of_cost"] < 0
    assert abs(head["net_of_cost"] - head["raw"]) < 0.0005


def test_more_frequent_rebalancing_is_monotonically_worse(summary):
    s = summary[(summary["allocation"] == "60/40")].set_index("rule")
    assert s.loc["monthly", "raw_bonus"] < s.loc["quarterly", "raw_bonus"]
    assert s.loc["quarterly", "raw_bonus"] < s.loc["annual", "raw_bonus"]


def test_threshold_bands_trade_less_than_calendar_rules(summary):
    s = summary[(summary["allocation"] == "60/40")].set_index("rule")
    assert s.loc["threshold_10", "annual_turnover"] < s.loc["annual", "annual_turnover"]
    assert s.loc["threshold_10", "vol_reduction"] > 0.005


def test_the_raw_penalty_grows_with_the_bond_weight(summary):
    s = summary[summary["rule"] == "annual"].set_index("allocation")
    assert s.loc["20/80", "raw_bonus"] < s.loc["80/20", "raw_bonus"]


def test_the_never_rule_is_a_null_row(summary):
    s = summary[(summary["allocation"] == "60/40") & (summary["rule"] == "never")]
    assert len(s) == 1
    assert s["raw_bonus"].iloc[0] == 0.0
    assert s["matched_risk_bonus"].iloc[0] == 0.0


def test_result_agrees_with_track_2s_incidental_finding(head):
    """Track 2 found that never rebalancing raised the median safe withdrawal
    rate. Two tracks, two methods, same sign."""
    assert head["raw"] < 0


# ---------------------------------------------------------------- report

def test_report_renders(results):
    text = rb.report.render_markdown(results)
    assert text.startswith("# Track 5: is there a rebalancing bonus?")
    assert "No return bonus" in text
    assert "Limits of this result" in text


def test_report_states_the_volatility_caveat(results):
    text = rb.report.render_markdown(results)
    assert "Volatility is not risk" in text
    assert "No taxes" in text


def test_report_writes_files(panel, tmp_path):
    path = rb.report.write(tmp_path, panel, step_months=24)
    assert path.exists()
    assert (tmp_path / "figures" / "track5_rebalancing_bonus.png").exists()

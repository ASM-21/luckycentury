"""Track 7: buying the dip against staying the course.

The rule is easy to get subtly wrong (look-ahead in the trigger, cash credited
twice, a reserve that never runs dry), so most tests here are about the
mechanics, on synthetic series where the right answer is known.
"""

import numpy as np
import pytest

from luckycentury.tracks import cash, dip


def _random(n=360, seed=0):
    rng = np.random.default_rng(seed)
    return rng.normal(0.006, 0.045, n), rng.normal(0.001, 0.003, n)


def _windows(eq, bl, trig, h, threshold):
    sig = dip.trigger_signal(trig, threshold)
    return (
        cash.window_matrix(eq, h),
        cash.window_matrix(bl, h),
        cash.window_matrix(sig.astype(float), h).astype(bool),
    )


# --------------------------------------------------------------- the trigger


def test_drawdown_is_zero_at_new_highs_and_negative_below():
    dd = dip.drawdown(np.array([0.10, -0.20, 0.05, 0.30]))
    assert dd[0] == 0.0
    assert dd[1] == pytest.approx(0.88 / 1.10 - 1)
    assert dd[3] == 0.0


def test_drawdown_counts_a_fall_from_the_starting_level():
    """The starting level is a high too: a fall in month 0 is a drawdown."""
    dd = dip.drawdown(np.array([-0.25]))
    assert dd[0] == pytest.approx(-0.25)


def test_signal_uses_only_the_previous_month():
    """No look-ahead: a crash in month t can only trigger a purchase in t+1."""
    r = np.zeros(6)
    r[2] = -0.30
    sig = dip.trigger_signal(r, 0.20)
    assert not sig[2]
    assert sig[3]
    assert not sig[0]


def test_signal_is_unchanged_by_future_returns():
    rng = np.random.default_rng(1)
    r = rng.normal(0.005, 0.05, 200)
    base = dip.trigger_signal(r, 0.15)
    for cut in (50, 120, 199):
        altered = r.copy()
        altered[cut:] = rng.normal(-0.05, 0.1, len(r) - cut)
        assert (dip.trigger_signal(altered, 0.15)[: cut + 1] == base[: cut + 1]).all()


def test_trigger_validation():
    with pytest.raises(ValueError):
        dip.trigger_signal(np.zeros(3), 0.0)
    with pytest.raises(ValueError):
        dip.trigger_signal(np.zeros(3), 1.0)


# ------------------------------------------------------------- the investors


def test_vectorized_simulation_matches_the_plain_loop():
    eq, bl = _random(seed=2)
    trig = eq + 0.002
    h = 120
    eq_w, cash_w, sig_w = _windows(eq, bl, trig, h, 0.10)
    for f in (0.25, 0.5, 1.0):
        sim = dip.simulate(eq_w, cash_w, sig_w, f)
        for i in range(0, len(eq_w), 17):
            stay, d = dip.simulate_scalar(eq_w[i], cash_w[i], sig_w[i], f)
            assert sim["stay"][i] == pytest.approx(stay, rel=1e-12)
            assert sim["dip"][i] == pytest.approx(d, rel=1e-12)


def test_never_triggering_leaves_the_reserve_in_cash():
    eq = np.full((1, 24), 0.01)
    bl = np.zeros((1, 24))
    never = np.zeros((1, 24), dtype=bool)
    sim = dip.simulate(eq, bl, never, 0.5)
    assert sim["dip"][0] < sim["stay"][0]
    assert sim["deployments"][0] == 0
    # half of every contribution is still in cash, earning zero
    assert sim["terminal_cash_share"][0] == pytest.approx(12 / sim["dip"][0])


def test_triggering_every_month_is_staying_the_course():
    eq, bl = _random(n=60, seed=4)
    always = np.ones((1, 60), dtype=bool)
    sim = dip.simulate(eq[None, :], bl[None, :], always, 0.5)
    assert sim["dip"][0] == pytest.approx(sim["stay"][0])


def test_wealth_is_linear_in_the_reserve_fraction():
    """A dip-buyer holding back f is (1 - f) stay-the-course plus f all-in dip-buyer.
    So the win rate cannot depend on f, and the gap scales with it."""
    eq, bl = _random(seed=6)
    eq_w, cash_w, sig_w = _windows(eq, bl, eq, 120, 0.15)
    all_in = dip.simulate(eq_w, cash_w, sig_w, 1.0)
    for f in (0.25, 0.5):
        sim = dip.simulate(eq_w, cash_w, sig_w, f)
        assert sim["dip"] == pytest.approx((1 - f) * all_in["stay"] + f * all_in["dip"], rel=1e-10)
        assert ((sim["dip"] > sim["stay"]) == (all_in["dip"] > all_in["stay"])).all()


def test_a_well_timed_crash_rewards_the_dip_buyer():
    """Sanity: the rule CAN win, so a loss in history is not built in."""
    r = np.full(122, 0.005)  # three 10-year windows, all containing the crash
    r[60] = -0.35
    r[61:72] = 0.04
    bl = np.zeros(122)
    s = dip.compare(r, bl, r, 0.20, 0.5, horizon_years=10)
    assert s["dip_win_rate"] == 1.0
    assert s["mean_gap"] > 0


def test_simulation_validation():
    w = np.zeros((2, 10))
    s = np.zeros((2, 10), dtype=bool)
    with pytest.raises(ValueError, match="reserve_fraction"):
        dip.simulate(w, w, s, 0.0)
    with pytest.raises(ValueError, match="reserve_fraction"):
        dip.simulate(w, w, s, 1.5)
    with pytest.raises(ValueError, match="same shape"):
        dip.simulate(w, np.zeros((2, 9)), s, 0.5)


def test_headline_statistics_needs_both_equity_columns():
    eq, bl = _random()
    with pytest.raises(ValueError, match="two columns"):
        dip.headline_statistics(eq, bl)


def test_idle_cash_credit_helps_the_dip_buyer():
    eq, bl = _random(n=400, seed=11)
    bl = np.abs(bl)
    bills = dip.compare(eq, bl, eq, 0.15, 0.5, horizon_years=10)
    zero = dip.compare(eq, bl, eq, 0.15, 0.5, horizon_years=10, idle_cash="zero")
    assert bills["mean_gap"] > zero["mean_gap"]


# ------------------------------------------------------- the published numbers


@pytest.fixture(scope="module")
def results(panel):
    return dip.report.build_results(panel)


@pytest.fixture(scope="module")
def headline(results):
    return dip.report.headline(results)


def test_headline_win_rate(headline):
    assert headline["dip_win_rate"] == pytest.approx(0.3239, abs=0.0005)


def test_headline_mean_gap(headline):
    assert headline["mean_gap"] == pytest.approx(-0.0593, abs=0.0005)


def test_headline_overlap_accounting(headline):
    assert headline["n_independent_windows"] == 7


def test_every_grid_cell_trails_on_average(headline):
    assert headline["grid_negative"] == headline["grid_cells"] == 21


def test_every_robustness_configuration_trails(headline):
    assert headline["robust_negative"] == headline["robust_configs"] == 168


def test_dip_buyer_has_the_better_bad_case(headline):
    """The behavioral-risk reading: a smaller spread and a higher 5th percentile."""
    assert headline["dip_p5"] > headline["stay_p5"]
    assert headline["dip_std"] < headline["stay_std"]


def test_crediting_cash_narrows_the_gap(headline):
    assert headline["cash_credit_shift"] > 0


def test_headline_statistics_match_the_report(panel, headline):
    frame = dip.aligned(panel)
    stats = dip.headline_statistics(
        frame[["equity", "equity_nominal"]].to_numpy(), frame["bills"].to_numpy()
    )
    assert stats["dip_win_rate"] == pytest.approx(headline["dip_win_rate"])
    assert stats["mean_gap"] == pytest.approx(headline["mean_gap"])


def test_win_rate_does_not_depend_on_reserve_size(results):
    g = results["grid"]
    for trig, cells in g.groupby(g["trigger"].round(4)):
        assert cells["dip_win_rate"].nunique() == 1, trig


# ------------------------------------------------------------------- report


def test_markdown_has_the_caveats(results):
    text = dip.report.render_markdown(results)
    assert text.startswith("# Track 7")
    assert "non-overlapping" in text
    assert "Track 9" in text
    assert "size of the bet, not its odds" in text


def test_result_records(results):
    records = dip.report.result_records(results)
    keys = {r.key for r in records}
    assert {"track7.dip_win_rate", "track7.mean_gap", "track7.n_independent_20y"} <= keys
    assert all(r.provenance == "observed" for r in records)


def test_write_does_not_touch_committed_results(panel, tmp_path):
    from pathlib import Path

    published = Path("results/track7.json").read_bytes()
    path = dip.report.write(tmp_path / "reports", panel)
    assert Path("results/track7.json").read_bytes() == published
    assert (tmp_path / "results" / "track7.json").exists()
    assert path.read_text().startswith("# Track 7")


def test_the_odds_caveat_is_backed_by_track_9():
    """The report says track 9 does not support the win rate. Check it does not."""
    import json
    from pathlib import Path

    data = json.loads(Path("results/track9.json").read_text())
    assert data["track9.dip_win_rate_ci_high"]["value"] > 0.5
    assert data["track9.dip_mean_gap_ci_high"]["value"] < 0

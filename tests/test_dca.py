"""Track 3: dollar-cost averaging against a lump sum.

The simulation tests run on synthetic series and need no data. The headline
tests pin the published numbers on the shared panel, so a change that moves
them has to say so.
"""

import numpy as np
import pandas as pd
import pytest

from luckycentury.tracks import cash, dca


def _random(n=240, seed=0):
    rng = np.random.default_rng(seed)
    return rng.normal(0.006, 0.045, n), rng.normal(0.001, 0.003, n)


# ------------------------------------------------------------ shared helpers


def test_window_matrix_rows_are_consecutive_slices():
    m = cash.window_matrix(np.arange(6.0), 3)
    assert m.shape == (4, 3)
    assert list(m[2]) == [2.0, 3.0, 4.0]


def test_window_matrix_rejects_bad_horizons():
    with pytest.raises(ValueError, match="positive"):
        cash.window_matrix(np.arange(5.0), 0)
    with pytest.raises(ValueError, match="at least"):
        cash.window_matrix(np.arange(5.0), 6)


def test_idle_cash_modes():
    bills = np.array([0.01, -0.02])
    assert list(cash.idle_cash_returns(bills, "bills")) == [0.01, -0.02]
    assert list(cash.idle_cash_returns(bills, "zero")) == [0.0, 0.0]
    with pytest.raises(ValueError):
        cash.idle_cash_returns(bills, "gold")


def test_idle_cash_returns_a_copy():
    bills = np.array([0.01])
    out = cash.idle_cash_returns(bills, "bills")
    out[0] = 9.0
    assert bills[0] == 0.01


# ---------------------------------------------------------------- the arms


def test_dca_over_one_month_is_a_lump_sum():
    eq, bl = _random()
    eq_w, cash_w = cash.window_matrix(eq, 120), cash.window_matrix(bl, 120)
    one, share = dca.dca_terminal(eq_w, cash_w, 1)
    assert one == pytest.approx(dca.lump_sum_terminal(eq_w), rel=1e-12)
    assert share == pytest.approx(np.ones(len(one)))


def test_vectorized_dca_matches_the_plain_loop():
    eq, bl = _random(seed=3)
    h = 120
    eq_w, cash_w = cash.window_matrix(eq, h), cash.window_matrix(bl, h)
    for months in (1, 6, 12, 36, h):
        fast, _ = dca.dca_terminal(eq_w, cash_w, months)
        slow = [dca.dca_terminal_scalar(eq_w[i], cash_w[i], months) for i in range(len(eq_w))]
        assert fast == pytest.approx(np.array(slow), rel=1e-12)


def test_dca_is_fully_invested_after_the_phase_in():
    """No cash is left over, even when bills lose money in real terms."""
    eq = np.zeros(24)
    bl = np.full(24, -0.01)
    terminal, share = dca.dca_terminal(eq[None, :], bl[None, :], 12)
    # every installment is invested before any further loss, so the account is
    # exactly what was invested: the losses on cash while waiting, and no more
    expected = dca.dca_terminal_scalar(eq, bl, 12)
    assert terminal[0] == pytest.approx(expected)
    assert expected < 1.0
    assert 0.5 < share[0] < 1.0


def test_flat_markets_make_the_arms_equal():
    flat = np.zeros((3, 60))
    lump = dca.lump_sum_terminal(flat)
    phased, _ = dca.dca_terminal(flat, flat, 12)
    assert lump == pytest.approx(phased)


def test_a_crash_after_the_start_favours_dca():
    eq = np.zeros(24)
    eq[0] = -0.40
    bl = np.zeros(24)
    lump = dca.lump_sum_terminal(eq[None, :])[0]
    phased, _ = dca.dca_terminal(eq[None, :], bl[None, :], 12)
    assert phased[0] > lump


def test_dca_validation():
    w = np.zeros((2, 10))
    with pytest.raises(ValueError, match="same shape"):
        dca.dca_terminal(w, np.zeros((2, 9)), 3)
    with pytest.raises(ValueError, match="between 1 and the horizon"):
        dca.dca_terminal(w, w, 0)
    with pytest.raises(ValueError, match="between 1 and the horizon"):
        dca.dca_terminal(w, w, 11)
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        dca.static_mix_terminal(w, w, 1.5)


def test_static_mix_end_points():
    eq, bl = _random(seed=5)
    eq_w, cash_w = cash.window_matrix(eq, 60), cash.window_matrix(bl, 60)
    assert dca.static_mix_terminal(eq_w, cash_w, 1.0) == pytest.approx(dca.lump_sum_terminal(eq_w))
    assert dca.static_mix_terminal(eq_w, cash_w, 0.0) == pytest.approx(np.prod(1 + cash_w, axis=1))


def test_matched_weight_reproduces_the_target_spread():
    eq, bl = _random(n=600, seed=7)
    eq_w, cash_w = cash.window_matrix(eq, 120), cash.window_matrix(bl, 120)
    phased, _ = dca.dca_terminal(eq_w, cash_w, 12)
    target = float(np.std(phased, ddof=1))
    w = dca.matched_dispersion_weight(eq_w, cash_w, target)
    assert 0.0 < w < 1.0
    got = float(np.std(dca.static_mix_terminal(eq_w, cash_w, w), ddof=1))
    assert got == pytest.approx(target, rel=1e-4)


def test_matched_weight_clamps_at_the_ends():
    eq, bl = _random(n=300, seed=8)
    eq_w, cash_w = cash.window_matrix(eq, 60), cash.window_matrix(bl, 60)
    assert dca.matched_dispersion_weight(eq_w, cash_w, 0.0) == 0.0
    assert dca.matched_dispersion_weight(eq_w, cash_w, 1e9) == 1.0


def test_compare_is_internally_consistent():
    eq, bl = _random(n=400, seed=9)
    s = dca.compare(eq, bl, 12, horizon_years=10)
    assert 0.0 <= s["ls_win_rate"] <= 1.0
    assert s["n_windows"] == 400 - 120 + 1
    assert s["std_reduction"] == pytest.approx(1 - s["dca_std"] / s["ls_std"])
    assert s["matched_std"] == pytest.approx(s["dca_std"], rel=1e-4)


def test_zero_cash_credit_only_helps_the_lump_sum():
    eq, bl = _random(n=400, seed=10)
    bl = np.abs(bl)  # positive real bill returns
    bills = dca.compare(eq, bl, 12, horizon_years=10, matched=False)
    zero = dca.compare(eq, bl, 12, horizon_years=10, idle_cash="zero", matched=False)
    assert zero["mean_gap"] > bills["mean_gap"]


# ------------------------------------------------------- the published numbers


@pytest.fixture(scope="module")
def results(panel):
    return dca.report.build_results(panel)


@pytest.fixture(scope="module")
def headline(results):
    return dca.report.headline(results)


def test_headline_lump_sum_wins_about_64_percent(headline):
    assert headline["ls_win_rate"] == pytest.approx(0.6374, abs=0.0005)


def test_headline_mean_gap(headline):
    assert headline["mean_gap"] == pytest.approx(0.0248, abs=0.0002)


def test_headline_overlap_accounting(headline):
    assert headline["n_independent_windows"] == 15
    assert headline["n_windows"] == 1710


def test_mean_and_spread_cuts_track_the_equity_share(headline):
    """Both effects come from holding less equity, at roughly its price."""
    equity_gap = 1 - headline["dca_avg_equity_share"]
    assert 0 < headline["mean_reduction"] < equity_gap
    assert 0 < headline["std_reduction"] < equity_gap


def test_headline_matched_gap_is_small_and_shrinks_after_1926(headline):
    assert -0.02 < headline["dca_vs_matched_mean_gap"] < 0
    assert abs(headline["crsp_matched_gap"]) < abs(headline["dca_vs_matched_mean_gap"])


def test_crediting_cash_shrinks_the_gap(headline):
    assert headline["cash_credit_shift"] > 0
    assert headline["zero_mean_gap"] > headline["mean_gap"]


def test_longer_phase_ins_cost_more(results):
    b = results["sweep"]
    b = b[b["idle_cash"] == "bills"].sort_values("dca_months")
    assert b["mean_gap"].is_monotonic_increasing


def test_every_sweep_row_carries_overlap_accounting(results):
    for key in ("sweep", "post1915", "shiller_1926", "crsp"):
        frame = results[key]
        assert {"n_independent_windows", "overlap_ratio"} <= set(frame.columns)
        assert (frame["n_independent_windows"] >= 1).all()


def test_crsp_and_shiller_agree_on_the_same_months(results):
    sh = dca.report._row(results["shiller_1926"], 12)
    cr = dca.report._row(results["crsp"], 12)
    assert sh["mean_gap"] == pytest.approx(cr["mean_gap"], abs=0.005)


def test_headline_statistics_match_the_report(panel, headline):
    frame = dca.aligned(panel)
    stats = dca.headline_statistics(frame["equity"].to_numpy(), frame["bills"].to_numpy())
    assert stats["ls_win_rate"] == pytest.approx(headline["ls_win_rate"])
    assert stats["mean_gap"] == pytest.approx(headline["mean_gap"])
    assert stats["dca_vs_matched_mean_gap"] == pytest.approx(headline["dca_vs_matched_mean_gap"])


# ------------------------------------------------------------------- report


def test_markdown_carries_the_caveats_and_the_withdrawal(results):
    text = dca.report.render_markdown(results)
    assert text.startswith("# Track 3")
    assert "non-overlapping" in text
    assert "Track 9" in text
    # the withdrawn reading lives only in a blockquote
    for line in text.splitlines():
        if "worse way to hold" in line:
            assert line.startswith(">")


def test_result_records_have_provenance(results):
    records = dca.report.result_records(results)
    keys = {r.key for r in records}
    assert "track3.ls_win_rate_12m" in keys and "track3.mean_gap_12m" in keys
    assert all(r.provenance == "observed" for r in records)


def test_write_does_not_touch_committed_results(panel, tmp_path):
    from pathlib import Path

    published = Path("results/track3.json").read_bytes()
    path = dca.report.write(tmp_path / "reports", panel)
    assert Path("results/track3.json").read_bytes() == published
    assert (tmp_path / "results" / "track3.json").exists()
    assert path.read_text().startswith("# Track 3")


def test_the_withdrawal_is_backed_by_track_9():
    """Track 3's blockquote says track 9's interval contains zero. Check it does."""
    import json
    from pathlib import Path

    data = json.loads(Path("results/track9.json").read_text())
    lo = data["track9.dca_matched_gap_ci_low"]["value"]
    hi = data["track9.dca_matched_gap_ci_high"]["value"]
    assert lo < 0 < hi


def test_sweep_returns_a_frame(panel):
    out = dca.sweep(panel, dca_months=(12,), idle_cash_modes=("bills",))
    assert isinstance(out, pd.DataFrame) and len(out) == 1

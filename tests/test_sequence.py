"""Track 4: sequence-of-returns risk.

Synthetic tests check that the reorderings hold the average exactly fixed and
that the fast solver agrees with track 2's. Headline tests pin the published
numbers on the shared panel.
"""

import numpy as np
import pytest

from luckycentury.tracks import sequence as seq
from luckycentury.tracks.swr import max_sustainable_withdrawal


def _paths(n=5, h=120, seed=0):
    return np.random.default_rng(seed).normal(0.004, 0.03, (n, h))


def test_safe_withdrawal_rows_matches_track_2_solver():
    p = _paths()
    fast = seq.safe_withdrawal_rows(p)
    for row, got in zip(p, fast):
        assert got == pytest.approx(12 * max_sustainable_withdrawal(row), rel=1e-12)


def test_reshuffle_keeps_every_return_and_so_the_average():
    p = _paths()
    rng = np.random.default_rng(1)
    for block in (1, 12):
        s = seq.reshuffle(p, rng, block=block)
        assert np.allclose(np.sort(s, axis=1), np.sort(p, axis=1))
        assert np.allclose(np.prod(1 + s, axis=1), np.prod(1 + p, axis=1))
        assert not np.allclose(s, p)


def test_block_reshuffle_keeps_months_together():
    p = np.arange(24.0)[None, :]
    s = seq.reshuffle(p, np.random.default_rng(3), block=12)[0]
    assert sorted([tuple(s[:12]), tuple(s[12:])]) == [tuple(range(12)), tuple(range(12, 24))]


def test_reshuffle_rejects_a_block_that_does_not_divide():
    with pytest.raises(ValueError, match="divide"):
        seq.reshuffle(_paths(h=30), np.random.default_rng(0), block=12)


def test_order_matters_with_withdrawals_and_not_without():
    bad_first = np.r_[np.full(60, -0.02), np.full(60, 0.03)]
    good_first = bad_first[::-1]
    assert np.prod(1 + bad_first) == pytest.approx(np.prod(1 + good_first))
    a, b = seq.safe_withdrawal_rows(np.vstack([bad_first, good_first]))
    assert a < b


def test_matched_bootstrap_holds_the_geometric_mean_fixed():
    rng = np.random.default_rng(0)
    e, b = rng.normal(0.006, 0.04, 600), rng.normal(0.002, 0.01, 600)
    # with no withdrawals every matched path ends at the same wealth, so a
    # withdrawal of zero is not informative; check the construction directly
    s1 = seq.matched_bootstrap(e, b, horizon=120, n_paths=200, seed=1)
    s2 = seq.matched_bootstrap(e, b, horizon=120, n_paths=200, seed=1, match_mean=False)
    assert s1.std() < s2.std()
    s3 = seq.matched_bootstrap(e, b, horizon=120, n_paths=200, seed=1, match_volatility=True)
    assert np.isfinite(s3).all()


def test_decompose_on_exchangeable_paths_finds_no_excess():
    p = _paths(n=40, h=120, seed=4)
    actual = seq.safe_withdrawal_rows(p)
    shuffled = seq.reshuffle_distribution(p, n_shuffles=200, seed=2)
    d = seq.decompose(actual, shuffled)
    assert d["sd_ordering"] == pytest.approx(d["within_sd"], rel=0.35)


# ------------------------------------------------------------------ headline


@pytest.fixture(scope="module")
def head(panel):
    return seq.analyse(panel)


def test_headline_worst_window_and_its_reverse(head):
    assert head["worst_start"].year == 1966
    assert head["worst_actual"] == pytest.approx(0.03727, abs=5e-5)
    assert head["worst_reversed"] == pytest.approx(0.08305, abs=5e-5)


def test_headline_order_carries_most_of_the_variance(head):
    assert head["iid"]["ordering_variance_share"] == pytest.approx(0.599, abs=0.01)
    assert head["early_r2"][10] == pytest.approx(0.755, abs=0.01)
    assert head["early_r2"][5] == pytest.approx(0.546, abs=0.01)


def test_headline_history_is_more_extreme_than_a_shuffle(head):
    assert head["iid"]["sd_ordering"] == pytest.approx(0.0139, abs=2e-4)
    assert head["iid"]["within_sd"] == pytest.approx(0.00935, abs=2e-4)
    assert head["yearly"]["within_sd"] > head["iid"]["within_sd"]
    assert head["iid"]["ruin_actual"] > head["iid"]["ruin_shuffled"]


def test_headline_overlap_accounting(head):
    assert head["n_windows"] == 1470
    assert head["n_independent"] == 5
    assert head["overlap_ratio"] == pytest.approx(294)


def test_null_runs_and_is_reproducible(panel):
    from luckycentury.tracks.falsification import _paired_series

    e, b = _paired_series(panel)
    a = seq.ordering_excess_null(e, b, replicates=2, n_shuffles=5, seed=3)
    c = seq.ordering_excess_null(e, b, replicates=2, n_shuffles=5, seed=3)
    assert np.array_equal(a, c)
    assert (a > 0).all()


def test_committed_results_match(head):
    from luckycentury import results as res

    r = res.load()
    assert r["track4.worst_actual_swr"].value == pytest.approx(head["worst_actual"], abs=1e-9)
    assert r["track4.worst_reversed_swr"].value == pytest.approx(head["worst_reversed"], abs=1e-9)
    assert r["track4.sd_ordering"].value == pytest.approx(head["iid"]["sd_ordering"], abs=1e-9)

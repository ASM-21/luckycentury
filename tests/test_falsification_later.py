"""Track 9 against tracks 4, 6 and 8.

The fast statistics must agree with the tracks they stand in for, the verdict
rules must do what the module docstring says, and the committed verdicts are
pinned so a re-run that changes one fails here before it reaches the prose.
"""

import numpy as np
import pandas as pd
import pytest

from luckycentury.tracks import international as intl
from luckycentury.tracks import mortgage as mg
from luckycentury.tracks.falsification import BootstrapResult, later
from luckycentury.tracks.falsification.analysis import MECHANICAL, NOT_SUPPORTED, SURVIVES


def _res(values, observed=0.6):
    return BootstrapResult("x", observed, np.asarray(values, dtype=float), 1)


# ----------------------------------------------------------- verdict rules


def test_most_needs_the_whole_interval_above_one_half():
    above, straddle = _res(np.linspace(0.55, 0.9, 101)), _res(np.linspace(0.4, 0.9, 101))
    null_low = _res(np.linspace(0.3, 0.7, 101))
    assert later._most("c", "6", above, null_low, "", "").verdict == SURVIVES
    assert later._most("c", "6", above, above, "", "").verdict == MECHANICAL
    assert later._most("c", "6", straddle, null_low, "", "").verdict == NOT_SUPPORTED


def test_fewer_needs_the_whole_interval_below_one_half():
    below, straddle = _res(np.linspace(0.05, 0.45, 101)), _res(np.linspace(0.2, 0.6, 101))
    assert later._fewer("c", "6", below, straddle, "", "").verdict == SURVIVES
    assert later._fewer("c", "6", below, below, "", "").verdict == MECHANICAL
    assert later._fewer("c", "6", straddle, below, "", "").verdict == NOT_SUPPORTED


def test_bootstrap_rows_keeps_each_row_together_and_is_reproducible():
    data = np.column_stack([np.arange(50.0), np.arange(50.0) * 10])

    def stat(a):
        assert np.allclose(a[:, 1], a[:, 0] * 10)
        return {"m": float(a[:, 0].mean())}

    a = later.bootstrap_rows(data, stat, replicates=20, seed=3)
    b = later.bootstrap_rows(data, stat, replicates=20, seed=3)
    assert np.array_equal(a["m"].replicates, b["m"].replicates)
    assert a["m"].observed == pytest.approx(24.5)


# ------------------------------------------- fast statistics match the tracks


def test_international_statistics_match_track_8(panel, cache_dir):
    from luckycentury.sources import jst

    macro = jst.load_fx_gdp(cache_dir=cache_dir)
    f = intl.frame(panel, macro)
    fast = later.international_statistics(f[["us", "intl", "rf"]].to_numpy())
    slow20, slow30 = intl.rolling_summary(f, 20), intl.rolling_summary(f, 30)
    assert fast["better_20y"] == pytest.approx(slow20["blend_better"])
    assert fast["median_gain_20y"] == pytest.approx(slow20["median_delta"])
    assert fast["home_won_20y"] == pytest.approx(slow20["home_won"])
    assert fast["better_30y"] == pytest.approx(slow30["blend_better"])


def test_mortgage_statistics_match_track_6(panel, mortgage_csv, cache_dir):
    frame = mg.aligned(panel, cache_dir=cache_dir)
    fast = later.mortgage_statistics(later.mortgage_input(panel, cache_dir=cache_dir))
    assert fast["win_10y"] == pytest.approx(mg.run(frame, horizon_years=10)["invest_wins"].mean())
    assert fast["win_30y_taxed"] == pytest.approx(
        mg.run(frame, horizon_years=30, taxed=True)["invest_wins"].mean())


def test_sequence_statistics_track_track_4(panel):
    s = later.sequence_statistics(later.sequence_input(panel), seed=0)
    assert s["ordering_share"] == pytest.approx(0.60, abs=0.05)
    assert s["early_r2_10y"] == pytest.approx(0.755, abs=0.05)
    assert s["ordering_excess"] > 0


# ------------------------------------------------------------------- run


@pytest.fixture(scope="module")
def small(panel, mortgage_csv, cache_dir):
    return later.run(panel, replicates=40, cache_dir=cache_dir)


def test_every_claim_gets_a_verdict(small):
    claims = {v.claim for v in small.verdicts}
    assert claims == {later.T4_ORDER, later.T4_EARLY, later.T4_EXCESS, later.T6_WIN10,
                      later.T6_WIN30, later.T6_TAX, later.T6_BILLS, later.T8_BETTER,
                      later.T8_GAIN, later.T8_EX, later.T8_HOME}


def test_report_renders(small):
    text = later.render_markdown(small)
    assert "cannot be tested this way" in text
    assert "## Verdicts" in text


def test_write_never_touches_committed_results(tmp_path, panel, mortgage_csv, cache_dir):
    from luckycentury import results as res

    before = res.load()["track9.t6_win_10y_ci_low"].value
    later.write(tmp_path / "reports", panel, replicates=5, cache_dir=cache_dir)
    assert (tmp_path / "results" / "track9_later.json").exists()
    assert res.load()["track9.t6_win_10y_ci_low"].value == before


def test_committed_verdicts():
    """The verdicts the prose rests on. A re-run that moves one fails here."""
    from luckycentury import results as res

    r = res.load()
    assert r["track9.later_n_not_supported"].value == 9
    assert r["track9.t6_win_10y_ci_low"].value < 0.5 < r["track9.t6_win_10y_ci_high"].value
    assert r["track9.t8_better_20y_ci_low"].value < 0.5
    assert r["track9.t6_bills_win_10y_ci_high"].value < 0.5
    assert r["track9.t8_median_gain_20y_ci_low"].value < 0 < r["track9.t8_median_gain_20y_ci_high"].value
    assert r["track9.t4_ordering_share_ci_low"].value < 0.5
    assert r["track9.t4_excess_null_percentile"].value == pytest.approx(0.975)

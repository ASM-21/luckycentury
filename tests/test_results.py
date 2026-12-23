import json
from pathlib import Path

import pytest

from luckycentury import results as res


def test_round_trip(tmp_path):
    rs = [res.Result("a.x", 0.5, "observed", "a", "x"), res.Result("a.y", 2.0, "resampled", "a", "y")]
    res.write("a", rs, tmp_path)
    loaded = res.load(tmp_path)
    assert loaded["a.x"].value == 0.5
    assert loaded["a.y"].provenance == "resampled"


def test_unknown_provenance_is_rejected():
    with pytest.raises(ValueError, match="provenance"):
        res.Result("a.x", 1.0, "modeled", "a", "x")


def test_duplicate_keys_in_one_file_are_rejected(tmp_path):
    rs = [res.Result("a.x", 1.0, "observed", "a", "x")] * 2
    with pytest.raises(ValueError, match="duplicate"):
        res.write("a", rs, tmp_path)


def test_the_same_key_in_two_files_is_rejected(tmp_path):
    res.write("a", [res.Result("k", 1.0, "observed", "a", "")], tmp_path)
    res.write("b", [res.Result("k", 2.0, "observed", "b", "")], tmp_path)
    with pytest.raises(ValueError, match="more than one file"):
        res.load(tmp_path)


def test_citable_refuses_synthetic(tmp_path):
    res.write("a", [res.Result("a.t", -17.0, "synthetic", "a", "control")], tmp_path)
    with pytest.raises(res.NotCitableError):
        res.citable("a.t", tmp_path)


def test_citable_accepts_observed_and_resampled(tmp_path):
    res.write("a", [
        res.Result("a.o", 1.0, "observed", "a", ""),
        res.Result("a.r", 2.0, "resampled", "a", ""),
    ], tmp_path)
    assert res.citable("a.o", tmp_path).value == 1.0
    assert res.citable("a.r", tmp_path).value == 2.0


def test_citable_raises_on_a_missing_key(tmp_path):
    res.write("a", [], tmp_path)
    with pytest.raises(KeyError, match="run the track"):
        res.citable("nope", tmp_path)


def test_the_published_results_label_the_synthetic_control():
    """The one generated figure in the repo must be labelled as such."""
    data = json.loads(Path("results/track9.json").read_text(encoding="utf-8"))
    assert data["track9.control_matched_t"]["provenance"] == "synthetic"
    assert all(v["provenance"] != "synthetic" for k, v in data.items() if k != "track9.control_matched_t")


def test_report_writers_never_touch_the_committed_results(panel, tmp_path):
    """A report written to a temporary directory must keep its results there too.

    This failed once: track 9's writer defaulted to ./results, so the test suite
    silently replaced the published 400-replicate results with a 30-replicate run.
    """
    from pathlib import Path

    from luckycentury.tracks.swr import report as swr_report

    repo_results = Path("results") / "track2.json"
    before = repo_results.read_bytes()
    swr_report.write(tmp_path / "reports", panel)
    assert (tmp_path / "results" / "track2.json").exists()
    assert repo_results.read_bytes() == before

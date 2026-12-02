"""The prose guard. Every check is proved by injecting the failure it catches.

A guard that has never fired is an assumption, so each test below copies the
real repository into a temporary directory, breaks one thing, and confirms the
guard notices.
"""

import json
import shutil
from pathlib import Path

import pytest

from luckycentury import claims

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def repo(tmp_path):
    """A disposable copy of the prose and results."""
    for rel in claims.SCANNED:
        src = ROOT / rel
        if src.exists():
            dst = tmp_path / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, dst)
    shutil.copytree(ROOT / "results", tmp_path / "results")
    return tmp_path


def _edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text, f"{old!r} not in {path.name}; the test fixture is stale"
    path.write_text(text.replace(old, new, 1))


def test_the_live_repository_passes(repo):
    result = claims.check(repo)
    assert result.ok, result.render()
    assert len(result.files_checked) >= 10


# -------------------------------------------------------------- 1. figure drift


def test_a_changed_figure_in_the_prose_is_caught(repo):
    """Only one of several mentions is changed, so the correct figure still appears
    elsewhere in the file. A presence check alone would pass; the scan for
    unregistered percentages is what catches it."""
    _edit(repo / "README.md", "3.73%", "3.95%")
    result = claims.check(repo)
    assert any("'3.95%'" in d for d in result.drift)


def test_every_mention_changed_is_caught_as_drift(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text().replace("3.73%", "3.95%"))
    result = claims.check(repo)
    assert any("US worst case" in d for d in result.drift)


def test_a_changed_result_is_caught_even_when_the_prose_is_untouched(repo):
    """The other direction: a track is re-run, the number moves, nobody edits the README."""
    path = repo / "results" / "track2.json"
    data = json.loads(path.read_text())
    data["track2.worst_60_40"]["value"] = 0.0391
    path.write_text(json.dumps(data))
    result = claims.check(repo)
    assert any("should read '3.91%'" in d for d in result.drift)


def test_a_missing_results_file_is_caught(repo):
    (repo / "results" / "headline.json").unlink()
    result = claims.check(repo)
    assert any("results missing" in d for d in result.drift)


# ----------------------------------------------------------- 2. deleted caveats


def test_deleting_the_upper_bound_caveat_is_caught(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text().replace("upper bound", "estimate"))
    result = claims.check(repo)
    assert any("upper bound" in m for m in result.missing_caveats)


def test_deleting_the_literature_attribution_is_caught(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text().replace("Pfau (2010)", "earlier work"))
    result = claims.check(repo)
    assert any("Pfau (2010)" in m for m in result.missing_caveats)


def test_deleting_the_denmark_caveat_is_caught(repo):
    _edit(repo / "FINDINGS.md", "less than half a basis point", "a small margin")
    result = claims.check(repo)
    assert any("half a basis point" in m for m in result.missing_caveats)


# ------------------------------------------------- 3. overclaiming, blockquotes


def test_a_withdrawn_claim_outside_a_blockquote_is_caught(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\nThe 4% rule fails by 27 basis points.\n")
    result = claims.check(repo)
    assert any("27 basis points" in m for m in result.overclaims)


def test_the_same_claim_inside_a_blockquote_is_allowed(repo):
    """Blockquotes are where this repo records what it used to say and why it stopped."""
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\n> Withdrawn: it once said 27 basis points.\n")
    assert claims.check(repo).ok


def test_the_baseline_count_without_its_range_is_caught(repo):
    readme = repo / "README.md"
    readme.write_text(
        readme.read_text() + "\nA 4% withdrawal failed at least once in 15 of 16 countries.\n"
    )
    result = claims.check(repo)
    assert any("15 of 16" in m for m in result.overclaims)


def test_the_baseline_count_with_its_range_is_allowed(repo):
    readme = repo / "README.md"
    readme.write_text(
        readme.read_text()
        + "\nA 4% withdrawal failed at least once in 15 of 16 countries, 12 to 16 under resampling.\n"
    )
    assert claims.check(repo).ok


def test_a_discovery_claim_is_caught(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\nThis repository is the first to show it.\n")
    assert any("first" in m for m in claims.check(repo).overclaims)


def test_placeholders_are_caught_even_inside_a_blockquote(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\n> clone github.com/YOUR-USERNAME/x\n")
    assert any("YOUR-USERNAME" in m for m in claims.check(repo).overclaims)


def test_an_invented_repository_url_is_caught(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\nSee github.com/andrewjmoss/luckycentury.\n")
    assert not claims.check(repo).ok


# ------------------------------------------- 4. generated results in FINDINGS


def test_a_synthetic_figure_in_findings_is_refused(repo):
    findings = repo / "FINDINGS.md"
    findings.write_text(findings.read_text() + "\nThe control found t = -17.\n")
    result = claims.check(repo)
    assert result.not_citable


def test_a_registered_figure_whose_result_is_synthetic_is_refused(repo):
    path = repo / "results" / "track2.json"
    data = json.loads(path.read_text())
    data["track2.worst_60_40"]["provenance"] = "synthetic"
    path.write_text(json.dumps(data))
    result = claims.check(repo)
    assert any("track2.worst_60_40" in m for m in result.not_citable)


# ------------------------------------------------------------------- helpers


def test_formatters():
    assert claims.pct()(0.03727) == "3.73%"
    assert claims.pct(1)(0.9525) == "95.2%"
    assert claims.integer(1470) == "1,470"
    assert [claims.ordinal(n) for n in (1, 2, 3, 4, 11, 12, 13, 21)] == [
        "1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st",
    ]


def test_every_registered_figure_names_real_files():
    for fig in claims.FIGURES:
        for rel in fig.files:
            assert (ROOT / rel).exists(), rel


def test_allowed_scope_literals_are_not_flagged(repo):
    """Thresholds stated as scope are not results and need no registration."""
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\nRetirees drawing 3.5% to 4.5% were checked.\n")
    assert claims.check(repo).ok


# ------------------------------------------------------- tracks 4, 6 and 8


@pytest.mark.parametrize("track", ["track4", "track6", "track8"])
def test_every_new_figure_fires_when_its_result_moves(repo, track):
    """Each registered figure from the new tracks is checked one at a time: move
    its result and the guard must report drift for that figure."""
    figures = [f for f in claims.FIGURES if any(k.startswith(track + ".") for k in f.keys)]
    assert figures
    path = repo / "results" / f"{track}.json"
    original = path.read_text()
    for fig in figures:
        data = json.loads(original)
        key = fig.keys[0]
        v = data[key]["value"]
        data[key]["value"] = v + 0.37 if abs(v) < 1 else v + 1
        path.write_text(json.dumps(data))
        result = claims.check(repo)
        assert any(fig.label in d for d in result.drift), (fig.label, result.render())
    path.write_text(original)


def test_deleting_the_prepayment_caveat_is_caught(repo):
    _edit(repo / "FINDINGS.md", "cannot be ranked on averages", "are easy to rank")
    assert any("riskless" in m for m in claims.check(repo).missing_caveats)


def test_investing_always_wins_is_caught(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\nOn a mortgage, investing always wins.\n")
    assert any("1980" in m for m in claims.check(repo).overclaims)


def test_diversifying_abroad_always_pays_is_caught(repo):
    readme = repo / "README.md"
    readme.write_text(readme.read_text() + "\nHistory shows diversifying abroad always pays.\n")
    assert any("one era of five" in m for m in claims.check(repo).overclaims)

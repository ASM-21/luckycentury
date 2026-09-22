"""Tests for the claims check.

The claims check is the thing that stops a corrected result from surviving
somewhere else in the repo, so it needs to actually fire.
"""

import pytest

from pfl import claims


def test_repo_is_currently_clean(tmp_path):
    """The live repo must pass its own check."""
    result = claims.check(".", check_numbers=False)
    assert result.ok, result.render()
    assert len(result.files_checked) >= 6


def test_retracted_framing_is_caught(tmp_path):
    (tmp_path / "README.md").write_text(
        "The 4% rule survives the US record by about 27 basis points."
    )
    result = claims.check(tmp_path, check_numbers=False)
    assert not result.ok
    assert any("27 basis points" in h["match"] for h in result.retraction_hits)


def test_placeholders_are_caught(tmp_path):
    (tmp_path / "README.md").write_text("Clone from github.com/YOUR-USERNAME/x. TODO: fix.")
    result = claims.check(tmp_path, check_numbers=False)
    assert len(result.retraction_hits) >= 2


def test_a_sentence_that_performs_the_retraction_is_not_flagged(tmp_path):
    """Otherwise the report doing the correcting trips the check enforcing it."""
    (tmp_path / "README.md").write_text(
        "The conclusion that a 4% withdrawal fails by 27 basis points is not supportable."
    )
    result = claims.check(tmp_path, check_numbers=False)
    assert result.ok, result.render()


def test_negation_window_is_bounded(tmp_path):
    """A negation far away in the file must not launder a live claim."""
    filler = "x" * 900
    (tmp_path / "README.md").write_text(
        f"That claim is not supportable.\n{filler}\nThe 4% rule survives by 27 basis points."
    )
    result = claims.check(tmp_path, check_numbers=False)
    assert not result.ok


def test_headline_figure_must_travel_with_its_caveat(tmp_path):
    (tmp_path / "FINDINGS.md").write_text("The worst cohort sustained 3.73% at 60/40.")
    result = claims.check(tmp_path, check_numbers=False)
    assert result.pairing_misses
    assert result.pairing_misses[0]["file"] == "FINDINGS.md"


def test_headline_figure_with_its_caveat_passes(tmp_path):
    (tmp_path / "FINDINGS.md").write_text(
        "The worst cohort sustained 3.73%, with a track 9 interval of [2.07%, 4.67%]."
    )
    result = claims.check(tmp_path, check_numbers=False)
    assert not result.pairing_misses


def test_missing_files_are_skipped_not_errors(tmp_path):
    result = claims.check(tmp_path, check_numbers=False)
    assert result.ok
    assert result.files_checked == []


def test_pinned_numbers_match_what_the_code_computes(panel):
    """Catches a documented figure drifting away from its generator."""
    for pinned in claims.pinned_numbers(panel):
        assert abs(pinned.value - claims._parse(pinned.formatted)) <= pinned.tolerance, (
            f"{pinned.name}: docs say {pinned.formatted}, code says {pinned.value}"
        )


def test_number_drift_is_reported(panel, monkeypatch):
    """Force a drift and confirm the checker notices."""
    real = claims.pinned_numbers

    def fake(_panel=None):
        out = list(real(panel))
        out[0] = claims.PinnedNumber(out[0].name, 0.9, 0.0005, out[0].formatted, out[0].source)
        return out

    monkeypatch.setattr(claims, "pinned_numbers", fake)
    result = claims.check(".", panel=panel)
    assert result.number_drift
    assert "docs say" in result.render()


def test_parse_handles_the_documented_formats():
    assert claims._parse("3.73%") == pytest.approx(0.0373)
    assert claims._parse("15 of 16") == pytest.approx(15.0)
    assert claims._parse("42") == pytest.approx(42.0)


def test_render_is_readable_when_clean():
    result = claims.ClaimsResult(files_checked=["README.md"])
    assert "all clear" in result.render()

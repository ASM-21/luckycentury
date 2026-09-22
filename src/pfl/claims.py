"""Claims check: stop a corrected result from surviving somewhere else in the repo.

The failure mode this exists for is specific and this repo already hit it. Track 2
published a worst-case safe withdrawal rate of 3.73% and framed it as "the 4% rule
fails by 27 basis points". Track 9 later put a bootstrap interval of roughly
[2.1%, 4.7%] around that number, which makes the 27-basis-point framing
unsupportable. The track 9 report said so. The README, FINDINGS.md and the track 2
report went on repeating the retracted framing anyway, because nothing connected
them.

So: every number this repo publishes outside a report body is registered here,
along with any phrasing that has been retracted. ``pfl claims`` fails if a
retracted phrase reappears, if a headline number drifts from what the code now
computes, or if a precise-sounding figure is quoted without the uncertainty that
was later attached to it.

This is a text check, not a statistical one. It cannot tell you a claim is true.
It can tell you that two files in the same repo disagree, which is the more common
and more embarrassing problem.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

DOC_FILES = ["README.md", "FINDINGS.md", "ROADMAP.md", "TRACKS.md"]
REPORT_FILES = [
    "reports/track2_swr.md",
    "reports/track5_rebalancing.md",
    "reports/track9_falsification.md",
    "reports/validation.md",
]


@dataclass(frozen=True)
class Retraction:
    """A phrasing that was published and later withdrawn."""

    pattern: str
    reason: str
    retracted_by: str

    #: Words that mean the surrounding sentence is WITHDRAWING the claim rather
    #: than making it. Without this, the report that performs a retraction trips
    #: the check that enforces the retraction.
    NEGATIONS = (
        "not supportable",
        "not supported",
        "no longer",
        "does not hold",
        "is wrong",
        "retract",
        "withdrawn",
        "cannot distinguish",
    )

    def hits(self, text: str) -> list[str]:
        found = []
        for m in re.finditer(self.pattern, text, flags=re.IGNORECASE):
            window = text[max(0, m.start() - 200) : m.end() + 200].lower()
            if any(neg in window for neg in self.NEGATIONS):
                continue
            found.append(m.group(0))
        return found


@dataclass(frozen=True)
class Pairing:
    """A figure that must never appear without its caveat in the same file."""

    figure: str
    requires_any: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class PinnedNumber:
    """A published number and the code path that regenerates it."""

    name: str
    value: float
    tolerance: float
    formatted: str
    source: str


RETRACTIONS: tuple[Retraction, ...] = (
    Retraction(
        pattern=r"(survives|fails|holds)[^.]{0,40}\b27 basis points",
        reason=(
            "Implies the 27 bp gap between 3.73% and 4% is resolvable. Track 9's "
            "bootstrap interval on the worst case is roughly [2.1%, 4.7%], which "
            "cannot distinguish 3% from 4.5%, let alone 3.73% from 4.00%."
        ),
        retracted_by="track 9",
    ),
    Retraction(
        pattern=r"\b4% rule survives\b(?![^.]{0,80}interval)",
        reason=(
            "The point estimate clears 4% but the interval does not. State the "
            "interval alongside any survival claim."
        ),
        retracted_by="track 9",
    ),
    Retraction(
        pattern=r"machinery sees a rebalancing bonus when one is really there",
        reason=(
            "The original single-draw positive control had noise larger than its "
            "signal. The repeated, common-random-numbers version finds the harness "
            "does respond to injected mean reversion, but with the OPPOSITE sign."
        ),
        retracted_by="track 9 attack 4",
    ),
    Retraction(
        pattern=r"\bTODO\b|\bFIXME\b|YOUR-USERNAME|lorem ipsum|github\.com/(andrewjmoss|username|example)\b",
        reason=(
            "Leftover placeholder, or an invented repository URL. A guessed GitHub "
            "handle is worse than no link: it looks checkable and is not."
        ),
        retracted_by="housekeeping",
    ),
)

PAIRINGS: tuple[Pairing, ...] = (
    Pairing(
        figure=r"3\.73%",
        requires_any=("2.1%", "2.07%", "[2.1", "interval", "track 9"),
        reason=(
            "The worst-case safe withdrawal rate is the single most quotable number "
            "in this repo and the one track 9 most weakened. It never travels alone."
        ),
    ),
)


def pinned_numbers(panel: pd.DataFrame | None = None) -> list[PinnedNumber]:
    """Recompute the headline numbers the docs quote.

    Kept deliberately small. These are the figures that appear in the README and
    FINDINGS.md, where nothing else would catch them drifting.
    """
    from .panel import build_panel
    from .tracks import swr

    panel = build_panel() if panel is None else panel
    summary = swr.summarize(swr.sweep_allocations(panel)).set_index("allocation")
    world = swr.international.summarize_countries(swr.international.sweep_countries(panel))
    rank = swr.international.us_rank(world)

    return [
        PinnedNumber(
            "worst 60/40 safe withdrawal rate",
            float(summary.loc["60/40", "worst"]),
            0.0005,
            "3.73%",
            "pfl swr",
        ),
        PinnedNumber(
            "median 60/40 safe withdrawal rate",
            float(summary.loc["60/40", "median"]),
            0.0010,
            "6.26%",
            "pfl swr",
        ),
        PinnedNumber(
            "countries where 4% ever failed",
            float(rank["countries_where_4pct_ever_failed"]),
            0.0,
            "15 of 16",
            "pfl swr",
        ),
    ]


@dataclass
class ClaimsResult:
    retraction_hits: list[dict] = field(default_factory=list)
    pairing_misses: list[dict] = field(default_factory=list)
    number_drift: list[dict] = field(default_factory=list)
    files_checked: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.retraction_hits or self.pairing_misses or self.number_drift)

    def render(self) -> str:
        lines = [f"claims check over {len(self.files_checked)} files"]
        if self.ok:
            lines.append("  all clear")
            return "\n".join(lines)
        for hit in self.retraction_hits:
            lines.append(
                f"  RETRACTED  {hit['file']}: {hit['match']!r}\n"
                f"             withdrawn by {hit['retracted_by']}: {hit['reason']}"
            )
        for miss in self.pairing_misses:
            lines.append(
                f"  UNQUALIFIED {miss['file']}: quotes {miss['figure']} without any of "
                f"{list(miss['requires_any'])}\n             {miss['reason']}"
            )
        for drift in self.number_drift:
            lines.append(
                f"  DRIFT      {drift['name']}: docs say {drift['formatted']}, "
                f"{drift['source']} now computes {drift['computed']:.4%}"
            )
        return "\n".join(lines)


def check(
    root: Path | None = None,
    *,
    panel: pd.DataFrame | None = None,
    check_numbers: bool = True,
) -> ClaimsResult:
    root = Path(root or ".")
    result = ClaimsResult()

    for rel in DOC_FILES + REPORT_FILES:
        path = root / rel
        if not path.exists():
            continue
        result.files_checked.append(rel)
        text = path.read_text()

        for retraction in RETRACTIONS:
            for match in retraction.hits(text):
                result.retraction_hits.append(
                    {
                        "file": rel,
                        "match": match,
                        "reason": retraction.reason,
                        "retracted_by": retraction.retracted_by,
                    }
                )

        for pairing in PAIRINGS:
            if re.search(pairing.figure, text) and not any(
                token.lower() in text.lower() for token in pairing.requires_any
            ):
                result.pairing_misses.append(
                    {
                        "file": rel,
                        "figure": pairing.figure,
                        "requires_any": pairing.requires_any,
                        "reason": pairing.reason,
                    }
                )

    if check_numbers:
        for pinned in pinned_numbers(panel):
            if abs(pinned.value - _parse(pinned.formatted)) > pinned.tolerance:
                result.number_drift.append(
                    {
                        "name": pinned.name,
                        "formatted": pinned.formatted,
                        "computed": pinned.value,
                        "source": pinned.source,
                    }
                )
    return result


def _parse(formatted: str) -> float:
    """Turn a documented figure back into the number it claims."""
    if formatted.endswith("%"):
        return float(formatted.rstrip("%")) / 100.0
    if " of " in formatted:
        return float(formatted.split(" of ")[0])
    return float(formatted)

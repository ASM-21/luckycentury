"""Machine-readable results, the only place quoted figures may come from.

Every track writes its headline numbers here as JSON, one file per track, under
``results/``. The prose guard in :mod:`luckycentury.claims` reads these files, not
the code, and fails the build when a figure quoted in README.md or FINDINGS.md
no longer matches them.

Each value carries a provenance label:

``observed``
    A point estimate computed on the historical panel.
``resampled``
    Inference on the historical panel: a bootstrap interval, a null
    distribution. Citable as uncertainty about an observed quantity.
``synthetic``
    Computed on data this repo generated, such as the positive-control series
    in track 9. Useful for checking the machinery. Never a finding about
    markets, and :func:`citable` refuses to hand it to the findings page.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

RESULTS_DIR = Path("results")
PROVENANCES = ("observed", "resampled", "synthetic")
CITABLE = ("observed", "resampled")


@dataclass(frozen=True)
class Result:
    key: str
    value: float
    provenance: str
    track: str
    description: str

    def __post_init__(self) -> None:
        if self.provenance not in PROVENANCES:
            raise ValueError(
                f"{self.key}: provenance {self.provenance!r} not in {PROVENANCES}"
            )


class NotCitableError(ValueError):
    """Raised when generated results are requested for the findings page."""


def write(track: str, results: list[Result], out_dir: Path | None = None) -> Path:
    out_dir = Path(out_dir or RESULTS_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    keys = [r.key for r in results]
    if len(keys) != len(set(keys)):
        raise ValueError(f"duplicate result keys in {track}")
    path = out_dir / f"{track}.json"
    payload = {r.key: asdict(r) for r in results}
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path


def load(out_dir: Path | None = None) -> dict[str, Result]:
    out_dir = Path(out_dir or RESULTS_DIR)
    merged: dict[str, Result] = {}
    for path in sorted(out_dir.glob("*.json")):
        for key, raw in json.loads(path.read_text()).items():
            if key in merged:
                raise ValueError(f"result key {key!r} defined in more than one file")
            merged[key] = Result(**raw)
    return merged


def citable(key: str, out_dir: Path | None = None, *, results=None) -> Result:
    """Fetch a result for the findings page, refusing anything generated."""
    results = load(out_dir) if results is None else results
    if key not in results:
        raise KeyError(f"no result {key!r}; run the track that produces it first")
    r = results[key]
    if r.provenance not in CITABLE:
        raise NotCitableError(
            f"{key} has provenance {r.provenance!r}. Generated results check the "
            "machinery; they are not findings about markets and cannot be cited."
        )
    return r

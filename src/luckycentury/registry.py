"""Registry of upstream data files, with pinned hashes and license terms.

Every byte this repo reads comes from here. Each entry records the exact URL,
the sha256 of the file as of the pin date, the upstream license, and whether the
file may be redistributed inside this repository.

Every URL is pinned to an upstream COMMIT, not a branch. The first version of
this registry pointed at ``main``/``master`` and was broken within a month: the
datasets/s-and-p-500 mirror republishes its CSV on the first of every month, so
a fresh clone fetched a newer file and the sha256 guard refused it. The guard
worked, which is the only reason the drift was noticed rather than silently
moving every headline number. Commit-pinned URLs cannot drift.

Why fetch instead of vendor: two of the four sources are licensed
CC-BY-NC-SA-4.0 (non-commercial), which is incompatible with redistributing
them from an Apache-2.0 repo. Those are downloaded to a local cache at runtime
and never committed. See NOTICE.
"""

from __future__ import annotations

import hashlib
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path

PIN_DATE = "2026-08-09"  # hashes; URLs re-pinned to commits 2026-09-21

DEFAULT_CACHE = Path(
    os.environ.get("LUCKYCENTURY_DATA_DIR", Path.home() / ".cache" / "luckycentury")
)


@dataclass(frozen=True)
class Source:
    key: str
    filename: str
    url: str
    sha256: str
    upstream: str
    license: str
    redistributable: bool
    notes: str

    def path(self, cache_dir: Path | None = None) -> Path:
        return (cache_dir or DEFAULT_CACHE) / self.filename


SOURCES: dict[str, Source] = {
    "shiller_csv": Source(
        key="shiller_csv",
        filename="shiller_sp500_monthly.csv",
        url="https://raw.githubusercontent.com/datasets/s-and-p-500/6dd5b39e29b08ee94e1ba708634563f35c834889/data/data.csv",
        sha256="c46d7d5b379c681a7cad842821ea2cab8c58e8c0702d1319a9d09df5ab118876",
        upstream="Robert J. Shiller, Irrational Exuberance (online data), redistributed by datasets/s-and-p-500",
        license="ODC-PDDL-1.0 (public domain dedication asserted by the redistributor)",
        redistributable=True,
        notes=(
            "Monthly US S&P composite price, dividend, earnings, CPI and 10y yield from "
            "1871-01. Price is extended past 2023 from FRED but dividend/CPI are zero-filled "
            "there, so the parser truncates at the last fully populated month."
        ),
    ),
    "shiller_xls": Source(
        key="shiller_xls",
        filename="ie_data.xls",
        url="https://raw.githubusercontent.com/jamesplease/stock-market-data/174013f0b476960bbba4605760359778e4f6ea39/ie_data.xls",
        sha256="70522ff18c8fe3cf0c69c4126d7b6e716173ffae10d0c830f4a5e371155c18d0",
        upstream="Robert J. Shiller, ie_data.xls, mirrored by jamesplease/stock-market-data",
        license="No explicit statement upstream; Shiller distributes the file freely for research use",
        redistributable=False,
        notes=(
            "Used only as an independent check on the CSV mirror and, critically, as the "
            "reference for our constructed 10y bond total return series. Snapshot ends "
            "2023-04."
        ),
    ),
    "jst": Source(
        key="jst",
        filename="JSTdatasetR4.xlsx",
        url="https://raw.githubusercontent.com/Herold1989/MacroHistoryProjects/4e1a5320b40fcf0e1aa185b304ec79276813197e/JSTdatasetR4.xlsx",
        sha256="477adca111dcd8f8ac782e255a8d74b99f527612452b330e3993de5619759868",
        upstream="Jorda-Schularick-Taylor Macrohistory Database, release 4 (macrohistory.net)",
        license="CC-BY-NC-SA-4.0",
        redistributable=False,
        notes=(
            "Annual equity/bond/bill total returns and CPI for 17 advanced economies, "
            "1870-2016. This is the international and cash layer. Non-commercial license: "
            "not committed to this repo, downloaded at runtime."
        ),
    ),
    "goyal_welch": Source(
        key="goyal_welch",
        filename="PredictorData2024.xlsx",
        url=(
            "https://raw.githubusercontent.com/yashikaanand-123/"
            "equity-premium-predictability/b7692988e1f920a3a736b9cc8a5248c5026226bc/"
            "PredictorData2024.xlsx"
        ),
        sha256="c906783dd710c472d1d678432d678cbaf412ca842a802e2d0527757de451c304",
        upstream=(
            "Amit Goyal and Ivo Welch, predictor dataset accompanying 'A Comprehensive "
            "Look at the Empirical Performance of Equity Premium Prediction' (RFS 2008), "
            "2024 update"
        ),
        license="No explicit statement upstream; distributed by the authors for research use",
        redistributable=False,
        notes=(
            "Monthly US 1871-2024. Supplies the monthly risk-free return (Rfree, 1871-02 "
            "onward), an independently constructed month-end equity total return "
            "(CRSP_SPvw, 1926 onward), and a long-term government bond return (ltr). "
            "Closes three gaps the roadmap listed as open after the first build pass."
        ),
    ),
    "rore": Source(
        key="rore",
        filename="rore_public_main.parquet",
        url=(
            "https://raw.githubusercontent.com/FullerAndrew/rate_of_return_on_everything/"
            "29450d1b619f3aa9e62d0bb13e5285baa87de8a8/"
            "6389799/RORE_QJE_replication_v2/data/rore_public_main.parquet"
        ),
        sha256="3e12f8768d393c9d731c339d1f6a493263e448f498fbea9866bcb8139790b7f2",
        upstream=(
            "Jorda, Knoll, Kuvshinov, Schularick, Taylor, 'The Rate of Return on Everything, "
            "1870-2015', QJE 2019, replication package"
        ),
        license="CC-BY-NC-SA-4.0 (same family as JST)",
        redistributable=False,
        notes=(
            "Second, partially independent construction of the same annual return series. "
            "Used only for cross-source validation of the JST layer, never as a primary "
            "input, because the two share authors and underlying country sources."
        ),
    ),
    "mortgage30us": Source(
        key="mortgage30us",
        filename="MORTGAGE30US.csv",
        url=(
            "https://raw.githubusercontent.com/LinkedInLearning/"
            "advanced-power-bi-dax-language-formulas-and-calculations-5987068/"
            "c08ea7dd359f2e94e222401f9a773ecf78f6a179/MORTGAGE30US.csv"
        ),
        sha256="8fd60e8ece1ec23089dac1127db673d96557eecf652c918bc774ef9ae07c1652",
        upstream=(
            "Freddie Mac Primary Mortgage Market Survey, 30-year fixed rate, weekly, as "
            "published by FRED (series MORTGAGE30US), via LinkedInLearning/"
            "advanced-power-bi-dax-language-formulas-and-calculations-5987068"
        ),
        license="Freddie Mac copyright, reprinted by FRED with permission; no open licence",
        redistributable=False,
        notes=(
            "Weekly average 30-year fixed mortgage rate, 1971-04-02 to 2026-01-15. Track 6 "
            "only. fred.stlouisfed.org and freddiemac.com are unreachable from the build "
            "environment; this mirror was checked on 2026-11-30 against two independent "
            "copies of the same FRED series (validmind/validmind-library and "
            "nathandow4060/Real-Estate-ML-App-Team-10-), which agree with it on every "
            "overlapping week (2,718 and 2,860 weeks, maximum difference 0.00)."
        ),
    ),
}


class IntegrityError(RuntimeError):
    """Raised when a downloaded file does not match its pinned hash."""


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(
    key: str,
    *,
    cache_dir: Path | None = None,
    verify: bool = True,
    allow_stale: bool = True,
) -> Path:
    """Return a local path to a source file, downloading it if needed.

    ``allow_stale=True`` means a hash mismatch on an already-cached or freshly
    downloaded file is surfaced as a warning-shaped exception message only when
    ``verify`` is set. Upstream mirrors do get updated; the point of the pin is
    that a number moving is never silent.
    """
    src = SOURCES[key]
    cache = cache_dir or DEFAULT_CACHE
    cache.mkdir(parents=True, exist_ok=True)
    dest = src.path(cache)

    if not dest.exists():
        tmp = dest.with_suffix(dest.suffix + ".part")
        with urllib.request.urlopen(src.url, timeout=120) as resp, open(tmp, "wb") as fh:
            fh.write(resp.read())
        tmp.replace(dest)

    if verify:
        got = sha256_of(dest)
        if got != src.sha256:
            msg = (
                f"{src.filename} sha256 {got} does not match the value pinned on "
                f"{PIN_DATE} ({src.sha256}). Upstream may have refreshed the file. "
                "Re-run the validation report and update the pin deliberately."
            )
            if not allow_stale:
                raise IntegrityError(msg)
            raise IntegrityError(msg)
    return dest


def license_table() -> str:
    """Markdown table of sources and their terms, embedded in NOTICE and reports."""
    lines = [
        "| key | upstream | license | redistributable |",
        "| --- | --- | --- | --- |",
    ]
    for s in SOURCES.values():
        lines.append(
            f"| `{s.key}` | {s.upstream} | {s.license} | {'yes' if s.redistributable else 'no'} |"
        )
    return "\n".join(lines)

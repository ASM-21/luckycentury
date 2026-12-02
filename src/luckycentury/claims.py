"""Prose guard: the build fails when the writing and the results disagree.

Four checks, each verified by a test that injects the failure it claims to catch
(``tests/test_claims.py``). A guard that has never fired is an assumption.

1. FIGURE DRIFT. Every number quoted in README.md and FINDINGS.md is registered
   below against a key in ``results/*.json``. The check formats the current
   result and requires that exact string to appear in the file. If a track is
   re-run and a number moves, the prose no longer contains it and the build
   fails until someone rewrites the sentence.

2. DELETED CAVEATS. Some sentences exist only to limit a claim: the bootstrap
   interval next to the 3.73% figure, the count of independent windows, the
   statement that international numbers are upper bounds. They are registered
   as required and the build fails if one disappears.

3. OVERCLAIMING OUTSIDE A SCOPED BLOCKQUOTE. Phrasings that have been withdrawn,
   or that claim more than the evidence can carry, may appear only inside a
   Markdown blockquote (a line starting with ``>``), which is where this repo
   records what it used to say and why it stopped. Anywhere else they fail.

4. GENERATED RESULTS IN THE FINDINGS. FINDINGS.md may quote only results whose
   provenance is ``observed`` or ``resampled``. A figure computed on synthetic
   data fails the build even if it is correct.

Placeholders (TODO, YOUR-USERNAME, invented repository URLs) are caught as a
special case of 3 with no blockquote exemption.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import results as res

SCANNED = [
    "README.md",
    "FINDINGS.md",
    "LITERATURE.md",
    "BLOCKERS.md",
    "CONTRIBUTING.md",
    "ROADMAP.md",
    "TRACKS.md",
    "reports/track2_swr.md",
    "reports/track3_dca.md",
    "reports/track5_rebalancing.md",
    "reports/track7_dip.md",
    "reports/track9_falsification.md",
    "reports/track4_sequence.md",
    "reports/track6_mortgage.md",
    "reports/track8_international.md",
    "reports/track9_later_tracks.md",
    "reports/headline_attack.md",
]


def pct(d: int = 2) -> Callable[[float], str]:
    return lambda v: f"{v * 100:.{d}f}%"


def integer(v: float) -> str:
    return f"{int(round(v)):,}"


def ordinal(v: float) -> str:
    n = int(round(v))
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


@dataclass(frozen=True)
class Figure:
    """A quoted number: which result it comes from and which files quote it."""

    keys: tuple[str, ...]
    render: Callable[..., str]
    files: tuple[str, ...]
    label: str

    def text(self, values: list[float]) -> str:
        return self.render(*values)


FIGURES: tuple[Figure, ...] = (
    Figure(("track2.worst_60_40",), pct(), ("README.md", "FINDINGS.md"), "US worst case"),
    Figure(
        ("track9.worst_ci_low", "track9.worst_ci_high"),
        lambda a, b: f"[{a * 100:.2f}%, {b * 100:.2f}%]",
        ("README.md", "FINDINGS.md"),
        "bootstrap interval on the US worst case",
    ),
    Figure(("track2.median_60_40",), pct(), ("FINDINGS.md",), "US median"),
    Figure(
        ("track9.median_ci_low", "track9.median_ci_high"),
        lambda a, b: f"[{a * 100:.2f}%, {b * 100:.2f}%]",
        ("FINDINGS.md",),
        "bootstrap interval on the US median",
    ),
    Figure(("track2.worst_start_year",), lambda v: str(int(v)), ("README.md", "FINDINGS.md"), "worst cohort year"),
    Figure(("track2.n_independent_30y",), lambda v: f"{int(v)} non-overlapping", ("README.md", "FINDINGS.md"),
           "independent windows"),
    Figure(("track2.n_overlapping_30y",), integer, ("README.md", "FINDINGS.md"), "overlapping windows"),
    Figure(
        ("headline.baseline_n_fail", "headline.baseline_n_countries"),
        lambda a, b: f"{int(a)} of {int(b)}",
        ("README.md", "FINDINGS.md"),
        "baseline failing count",
    ),
    Figure(("headline.n_configs",), integer, ("README.md", "FINDINGS.md"), "configurations swept"),
    Figure(("headline.share_configs_majority_fail",), pct(1), ("README.md", "FINDINGS.md"),
           "share of configurations with a failing majority"),
    Figure(
        ("headline.boot_fail_ci_low", "headline.boot_fail_ci_high"),
        lambda a, b: f"{int(a)} to {int(b)}",
        ("README.md", "FINDINGS.md"),
        "bootstrap range on the failing count",
    ),
    Figure(("headline.us_rank_worst",), ordinal, ("README.md", "FINDINGS.md"), "worst US rank"),
    Figure(("headline.share_configs_us_fails",), pct(0), ("FINDINGS.md",), "share of configs where the US fails"),
    Figure(("headline.denmark_floor",), pct(3), ("FINDINGS.md",), "Denmark's floor"),
    Figure(("track2.us_annual_floor",), pct(), ("FINDINGS.md",), "US floor, annual layer"),
    Figure(("track2.median_country_floor",), pct(), ("FINDINGS.md",), "median country floor"),
    Figure(("track2.france_floor",), pct(), ("FINDINGS.md",), "France's floor"),
    Figure(("track9.alt_basis_worst",), pct(), ("FINDINGS.md",), "US worst case, CRSP basis"),
    Figure(("track2.share_below_4pct",), pct(1), ("FINDINGS.md",), "share of US start months where 4% failed"),
    Figure(("track3.ls_win_rate_12m",), pct(1), ("README.md", "FINDINGS.md"),
           "share of start months where a lump sum beat 12-month DCA"),
    Figure(("track3.mean_gap_12m",), pct(2), ("README.md", "FINDINGS.md"), "lump sum's mean lead over 12-month DCA"),
    Figure(("track3.std_reduction_12m",), pct(2), ("FINDINGS.md",), "DCA's cut in the spread of outcomes"),
    Figure(("track3.n_independent_10y",), lambda v: f"{int(v)} non-overlapping 10-year", ("FINDINGS.md",),
           "independent 10-year windows"),
    Figure(
        ("track9.dca_matched_gap_ci_low", "track9.dca_matched_gap_ci_high"),
        lambda a, b: f"[{a * 100:+.2f}%, {b * 100:+.2f}%]",
        ("FINDINGS.md",),
        "bootstrap interval on DCA against a same-spread mix",
    ),
    Figure(("track7.mean_gap",), lambda v: f"{abs(v) * 100:.2f}%", ("README.md", "FINDINGS.md"),
           "dip-buyer's mean shortfall"),
    Figure(("track7.dip_win_rate",), pct(1), ("FINDINGS.md",), "dip-buyer's win rate"),
    Figure(("track7.n_independent_20y",), lambda v: f"{int(v)} non-overlapping 20-year", ("FINDINGS.md",),
           "independent 20-year windows"),
    Figure(
        ("track9.dip_mean_gap_ci_low", "track9.dip_mean_gap_ci_high"),
        lambda a, b: f"[{a * 100:+.2f}%, {b * 100:+.2f}%]",
        ("FINDINGS.md",),
        "bootstrap interval on the dip-buyer's mean gap",
    ),
    Figure(
        ("track9.dip_win_rate_ci_low", "track9.dip_win_rate_ci_high"),
        lambda a, b: f"{a * 100:.0f}% to {b * 100:.0f}%",
        ("README.md", "FINDINGS.md"),
        "bootstrap interval on the dip-buyer's win rate",
    ),
    Figure(("track4.worst_actual_swr",), pct(), ("README.md", "FINDINGS.md"), "1966 window as it happened"),
    Figure(("track4.worst_reversed_swr",), pct(), ("README.md", "FINDINGS.md"), "1966 window in reverse order"),
    Figure(("track4.worst_median_swr",), pct(), ("FINDINGS.md",), "1966 window at the median reordering"),
    Figure(("track4.ordering_variance_share",), lambda v: f"{v * 100:.0f}% of the variance", ("README.md", "FINDINGS.md"),
           "ordering's share of the variance in safe withdrawal rates"),
    Figure(("track4.early_r2_10y",), lambda v: f"explains {v * 100:.0f}%", ("FINDINGS.md",),
           "first 10 years' share of the ordering effect"),
    Figure(("track4.null_p_iid",), lambda v: "none of 100" if v == 0 else f"{v * 100:.0f} of 100", ("FINDINGS.md",),
           "memoryless null records reaching history's ordering spread"),
    Figure(("track4.null_p_block",), lambda v: f"{v * 100:.0f} of 100 records", ("FINDINGS.md",),
           "year-block null records reaching history's ordering spread"),
    Figure(("track4.n_independent_30y",), lambda v: f"{int(v)} non-overlapping 30-year", ("FINDINGS.md",),
           "independent 30-year windows behind track 4"),
    Figure(("track6.invest_win_rate_10y",), lambda v: f"{v * 100:.0f}% of", ("README.md", "FINDINGS.md"),
           "10-year starts where investing beat prepaying"),
    Figure(("track6.invest_win_rate_30y",), lambda v: f"term in {v * 100:.0f}%", ("FINDINGS.md",),
           "full-term starts where investing beat prepaying"),
    Figure(("track6.invest_win_rate_30y_taxed",), lambda v: f"share to {v * 100:.0f}%", ("FINDINGS.md",),
           "full-term win rate with the tax sensitivity"),
    Figure(("track6.bills_win_rate_10y",), lambda v: f"in {v * 100:.0f}% of 10-year", ("FINDINGS.md",),
           "10-year starts where bills beat prepaying"),
    Figure(("track6.n_independent_10y",), lambda v: f"{int(v)} non-overlapping windows", ("FINDINGS.md",),
           "independent 10-year windows behind track 6"),
    Figure(("track6.n_independent_30y",), lambda v: f"{int(v)} non-overlapping history", ("FINDINGS.md",),
           "independent 30-year windows behind track 6"),
    Figure(("track8.blend_better_20y",), lambda v: f"{v * 100:.0f}% of 20-year windows", ("README.md", "FINDINGS.md"),
           "20-year windows where 40% abroad raised the Sharpe ratio"),
    Figure(("track8.blend_better_20y_ex_deu_jpn",), lambda v: f"share falls to {v * 100:.0f}%", ("FINDINGS.md",),
           "the same without Germany and Japan"),
    Figure(("track8.median_delta_20y",), lambda v: f"median of {v:.2f}", ("FINDINGS.md",), "median Sharpe gain"),
    Figure(("track8.home_won_20y",), lambda v: f"basket in {v * 100:.0f}% of", ("FINDINGS.md",),
           "20-year windows where the US out-returned the basket"),
    Figure(("track8.home_won_20y_ex_deu_jpn",), lambda v: f"({v * 100:.0f}% once", ("FINDINGS.md",),
           "the same without Germany and Japan"),
    Figure(("track8.corr_since_2000",), lambda v: f"is {v:.2f} and the blend", ("FINDINGS.md",),
           "US-international correlation since 2000"),
    Figure(("track8.n_eras_surviving",),
           lambda v: f"only {('no', 'one', 'two', 'three', 'four', 'five')[int(v)]} of five", ("README.md",),
           "eras whose interval excludes zero"),
    Figure(("track9.t4_ordering_share_ci_low", "track9.t4_ordering_share_ci_high"), lambda a, b: f"{a * 100:.0f}% to {b * 100:.0f}%",
           ("README.md", "FINDINGS.md"), "track 9 interval on ordering's share of the variance"),
    Figure(("track9.t4_early_r2_10y_ci_low", "track9.t4_early_r2_10y_ci_high"), lambda a, b: f"{a * 100:.0f}% to {b * 100:.0f}%",
           ("FINDINGS.md",), "track 9 interval on the first decade's share"),
    Figure(("track9.t4_excess_null_percentile",), lambda v: f"{v * 100:.1f}th percentile", ("FINDINGS.md",),
           "history's ordering excess in track 9's iid null"),
    Figure(("track9.t6_win_10y_ci_low", "track9.t6_win_10y_ci_high"), lambda a, b: f"{a * 100:.0f}% to {b * 100:.0f}%",
           ("README.md", "FINDINGS.md"), "track 9 interval on the 10-year investing share"),
    Figure(("track9.t6_win_30y_ci_low", "track9.t6_win_30y_ci_high"), lambda a, b: f"{a * 100:.0f}% to {b * 100:.0f}%",
           ("FINDINGS.md",), "track 9 interval on the full-term investing share"),
    Figure(("track9.t6_alt_basis_win_30y_taxed",), lambda v: f"{v * 100:.0f}% on CRSP", ("FINDINGS.md",),
           "taxed full-term share on CRSP month-end returns"),
    Figure(("track9.t8_better_20y_ci_low", "track9.t8_better_20y_ci_high"), lambda a, b: f"{a * 100:.0f}% to {b * 100:.0f}%",
           ("README.md", "FINDINGS.md"), "track 9 interval on the share of windows where 40% abroad helped"),
    Figure(("track9.t8_median_gain_20y_ci_low", "track9.t8_median_gain_20y_ci_high"),
           lambda a, b: f"{a:+.2f} to {b:+.2f}",
           ("FINDINGS.md",), "track 9 interval on the median Sharpe gain"),
    Figure(("track8.n_independent_20y",), lambda v: f"{int(v)} non-overlapping 20-year", ("FINDINGS.md",),
           "independent 20-year windows behind track 8"),
)


@dataclass(frozen=True)
class Caveat:
    file: str
    phrase: str
    why: str


REQUIRED_CAVEATS: tuple[Caveat, ...] = (
    Caveat("README.md", "non-overlapping", "the independent-window count must travel with every distribution"),
    Caveat("README.md", "upper bound", "international numbers omit the wartime windows"),
    Caveat("README.md", "Pfau (2010)", "the international result is a replication, and must say of what"),
    Caveat("FINDINGS.md", "Scope:", "every numbered finding carries its scope conditions"),
    Caveat("FINDINGS.md", "upper bound", "international numbers omit the wartime windows"),
    Caveat("FINDINGS.md", "less than half a basis point", "the 15-of-16 count hinges on Denmark"),
    Caveat("FINDINGS.md", "LITERATURE.md", "findings must point at what the literature already knew"),
    Caveat("reports/track2_swr.md", "track 9", "the 3.73% figure must point at its interval"),
    Caveat("reports/track3_dca.md", "non-overlapping", "the independent-window count must travel with every distribution"),
    Caveat("reports/track3_dca.md", "Track 9", "the headline must point at its interval"),
    Caveat("reports/track7_dip.md", "non-overlapping", "the independent-window count must travel with every distribution"),
    Caveat("reports/track7_dip.md", "Track 9", "the headline must point at its interval"),
    Caveat("reports/track4_sequence.md", "non-overlapping", "the independent-window count must travel with every distribution"),
    Caveat("reports/track4_sequence.md", "understates", "the single-month shuffle is not a neutral null"),
    Caveat("reports/track6_mortgage.md", "non-overlapping", "the independent-window count must travel with every distribution"),
    Caveat("reports/track6_mortgage.md", "guaranteed return", "prepaying is riskless and investing is not; the headline must say so"),
    Caveat("reports/track8_international.md", "non-overlapping", "the independent-window count must travel with every distribution"),
    Caveat("reports/track8_international.md", "upper bound", "the basket skips the worst wartime country-years"),
    Caveat("FINDINGS.md", "cannot be ranked on averages", "prepaying is riskless and investing is not"),
    Caveat("FINDINGS.md", "Without Germany and Japan", "the international result must show how much rests on two countries"),
    Caveat("reports/track4_sequence.md", "What track 9 adds", "the headline must point at its interval"),
    Caveat("reports/track6_mortgage.md", "What track 9 adds", "the headline must point at its interval"),
    Caveat("reports/track8_international.md", "What track 9 adds", "the headline must point at its interval"),
    Caveat("reports/track9_later_tracks.md", "cannot be tested this way",
           "the full-term mortgage split is one history and the bootstrap cannot test it"),
    Caveat("FINDINGS.md", "Withdrawn by track 9", "withdrawn claims stay on the page as quoted corrections"),
)


@dataclass(frozen=True)
class Overclaim:
    pattern: str
    reason: str
    blockquote_ok: bool = True


OVERCLAIMS: tuple[Overclaim, ...] = (
    Overclaim(r"\b27 basis points\b", "withdrawn by track 9: the interval cannot resolve 27 bp"),
    Overclaim(r"\b(survives|fails|holds) by \d", "a margin the bootstrap interval cannot resolve"),
    Overclaim(
        r"\bfailed at least once in 15 of (the )?16 countries\b"
        r"(?![^\n]{0,200}(range|configuration|of 400|12 to 16))",
        "the baseline count quoted without its range; Denmark clears 4% by under half a basis point",
    ),
    Overclaim(r"\b(we|this repo(sitory)?) (discovered|discovers|is the first)\b",
              "LITERATURE.md shows the core results were known; claim a replication, not a discovery"),
    Overclaim(r"machinery sees a rebalancing bonus when one is really there",
              "the single-draw control had noise larger than its signal"),
    Overclaim(r"\bDCA (is|was) an? (slightly )?(worse|less efficient|inefficient) way to hold less equity\b",
              "withdrawn by track 9: the interval on DCA against a same-spread static mix contains zero"),
    Overclaim(r"\bbuying the dip (loses|underperforms|trails) (in )?(most|the majority of)\b",
              "track 9's interval on the dip-buyer's win rate reaches one half; only the average cost holds"),
    Overclaim(r"\bmean reversion (helps|rewards|favou?rs|pays) (the )?dip[- ]buy",
              "real history sits well inside the iid null for the dip-buyer's gap"),
    Overclaim(r"(?<![\"'])\binvest(ing)?( the difference)? always (wins|beats|comes out ahead)\b",
              "track 6: every full-term loan from 1980 on favoured prepaying"),
    Overclaim(r"\b(diversifying|investing) abroad (always|reliably) (pays|wins|helps)\b",
              "track 8: the gain is distinguishable from zero in one era of five"),
    Overclaim(r"\bwon over 10\s+years more often than not\b",
              "track 9: the interval on the 10-year share reaches below one half"),
    Overclaim(r"\braised the Sharpe ratio in most\b",
              "track 9: the interval on the share of 20-year windows reaches below one half"),
    Overclaim(r"\btaxes flip the full-term answer\b",
              "track 9: the interval on the taxed full-term share reaches below one half"),
    Overclaim(r"\bordering accounts for most of the variance\b",
              "track 9: the interval on ordering's share reaches below one half"),
    Overclaim(r"\bTODO\b|\bFIXME\b|YOUR-USERNAME|lorem ipsum|github\.com/(andrewjmoss|username|example)\b",
              "placeholder or invented URL", blockquote_ok=False),
)

#: Decimal percentages that may appear in README.md and FINDINGS.md without being
#: registered figures: thresholds and hypotheticals stated as scope, not results.
#: Anything else that looks like a result must come from results/. Without this,
#: a stale number could sit in one sentence while the correct one sits in
#: another, and a presence check would pass; the injection test found exactly that.
LITERAL_PERCENTAGES = {"3.5%", "4.5%", "0.5%", "95.0%"}
LITERAL_SCAN = ("README.md", "FINDINGS.md")

#: How the synthetic-data result in track 9 renders. FINDINGS.md may not contain it.
SYNTHETIC_RENDERINGS = (r"t\s*=\s*-1[67]\b", r"-16\.7\b")


@dataclass
class ClaimsResult:
    drift: list[str] = field(default_factory=list)
    missing_caveats: list[str] = field(default_factory=list)
    overclaims: list[str] = field(default_factory=list)
    not_citable: list[str] = field(default_factory=list)
    files_checked: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not (self.drift or self.missing_caveats or self.overclaims or self.not_citable)

    def render(self) -> str:
        lines = [f"claims check over {len(self.files_checked)} files"]
        for label, items in (
            ("DRIFT", self.drift),
            ("CAVEAT DELETED", self.missing_caveats),
            ("OVERCLAIM", self.overclaims),
            ("NOT CITABLE", self.not_citable),
        ):
            lines += [f"  {label:15s} {m}" for m in items]
        if self.ok:
            lines.append("  all clear")
        return "\n".join(lines)


def _outside_blockquotes(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(">"))


def check(root: Path | None = None, *, results_dir: Path | None = None) -> ClaimsResult:
    root = Path(root or ".")
    out = ClaimsResult()
    texts = {}
    for rel in SCANNED:
        path = root / rel
        if path.exists():
            texts[rel] = path.read_text()
            out.files_checked.append(rel)

    results_dir = Path(results_dir) if results_dir else root / res.RESULTS_DIR
    loaded = res.load(results_dir) if results_dir.exists() else {}

    for fig in FIGURES:
        missing = [k for k in fig.keys if k not in loaded]
        if missing:
            out.drift.append(f"{fig.label}: results missing {missing}; run the producing track")
            continue
        rendered = fig.text([loaded[k].value for k in fig.keys])
        for rel in fig.files:
            if rel in texts and rendered not in texts[rel]:
                out.drift.append(f"{rel}: {fig.label} should read {rendered!r} per results/")
            if rel == "FINDINGS.md":
                for k in fig.keys:
                    if loaded[k].provenance not in res.CITABLE:
                        out.not_citable.append(f"FINDINGS.md cites {k} ({loaded[k].provenance})")

    rendered_all = {
        fig.text([loaded[k].value for k in fig.keys])
        for fig in FIGURES
        if all(k in loaded for k in fig.keys)
    }
    allowed = set(LITERAL_PERCENTAGES)
    for r in rendered_all:
        allowed.update(re.findall(r"\d+\.\d+%", r))
    for rel in LITERAL_SCAN:
        if rel not in texts:
            continue
        for m in re.finditer(r"(?<![\d.])\d+\.\d+%", _outside_blockquotes(texts[rel])):
            if m.group(0) not in allowed:
                out.drift.append(
                    f"{rel}: {m.group(0)!r} is not a registered result or an allowed literal"
                )

    for cav in REQUIRED_CAVEATS:
        if cav.file in texts and cav.phrase not in texts[cav.file]:
            out.missing_caveats.append(f"{cav.file}: {cav.phrase!r} ({cav.why})")

    for rel, text in texts.items():
        for oc in OVERCLAIMS:
            scope = _outside_blockquotes(text) if oc.blockquote_ok else text
            for m in re.finditer(oc.pattern, scope, flags=re.IGNORECASE):
                out.overclaims.append(f"{rel}: {m.group(0)!r} ({oc.reason})")

    if "FINDINGS.md" in texts:
        for pat in SYNTHETIC_RENDERINGS:
            for m in re.finditer(pat, texts["FINDINGS.md"]):
                out.not_citable.append(f"FINDINGS.md quotes {m.group(0)!r}, a synthetic-data result")
    return out

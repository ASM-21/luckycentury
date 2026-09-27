"""Validation of the shared panel.

Three kinds of check, in increasing order of how much they actually prove:

1. INTERNAL CONSISTENCY. Fisher identity holds, annualizing monthly data
   reproduces the same compounded result, no duplicate keys, no gaps.
2. EXTERNAL ANCHORS. Long-run statistics land inside loose ranges that are
   widely cited in the literature. These are plausibility bands, not exact
   replication targets, and are written as ranges on purpose.
3. CROSS-SOURCE AGREEMENT. Series we construct match the same series as
   published by someone else. This is the only category that can catch a
   construction error we have not thought of, which is why the bond return
   check is the most valuable single test in this package.

Every check is pinned by a test in ``tests/test_validation_references.py`` so
that a number moving fails CI rather than moving quietly.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .panel import (
    build_panel,
    independent_window_count,
    overlap_ratio,
    series,
    to_annual,
)
from .registry import license_table
from .returns import annualized_volatility, cagr, constant_maturity_bond_returns
from .schema import Frequency, coverage_frame
from .sources import goyal_welch, jst, rore, shiller


@dataclass
class Check:
    name: str
    value: float
    low: float
    high: float
    reference: str
    kind: str = "anchor"
    detail: str = ""

    @property
    def passed(self) -> bool:
        return bool(np.isfinite(self.value) and self.low <= self.value <= self.high)


@dataclass
class ValidationResult:
    checks: list[Check] = field(default_factory=list)
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    def by_name(self, name: str) -> Check:
        for c in self.checks:
            if c.name == name:
                return c
        raise KeyError(name)

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "check": c.name,
                    "kind": c.kind,
                    "value": c.value,
                    "expected_low": c.low,
                    "expected_high": c.high,
                    "passed": c.passed,
                    "reference": c.reference,
                }
                for c in self.checks
            ]
        )


def run(panel: pd.DataFrame | None = None, *, cache_dir: Path | None = None) -> ValidationResult:
    panel = build_panel(cache_dir=cache_dir) if panel is None else panel
    res = ValidationResult()

    _external_anchors(panel, res)
    _internal_consistency(panel, res)
    _bond_construction(panel, res, cache_dir=cache_dir)
    _cross_source_us(panel, res)
    _jst_rore(res, cache_dir=cache_dir)
    _goyal_welch(panel, res, cache_dir=cache_dir)
    _sample_size(panel, res)

    res.tables["coverage"] = coverage_frame(panel)
    res.tables["missing"] = jst.missing_series(panel)
    res.tables["worst_years"] = jst.worst_years(panel, n=10)
    return res


def _external_anchors(panel: pd.DataFrame, res: ValidationResult) -> None:
    eq = series(panel, "USA", "equity", "monthly")
    bond = series(panel, "USA", "long_bond", "monthly")
    infl = panel[
        (panel["country"] == "USA")
        & (panel["asset_class"] == "equity")
        & (panel["frequency"] == Frequency.MONTHLY.value)
    ].set_index("date")["inflation"]

    res.checks += [
        Check(
            "us_real_equity_cagr_monthly",
            cagr(eq, 12),
            0.055,
            0.080,
            "Widely cited long-run US real equity return of roughly 6.5-7% per year",
        ),
        Check(
            "us_real_long_bond_cagr_monthly",
            cagr(bond, 12),
            0.010,
            0.040,
            "Long-run US real bond return commonly quoted in the 2-3% range",
        ),
        Check(
            "us_inflation_cagr_monthly",
            cagr(infl, 12),
            0.015,
            0.030,
            "US CPI averaged roughly 2% per year since 1871",
        ),
        Check(
            "us_equity_annualized_vol_monthly",
            annualized_volatility(eq, 12),
            0.11,
            0.22,
            "Monthly-sampled US equity volatility, annualized; lower than the annual-sampled figure",
        ),
        Check(
            "us_equity_premium_over_bonds",
            cagr(eq, 12) - cagr(bond, 12),
            0.02,
            0.07,
            "Historical US equity premium over long bonds, commonly cited near 4%",
        ),
    ]


def _internal_consistency(panel: pd.DataFrame, res: ValidationResult) -> None:
    annual = to_annual(panel)
    eq_annual = annual[annual["asset_class"] == "equity"]
    monthly = series(panel, "USA", "equity", "monthly")

    # Compounding monthly real returns over a complete year must equal rebuilding
    # the real return from compounded nominal and compounded inflation. This is
    # the Fisher relation being multiplicative; it fails the moment someone
    # swaps in the additive nominal-minus-inflation approximation.
    m = monthly.to_frame("real").assign(year=monthly.index.year)
    counts = m.groupby("year").size()
    complete = counts[counts == 12].index
    compounded = m[m["year"].isin(complete)].groupby("year")["real"].apply(
        lambda x: float(np.prod(1.0 + x) - 1.0)
    )
    rebuilt = pd.Series(eq_annual["real_return"].to_numpy(), index=eq_annual["date"].dt.year)
    joined = pd.DataFrame({"a": compounded, "b": rebuilt}).dropna()
    max_gap = float((joined["a"] - joined["b"]).abs().max())

    res.checks.append(
        Check(
            "fisher_identity_max_gap",
            max_gap,
            0.0,
            1e-12,
            "Compounded monthly real returns equal real returns rebuilt from compounded components",
            kind="internal",
            detail=f"over {len(joined)} complete calendar years",
        )
    )

    dupes = int(panel.duplicated(subset=["date", "country", "asset_class", "frequency"]).sum())
    res.checks.append(
        Check("duplicate_keys", float(dupes), 0.0, 0.0, "Panel keys are unique", kind="internal")
    )

    monthly_rows = panel[panel["frequency"] == Frequency.MONTHLY.value]
    gaps = monthly_rows.groupby(["country", "asset_class"])["date"].apply(
        lambda s: s.sort_values().diff().dt.days.max()
    )
    res.checks.append(
        Check(
            "max_monthly_gap_days",
            float(gaps.max()),
            28.0,
            31.0,
            "Monthly series have no missing months",
            kind="internal",
        )
    )


def _bond_construction(
    panel: pd.DataFrame, res: ValidationResult, *, cache_dir: Path | None = None
) -> None:
    """Check our 10y bond return construction against Shiller's own column.

    Shiller publishes a monthly bond total return computed from the same GS10
    yield we start from, dated FORWARD (his row t holds the return earned from t
    to t+1). Ours is dated backward. If the two agree after shifting, both the
    construction and the dating convention are right; if the correlation is high
    but not 1.0, the dating is off, which is exactly the failure this check
    exists to catch.
    """
    ref = shiller.load_reference_xls(cache_dir=cache_dir)
    ours = constant_maturity_bond_returns(ref["gs10"].to_numpy() / 100.0, periods_per_year=12)
    cmp = pd.DataFrame({"ours_backward": ours, "shiller_forward": ref["shiller_bond_return"]})
    cmp["ours_forward"] = cmp["ours_backward"].shift(-1)
    cmp = cmp.dropna(subset=["ours_forward", "shiller_forward"])

    corr = float(cmp["ours_forward"].corr(cmp["shiller_forward"]))
    max_diff = float((cmp["ours_forward"] - cmp["shiller_forward"]).abs().max())
    misaligned_corr = float(cmp["ours_backward"].corr(cmp["shiller_forward"]))

    res.checks += [
        Check(
            "bond_construction_corr_vs_shiller",
            corr,
            0.9999,
            1.0,
            "Our constant-maturity bond return reproduces Shiller's published series",
            kind="cross_source",
            detail=f"n={len(cmp)} months",
        ),
        Check(
            "bond_construction_max_abs_diff",
            max_diff,
            0.0,
            0.005,
            "Residual differences are rounding-scale, not structural",
            kind="cross_source",
        ),
        Check(
            "bond_dating_misalignment_corr",
            misaligned_corr,
            -1.0,
            0.6,
            "Deliberately misaligning the convention destroys the match, proving the check has teeth",
            kind="cross_source",
            detail="a high value here would mean the dating check cannot detect an off-by-one",
        ),
    ]


def _cross_source_us(panel: pd.DataFrame, res: ValidationResult) -> None:
    """Shiller monthly, annualized, against JST's separately-built US annual series.

    Not fully independent: both ultimately lean on Cowles-era reconstructions
    before about 1915. The size of the pre-1915 disagreement is itself reported
    as a check, because that is the honest measure of how much the early record
    can carry.
    """
    annual = to_annual(panel)
    a = annual[annual["asset_class"] == "equity"]
    shiller_annual = pd.Series(a["real_return"].to_numpy(), index=a["date"].dt.year)
    j = panel[
        (panel["country"] == "USA")
        & (panel["asset_class"] == "equity")
        & (panel["frequency"] == Frequency.ANNUAL.value)
    ]
    jst_annual = pd.Series(j["real_return"].to_numpy(), index=j["date"].dt.year)
    both = pd.DataFrame({"shiller": shiller_annual, "jst": jst_annual}).dropna()

    pre = both[both.index < 1915]
    post = both[both.index >= 1915]

    res.checks += [
        Check(
            "us_shiller_vs_jst_corr",
            float(both["shiller"].corr(both["jst"])),
            0.90,
            1.0,
            "Two differently-constructed US equity return series agree year by year",
            kind="cross_source",
            detail=f"n={len(both)} years, {both.index.min()}-{both.index.max()}",
        ),
        Check(
            "us_shiller_vs_jst_cagr_gap",
            abs(cagr(both["shiller"], 1) - cagr(both["jst"], 1)),
            0.0,
            0.005,
            "Long-run CAGRs from the two sources differ by less than 50 bps",
            kind="cross_source",
        ),
        Check(
            "us_source_disagreement_pre1915",
            float((pre["shiller"] - pre["jst"]).abs().mean()),
            0.02,
            0.12,
            "Pre-1915 US annual returns are materially source-dependent",
            kind="cross_source",
            detail=(
                "This check passes when disagreement is LARGE. It documents a real "
                "limitation: any track making claims about specific pre-1915 cohorts "
                "should report results under both sources."
            ),
        ),
        Check(
            "us_source_disagreement_post1915",
            float((post["shiller"] - post["jst"]).abs().mean()),
            0.0,
            0.03,
            "Post-1915 the two sources agree closely",
            kind="cross_source",
        ),
    ]


def _jst_rore(res: ValidationResult, *, cache_dir: Path | None = None) -> None:
    """Compare the JST layer to the RORE replication file.

    Result of running this: the two files are numerically identical on every
    overlapping observation. RORE is therefore NOT an independent check on the
    JST numbers. It confirms only that our two parsers, reading an xlsx and a
    parquet, extract the same values. The report says so explicitly so that no
    track cites RORE agreement as evidence the underlying history is right.
    """
    raw = jst.load_raw(cache_dir=cache_dir).drop(columns=["country"]).rename(columns={"iso": "country"})
    frames = []
    for col, asset in (("eq_tr", "equity"), ("bond_tr", "long_bond"), ("bill_rate", "bills")):
        sub = raw[["year", "country", col]].dropna().rename(columns={col: "jst"})
        sub["asset_class"] = asset
        frames.append(sub)
    jst_long = pd.concat(frames, ignore_index=True)
    rore_long = rore.nominal_long(cache_dir=cache_dir).rename(columns={"nominal_return": "rore"})
    merged = jst_long.merge(rore_long, on=["year", "country", "asset_class"], how="inner")

    diff = (merged["jst"] - merged["rore"]).abs()
    res.checks += [
        Check(
            "jst_rore_overlap_rows",
            float(len(merged)),
            5000.0,
            10000.0,
            "The two files overlap on several thousand country-year-asset observations",
            kind="cross_source",
        ),
        Check(
            "jst_rore_max_abs_diff",
            float(diff.max()),
            0.0,
            1e-6,
            "JST and RORE carry identical values, so RORE validates parsing only",
            kind="cross_source",
            detail="Not evidence of independent confirmation of the underlying history.",
        ),
    ]
    res.notes.append(
        "RORE and the JST database are numerically identical on all "
        f"{len(merged)} overlapping observations. Treat RORE as a parser check, "
        "not as a second opinion on the history."
    )


def _goyal_welch(
    panel: pd.DataFrame, res: ValidationResult, *, cache_dir: Path | None = None
) -> None:
    """Checks on the second build pass's additions.

    The CRSP comparison is the first genuinely independent check in this repo.
    Shiller's bond column checks our arithmetic against his; RORE checks our
    parsers against themselves. CRSP is a different group building the same
    quantity from different underlying records, and the disagreement it reveals
    is a real property of the data rather than a bug in ours.
    """
    bills = series(panel, "USA", "bills", "monthly")
    ref = goyal_welch.reference_frame(cache_dir=cache_dir)
    infl = ref[["our_inflation", "gw_inflation"]].dropna()
    bond = ref[["our_bond", "long_bond_return"]].dropna()
    smooth = goyal_welch.smoothing_comparison(cache_dir=cache_dir)

    res.checks += [
        Check(
            "us_real_bills_cagr_monthly",
            cagr(bills, 12),
            0.005,
            0.025,
            "Long-run US real return on cash, commonly quoted a little above 1%",
        ),
        Check(
            "bond_premium_over_bills",
            float(
                cagr(series(panel, "USA", "long_bond", "monthly"), 12) - cagr(bills, 12)
            ),
            0.002,
            0.030,
            "Long bonds beat cash over the long run, completing the risk ladder",
            kind="internal",
            detail="Equity > long bonds is checked separately by us_equity_premium_over_bonds.",
        ),
        Check(
            "gw_vs_shiller_inflation_corr",
            float(infl["our_inflation"].corr(infl["gw_inflation"])),
            0.999,
            1.0,
            "Two sources agree on US CPI, confirming the monthly alignment of the new source",
            kind="cross_source",
            detail=f"n={len(infl)} months",
        ),
        Check(
            "crsp_vs_shiller_equity_cagr_gap",
            abs(smooth["our_cagr"] - smooth["crsp_cagr"]),
            0.0,
            0.005,
            "Shiller and CRSP agree on the long-run US equity return to within 50 bps",
            kind="cross_source",
            detail=f"n={int(smooth['n_months'])} months from 1926",
        ),
        Check(
            "crsp_vs_shiller_monthly_corr",
            smooth["monthly_correlation"],
            0.55,
            0.80,
            "Month by month the two series agree only moderately",
            kind="cross_source",
            detail=(
                "This check passes when the correlation is LOW. Shiller's prices are "
                "monthly averages of daily closes, so his monthly returns are a smoothed "
                "version of the month-end series. Any track keyed on monthly timing must "
                "run on the CRSP basis."
            ),
        ),
        Check(
            "crsp_vs_shiller_annual_corr",
            smooth["annual_correlation"],
            0.97,
            1.0,
            "Compounded to calendar years the same two series agree almost perfectly",
            kind="cross_source",
            detail="Together with the previous check this localizes the disagreement to within-year timing.",
        ),
        Check(
            "shiller_monthly_vol_understated",
            smooth["crsp_monthly_vol"] - smooth["our_monthly_vol"],
            0.02,
            0.05,
            "Averaging suppresses measured monthly volatility by 2-5 points",
            kind="cross_source",
            detail=(
                f"Shiller {smooth['our_monthly_vol']:.3f} vs CRSP "
                f"{smooth['crsp_monthly_vol']:.3f} annualized"
            ),
        ),
        Check(
            "gw_long_bond_has_more_duration_than_ours",
            float(
                (bond["long_bond_return"].std(ddof=1) / bond["our_bond"].std(ddof=1))
            ),
            1.2,
            2.0,
            "Goyal-Welch's ~20y bond is more volatile than our constant-maturity 10y, as it should be",
            kind="cross_source",
            detail="So it is a sanity check on our construction, not a replication target.",
        ),
    ]
    res.notes.append(
        "Shiller and CRSP monthly equity returns correlate "
        f"{smooth['monthly_correlation']:.2f} but their calendar-year returns correlate "
        f"{smooth['annual_correlation']:.2f}. The worst month is November 1929 on the "
        "Shiller basis and September 1931 on the CRSP basis. Monthly-timing results "
        "computed on Shiller data are measuring a smoothed series."
    )


def _sample_size(panel: pd.DataFrame, res: ValidationResult) -> None:
    """Record how little independent data a 30-year study actually has.

    This is the number tracks 2 through 7 have to live with, so it belongs in
    the shared validation report rather than being rediscovered per track.
    """
    n_months = len(series(panel, "USA", "equity", "monthly"))
    res.checks += [
        Check(
            "independent_30y_windows",
            float(independent_window_count(n_months, 360)),
            4.0,
            6.0,
            "Non-overlapping 30-year windows available in the monthly US record",
            kind="internal",
            detail=f"{n_months - 360 + 1} overlapping windows exist over the same span",
        ),
        Check(
            "overlap_ratio_30y",
            overlap_ratio(n_months, 360),
            200.0,
            400.0,
            "Overlapping windows per independent window at a 30-year horizon",
            kind="internal",
        ),
    ]


def render_markdown(res: ValidationResult) -> str:
    lines = [
        "# Track 1 validation report",
        "",
        "Generated by `luckycentury validate`. Every row below is pinned by a test in "
        "`tests/test_validation_references.py`.",
        "",
        "## Checks",
        "",
        "| check | kind | value | expected | result |",
        "| --- | --- | --- | --- | --- |",
    ]
    for c in res.checks:
        lines.append(
            f"| `{c.name}` | {c.kind} | {c.value:.6g} | [{c.low:g}, {c.high:g}] | "
            f"{'pass' if c.passed else 'FAIL'} |"
        )
    lines += ["", "### What each check is for", ""]
    for c in res.checks:
        detail = f" {c.detail}" if c.detail else ""
        lines.append(f"- `{c.name}`: {c.reference}.{detail}")

    lines += ["", "## Coverage", "", res.tables["coverage"].to_markdown(index=False)]

    missing = res.tables["missing"]
    lines += ["", "## Series absent from the annual layer", ""]
    lines.append(
        missing.to_markdown(index=False) if len(missing) else "None."
    )

    lines += [
        "",
        "## Ten worst real annual returns in the panel",
        "",
        "Kept, not winsorized. These are the observations that make the tails of every "
        "downstream backtest.",
        "",
        res.tables["worst_years"].to_markdown(index=False),
    ]

    if res.notes:
        lines += ["", "## Notes", ""] + [f"- {n}" for n in res.notes]

    lines += ["", "## Sources", "", license_table(), ""]
    return "\n".join(lines)

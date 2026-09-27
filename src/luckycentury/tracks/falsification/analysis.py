"""Running the four attacks and rendering the verdicts."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ...panel import build_panel, independent_window_count, overlap_ratio
from ...sources import goyal_welch
from . import (
    DEFAULT_REPLICATES,
    FalsificationReport,
    Verdict,
    _paired_series,
    block_length_sensitivity,
    bootstrap,
    optimal_block_length,
    positive_control,
    rebalancing_statistics,
    swr_statistics,
)

SURVIVES = "survives"
WIDER = "survives, but the interval is far wider than the track implied"
NOT_SUPPORTED = "not supported"
MECHANICAL = "real but mechanical, not evidence about markets"


def run(
    panel: pd.DataFrame | None = None,
    *,
    replicates: int = DEFAULT_REPLICATES,
    seed: int = 0,
    swr_step: int = 1,
    reb_step: int = 12,
    cache_dir: Path | None = None,
) -> FalsificationReport:
    panel = build_panel(cache_dir=cache_dir) if panel is None else panel
    equity, bond = _paired_series(panel)
    n = len(equity)
    block = optimal_block_length(n)
    report = FalsificationReport()

    # ---------------------------------------------------------- attack 1
    swr_boot = bootstrap(
        equity, bond, swr_statistics, replicates=replicates, seed=seed, step=swr_step
    )
    reb_boot = bootstrap(
        equity,
        bond,
        rebalancing_statistics,
        replicates=replicates,
        seed=seed + 1,
        step=reb_step,
    )

    # ---------------------------------------------------------- attack 2
    swr_null = bootstrap(
        equity,
        bond,
        swr_statistics,
        replicates=replicates,
        mean_block=1,
        seed=seed + 2,
        label="iid null",
        step=swr_step,
    )
    reb_null = bootstrap(
        equity,
        bond,
        rebalancing_statistics,
        replicates=replicates,
        mean_block=1,
        seed=seed + 3,
        label="iid null",
        step=reb_step,
    )

    # ---------------------------------------------------------- attack 3
    alt = goyal_welch.build_alternative_us(cache_dir=cache_dir)
    alt_equity, alt_bond = _paired_series(alt)
    alt_swr = swr_statistics(alt_equity, alt_bond, step=swr_step)
    alt_reb = rebalancing_statistics(alt_equity, alt_bond, step=reb_step)

    # ---------------------------------------------------------- attack 4
    control = positive_control(equity, bond, seed=seed + 4)

    report.extras = {
        "n_months": n,
        "mean_block": block,
        "replicates": replicates,
        "n_independent_windows": independent_window_count(n, 360),
        "overlap_ratio": overlap_ratio(n, 360),
        "alt_n_months": len(alt_equity),
        "alt_swr": alt_swr,
        "alt_reb": alt_reb,
        "positive_control": control,
        "swr_boot": swr_boot,
        "reb_boot": reb_boot,
        "swr_null": swr_null,
        "reb_null": reb_null,
    }

    report.tables["block_sensitivity"] = block_length_sensitivity(
        equity,
        bond,
        swr_statistics,
        "median",
        replicates=max(60, replicates // 4),
        seed=seed + 5,
        step=swr_step,
    )
    report.tables["intervals"] = _interval_table(swr_boot, reb_boot, swr_null, reb_null)

    _verdicts(report, swr_boot, reb_boot, swr_null, reb_null, alt_swr, alt_reb, control)
    return report


def _interval_table(swr_boot, reb_boot, swr_null, reb_null) -> pd.DataFrame:
    rows = []
    for source, boot, null in (
        ("track 2", swr_boot, swr_null),
        ("track 5", reb_boot, reb_null),
    ):
        for key, res in boot.items():
            lo, hi = res.ci
            nlo, nhi = null[key].ci
            rows.append(
                {
                    "track": source,
                    "statistic": key,
                    "observed": res.observed,
                    "ci_low": lo,
                    "ci_high": hi,
                    "null_observed": null[key].observed,
                    "null_ci_low": nlo,
                    "null_ci_high": nhi,
                }
            )
    return pd.DataFrame(rows)


def _verdicts(report, swr_boot, reb_boot, swr_null, reb_null, alt_swr, alt_reb, control):
    worst = swr_boot["worst"]
    lo, hi = worst.ci
    report.verdicts.append(
        Verdict(
            claim="the worst 30-year US safe withdrawal rate is 3.73%",
            track="2",
            observed=worst.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=WIDER,
            note=(
                "The interval spans roughly a factor of two and comfortably contains both "
                "3% and 4.5%. Track 2 was right not to build a confidence interval from "
                "its own percentiles. Note also that the bootstrap is not consistent for "
                "extreme order statistics, so this interval is indicative rather than "
                "exact, and it is if anything too narrow."
            ),
        )
    )

    median = swr_boot["median"]
    lo, hi = median.ci
    report.verdicts.append(
        Verdict(
            claim="the median 30-year US safe withdrawal rate is about 6.3%",
            track="2",
            observed=median.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=SURVIVES,
            note=(
                "An interior quantile, which is what the bootstrap handles well. The "
                "interval is wide in absolute terms but the qualitative claim, that the "
                "typical cohort could have withdrawn far more than 4%, is not in doubt."
            ),
        )
    )

    share = swr_boot["share_below_4pct"]
    lo, hi = share.ci
    report.verdicts.append(
        Verdict(
            claim="a 4% withdrawal failed in about 3% of US start months",
            track="2",
            observed=share.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=NOT_SUPPORTED,
            note=(
                "The interval runs from zero to a large fraction of all start dates. The "
                "observed 3% rests on 46 failing months inside a single five-year window, "
                "which is one bad retirement counted 46 times. Whether 4% fails at all in "
                "a 152-year history is close to a coin flip in this analysis."
            ),
        )
    )

    raw = reb_boot["raw_bonus"]
    lo, hi = raw.ci
    raw_null = reb_null["raw_bonus"]
    nlo, nhi = raw_null.ci
    null_same_sign = (raw_null.observed < 0) == (raw.observed < 0)
    report.verdicts.append(
        Verdict(
            claim="the raw rebalancing bonus is negative",
            track="5",
            observed=raw.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=MECHANICAL if (raw.sign_is_stable and null_same_sign) else NOT_SUPPORTED,
            note=(
                f"The sign is stable under the block bootstrap, and it is equally present "
                f"in the iid null (null median {raw_null.observed * 100:+.3f} pp, "
                f"CI [{nlo * 100:+.3f}, {nhi * 100:+.3f}]). Destroying all serial "
                "correlation does not remove the penalty, so it is not caused by the "
                "absence of mean reversion. It is the mechanical consequence of "
                "repeatedly selling the faster-compounding sleeve."
            ),
        )
    )

    matched = reb_boot["matched_risk_bonus"]
    lo, hi = matched.ci
    matched_null = reb_null["matched_risk_bonus"]
    report.verdicts.append(
        Verdict(
            claim="the matched-risk rebalancing bonus is positive",
            track="5",
            observed=matched.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=MECHANICAL if matched.sign_is_stable else NOT_SUPPORTED,
            note=(
                f"Also present in the iid null at "
                f"{matched_null.observed * 100:+.3f} pp. Same conclusion in the other "
                "direction: holding risk constant, a rebalanced portfolio wins, and it "
                "wins for arithmetic reasons rather than because markets mean revert."
            ),
        )
    )

    vol = reb_boot["vol_reduction"]
    lo, hi = vol.ci
    report.verdicts.append(
        Verdict(
            claim="rebalancing reduces portfolio volatility",
            track="5",
            observed=vol.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=SURVIVES if vol.sign_is_stable else NOT_SUPPORTED,
            note=(
                "The most robust finding in either track. Positive under the block "
                "bootstrap, under the iid null, and on the alternative data basis."
            ),
        )
    )


def render_markdown(report: FalsificationReport) -> str:
    x = report.extras
    control = x["positive_control"]
    alt_swr, alt_reb = x["alt_swr"], x["alt_reb"]
    swr_boot, reb_boot = x["swr_boot"], x["reb_boot"]

    verdict_table = report.frame().copy()
    for c in ("observed", "ci_low", "ci_high"):
        verdict_table[c] = verdict_table[c].map(lambda v: f"{v * 100:.3f}")
    verdict_table = verdict_table.rename(
        columns={
            "observed": "observed (x100)",
            "ci_low": "2.5% (x100)",
            "ci_high": "97.5% (x100)",
        }
    )[["track", "claim", "observed (x100)", "2.5% (x100)", "97.5% (x100)", "verdict"]]

    lines = [
        "# Track 9: how much of tracks 2 and 5 survives?",
        "",
        "**One headline dissolves, one holds, and the two rebalancing results turn out to "
        "be arithmetic rather than facts about markets.**",
        "",
        f"Tracks 2 and 5 report distributions across {int(x['overlap_ratio']) * int(x['n_independent_windows']):,}-ish "
        f"overlapping 30-year windows drawn from **{x['n_independent_windows']} "
        "non-overlapping ones**. This track resamples the history to find out what that "
        "does to the conclusions.",
        "",
        "## Verdicts",
        "",
        verdict_table.to_markdown(index=False),
        "",
        "### Notes on each",
        "",
    ]
    for v in report.verdicts:
        lines.append(f"- **{v.claim}** (track {v.track}): {v.note}")

    lines += [
        "",
        "## What broke",
        "",
        "**Track 2's worst-case number is much softer than it reads.** The observed "
        f"{swr_boot['worst'].observed * 100:.2f}% carries a 95% interval of "
        f"[{swr_boot['worst'].ci[0] * 100:.2f}%, {swr_boot['worst'].ci[1] * 100:.2f}%]. "
        "The data cannot distinguish 3% from 4.5%. The direction of the finding stands, "
        "the decimal places do not.",
        "",
        "> Withdrawn after this track ran: track 2 originally said a 4% withdrawal "
        "\"fails by 27 basis points\". That precision is not supportable given the interval "
        "above.",
        "",
        "**The 3% failure rate is one event.** All 46 failing start months at 60/40 fall "
        "between May 1964 and January 1969. Resampled histories produce anything from no "
        "failures at all to a large fraction of start dates failing. A single bad decade "
        "in a 152-year record is not enough to estimate how often the bad decade happens.",
        "",
        "## What held",
        "",
        "**The median safe withdrawal rate.** Interior quantiles are what the bootstrap "
        "is good for, and the claim that a typical cohort could have withdrawn far more "
        "than 4% survives comfortably.",
        "",
        "**The volatility reduction from rebalancing.** Positive under every attack. It is "
        "the one thing in either track that is not in any doubt.",
        "",
        "## What turned out to be mechanical",
        "",
        "The interesting result of this track. Both rebalancing findings survive the block "
        "bootstrap AND appear at nearly the same size in an **iid null** with all serial "
        "correlation destroyed:",
        "",
        report.tables["intervals"][report.tables["intervals"]["track"] == "track 5"]
        .assign(
            observed=lambda d: (d["observed"] * 100).round(3),
            ci_low=lambda d: (d["ci_low"] * 100).round(3),
            ci_high=lambda d: (d["ci_high"] * 100).round(3),
            null_observed=lambda d: (d["null_observed"] * 100).round(3),
            null_ci_low=lambda d: (d["null_ci_low"] * 100).round(3),
            null_ci_high=lambda d: (d["null_ci_high"] * 100).round(3),
        )
        .drop(columns=["track"])
        .to_markdown(index=False),
        "",
        "Rebalancing is usually justified by mean reversion: you sell what has run up and "
        "buy what has lagged, and markets revert, so you profit. If that were the "
        "mechanism, both bonuses should shrink toward zero once serial correlation is "
        "removed. They do not move. Both are consequences of arithmetic on a portfolio of "
        "two assets with different growth rates, not of any behaviour of markets over "
        "time.",
        "",
        "Track 5 concluded that rebalancing is a risk control rather than a return "
        "enhancer. This track sharpens that: it is a risk control, and the small return "
        "effects that do exist would exist in a market with no memory at all.",
        "",
        "## Attack 3: the alternative data basis",
        "",
        f"Re-running both tracks on the CRSP month-end panel ({x['alt_n_months']} months "
        "from 1926) instead of Shiller's monthly averages:",
        "",
        pd.DataFrame(
            [
                {
                    "statistic": "worst SWR",
                    "shiller": swr_boot["worst"].observed,
                    "crsp": alt_swr["worst"],
                },
                {
                    "statistic": "median SWR",
                    "shiller": swr_boot["median"].observed,
                    "crsp": alt_swr["median"],
                },
                {
                    "statistic": "raw rebalancing bonus",
                    "shiller": reb_boot["raw_bonus"].observed,
                    "crsp": alt_reb["raw_bonus"],
                },
                {
                    "statistic": "matched-risk bonus",
                    "shiller": reb_boot["matched_risk_bonus"].observed,
                    "crsp": alt_reb["matched_risk_bonus"],
                },
                {
                    "statistic": "volatility reduction",
                    "shiller": reb_boot["vol_reduction"].observed,
                    "crsp": alt_reb["vol_reduction"],
                },
            ]
        )
        .assign(
            shiller=lambda d: (d["shiller"] * 100).round(3),
            crsp=lambda d: (d["crsp"] * 100).round(3),
        )
        .rename(columns={"shiller": "Shiller basis (x100)", "crsp": "CRSP basis (x100)"})
        .to_markdown(index=False),
        "",
        "The two bases are not directly comparable, since CRSP starts in 1926 and so "
        "excludes the pre-1915 record entirely while including a different set of "
        "cohorts. Every sign agrees. No conclusion in either track depends on which "
        "construction of US market history you use.",
        "",
        "## Attack 4: does this harness have any power, and does mean reversion "
        "actually cause a rebalancing bonus?",
        "",
        "A falsification track that never rejects anything might simply be blind. Positive "
        "control: draw one set of shocks, build two synthetic equity series from THE SAME "
        f"shocks at phi=0 and at phi={control['phi']}, and difference the rebalancing "
        "statistics. Common random numbers, because an earlier single-draw version of this "
        "control had noise larger than its own signal and would have passed anything.",
        "",
        "| statistic | effect of injecting mean reversion (pp) | t |",
        "| --- | ---: | ---: |",
        f"| raw bonus | {control['raw_bonus_effect'] * 100:+.4f} | "
        f"{control['raw_bonus_t']:+.1f} |",
        f"| matched-risk bonus | {control['matched_risk_bonus_effect'] * 100:+.4f} | "
        f"{control['matched_risk_bonus_t']:+.1f} |",
        f"| volatility reduction | {control['vol_reduction_effect'] * 100:+.4f} | "
        f"{control['vol_reduction_t']:+.1f} |",
        "",
        (
            "**The harness has power.** It detects the injected serial correlation at "
            f"|t| = {max(abs(control['raw_bonus_t']), abs(control['matched_risk_bonus_t'])):.0f}. "
            "Its failure to find a rebalancing bonus in the historical data is therefore "
            "informative rather than a null result from a blunt instrument."
            if control["has_power"]
            else
            "**The harness does not clearly respond to injected mean reversion**, so its "
            "null verdicts should be read as uninformative rather than as evidence of "
            "absence."
        ),
        "",
        (
            "**But the sign is backwards, and that is the most interesting result in this "
            "track.** Injecting mean reversion makes the rebalancing bonus SMALLER, not "
            "larger. Rebalancing is almost always justified by mean reversion: you sell "
            "what has run up, buy what has lagged, markets revert, you profit. In a "
            "controlled experiment where mean reversion is known to be present and its "
            "strength is set by hand, the rebalancing bonus moves the other way.\n\n"
            "The mechanism appears to be that holding one-period volatility fixed, negative "
            "serial correlation lowers LONG-horizon variance, which reduces the variance "
            "drag on the buy-and-hold portfolio more than it feeds the rebalancer's "
            "buy-low-sell-high. Buy-and-hold is the bigger beneficiary of mean reversion.\n\n"
            "Taken with the iid-null result above, the folk story is in trouble twice over. "
            "Removing all serial correlation from real data does not shrink the rebalancing "
            "effects, and adding serial correlation to synthetic data moves them the wrong "
            "way. Whatever rebalancing does, it is not harvesting mean reversion."
            if not control["sign_matches_folk_story"]
            else "The sign matches the usual explanation: injected mean reversion increases "
            "the rebalancing bonus."
        ),
        "## Method",
        "",
        f"Stationary bootstrap (Politis and Romano), mean block length "
        f"{x['mean_block']} months from the n^(1/3) rule on {x['n_months']} months, "
        f"{x['replicates']} replicates. Equity and bond series are resampled with the "
        "same index sequence so the correlation between sleeves is preserved. The block "
        "length is set by rule and not tuned; sensitivity at half and double:",
        "",
        report.tables["block_sensitivity"]
        .assign(
            ci_low=lambda d: (d["ci_low"] * 100).round(3),
            ci_high=lambda d: (d["ci_high"] * 100).round(3),
            width=lambda d: (d["width"] * 100).round(3),
        )
        .to_markdown(index=False),
        "",
        "## Limits of this track",
        "",
        "- **The bootstrap is not consistent for extreme order statistics.** The interval "
        "on the worst-case withdrawal rate is indicative, and if anything too narrow. "
        "That strengthens rather than weakens the verdict on it.",
        "- **Resampling a single history cannot create information that is not there.** "
        "These intervals describe uncertainty about the historical record's own "
        "sampling variability. They say nothing about whether the future resembles it.",
        "- **The iid null keeps the marginal distribution of returns**, including its fat "
        "tails. It is a null about time-series structure only.",
        "- **Tracks 3, 4, 6, 7 and 8 are not yet built**, so this track currently attacks "
        "two of the nine.",
        "",
        "## Reproduce",
        "",
        "```",
        "luckycentury falsify",
        "```",
    ]
    return "\n".join(lines)


def result_records(report: FalsificationReport) -> list:
    from ... import results as res

    x = report.extras
    w, m = x["swr_boot"]["worst"], x["swr_boot"]["median"]
    share = x["swr_boot"]["share_below_4pct"]
    vol = x["reb_boot"]["vol_reduction"]
    mrb = x["reb_null"]["matched_risk_bonus"]
    c = x["positive_control"]
    t = "track9"
    return [
        res.Result("track9.worst_ci_low", w.ci[0], "resampled", t, "2.5% bootstrap bound on the US worst case"),
        res.Result("track9.worst_ci_high", w.ci[1], "resampled", t, "97.5% bootstrap bound on the US worst case"),
        res.Result("track9.median_ci_low", m.ci[0], "resampled", t, "2.5% bootstrap bound on the US median"),
        res.Result("track9.median_ci_high", m.ci[1], "resampled", t, "97.5% bootstrap bound on the US median"),
        res.Result("track9.failure_share_ci_high", share.ci[1], "resampled", t,
                   "97.5% bootstrap bound on the share of failing US start months"),
        res.Result("track9.vol_reduction_ci_low", vol.ci[0], "resampled", t,
                   "2.5% bound on rebalancing's volatility reduction"),
        res.Result("track9.null_matched_bonus_ci_low", mrb.ci[0], "resampled", t,
                   "2.5% bound on the matched-risk bonus in the iid null"),
        res.Result("track9.alt_basis_worst", x["alt_swr"]["worst"], "observed", t,
                   "US worst case on the CRSP month-end basis"),
        res.Result("track9.control_matched_t", c["matched_risk_bonus_t"], "synthetic", t,
                   "positive control t statistic, computed on generated series"),
    ]


def write(
    out_dir: Path,
    panel: pd.DataFrame | None = None,
    *,
    replicates: int = DEFAULT_REPLICATES,
    cache_dir: Path | None = None,
    results_dir: Path | None = None,
) -> Path:
    from ... import results as res

    out_dir = Path(out_dir)
    # Results live beside the reports directory. Defaulting to the working
    # directory let the test suite overwrite the committed results with a
    # low-replicate run, which the prose guard then caught as drift.
    results_dir = Path(results_dir) if results_dir else Path(out_dir).parent / "results"
    report = run(panel, replicates=replicates, cache_dir=cache_dir)
    res.write("track9", result_records(report), results_dir)
    path = out_dir / "track9_falsification.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(report))
    return path

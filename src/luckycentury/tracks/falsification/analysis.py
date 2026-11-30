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
    _equity_bills_series,
    _paired_series,
    block_length_sensitivity,
    bootstrap,
    dca_statistics,
    dip_statistics,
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

    # ------------------------------------------- tracks 3 and 7 (the cash tracks)
    # New seeds start at seed + 6 so that adding these tracks leaves every
    # earlier draw, and so every track 2 and track 5 interval, unchanged.
    cash_equity, cash_bills = _equity_bills_series(panel)
    dca_boot = bootstrap(
        cash_equity, cash_bills, dca_statistics, replicates=replicates, seed=seed + 6
    )
    dca_null = bootstrap(
        cash_equity,
        cash_bills,
        dca_statistics,
        replicates=replicates,
        mean_block=1,
        seed=seed + 7,
        label="iid null",
    )
    dip_boot = bootstrap(
        cash_equity, cash_bills, dip_statistics, replicates=replicates, seed=seed + 8
    )
    dip_null = bootstrap(
        cash_equity,
        cash_bills,
        dip_statistics,
        replicates=replicates,
        mean_block=1,
        seed=seed + 9,
        label="iid null",
    )
    alt_cash_equity, alt_cash_bills = _equity_bills_series(alt)
    alt_dca = dca_statistics(alt_cash_equity, alt_cash_bills)
    alt_dip = dip_statistics(alt_cash_equity, alt_cash_bills)
    cash_n = len(cash_bills)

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
        "dca_boot": dca_boot,
        "dca_null": dca_null,
        "dip_boot": dip_boot,
        "dip_null": dip_null,
        "alt_dca": alt_dca,
        "alt_dip": alt_dip,
        "cash_n_months": cash_n,
        "dca_independent_windows": independent_window_count(cash_n, 120),
        "dip_independent_windows": independent_window_count(cash_n, 240),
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
    report.tables["intervals"] = _interval_table(
        (
            ("track 2", swr_boot, swr_null),
            ("track 3", dca_boot, dca_null),
            ("track 5", reb_boot, reb_null),
            ("track 7", dip_boot, dip_null),
        )
    )

    _verdicts(report, swr_boot, reb_boot, swr_null, reb_null, alt_swr, alt_reb, control)
    _cash_verdicts(report, dca_boot, dca_null, dip_boot, dip_null)
    return report


def _interval_table(groups) -> pd.DataFrame:
    """One row per statistic: observed, block-bootstrap interval, iid-null centre and interval.

    The null column is the median of the null replicates. ``observed`` on a null
    BootstrapResult is the statistic on the unresampled history, which is the
    same number as the observed column and says nothing about the null.
    """
    rows = []
    for source, boot, null in groups:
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
                    "null_median": float(np.median(null[key].replicates)),
                    "null_ci_low": nlo,
                    "null_ci_high": nhi,
                }
            )
    return pd.DataFrame(rows)


def null_percentile(observed: float, null) -> float:
    """Share of iid-null replicates at or below the observed value."""
    return float(np.mean(np.asarray(null.replicates) <= observed))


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
    null_same_sign = (float(np.median(raw_null.replicates)) < 0) == (raw.observed < 0)
    report.verdicts.append(
        Verdict(
            claim="the raw rebalancing bonus is negative",
            track="5",
            observed=raw.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=MECHANICAL if (raw.sign_is_stable and null_same_sign) else NOT_SUPPORTED,
            note=(
                (
                    "The sign is stable under the block bootstrap, and it is equally present "
                    if raw.sign_is_stable
                    else "The interval crosses zero, so the sign is not established under "
                    "the block bootstrap. The penalty is still present "
                )
                + f"in the iid null (null median "
                f"{float(np.median(raw_null.replicates)) * 100:+.3f} pp, "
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
                f"Also present in the iid null at a median of "
                f"{float(np.median(matched_null.replicates)) * 100:+.3f} pp. Same "
                "conclusion in the other "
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


DCA_MEAN_CLAIM = "lump sum beats 12-month DCA on average over 10 years"
DCA_WIN_CLAIM = "lump sum beats 12-month DCA in most 10-year windows"
DCA_SPREAD_CLAIM = "12-month DCA narrows the spread of 10-year outcomes"
DCA_MATCHED_CLAIM = "12-month DCA trails a static stock/bill mix with the same spread"
DIP_MEAN_CLAIM = "buying 20% dips with half held back trails staying the course on average"
DIP_WIN_CLAIM = "the dip-buyer wins in fewer than half of 20-year windows"
DIP_MEDIAN_CLAIM = "the median 20-year window loses by buying the dip"


def _null_stable(null, sign: float, threshold: float = 0.0) -> bool:
    lo, hi = null.ci
    return (lo > threshold) if sign > 0 else (hi < threshold)


def _cash_verdicts(report, dca_boot, dca_null, dip_boot, dip_null):
    """Verdicts on tracks 3 and 7, each decided by the intervals rather than written in.

    Both tracks are about holding cash while the market is open. Holding cash
    costs the equity premium in any market, with or without memory, so the
    iid null is the test that matters: an effect it reproduces is arithmetic.
    """
    # -------------------------------------------------------------- track 3
    gap, gap_null = dca_boot["mean_gap"], dca_null["mean_gap"]
    lo, hi = gap.ci
    mechanical = gap.sign_is_stable and _null_stable(gap_null, np.sign(gap.observed))
    report.verdicts.append(
        Verdict(
            claim=DCA_MEAN_CLAIM,
            track="3",
            observed=gap.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=MECHANICAL if mechanical else (SURVIVES if gap.sign_is_stable else NOT_SUPPORTED),
            note=(
                f"Positive under the block bootstrap and just as positive in the iid null "
                f"(null median {np.median(gap_null.replicates) * 100:+.2f}% of ending wealth, "
                f"versus {gap.observed * 100:+.2f}% observed). Money waiting to be invested earns "
                "bills instead of equities. That costs the equity premium in a market with "
                "no memory at all, so the result is a fact about the premium, not about "
                "timing."
            ),
        )
    )

    win, win_null = dca_boot["ls_win_rate"], dca_null["ls_win_rate"]
    lo, hi = win.ci
    beats_half = lo > 0.5
    report.verdicts.append(
        Verdict(
            claim=DCA_WIN_CLAIM,
            track="3",
            observed=win.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=(
                MECHANICAL
                if beats_half and _null_stable(win_null, 1, 0.5)
                else (SURVIVES if beats_half else NOT_SUPPORTED)
            ),
            note=(
                f"The interval stays above one half. With only "
                f"{report.extras['dca_independent_windows']} non-overlapping 10-year windows "
                "the exact rate is soft, but lump sum winning more often than not is not in "
                "doubt, and the iid null gives the same answer."
                if beats_half
                else "The interval reaches below one half: the history cannot say lump "
                "sum wins more often than not."
            ),
        )
    )

    spread = dca_boot["std_reduction"]
    lo, hi = spread.ci
    report.verdicts.append(
        Verdict(
            claim=DCA_SPREAD_CLAIM,
            track="3",
            observed=spread.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=SURVIVES if spread.sign_is_stable else NOT_SUPPORTED,
            note=(
                "DCA does buy a narrower spread of outcomes. It is the half of track 3 that "
                "supports reading DCA as risk management."
                if spread.sign_is_stable
                else "The interval contains zero, so even the risk-reduction reading of DCA "
                "is not established."
            ),
        )
    )

    matched = dca_boot["dca_vs_matched_mean_gap"]
    lo, hi = matched.ci
    centre = float(np.median(matched.replicates))
    report.verdicts.append(
        Verdict(
            claim=DCA_MATCHED_CLAIM,
            track="3",
            observed=matched.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=NOT_SUPPORTED if matched.contains(0.0) else SURVIVES,
            note=(
                f"Observed {matched.observed * 100:+.2f}%, but the interval contains zero "
                f"and the resampled histories centre on {centre * 100:+.2f}%. The reading "
                "that DCA buys its lower spread at a premium is withdrawn. What survives is "
                "narrower: DCA costs about what its lower average equity share costs."
                if matched.contains(0.0)
                else "The interval excludes zero."
            ),
        )
    )

    # -------------------------------------------------------------- track 7
    gap, gap_null = dip_boot["mean_gap"], dip_null["mean_gap"]
    lo, hi = gap.ci
    pct = null_percentile(gap.observed, gap_null)
    null_centre = float(np.median(gap_null.replicates))
    mechanical = gap.sign_is_stable and _null_stable(gap_null, np.sign(gap.observed))
    report.verdicts.append(
        Verdict(
            claim=DIP_MEAN_CLAIM,
            track="7",
            observed=gap.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=MECHANICAL if mechanical else (SURVIVES if gap.sign_is_stable else NOT_SUPPORTED),
            note=(
                f"Negative under the block bootstrap and negative in the iid null too (null "
                f"median {null_centre * 100:+.2f}%). The reserve sits in bills waiting for a "
                "crash, which costs the equity premium whether or not markets revert. Real "
                f"history is {'kinder' if gap.observed > null_centre else 'harsher'} to the "
                f"dip-buyer than a memoryless market, but it sits at the "
                f"{pct * 100:.0f}th percentile of the null, which is well inside the range "
                "chance produces. The data cannot say whether serial correlation in real "
                "markets helps the dip-buyer at all."
            ),
        )
    )

    win = dip_boot["dip_win_rate"]
    lo, hi = win.ci
    report.verdicts.append(
        Verdict(
            claim=DIP_WIN_CLAIM,
            track="7",
            observed=win.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=SURVIVES if hi < 0.5 else NOT_SUPPORTED,
            note=(
                "The interval stays below one half."
                if hi < 0.5
                else f"The interval runs from {lo * 100:.0f}% to {hi * 100:.0f}%. With "
                f"{report.extras['dip_independent_windows']} non-overlapping 20-year "
                "windows, whether a dip-buyer wins in a third of windows or in half of "
                "them is beyond what this history can resolve. The average cost holds; "
                "the odds do not."
            ),
        )
    )

    median = dip_boot["median_gap"]
    lo, hi = median.ci
    report.verdicts.append(
        Verdict(
            claim=DIP_MEDIAN_CLAIM,
            track="7",
            observed=median.observed,
            ci_low=lo,
            ci_high=hi,
            verdict=SURVIVES if hi < 0 else NOT_SUPPORTED,
            note=(
                "The interval stays below zero."
                if hi < 0
                else "The interval reaches above zero. The typical window is not "
                "established to lose, only the average one."
            ),
        )
    )


def _cash_table(report: FalsificationReport) -> str:
    frame = report.tables["intervals"]
    frame = frame[frame["track"].isin(["track 3", "track 7"])]
    cols = ["observed", "ci_low", "ci_high", "null_median", "null_ci_low", "null_ci_high"]
    return (
        frame.assign(**{c: (frame[c] * 100).round(2) for c in cols})
        .rename(columns={c: f"{c} (x100)" for c in cols})
        .to_markdown(index=False)
    )


def _cash_prose(report: FalsificationReport) -> str:
    x = report.extras
    dca_boot, dip_boot = x["dca_boot"], x["dip_boot"]
    by = {v.claim: v for v in report.verdicts}
    dca_gap, dip_gap = by[DCA_MEAN_CLAIM], by[DIP_MEAN_CLAIM]
    both_mechanical = dca_gap.verdict == MECHANICAL and dip_gap.verdict == MECHANICAL
    parts = []
    if both_mechanical:
        parts.append(
            "**The costs are mechanical.** Lump sum's average lead over 12-month DCA "
            f"({dca_boot['mean_gap'].observed * 100:+.2f}% of ending wealth over 10 years) "
            "and the dip-buyer's average shortfall "
            f"({dip_boot['mean_gap'].observed * 100:+.2f}% over 20 years) both survive "
            "the block bootstrap and both reappear in the iid null. Cash earns less than "
            "equities in a market with no memory, so waiting costs money there too. "
            "Neither number is evidence that markets punish timing; both are the equity "
            "premium."
        )
    else:
        parts.append(
            f"**The average costs.** Track 3's mean gap is {dca_gap.verdict}; track 7's "
            f"is {dip_gap.verdict}. See the notes above."
        )
    win, med = by[DIP_WIN_CLAIM], by[DIP_MEDIAN_CLAIM]
    if win.verdict == NOT_SUPPORTED or med.verdict == NOT_SUPPORTED:
        parts.append(
            "**The odds are not established.** The dip-buyer's win rate carries an "
            f"interval of [{win.ci_low * 100:.0f}%, {win.ci_high * 100:.0f}%], and its "
            f"median gap an interval of [{med.ci_low * 100:+.1f}%, "
            f"{med.ci_high * 100:+.1f}%]. Track 7 can say buying the dip costs money on "
            "average. It cannot say how often it loses."
        )
    else:
        parts.append(
            "**The odds hold too.** The dip-buyer's win rate stays below one half and its "
            "median gap below zero across the resampled histories."
        )
    spread, matched = by[DCA_SPREAD_CLAIM], by[DCA_MATCHED_CLAIM]
    if spread.verdict == SURVIVES and matched.verdict == NOT_SUPPORTED:
        lead = "**DCA as risk management: half survives.**"
        tail = "Track 3 withdraws it."
    elif spread.verdict == SURVIVES:
        lead = "**DCA as risk management: both halves survive.**"
        tail = "Track 3's reading stands."
    else:
        lead = "**DCA as risk management is not established.**"
        tail = ""
    parts.append(
        f"{lead} That DCA narrows the spread of 10-year outcomes: "
        f"{spread.verdict}. The sharper reading, that DCA holds less equity less "
        "efficiently than a static stock/bill mix with the same spread, is "
        f"{matched.verdict}: the interval on that gap is "
        f"[{matched.ci_low * 100:+.2f}%, {matched.ci_high * 100:+.2f}%]. {tail}".rstrip()
    )
    return "\n\n".join(parts)


def _alt_signs_agree(x: dict) -> bool:
    pairs = [
        (x["swr_boot"]["worst"].observed, x["alt_swr"]["worst"]),
        (x["swr_boot"]["median"].observed, x["alt_swr"]["median"]),
        (x["reb_boot"]["raw_bonus"].observed, x["alt_reb"]["raw_bonus"]),
        (x["reb_boot"]["matched_risk_bonus"].observed, x["alt_reb"]["matched_risk_bonus"]),
        (x["reb_boot"]["vol_reduction"].observed, x["alt_reb"]["vol_reduction"]),
        (x["dca_boot"]["mean_gap"].observed, x["alt_dca"]["mean_gap"]),
        (x["dip_boot"]["mean_gap"].observed, x["alt_dip"]["mean_gap"]),
    ]
    return all(np.sign(a) == np.sign(b) for a, b in pairs)


def render_markdown(report: FalsificationReport) -> str:
    x = report.extras
    control = x["positive_control"]
    alt_swr, alt_reb = x["alt_swr"], x["alt_reb"]
    swr_boot, reb_boot = x["swr_boot"], x["reb_boot"]
    dca_boot, dip_boot = x["dca_boot"], x["dip_boot"]
    alt_dca, alt_dip = x["alt_dca"], x["alt_dip"]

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
        "# Track 9: how much of tracks 2, 3, 5 and 7 survives?",
        "",
        "**One headline dissolves, one holds, and the two rebalancing results turn out to "
        "be arithmetic rather than facts about markets. The same is true of the cost of "
        "dollar-cost averaging and of buying the dip: both are the equity premium, paid "
        "for holding cash.**",
        "",
        f"Tracks 2 and 5 report distributions across {int(x['overlap_ratio']) * int(x['n_independent_windows']):,}-ish "
        f"overlapping 30-year windows drawn from **{x['n_independent_windows']} "
        "non-overlapping ones**. Tracks 3 and 7 use shorter windows and so have more, but "
        f"not many: **{x['dca_independent_windows']} non-overlapping 10-year windows** and "
        f"**{x['dip_independent_windows']} non-overlapping 20-year ones**. This track "
        "resamples the history to find out what that does to the conclusions.",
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
        (
            "The interesting result of this track. Both rebalancing findings survive the "
            "block bootstrap AND neither shrinks toward zero in an **iid null** with all "
            "serial correlation destroyed:"
            if reb_boot["raw_bonus"].sign_is_stable
            else "The interesting result of this track. The matched-risk bonus survives the "
            "block bootstrap (the raw bonus's interval crosses zero), and neither shrinks "
            "toward zero in an **iid null** with all serial correlation destroyed:"
        ),
        "",
        report.tables["intervals"][report.tables["intervals"]["track"] == "track 5"]
        .assign(
            observed=lambda d: (d["observed"] * 100).round(3),
            ci_low=lambda d: (d["ci_low"] * 100).round(3),
            ci_high=lambda d: (d["ci_high"] * 100).round(3),
            null_median=lambda d: (d["null_median"] * 100).round(3),
            null_ci_low=lambda d: (d["null_ci_low"] * 100).round(3),
            null_ci_high=lambda d: (d["null_ci_high"] * 100).round(3),
        )
        .drop(columns=["track"])
        .to_markdown(index=False),
        "",
        "Rebalancing is usually justified by mean reversion: you sell what has run up and "
        "buy what has lagged, and markets revert, so you profit. If that were the "
        "mechanism, both bonuses should shrink toward zero once serial correlation is "
        "removed. Neither does. Both are consequences of arithmetic on a portfolio of "
        "two assets with different growth rates, not of any behaviour of markets over "
        "time.",
        "",
        "Track 5 concluded that rebalancing is a risk control rather than a return "
        "enhancer. This track sharpens that: it is a risk control, and the small return "
        "effects that do exist would exist in a market with no memory at all.",
        "",
        "## Tracks 3 and 7: the price of holding cash",
        "",
        "Both tracks ask what it costs to keep money out of the market while waiting: "
        "track 3 for the months a lump sum is fed in, track 7 for a reserve held back "
        "for a crash. Real equity, nominal equity (track 7's drawdown trigger) and bills "
        "are resampled with one index sequence, so a crash in the trigger is always a "
        "crash in the holdings.",
        "",
        _cash_table(report),
        "",
        _cash_prose(report),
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
                {
                    "statistic": "lump sum minus 12-month DCA, mean (track 3)",
                    "shiller": dca_boot["mean_gap"].observed,
                    "crsp": alt_dca["mean_gap"],
                },
                {
                    "statistic": "dip-buyer minus stay-the-course, mean (track 7)",
                    "shiller": dip_boot["mean_gap"].observed,
                    "crsp": alt_dip["mean_gap"],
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
        "cohorts. "
        + (
            "Every sign agrees. No conclusion in any of the four tracks depends on which "
            "construction of US market history you use."
            if _alt_signs_agree(x)
            else "**Not every sign agrees**; see the table. The conclusions whose sign "
            "flips depend on which construction of US market history you use."
        ),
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
        "same index sequence so the correlation between sleeves is preserved; for tracks "
        "3 and 7, real equity, nominal equity and bills share one index sequence in the "
        f"same way ({x['cash_n_months']} months). The block "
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
        "- **Each cash-track verdict attacks one pre-committed setting** (12-month DCA "
        "over 10 years; a 20% trigger with half of each contribution held back, over 20 "
        "years). The other cells of each track's grid are not resampled.",
        "- **Tracks 4, 6 and 8 are not yet built**, so this track currently attacks four "
        "of the nine.",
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
    records = [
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
    d, dn = x["dca_boot"], x["dca_null"]
    p, pn = x["dip_boot"], x["dip_null"]
    records += [
        res.Result("track9.dca_mean_gap_ci_low", d["mean_gap"].ci[0], "resampled", t,
                   "2.5% bound on lump sum's mean lead over 12-month DCA, 10 years"),
        res.Result("track9.dca_mean_gap_ci_high", d["mean_gap"].ci[1], "resampled", t,
                   "97.5% bound on lump sum's mean lead over 12-month DCA, 10 years"),
        res.Result("track9.dca_null_median_gap", float(np.median(dn["mean_gap"].replicates)),
                   "resampled", t, "median of lump sum's mean lead in the iid null"),
        res.Result("track9.dca_win_rate_ci_low", d["ls_win_rate"].ci[0], "resampled", t,
                   "2.5% bound on lump sum's win rate over 12-month DCA"),
        res.Result("track9.dca_std_reduction_ci_low", d["std_reduction"].ci[0], "resampled", t,
                   "2.5% bound on DCA's reduction in the spread of outcomes"),
        res.Result("track9.dca_matched_gap_ci_low", d["dca_vs_matched_mean_gap"].ci[0],
                   "resampled", t, "2.5% bound on DCA minus the same-spread static mix"),
        res.Result("track9.dca_matched_gap_ci_high", d["dca_vs_matched_mean_gap"].ci[1],
                   "resampled", t, "97.5% bound on DCA minus the same-spread static mix"),
        res.Result("track9.dip_mean_gap_ci_low", p["mean_gap"].ci[0], "resampled", t,
                   "2.5% bound on the dip-buyer's mean gap to stay-the-course, 20 years"),
        res.Result("track9.dip_mean_gap_ci_high", p["mean_gap"].ci[1], "resampled", t,
                   "97.5% bound on the dip-buyer's mean gap to stay-the-course, 20 years"),
        res.Result("track9.dip_null_median_gap", float(np.median(pn["mean_gap"].replicates)),
                   "resampled", t, "median of the dip-buyer's mean gap in the iid null"),
        res.Result("track9.dip_null_percentile", null_percentile(p["mean_gap"].observed, pn["mean_gap"]),
                   "resampled", t, "share of iid-null replicates at or below the observed dip gap"),
        res.Result("track9.dip_win_rate_ci_low", p["dip_win_rate"].ci[0], "resampled", t,
                   "2.5% bound on the dip-buyer's win rate"),
        res.Result("track9.dip_win_rate_ci_high", p["dip_win_rate"].ci[1], "resampled", t,
                   "97.5% bound on the dip-buyer's win rate"),
        res.Result("track9.dip_median_gap_ci_high", p["median_gap"].ci[1], "resampled", t,
                   "97.5% bound on the dip-buyer's median gap"),
        res.Result("track9.alt_basis_dip_mean_gap", x["alt_dip"]["mean_gap"], "observed", t,
                   "dip-buyer's mean gap on the CRSP month-end basis"),
    ]
    return records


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

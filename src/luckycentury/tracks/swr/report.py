"""Report and figure generation for track 2."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ...panel import build_panel
from . import international as intl
from . import (
    DEFAULT_ALLOCATIONS,
    MONTHS_PER_YEAR,
    four_percent_failure_rate,
    summarize,
    sweep_allocations,
    worst_cohorts,
)

HEADLINE_ALLOCATION = "60/40"


def build_results(panel: pd.DataFrame | None = None) -> dict[str, pd.DataFrame]:
    """Run every configuration this track reports on."""
    panel = build_panel() if panel is None else panel
    base = sweep_allocations(panel)
    return {
        "base": base,
        "summary": summarize(base),
        "failure": four_percent_failure_rate(base),
        "worst_cohorts": worst_cohorts(base, allocation=HEADLINE_ALLOCATION),
        "annual_withdrawal": summarize(sweep_allocations(panel, withdraw_every=12)),
        "rebalance_annual": summarize(sweep_allocations(panel, rebalance="annual")),
        "rebalance_never": summarize(sweep_allocations(panel, rebalance="never")),
        "since_1915": summarize(sweep_allocations(panel, start="1915-01-01")),
        "horizon_20": summarize(sweep_allocations(panel, horizon_years=20)),
        "horizon_40": summarize(sweep_allocations(panel, horizon_years=40)),
        "international": intl.summarize_countries(intl.sweep_countries(panel)),
        "gaps": intl.gap_report(panel),
    }


def sensitivity_table(results: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """How much each modelling choice moves the worst case and the median.

    In percentage points against the base case. A choice that moves the headline
    by more than the difference between allocations is doing more work than the
    allocation decision it is supposed to be informing.
    """
    base = results["summary"].set_index("allocation")
    rows = []
    for name, key in (
        ("withdraw annually, not monthly", "annual_withdrawal"),
        ("rebalance annually, not monthly", "rebalance_annual"),
        ("never rebalance", "rebalance_never"),
        ("restrict to 1915 onward", "since_1915"),
        ("20-year horizon", "horizon_20"),
        ("40-year horizon", "horizon_40"),
    ):
        other = results[key].set_index("allocation")
        rows.append(
            {
                "choice": name,
                "worst_shift_pp": 100 * (other.loc[HEADLINE_ALLOCATION, "worst"] - base.loc[HEADLINE_ALLOCATION, "worst"]),
                "median_shift_pp": 100 * (other.loc[HEADLINE_ALLOCATION, "median"] - base.loc[HEADLINE_ALLOCATION, "median"]),
            }
        )
    return pd.DataFrame(rows)


def make_figure(results: dict[str, pd.DataFrame], path: Path) -> Path:
    """Safe withdrawal rate by retirement start year, per allocation."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    base = results["base"]
    fig, ax = plt.subplots(figsize=(11, 6))
    for label in ("100/0", "75/25", "60/40", "50/50", "25/75", "0/100"):
        g = base[base["allocation"] == label]
        ax.plot(g["start_date"], g["swr_annual"] * 100, lw=1.1, label=label)

    ax.axhline(4.0, color="black", ls="--", lw=1.2)
    ax.annotate(
        "the 4% rule",
        xy=(base["start_date"].iloc[10], 4.0),
        xytext=(base["start_date"].iloc[10], 4.6),
        fontsize=9,
    )
    worst = base[base["allocation"] == HEADLINE_ALLOCATION].nsmallest(1, "swr_annual").iloc[0]
    ax.annotate(
        f"worst 60/40 cohort\n{worst['start_date']:%b %Y}, {worst['swr_annual'] * 100:.2f}%",
        xy=(worst["start_date"], worst["swr_annual"] * 100),
        xytext=(worst["start_date"], 9.5),
        arrowprops=dict(arrowstyle="->", lw=0.9),
        fontsize=9,
        ha="center",
    )
    ax.set_xlabel("retirement start date")
    ax.set_ylabel("maximum sustainable withdrawal rate (% of initial balance, real)")
    ax.set_title(
        "30-year safe withdrawal rate by start month, US 1871-2023\n"
        "1,470 overlapping windows drawn from 5 independent ones",
        fontsize=11,
    )
    ax.set_ylim(2, 16.5)
    ax.legend(
        title="equity/bond",
        ncol=6,
        fontsize=9,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.11),
        frameon=False,
    )
    ax.grid(alpha=0.25)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _pct(frame: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    out = frame.copy()
    for c in cols:
        out[c] = (out[c] * 100).round(2)
    return out


def render_markdown(results: dict[str, pd.DataFrame], figure: str | None = None) -> str:
    summary = results["summary"]
    headline = summary[summary["allocation"] == HEADLINE_ALLOCATION].iloc[0]
    base = results["base"]

    disp = _pct(
        summary[
            [
                "allocation",
                "worst",
                "p5",
                "median",
                "p95",
                "best",
                "share_below_4pct",
            ]
        ],
        ["worst", "p5", "median", "p95", "best", "share_below_4pct"],
    ).rename(
        columns={
            "worst": "worst %",
            "p5": "5th pct %",
            "median": "median %",
            "p95": "95th pct %",
            "best": "best %",
            "share_below_4pct": "4% fails, share of starts %",
        }
    )

    worst_row = base[base["allocation"] == HEADLINE_ALLOCATION].nsmallest(1, "swr_annual").iloc[0]

    world = results["international"]
    rank = intl.us_rank(world)
    gaps = results["gaps"]
    lost = gaps[gaps["windows_lost_to_gaps"] > 0]

    lines = [
        "# Track 2: safe withdrawal rate stress test",
        "",
        "**Does the 4% rule hold across every historical 30-year retirement start "
        "date, or only the favorable ones?**",
        "",
        "**It does not hold.** Narrowly, in one cluster of start dates, but it does not.",
        "",
        f"At {HEADLINE_ALLOCATION} the worst 30-year cohort in the US record could have "
        f"sustained **{headline['worst'] * 100:.2f}%**, starting "
        f"{worst_row['start_date']:%B %Y}. That is "
        f"{abs(headline['worst'] - 0.04) * 100:.2f} percentage points BELOW four percent, "
        f"and a 4% withdrawal would have exhausted the portfolio in "
        f"{headline['share_below_4pct'] * 100:.1f}% of historical start months, all of "
        "them clustered in the mid-1960s. The rule is close to right, and 'close to "
        "right' is doing real work in that sentence.",
        "",
        "> **Read this number with the interval from track 9.** A block bootstrap puts "
        "[2.07%, 4.67%] around the 3.73% figure. The data cannot distinguish 3% from "
        "4.5%, so the direction of this finding stands but its decimal places do not, "
        "and the 3.1% failure share is one bad decade counted 46 times. An earlier "
        "version of this report framed the gap as a resolvable 27 basis points. That "
        "framing has been withdrawn. See "
        "[track 9](track9_falsification.md).",
        "",
        f"The median cohort could have sustained **{headline['median'] * 100:.2f}%**, "
        "which is not a small gap against the worst: it is the difference between a "
        "comfortable retirement and a frightening one, and it is invisible in any "
        "presentation that quotes a single number.",
        "",
        "The distribution matters more than its minimum. So does how little independent "
        "data sits behind it.",
        "",
        "And the rule does not survive leaving the United States. Across "
        f"{rank['n_countries']} countries in the annual layer, a 4% withdrawal failed at "
        f"least once in {rank['countries_where_4pct_ever_failed']} of them, and the US "
        f"has the {rank['rank_from_best']}rd highest floor of the lot. That section is "
        "below, and it is the more important half of this track.",
        "",
        "## Distribution by allocation",
        "",
        "30-year horizon, monthly withdrawals, monthly rebalancing, real returns, "
        "zero fees and taxes.",
        "",
        disp.to_markdown(index=False),
        "",
        f"Each row is {int(headline['n_overlapping_windows']):,} overlapping start dates "
        f"drawn from **{int(headline['n_independent_windows'])} non-overlapping 30-year "
        f"windows** ({headline['overlap_ratio']:.0f} overlapping windows per independent "
        "one). The percentiles above describe the historical record's shape. They are not "
        "a sampling distribution and a confidence interval must not be built from them; "
        "that is track 9's job.",
        "",
        "## What the table says",
        "",
        "**The worst case is not the all-equity portfolio.** 100/0 has the lowest floor "
        f"({summary.loc[summary['allocation'] == '100/0', 'worst'].iloc[0] * 100:.2f}%) "
        "and the highest median. Bond-heavy portfolios have a higher floor than all-equity "
        "but a much lower ceiling, and 0/100 fails a 4% withdrawal in roughly half of all "
        "historical start dates. The floor is maximized somewhere in the 75/25 to 60/40 "
        "range, which is where the conventional advice sits, and that is a point in the "
        "conventional advice's favor.",
        "",
        "**The bad cohorts are not the ones people expect.** The worst 30-year retirements "
        "in the US record did not start at the 1929 peak. They started in the mid-1960s, "
        "when a decade of high inflation ate a fixed real withdrawal from both sleeves at "
        "once. 1929 retirees were rescued by deflation and then by a long recovery; 1966 "
        "retirees were not.",
        "",
        results["worst_cohorts"]
        .assign(worst_swr_in_decade=lambda d: (d["worst_swr_in_decade"] * 100).round(2))
        .rename(columns={"worst_swr_in_decade": f"worst {HEADLINE_ALLOCATION} SWR in decade, %"})
        .to_markdown(index=False),
        "",
        "Decades rather than months, because ten adjacent worst months are one bad "
        "retirement listed ten times.",
        "",
        "## How much of this is modelling choice",
        "",
        "Shift in the "
        f"{HEADLINE_ALLOCATION} result, in percentage points, from changing one assumption:",
        "",
        sensitivity_table(results).round(3).to_markdown(index=False),
        "",
        "Two things worth noticing. First, the withdrawal-timing convention moves the "
        "worst case by less than a tenth of a percentage point, so the common complaint "
        "that these studies are sensitive to it is not supported here. Second, **never "
        "rebalancing raises the median and lowers the worst case**, which is the cleanest "
        "possible statement of what rebalancing actually does: it is a risk control, not "
        "a return enhancer. Track 5 tests that directly.",
        "",
        "The horizon matters far more than any of it. A 40-year retirement is a different "
        "question from a 30-year one and the 4% rule was never an answer to it.",
        "",
        "## The same question asked outside the United States",
        "",
        "The 4% rule is a US finding quoted as a general one. The annual layer lets us "
        f"ask the same question of {rank['n_countries']} countries at "
        f"{HEADLINE_ALLOCATION}, 30-year horizon, annual withdrawals.",
        "",
        _pct(
            world[
                [
                    "country",
                    "n_windows",
                    "worst",
                    "p25",
                    "median",
                    "worst_start",
                    "share_below_4pct",
                ]
            ],
            ["worst", "p25", "median", "share_below_4pct"],
        )
        .rename(
            columns={
                "n_windows": "windows",
                "worst": "worst %",
                "p25": "25th pct %",
                "median": "median %",
                "worst_start": "worst start",
                "share_below_4pct": "4% fails, share of starts %",
            }
        )
        .to_markdown(index=False),
        "",
        f"**The US ranks {rank['rank_from_best']} of {rank['n_countries']} on the worst "
        f"case.** Its floor of {rank['us_worst'] * 100:.2f}% is half again the median "
        f"country's {rank['median_country_worst'] * 100:.2f}%. At this baseline a 4% "
        f"withdrawal failed at least once in {rank['countries_where_4pct_ever_failed']} of "
        f"{rank['n_countries']} countries, a count whose range across 400 analyst "
        "configurations is in [the headline attack](headline_attack.md). A French retiree "
        "starting in 1943 could have sustained about a third of one percent.",
        "",
        "This does not mean the US result is wrong. It means the 4% rule is a statement "
        "about the country that won the century, and it was derived by looking only at "
        "that country. If you want it to be a statement about equity portfolios in "
        "general, the historical record does not support it.",
        "",
        "### And this table is too kind to the worst cases",
        "",
        "A 30-year window spanning a hole in the data is not a 30-year window, so those "
        "windows are dropped rather than bridged. The holes are the wars:",
        "",
        lost[["country", "missing_years", "usable_windows", "windows_lost_to_gaps"]]
        .rename(
            columns={
                "missing_years": "missing",
                "usable_windows": "usable",
                "windows_lost_to_gaps": "dropped",
            }
        )
        .to_markdown(index=False),
        "",
        "Germany loses 1944-1948 and Japan loses 1946-1947, which removes precisely the "
        "30-year retirements that went worst in those countries. Japan's floor above "
        "reads as the second best in the table, which is an artifact of the missing "
        "years and not a fact about Japan. Every international number here should be "
        "read as an upper bound.",
        "",
        "## Limits of this result",
        "",
        "- **Five independent windows.** Everything above rests on roughly five "
        "non-overlapping 30-year US histories. Track 9 re-runs this under a block "
        "bootstrap; treat the percentiles as provisional until it does.",
        "- **The monthly headline is US only.** The international section above uses "
        "the annual layer, which is coarser and ends in 2015. The two are not directly "
        "comparable to each other beyond the sign of the result.",
        "- **The international comparison omits the worst episodes**, because the data "
        "for Germany and Japan stops during the years the disaster happened.",
        "- **No fees, no taxes.** Every number is an upper bound. A 50 bps fee is roughly "
        "a 50 bps reduction in the sustainable rate.",
        "- **Success is defined as not hitting zero.** Ending a 30-year retirement with "
        "one dollar counts. Nobody would describe that outcome as a success.",
        "- **Fixed real spending is not how people behave.** Retirees cut spending in bad "
        "markets. A rule that permits any flexibility at all sustains more than these "
        "numbers, and the whole failure mode this track measures is partly an artifact of "
        "assuming none.",
        "",
        "## Reproduce",
        "",
        "```",
        "luckycentury swr",
        "```",
    ]
    if figure:
        lines += ["", f"![Safe withdrawal rate by start year]({figure})"]
    return "\n".join(lines)


def result_records(results: dict) -> list:
    from ... import results as res

    summary = results["summary"].set_index("allocation")
    base = results["base"]
    head = base[base["allocation"] == HEADLINE_ALLOCATION]
    worst_row = head.nsmallest(1, "swr_annual").iloc[0]
    world = results["international"].set_index("country")
    rank = intl.us_rank(results["international"])
    t = "track2"
    return [
        res.Result("track2.worst_60_40", float(summary.loc["60/40", "worst"]), "observed", t,
                   "worst 30-year US safe withdrawal rate at 60/40, monthly"),
        res.Result("track2.median_60_40", float(summary.loc["60/40", "median"]), "observed", t,
                   "median 30-year US safe withdrawal rate at 60/40, monthly"),
        res.Result("track2.worst_start_year", float(worst_row["start_date"].year), "observed", t,
                   "start year of the worst US cohort"),
        res.Result("track2.share_below_4pct", float(summary.loc["60/40", "share_below_4pct"]), "observed", t,
                   "share of US start months where 4% failed"),
        res.Result("track2.n_overlapping_30y", float(summary.loc["60/40", "n_overlapping_windows"]), "observed", t,
                   "overlapping 30-year windows"),
        res.Result("track2.n_independent_30y", float(summary.loc["60/40", "n_independent_windows"]), "observed", t,
                   "non-overlapping 30-year windows"),
        res.Result("track2.us_annual_floor", float(world.loc["USA", "worst"]), "observed", t,
                   "US worst case in the annual layer"),
        res.Result("track2.median_country_floor", rank["median_country_worst"], "observed", t,
                   "median country's worst case"),
        res.Result("track2.us_rank", float(rank["rank_from_best"]), "observed", t, "US rank on floor"),
        res.Result("track2.france_floor", float(world.loc["FRA", "worst"]), "observed", t, "France's worst case"),
    ]


def write(out_dir: Path, panel: pd.DataFrame | None = None, *, results_dir: Path | None = None) -> Path:
    from ... import results as res

    out_dir = Path(out_dir)
    results_dir = Path(results_dir) if results_dir else Path(out_dir).parent / "results"
    results = build_results(panel)
    res.write("track2", result_records(results), results_dir)
    figure = None
    try:
        fig_path = make_figure(results, out_dir / "figures" / "track2_swr_by_start_year.png")
        figure = f"figures/{fig_path.name}"
    except ImportError:
        pass
    report = out_dir / "track2_swr.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_markdown(results, figure))
    return report

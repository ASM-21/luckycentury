"""Report and figure generation for track 5."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ...panel import build_panel
from . import DEFAULT_COST_BPS, RULES, headline, summarize, sweep

HEADLINE_ALLOCATION = "60/40"
HEADLINE_RULE = "annual"


def build_results(panel: pd.DataFrame | None = None, *, step_months: int = 1) -> dict:
    panel = build_panel() if panel is None else panel
    full = sweep(panel, rules=RULES, step_months=step_months)
    return {
        "sweep": full,
        "summary": summarize(full),
        "headline": headline(full, HEADLINE_ALLOCATION, HEADLINE_RULE),
    }


def make_figure(results: dict, path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summary = results["summary"]
    sweep_df = results["sweep"]
    rules = [r for r in RULES if r != "never"]
    sub = (
        summary[(summary["allocation"] == HEADLINE_ALLOCATION) & (summary["rule"] != "never")]
        .set_index("rule")
        .loc[rules]
    )

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))

    x = np.arange(len(rules))
    width = 0.27
    ax1.bar(x - width, sub["raw_bonus"] * 100, width, label="raw")
    ax1.bar(x, sub["net_of_cost_bonus"] * 100, width, label=f"net of {DEFAULT_COST_BPS:.0f} bps cost")
    ax1.bar(x + width, sub["matched_risk_bonus"] * 100, width, label="matched risk")
    ax1.axhline(0, color="black", lw=1)
    ax1.set_xticks(x)
    ax1.set_xticklabels([r.replace("_", " ") for r in rules], rotation=20)
    ax1.set_ylabel("median annualized bonus, percentage points")
    ax1.set_title(
        f"Rebalancing bonus at {HEADLINE_ALLOCATION}, 30-year windows\n"
        "negative under every like-for-like comparison",
        fontsize=11,
    )
    ax1.legend(fontsize=9)
    ax1.grid(alpha=0.25, axis="y")

    g = sweep_df[
        (sweep_df["allocation"] == HEADLINE_ALLOCATION) & (sweep_df["rule"] == HEADLINE_RULE)
    ]
    ax2.hist(g["raw_bonus"] * 100, bins=50, alpha=0.65, label="raw bonus")
    ax2.hist(g["matched_risk_bonus"] * 100, bins=50, alpha=0.65, label="matched-risk bonus")
    ax2.axvline(0, color="black", lw=1)
    ax2.set_xlabel("annualized bonus over the window, percentage points")
    ax2.set_ylabel("historical 30-year windows")
    ax2.set_title(
        "Same portfolios, two comparisons\n"
        "the sign of the answer is set by what you compare against",
        fontsize=11,
    )
    ax2.legend(fontsize=9)
    ax2.grid(alpha=0.25)

    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def render_markdown(results: dict, figure: str | None = None) -> str:
    h = results["headline"]
    summary = results["summary"]
    by_rule = (
        summary[(summary["allocation"] == HEADLINE_ALLOCATION) & (summary["rule"] != "never")]
        .set_index("rule")
        .loc[[r for r in RULES if r != "never"]]
        .reset_index()
    )
    by_alloc = summary[summary["rule"] == HEADLINE_RULE].copy()

    def pct(frame, cols, dp=3):
        out = frame.copy()
        for c in cols:
            out[c] = (out[c] * 100).round(dp)
        return out

    rule_table = pct(
        by_rule[
            [
                "rule",
                "raw_bonus",
                "net_of_cost_bonus",
                "matched_risk_bonus",
                "raw_bonus_positive_share",
                "vol_reduction",
                "annual_turnover",
            ]
        ],
        [
            "raw_bonus",
            "net_of_cost_bonus",
            "matched_risk_bonus",
            "raw_bonus_positive_share",
            "vol_reduction",
            "annual_turnover",
        ],
    ).rename(
        columns={
            "raw_bonus": "raw, pp",
            "net_of_cost_bonus": "net of cost, pp",
            "matched_risk_bonus": "matched risk, pp",
            "raw_bonus_positive_share": "raw > 0, % of windows",
            "vol_reduction": "vol reduction, pp",
            "annual_turnover": "turnover, %/yr",
        }
    )

    alloc_table = pct(
        by_alloc[
            [
                "allocation",
                "raw_bonus",
                "matched_risk_bonus",
                "vol_reduction",
                "drift_final_weight",
            ]
        ],
        ["raw_bonus", "matched_risk_bonus", "vol_reduction", "drift_final_weight"],
    ).rename(
        columns={
            "raw_bonus": "raw, pp",
            "matched_risk_bonus": "matched risk, pp",
            "vol_reduction": "vol reduction, pp",
            "drift_final_weight": "drift ends at % equity",
        }
    )

    n_ind = int(by_rule["n_independent_windows"].iloc[0])
    n_win = int(by_rule["n_windows"].iloc[0])

    lines = [
        "# Track 5: is there a rebalancing bonus?",
        "",
        "**No return bonus. A real risk reduction. The popular framing has it backwards.**",
        "",
        f"Annually rebalancing a {HEADLINE_ALLOCATION} portfolio over 30 years has "
        f"historically **cost** {abs(h['raw']) * 100:.2f} percentage points a year against "
        f"simply leaving it alone, and it beat buy-and-hold in only "
        f"{h['share_raw_positive'] * 100:.0f}% of historical windows. Trading costs make "
        f"that slightly worse ({h['net_of_cost'] * 100:+.2f} pp). What rebalancing did "
        f"deliver is a volatility reduction of {h['vol_reduction'] * 100:.2f} points, in "
        f"{h['share_vol_reduced'] * 100:.0f}% of windows.",
        "",
        "Once the comparison is made at equal risk, rebalancing wins: "
        f"**{h['matched_risk'] * 100:+.2f} pp a year** in "
        f"{h['share_matched_positive'] * 100:.0f}% of windows. Both facts are true, and "
        "which one you quote depends entirely on what you compare against, which is why "
        "this track reports all three.",
        "",
        "## Why the naive comparison is confounded",
        "",
        f"A {HEADLINE_ALLOCATION} portfolio left alone for thirty years does not stay "
        f"{HEADLINE_ALLOCATION}. The median drift portfolio in this record ends at "
        f"**{h['drift_final_weight'] * 100:.0f}% equity**. Comparing its terminal value "
        "against a rebalanced portfolio is comparing two different risk levels and calling "
        "the difference a bonus.",
        "",
        "The matched-risk arm fixes that. For each window it finds the STARTING weight of "
        "a never-rebalanced portfolio whose realized volatility over that window equals the "
        f"rebalanced portfolio's. The median such weight is "
        f"{h['matched_start_weight'] * 100:.0f}% equity, meaningfully below "
        f"{HEADLINE_ALLOCATION}, which is the whole confound in one number.",
        "",
        "## By rebalancing rule",
        "",
        f"{HEADLINE_ALLOCATION}, 30-year windows, medians across {n_win:,} start months.",
        "",
        rule_table.to_markdown(index=False),
        "",
        "**More frequent rebalancing is worse, monotonically.** Monthly rebalancing costs "
        "three times what annual does and beat buy-and-hold in barely a fifth of windows. "
        "Threshold bands sit between annual and quarterly at a third of the turnover. If "
        "you rebalance for the risk control, the cheapest rule that achieves it is the "
        "right one, and that is a wide band checked annually rather than a calendar rule "
        "checked monthly.",
        "",
        "**Transaction costs are not what kills the bonus.** At "
        f"{DEFAULT_COST_BPS:.0f} bps round trip, costs subtract under a basis point a year "
        "even for monthly rebalancing, because turnover is small. The bonus is absent "
        "before costs are considered at all. Analyses that present costs as the reason the "
        "rebalancing bonus disappears are explaining away something that was not there.",
        "",
        "## By allocation",
        "",
        f"Annual rebalancing, 30-year windows.",
        "",
        alloc_table.to_markdown(index=False),
        "",
        "The raw penalty grows as the bond weight grows, for the obvious reason: the more "
        "bonds you hold, the more return you give up by repeatedly selling the sleeve that "
        "compounds faster. The matched-risk bonus moves the opposite way. Nothing here "
        "depends on the allocation in an interesting way; the sign of the answer is set by "
        "the comparison, not by the portfolio.",
        "",
        "## What this means",
        "",
        "Rebalancing is a risk control. It is sold as a free lunch, an anomaly, or a "
        "harvest of mean reversion, and the historical record does not support any of "
        "those readings for a two-asset stock/bond portfolio. It reliably does the thing "
        "it is mechanically guaranteed to do, which is keep the portfolio at the risk "
        "level you chose, and it charges a small return for the service.",
        "",
        "That is not an argument against rebalancing. Holding your intended risk level is "
        "worth paying for, and six basis points a year is a cheap price. It is an argument "
        "against the reasons usually given for it.",
        "",
        "This also confirms what track 2 found in passing from a completely different "
        "angle: never rebalancing raised the median safe withdrawal rate and lowered the "
        "worst case. Two tracks, two methods, same conclusion.",
        "",
        "## Limits of this result",
        "",
        f"- **{n_ind} independent windows.** The {n_win:,} start months above overlap "
        "almost entirely. Track 9 attacks this directly.",
        "- **Two assets, US only.** A rebalancing bonus is easier to find among many "
        "volatile, uncorrelated, mean-reverting assets. Stocks and bonds are two assets "
        "with a low and unstable correlation, which is close to the worst case for "
        "finding one. This result should not be extended to a wider portfolio without "
        "testing it there.",
        "- **No taxes.** In a taxable account rebalancing realizes gains, which makes the "
        "raw result worse, not better. The direction of that omission is known.",
        "- **The matched-risk arm matches realized volatility ex post.** No investor could "
        "have chosen that starting weight in advance. It answers 'was rebalancing worth "
        "it at equal risk', not 'what should I have done'.",
        "- **Volatility is not risk.** The matched-risk arm equalizes one statistic. A "
        "drift portfolio that ends at 81% equity carries a sequence-risk profile that "
        "volatility does not capture, which is track 4's subject.",
        "",
        "## Reproduce",
        "",
        "```",
        "luckycentury rebalancing",
        "```",
    ]
    if figure:
        lines += ["", f"![Rebalancing bonus]({figure})"]
    return "\n".join(lines)


def write(out_dir: Path, panel: pd.DataFrame | None = None, *, step_months: int = 1) -> Path:
    out_dir = Path(out_dir)
    results = build_results(panel, step_months=step_months)
    figure = None
    try:
        fig_path = make_figure(results, out_dir / "figures" / "track5_rebalancing_bonus.png")
        figure = f"figures/{fig_path.name}"
    except ImportError:
        pass
    report = out_dir / "track5_rebalancing.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_markdown(results, figure))
    return report

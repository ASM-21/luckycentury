"""Report, figure and results for track 7."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ...panel import build_panel
from ...sources import goyal_welch
from . import (
    DEFAULT_HORIZON_YEARS,
    DEFAULT_RESERVE_FRACTIONS,
    DEFAULT_TRIGGERS,
    HEADLINE_RESERVE,
    HEADLINE_TRIGGER,
    TRIGGER_BASES,
    sweep,
)

CRSP_START = "1926-01-01"
HORIZONS = (10, 20, 30)


def build_results(
    panel: pd.DataFrame | None = None,
    *,
    alt_panel: pd.DataFrame | None = None,
    cache_dir: Path | None = None,
) -> dict:
    panel = build_panel(cache_dir=cache_dir) if panel is None else panel
    if alt_panel is None:
        alt_panel = goyal_welch.build_alternative_us(cache_dir=cache_dir)

    grid = sweep(panel)
    zero = sweep(panel, idle_cash="zero")
    robustness = pd.concat(
        [
            sweep(panel, horizon_years=hz, trigger_basis=basis, label=f"{hz}y, {basis} trigger")
            for hz in HORIZONS
            for basis in TRIGGER_BASES
        ]
        + [
            sweep(panel, start="1915-01-01", label="1915+"),
            sweep(alt_panel, label="CRSP month-end, 1926+"),
        ],
        ignore_index=True,
    )
    shiller_1926 = sweep(panel, start=CRSP_START, label="Shiller, 1926+")
    crsp = sweep(alt_panel, label="CRSP month-end, 1926+")
    return {
        "grid": grid,
        "zero": zero,
        "robustness": robustness,
        "shiller_1926": shiller_1926,
        "crsp": crsp,
    }


def _cell(frame: pd.DataFrame, trigger: float, reserve: float) -> pd.Series:
    sel = frame[
        (frame["trigger"].round(4) == round(trigger, 4))
        & (frame["reserve_fraction"].round(4) == round(reserve, 4))
    ]
    if sel.empty:
        raise KeyError(f"no row for trigger={trigger} reserve={reserve}")
    return sel.iloc[0]


def headline(results: dict) -> dict:
    g = results["grid"]
    row = _cell(g, HEADLINE_TRIGGER, HEADLINE_RESERVE)
    zero = _cell(results["zero"], HEADLINE_TRIGGER, HEADLINE_RESERVE)
    rob = results["robustness"]
    sh = _cell(results["shiller_1926"], HEADLINE_TRIGGER, HEADLINE_RESERVE)
    cr = _cell(results["crsp"], HEADLINE_TRIGGER, HEADLINE_RESERVE)
    best = g.loc[g["mean_gap"].idxmax()]
    return {
        **row.to_dict(),
        "zero_mean_gap": float(zero["mean_gap"]),
        "zero_win_rate": float(zero["dip_win_rate"]),
        "cash_credit_shift": float(row["mean_gap"] - zero["mean_gap"]),
        "grid_cells": int(len(g)),
        "grid_negative": int((g["mean_gap"] < 0).sum()),
        "grid_best_mean_gap": float(best["mean_gap"]),
        "grid_best_trigger": float(best["trigger"]),
        "grid_best_reserve": float(best["reserve_fraction"]),
        "grid_max_win_rate": float(g["dip_win_rate"].max()),
        "robust_configs": int(len(rob)),
        "robust_negative": int((rob["mean_gap"] < 0).sum()),
        "shiller_1926_mean_gap": float(sh["mean_gap"]),
        "crsp_mean_gap": float(cr["mean_gap"]),
        "shiller_1926_triggered": float(sh["share_months_triggered"]),
        "crsp_triggered": float(cr["share_months_triggered"]),
    }


def make_figure(results: dict, path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    g = results["grid"]
    sh = results["shiller_1926"]
    cr = results["crsp"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))

    for f in DEFAULT_RESERVE_FRACTIONS:
        sub = g[g["reserve_fraction"] == f].sort_values("trigger")
        ax1.plot(sub["trigger"] * 100, sub["mean_gap"] * 100, "o-",
                 label=f"reserve {f * 100:.0f}% of each contribution")
    ax1.axhline(0, color="black", lw=1)
    ax1.axvspan((HEADLINE_TRIGGER - 0.05) * 100, (HEADLINE_TRIGGER + 0.05) * 100,
                color="grey", alpha=0.12, label="headline trigger +/- 5 pp")
    ax1.set_xlabel("drawdown trigger, % below all-time high")
    ax1.set_ylabel("dip-buyer vs stay-the-course, mean % of ending wealth")
    ax1.set_title(
        f"Buy the dip, {DEFAULT_HORIZON_YEARS}-year contribution windows, 1871+\n"
        "behind on average at every trigger and reserve size",
        fontsize=11,
    )
    ax1.legend(fontsize=9)
    ax1.grid(alpha=0.25)

    for frame, label, style in ((sh, "Shiller monthly averages", "o-"), (cr, "CRSP month-end", "s--")):
        sub = frame[frame["reserve_fraction"] == HEADLINE_RESERVE].sort_values("trigger")
        ax2.plot(sub["trigger"] * 100, sub["mean_gap"] * 100, style, label=label)
    ax2.axhline(0, color="black", lw=1)
    ax2.set_xlabel("drawdown trigger, % below all-time high")
    ax2.set_ylabel("mean % of ending wealth")
    ax2.set_title(
        f"Same months (1926+), two index constructions, {HEADLINE_RESERVE * 100:.0f}% reserve\n"
        "the smoothing moves the size, not the sign",
        fontsize=11,
    )
    ax2.legend(fontsize=9)
    ax2.grid(alpha=0.25)

    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _pct(v: float, dp: int = 1) -> str:
    return f"{v * 100:.{dp}f}%"


def render_markdown(results: dict, figure: str | None = None) -> str:
    h = headline(results)
    g = results["grid"]

    pivot_gap = (
        g.pivot(index="trigger", columns="reserve_fraction", values="mean_gap") * 100
    ).round(1)
    pivot_gap.index = [f"{t * 100:.0f}%" for t in pivot_gap.index]
    pivot_gap.columns = [f"reserve {c * 100:.0f}%" for c in pivot_gap.columns]
    pivot_win = (
        g.pivot(index="trigger", columns="reserve_fraction", values="dip_win_rate") * 100
    ).round(0)
    pivot_win.index = pivot_gap.index
    pivot_win.columns = pivot_gap.columns

    sens = g[g["reserve_fraction"] == HEADLINE_RESERVE].sort_values("trigger")
    sens = sens[
        (sens["trigger"] >= HEADLINE_TRIGGER - 0.05 - 1e-9)
        & (sens["trigger"] <= HEADLINE_TRIGGER + 0.05 + 1e-9)
    ]
    sens_table = pd.DataFrame(
        {
            "trigger": [f"{t * 100:.0f}%" for t in sens["trigger"]],
            "months the trigger held, %": (sens["share_months_triggered"] * 100).round(1),
            "dip-buyer ahead, %": (sens["dip_win_rate"] * 100).round(1),
            "mean gap, %": (sens["mean_gap"] * 100).round(2),
            "median gap, %": (sens["median_gap"] * 100).round(2),
            "average wealth in cash, %": (sens["avg_cash_share"] * 100).round(1),
            "windows never deployed, %": (sens["share_never_deployed"] * 100).round(1),
        }
    )

    sh = results["shiller_1926"]
    cr = results["crsp"]
    smooth = []
    for t in DEFAULT_TRIGGERS:
        a = _cell(sh, t, HEADLINE_RESERVE)
        c = _cell(cr, t, HEADLINE_RESERVE)
        smooth.append(
            {
                "trigger": f"{t * 100:.0f}%",
                "months triggered, Shiller %": round(a["share_months_triggered"] * 100, 1),
                "months triggered, CRSP %": round(c["share_months_triggered"] * 100, 1),
                "mean gap, Shiller %": round(a["mean_gap"] * 100, 2),
                "mean gap, CRSP %": round(c["mean_gap"] * 100, 2),
            }
        )
    smooth = pd.DataFrame(smooth)
    crsp_less_bad = int(
        sum(
            _cell(cr, t, HEADLINE_RESERVE)["mean_gap"] > _cell(sh, t, HEADLINE_RESERVE)["mean_gap"]
            for t in DEFAULT_TRIGGERS
        )
    )

    crsp_fires_more = int(
        sum(
            _cell(cr, t, HEADLINE_RESERVE)["share_months_triggered"]
            > _cell(sh, t, HEADLINE_RESERVE)["share_months_triggered"]
            for t in DEFAULT_TRIGGERS
        )
    )
    sign_agrees = all(
        (_cell(cr, t, HEADLINE_RESERVE)["mean_gap"] < 0)
        == (_cell(sh, t, HEADLINE_RESERVE)["mean_gap"] < 0)
        for t in DEFAULT_TRIGGERS
    )

    rob = results["robustness"]
    rob_rows = []
    for label, sub in rob.groupby("sample", sort=False):
        cell = _cell(sub, HEADLINE_TRIGGER, HEADLINE_RESERVE)
        rob_rows.append(
            {
                "configuration": label,
                "independent windows": int(cell["n_independent_windows"]),
                "headline cell, mean gap %": round(cell["mean_gap"] * 100, 2),
                "headline cell, dip ahead %": round(cell["dip_win_rate"] * 100, 1),
                "cells with a negative mean gap": f"{int((sub['mean_gap'] < 0).sum())} of {len(sub)}",
            }
        )
    rob_table = pd.DataFrame(rob_rows)

    zero = results["zero"]
    cash_rows = []
    for t in (0.10, HEADLINE_TRIGGER, 0.30):
        b_ = _cell(g, t, HEADLINE_RESERVE)
        z_ = _cell(zero, t, HEADLINE_RESERVE)
        cash_rows.append(
            {
                "trigger": f"{t * 100:.0f}%",
                "mean gap, reserve earns bills %": round(b_["mean_gap"] * 100, 2),
                "mean gap, reserve earns zero %": round(z_["mean_gap"] * 100, 2),
                "dip ahead, bills %": round(b_["dip_win_rate"] * 100, 1),
                "dip ahead, zero %": round(z_["dip_win_rate"] * 100, 1),
            }
        )

    lines = [
        "# Track 7: buy the dip versus stay the course",
        "",
        f"**Holding back half of each contribution and deploying it after a "
        f"{HEADLINE_TRIGGER * 100:.0f}% drawdown left the investor behind in "
        f"{_pct(1 - h['dip_win_rate'], 0)} of {DEFAULT_HORIZON_YEARS}-year windows, by "
        f"{_pct(abs(h['mean_gap']), 1)} of ending wealth on average. The mean gap was "
        f"negative in {h['robust_negative']} of {h['robust_configs']} configurations "
        "tested.**",
        "",
        "Two investors put 1 real dollar a month into US equities for "
        f"{DEFAULT_HORIZON_YEARS} years, starting in every month of the record. One "
        "invests each dollar on arrival. The other invests part of each dollar and keeps "
        "the rest in a cash reserve earning the real bill rate; whenever the market closed "
        "the previous month at least the trigger below its all-time high, it invests the "
        "whole reserve. Both put in the same money; undeployed cash at the end still counts.",
        "",
        f"The {int(h['n_windows']):,} start months contain **{int(h['n_independent_windows'])} "
        f"non-overlapping {DEFAULT_HORIZON_YEARS}-year windows** (overlap ratio "
        f"{h['overlap_ratio']:.0f}). Track 9 puts an interval on the headline: the average "
        "cost holds under resampling, and so does its sign in a market with no memory, but "
        f"the share of windows lost does not. Read the win rates below as the shape of "
        f"{int(h['n_independent_windows'])} histories, not as odds.",
        "",
        "## The headline, and what it costs",
        "",
        f"At a {HEADLINE_TRIGGER * 100:.0f}% trigger with half of each contribution held back, "
        f"the dip-buyer was ahead in {_pct(h['dip_win_rate'], 0)} of windows. When it won, "
        f"it won by {_pct(h['dip_margin_when_wins'], 1)} on average; when it lost, it lost "
        f"by {_pct(abs(h['dip_shortfall_when_loses']), 1)}. It held "
        f"{_pct(h['avg_cash_share'], 1)} of its wealth in cash on average, and in "
        f"{_pct(h['share_never_deployed'], 1)} of windows the trigger never fired at all, so "
        "the reserve simply sat in bills for 20 years.",
        "",
        "That is the whole mechanism. The dip-buyer's edge, buying at lower prices, is real "
        "when a drawdown comes. Its cost, holding cash while the market rises, is paid "
        "every month a drawdown does not come, and in this record that is most months.",
        "",
        "## By trigger and reserve size",
        "",
        "Mean gap, dip-buyer minus stay-the-course, % of ending wealth:",
        "",
        pivot_gap.to_markdown(),
        "",
        "Share of windows in which the dip-buyer finished ahead, %:",
        "",
        pivot_win.to_markdown(),
        "",
        f"{h['grid_negative']} of {h['grid_cells']} cells have a negative mean gap. "
        "The least bad was a "
        f"{h['grid_best_trigger'] * 100:.0f}% trigger with a "
        f"{h['grid_best_reserve'] * 100:.0f}% reserve, at "
        f"{h['grid_best_mean_gap'] * 100:+.2f}%, which is the smallest possible bet on the "
        "strategy. A bigger reserve and a deeper trigger are both worse, because both mean "
        "more cash for longer. No cell had the dip-buyer ahead in more than "
        f"{_pct(h['grid_max_win_rate'], 0)} of windows.",
        "",
        "**The reserve size sets the size of the bet, not its odds.** The win rate is "
        "identical in every column, and the gap scales exactly with the reserve. That is "
        "arithmetic, not a coincidence: a dip-buyer holding back a fraction f of each "
        "contribution has exactly the wealth of a portfolio that is (1 - f) "
        "stay-the-course and f all-in dip-buyer, so its gap is f times the all-in gap. "
        "Only the trigger changes the odds.",
        "",
        "## Sensitivity to the trigger, and the smoothing artifact",
        "",
        "The spec requires the result at triggers 5 percentage points looser and tighter "
        "than the headline, because Shiller's prices are monthly averages of daily closes "
        "and a 20% trigger on them does not fire where one on daily closes would.",
        "",
        sens_table.to_markdown(index=False),
        "",
        "Re-running on CRSP month-end closes over exactly the same months:",
        "",
        smooth.to_markdown(index=False),
        "",
        f"Month-end closes reached the trigger in more months than monthly averages at "
        f"{crsp_fires_more} of {len(DEFAULT_TRIGGERS)} triggers. The dip-buyer did better "
        f"on CRSP at {crsp_less_bad} of {len(DEFAULT_TRIGGERS)} triggers, so on this "
        "evidence Shiller's smoothing biases the comparison "
        + ("slightly AGAINST dip-buying" if crsp_less_bad > len(DEFAULT_TRIGGERS) / 2
           else "slightly IN FAVOUR of dip-buying")
        + ". Daily closes would fire earlier still, and this track cannot measure that, "
        "so the direction of the remaining bias is unknown. "
        + ("What it can say is that the sign of the result is the same on both "
           "constructions at every trigger."
           if sign_agrees else
           "The sign of the result differs between constructions at some triggers, "
           "which is itself the finding: there the answer depends on the index."),
        "",
        "## Charging the reserve",
        "",
        pd.DataFrame(cash_rows).to_markdown(index=False),
        "",
        "Letting the reserve earn nothing, rather than the bill rate, would have made the "
        f"headline gap {h['cash_credit_shift'] * 100:.2f} points worse. The correct charge "
        "for holding the reserve is the equity return given up minus the bill return "
        "earned; charging the whole equity return overstates the case against dip-buying. "
        "With the reserve credited correctly, it still loses.",
        "",
        "## Robustness",
        "",
        rob_table.to_markdown(index=False),
        "",
        "Across horizons, trigger bases, samples and both index constructions, the "
        f"mean gap was negative in {h['robust_negative']} of {h['robust_configs']} "
        "trigger and reserve configurations.",
        "",
        "## What this means",
        "",
        "Waiting for a dip is a bet that a drawdown arrives soon enough, and deep enough, to "
        "repay the return given up while waiting. Historically it usually did not. At the "
        f"headline setting the dip-buyer's 5th-percentile outcome was "
        f"{(h['dip_p5'] / h['stay_p5'] - 1) * 100:+.1f}% against stay-the-course's, while "
        f"its mean was {_pct(abs(h['mean_gap']), 1)} lower, because the reserve is cash. "
        "That is the same shape as "
        "track 3: a strategy that holds more cash trades away mean for a slightly better "
        "floor. As a way to beat the market it fails; as a way to feel ready for a crash it "
        "is a risk decision with a measurable price.",
        "",
        "## Limits of this result",
        "",
        f"- **{int(h['n_independent_windows'])} independent windows.** Every percentage is a "
        "shape, not a sample statistic. Track 9 attacks the headline.",
        "- **The trigger is measured on a total-return index**, not a price index, because "
        "the panel carries returns. Dividends make drawdowns somewhat shallower, so each "
        "trigger fires a little less than the same trigger on a price chart.",
        "- **Monthly data.** Daily closes reach each trigger earlier and more often than "
        "either monthly basis here. The CRSP comparison measures one step of that "
        "smoothing, not all of it.",
        "- **One rule.** The dip-buyer deploys everything at once and re-arms immediately. "
        "Staged deployment, or a trigger relative to a recent rather than all-time high, "
        "are different strategies and are not tested.",
        "- **No fees or taxes.** The reserve's interest would be taxed as income, which "
        "makes dip-buying slightly worse.",
        "",
        "## Reproduce",
        "",
        "```",
        "luckycentury dip",
        "```",
    ]
    if figure:
        lines += ["", f"![Buy the dip against stay the course]({figure})"]
    return "\n".join(lines)


def result_records(results: dict) -> list:
    from ... import results as res

    h = headline(results)
    t = "track7"
    return [
        res.Result("track7.dip_win_rate", h["dip_win_rate"], "observed", t,
                   "share of 20-year windows in which the dip-buyer (20% trigger, 50% reserve) finished ahead"),
        res.Result("track7.mean_gap", h["mean_gap"], "observed", t,
                   "mean dip-buyer gap against stay-the-course, share of ending wealth"),
        res.Result("track7.median_gap", h["median_gap"], "observed", t,
                   "median dip-buyer gap against stay-the-course"),
        res.Result("track7.avg_cash_share", h["avg_cash_share"], "observed", t,
                   "average share of the dip-buyer's wealth held in cash"),
        res.Result("track7.share_never_deployed", h["share_never_deployed"], "observed", t,
                   "share of windows in which the trigger never fired"),
        res.Result("track7.cash_credit_shift", h["cash_credit_shift"], "observed", t,
                   "how much worse the gap looks if the reserve earned zero"),
        res.Result("track7.grid_best_mean_gap", h["grid_best_mean_gap"], "observed", t,
                   "least negative mean gap across the trigger and reserve grid"),
        res.Result("track7.robust_negative", float(h["robust_negative"]), "observed", t,
                   "configurations with a negative mean gap"),
        res.Result("track7.robust_configs", float(h["robust_configs"]), "observed", t,
                   "configurations tested"),
        res.Result("track7.crsp_mean_gap", h["crsp_mean_gap"], "observed", t,
                   "headline mean gap on the CRSP month-end basis, 1926+"),
        res.Result("track7.shiller_1926_mean_gap", h["shiller_1926_mean_gap"], "observed", t,
                   "headline mean gap on the Shiller basis over the same 1926+ months"),
        res.Result("track7.n_independent_20y", float(h["n_independent_windows"]), "observed", t,
                   "non-overlapping 20-year windows behind the distribution"),
    ]


def write(
    out_dir: Path,
    panel: pd.DataFrame | None = None,
    *,
    cache_dir: Path | None = None,
    results_dir: Path | None = None,
) -> Path:
    from ... import results as res

    out_dir = Path(out_dir)
    results_dir = Path(results_dir) if results_dir else out_dir.parent / "results"
    results = build_results(panel, cache_dir=cache_dir)
    res.write("track7", result_records(results), results_dir)
    figure = None
    try:
        fig_path = make_figure(results, out_dir / "figures" / "track7_dip.png")
        figure = f"figures/{fig_path.name}"
    except ImportError:
        pass
    report = out_dir / "track7_dip.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_markdown(results, figure))
    return report

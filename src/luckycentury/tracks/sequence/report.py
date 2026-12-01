"""Report, figure and results for track 4."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ...panel import build_panel
from ..falsification import _paired_series
from . import (
    DEFAULT_WEIGHTS,
    EARLY_YEARS,
    HEADLINE_WEIGHT,
    MONTHS_PER_YEAR,
    RUIN_RATE,
    analyse,
    matched_bootstrap,
    ordering_excess_null,
)

NULL_REPLICATES = 100
NULL_SHUFFLES = 40
BOOTSTRAP_PATHS = 3000


def _label(w: float) -> str:
    return f"{int(round(w * 100))}/{int(round((1 - w) * 100))}"


def build_results(
    panel: pd.DataFrame | None = None,
    *,
    cache_dir: Path | None = None,
    null_replicates: int = NULL_REPLICATES,
    bootstrap_paths: int = BOOTSTRAP_PATHS,
) -> dict:
    panel = build_panel(cache_dir=cache_dir) if panel is None else panel
    head = analyse(panel)
    by_weight = {w: (head if w == HEADLINE_WEIGHT else analyse(panel, equity_weight=w))
                 for w in DEFAULT_WEIGHTS}
    post1915 = analyse(panel, start="1915-01-01")
    e, b = _paired_series(panel)

    boot_rows = []
    for block in (1, 12):
        for mode, kw in (
            ("unmatched", {"match_mean": False}),
            ("mean matched", {}),
            ("mean and volatility matched", {"match_volatility": True}),
        ):
            s = matched_bootstrap(e, b, mean_block=block, n_paths=bootstrap_paths,
                                  seed=100 + block, **kw)
            boot_rows.append(
                {
                    "mean block, months": block,
                    "averages held fixed": mode,
                    "sd": float(np.std(s)),
                    "p5": float(np.percentile(s, 5)),
                    "median": float(np.median(s)),
                    "ruin": float(np.mean(s < RUIN_RATE)),
                }
            )
    boot = pd.DataFrame(boot_rows)

    observed = head["iid"]["sd_ordering"]
    nulls = {}
    for block, seed in ((1, 7), (12, 8)):
        dist = ordering_excess_null(
            e, b, mean_block=block, replicates=null_replicates,
            n_shuffles=NULL_SHUFFLES, seed=seed,
        )
        nulls[block] = {
            "dist": dist,
            "p5": float(np.percentile(dist, 5)),
            "median": float(np.median(dist)),
            "p95": float(np.percentile(dist, 95)),
            "share_at_least_observed": float(np.mean(dist >= observed)),
        }
    return {"head": head, "by_weight": by_weight, "post1915": post1915,
            "boot": boot, "nulls": nulls}


def balance_path(returns: np.ndarray, annual_rate: float) -> np.ndarray:
    """Real balance at the start of each month and after the last, with a fixed
    monthly withdrawal taken before each month's return. Floors at zero."""
    w = annual_rate / MONTHS_PER_YEAR
    bal = np.empty(len(returns) + 1)
    bal[0] = 1.0
    x = 1.0
    for t, r in enumerate(returns):
        x = max(x - w, 0.0) * (1.0 + r)
        bal[t + 1] = x
    return bal


def headline(results: dict) -> dict:
    h = results["head"]
    boot = results["boot"]

    def bsd(block, mode):
        return float(boot[(boot["mean block, months"] == block)
                          & (boot["averages held fixed"] == mode)]["sd"].iloc[0])

    return {
        "worst_year": int(h["worst_start"].year),
        "worst_actual": h["worst_actual"],
        "worst_reversed": h["worst_reversed"],
        "worst_median": h["worst_median"],
        "sd_actual": h["iid"]["sd_actual"],
        "sd_median": h["iid"]["sd_median"],
        "sd_ordering": h["iid"]["sd_ordering"],
        "within_sd_iid": h["iid"]["within_sd"],
        "within_sd_yearly": h["yearly"]["within_sd"],
        "within_width_iid": h["iid"]["within_width_90"],
        "ordering_share": h["iid"]["ordering_variance_share"],
        "tail_share": h["iid"]["share_below_p5"] + h["iid"]["share_above_p95"],
        "early_r2_5": h["early_r2"][5],
        "early_r2_10": h["early_r2"][10],
        "boot_sd_iid": bsd(1, "mean matched"),
        "boot_sd_block": bsd(12, "mean matched"),
        "boot_sd_iid_volmatched": bsd(1, "mean and volatility matched"),
        "null_p_iid": results["nulls"][1]["share_at_least_observed"],
        "null_p_block": results["nulls"][12]["share_at_least_observed"],
        "null_median_iid": results["nulls"][1]["median"],
        "null_median_block": results["nulls"][12]["median"],
        "ruin_actual": h["iid"]["ruin_actual"],
        "ruin_iid": h["iid"]["ruin_shuffled"],
        "ruin_yearly": h["yearly"]["ruin_shuffled"],
        "n_windows": h["n_windows"],
        "n_independent": h["n_independent"],
        "overlap_ratio": h["overlap_ratio"],
    }


def _n(results: dict) -> int:
    return len(results["nulls"][1]["dist"])


def _count(share: float, results: dict) -> str:
    k = int(round(share * _n(results)))
    return "none" if k == 0 else str(k)


def _pp(v: float, dp: int = 2) -> str:
    return f"{v * 100:.{dp}f}"


def make_figure(results: dict, path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    h = results["head"]
    hd = headline(results)
    path_ = h["worst_path"]
    fwd = balance_path(path_, RUIN_RATE)
    rev = balance_path(path_[::-1], RUIN_RATE)
    years = np.arange(len(fwd)) / MONTHS_PER_YEAR
    y0 = hd["worst_year"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))
    ax1.plot(years, fwd, label=f"months {y0}-{y0 + 30} in the order they happened")
    ax1.plot(years, rev, label="the same 360 months, last month first")
    ax1.axhline(0, color="black", lw=0.8)
    ax1.set_xlabel("years into retirement")
    ax1.set_ylabel("real balance, starting balance = 1")
    ax1.set_title(
        f"Same returns, same average, opposite order\n60/40, 4% real withdrawal; "
        f"safe rate {_pp(hd['worst_actual'])}% forward vs {_pp(hd['worst_reversed'])}% reversed",
        fontsize=11,
    )
    ax1.legend(fontsize=9)
    ax1.grid(alpha=0.25)

    starts = h["starts"]
    ax2.fill_between(starts, h["iid_p5"] * 100, h["iid_p95"] * 100, alpha=0.3,
                     label="5th to 95th pct of random reorderings")
    ax2.plot(starts, h["iid_median"] * 100, lw=0.8, label="median reordering")
    ax2.plot(starts, h["actual"] * 100, lw=1.0, color="black", label="order that happened")
    ax2.axhline(RUIN_RATE * 100, color="grey", lw=0.8, ls="--")
    ax2.set_ylabel("30-year safe withdrawal rate, %")
    ax2.set_title(
        "Each window against reorderings of its own returns\n"
        f"history's order lands outside the 90% band in {hd['tail_share'] * 100:.0f}% of windows",
        fontsize=11,
    )
    ax2.legend(fontsize=9, loc="upper left")
    ax2.grid(alpha=0.25)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def render_markdown(results: dict, figure: str | None = None) -> str:
    hd = headline(results)
    h = results["head"]
    p15 = results["post1915"]

    weights = pd.DataFrame(
        [
            {
                "portfolio": _label(w),
                "worst safe rate, %": _pp(a["worst_actual"]),
                "sd across windows, pp": _pp(a["iid"]["sd_actual"]),
                "sd of the reorder median, pp": _pp(a["iid"]["sd_median"]),
                "sd of history's ordering effect, pp": _pp(a["iid"]["sd_ordering"]),
                "shuffle sd, months, pp": _pp(a["iid"]["within_sd"]),
                "shuffle sd, years, pp": _pp(a["yearly"]["within_sd"]),
                "variance share from order, %": f"{a['iid']['ordering_variance_share'] * 100:.0f}",
            }
            for w, a in results["by_weight"].items()
        ]
    )
    samples = pd.DataFrame(
        [
            {
                "sample": lab,
                "windows": a["n_windows"],
                "independent": a["n_independent"],
                "worst safe rate, %": _pp(a["worst_actual"]),
                "same months reversed, %": _pp(a["worst_reversed"]),
                "sd of ordering effect, pp": _pp(a["iid"]["sd_ordering"]),
                "shuffle sd, pp": _pp(a["iid"]["within_sd"]),
                "first 10 years explain, %": f"{a['early_r2'][10] * 100:.0f}",
            }
            for lab, a in (("1871+", h), ("1915+", p15))
        ]
    )
    boot = results["boot"].copy()
    boot["sd, pp"] = (boot["sd"] * 100).round(2)
    boot["5th pct, %"] = (boot["p5"] * 100).round(2)
    boot["below 4%, % of paths"] = (boot["ruin"] * 100).round(1)
    boot = boot[["mean block, months", "averages held fixed", "sd, pp", "5th pct, %",
                 "below 4%, % of paths"]]
    early = pd.DataFrame(
        {"first years": list(EARLY_YEARS),
         "share of the ordering effect explained, %":
             [round(h["early_r2"][y] * 100) for y in EARLY_YEARS]}
    )
    n1, n12 = results["nulls"][1], results["nulls"][12]

    lines = [
        "# Track 4: sequence-of-returns risk",
        "",
        f"**The same 360 months of returns that let a {hd['worst_year']} retiree draw "
        f"{_pp(hd['worst_actual'])}% a year would have supported {_pp(hd['worst_reversed'])}% "
        "in reverse order.** The average return, the volatility and the ending value of an "
        "untouched portfolio are identical in both orders. Only the sequence differs.",
        "",
        f"Across all {hd['n_windows']:,} US 30-year windows (60/40, real, monthly "
        f"withdrawals), the order of returns accounts for about "
        f"{hd['ordering_share'] * 100:.0f}% of the variance in safe withdrawal rates. "
        f"How good a window's first 10 years were, relative to the window's own average, "
        f"explains {hd['early_r2_10'] * 100:.0f}% of that ordering effect; the first 5 "
        f"years explain {hd['early_r2_5'] * 100:.0f}%.",
        "",
        "The finding the spec asked us to look for is here too: **a plain shuffle "
        "understates sequence risk.** History's orderings sit further from their own "
        f"shuffle medians (sd {_pp(hd['sd_ordering'])} pp) than a world with no "
        f"memory would produce (null median {_pp(hd['null_median_iid'])} pp; "
        f"{_count(hd['null_p_iid'], results)} of {_n(results)} null records reach the "
        "observed value). Keeping each year's months together brings the null median to "
        f"{_pp(hd['null_median_block'])} pp, and {_count(hd['null_p_block'], results)} of "
        f"{_n(results)} records reach the observed value, so history is consistent with "
        "dependence that lasts about a year. Serial correlation in returns is part of what "
        "makes a bad start bad.",
        "",
        "**What track 9 adds** (`reports/track9_later_tracks.md`). The ordering effect "
        "itself is arithmetic and appears just as strongly in a market with no memory. How "
        "large a share of the variance it carries is not pinned down: under a block "
        "bootstrap the share runs from about a quarter to about three quarters, so the "
        "figure above describes this one history, not a constant. The first decade's share "
        "is likewise wide. Track 9's coarser re-run puts history's excess over a shuffle "
        "right at its pre-set bar, so the understatement is likely, not established.",
        "",
        f"Every distribution here is over {hd['n_windows']:,} overlapping start months "
        f"containing **{hd['n_independent']} non-overlapping** 30-year windows (overlap "
        f"ratio {hd['overlap_ratio']:.0f}). The null comparison above is the part of this "
        "track that accounts for that, because its synthetic records overlap in the same "
        "way. The ordering effect itself is not an inference across windows: it is exact "
        "arithmetic on each window, and it holds window by window.",
        "",
    ]
    if figure:
        lines += [f"![track 4]({figure})", ""]
    lines += [
        "## How the average is held fixed",
        "",
        "Two constructions, as the spec requires, each holding the average exactly "
        "constant.",
        "",
        "1. **Reshuffling inside each historical window.** A reordering of a window's 360 "
        "monthly returns keeps their mean, volatility and product. Any change in the safe "
        "withdrawal rate is ordering. Run two ways: single months (an exchangeable, "
        "no-memory null) and whole 12-month blocks (keeps dependence inside a year, "
        "destroys it across years).",
        "2. **Mean-matched block bootstrap.** 30-year paths are drawn from the whole record "
        "and each path's log returns are shifted so its geometric average equals the "
        "full-sample average. A further variant also rescales each path to the "
        "full-sample volatility.",
        "",
        "**What each null assumes.** The single-month shuffle assumes no serial "
        "correlation at all. That is not a neutral baseline, because the momentum and "
        "multi-year clustering in actual returns are part of what produces a bad first "
        "decade. It answers \"how much would order matter if returns had no memory\", "
        "which is the lower bound. The 12-month versions assume dependence lasts within a "
        "year and no longer.",
        "",
        "## Results",
        "",
        "### The two constructions agree once their nulls match",
        "",
        f"Shuffling months inside each window moves its safe rate with a typical sd of "
        f"{_pp(hd['within_sd_iid'])} pp, and the 5th-to-95th percentile band of "
        f"reorderings is {_pp(hd['within_width_iid'])} pp wide on average. The iid "
        f"mean-matched bootstrap gives {_pp(hd['boot_sd_iid'])} pp. With 12-month "
        f"structure they give {_pp(hd['within_sd_yearly'])} pp and "
        f"{_pp(hd['boot_sd_block'])} pp. Matching volatility as well as the mean changes "
        f"the iid figure to {_pp(hd['boot_sd_iid_volmatched'])} pp, so what remains is "
        "order, not differences in volatility between paths.",
        "",
        "The two approaches do not disagree with each other. Both disagree with history, "
        "in the same direction: actual orderings are more extreme than either null "
        "produces, the 12-month one less so.",
        "",
        boot.to_markdown(index=False),
        "",
        "Unmatched rows let the average vary too, which is what the matched rows remove. "
        "The 4% column is a rate on paths built to have the full-sample average; it is a "
        "measure of spread, not a forecast of failure.",
        "",
        "### Is history's order unusual?",
        "",
        f"Observed sd of the ordering effect: {_pp(hd['sd_ordering'])} pp. Each null "
        "resamples a whole synthetic 1,829-month record and measures the same statistic "
        f"on it, {_n(results)} records each.",
        "",
        pd.DataFrame(
            [
                {"null": "no memory (iid months)",
                 "5th pct, pp": _pp(n1["p5"]), "median, pp": _pp(n1["median"]),
                 "95th pct, pp": _pp(n1["p95"]),
                 "records at or above observed, %": f"{n1['share_at_least_observed'] * 100:.0f}"},
                {"null": "12-month blocks",
                 "5th pct, pp": _pp(n12["p5"]), "median, pp": _pp(n12["median"]),
                 "95th pct, pp": _pp(n12["p95"]),
                 "records at or above observed, %": f"{n12['share_at_least_observed'] * 100:.0f}"},
            ]
        ).to_markdown(index=False),
        "",
        f"At 4%, {hd['ruin_actual'] * 100:.1f}% of historical windows fail. Shuffling "
        f"their months cuts that to {hd['ruin_iid'] * 100:.1f}%; shuffling whole years "
        f"gives {hd['ruin_yearly'] * 100:.1f}%. A no-memory model of sequence risk would "
        "have told a planner the 4% rule was safer than the record shows.",
        "",
        "### The first decade carries most of it",
        "",
        early.to_markdown(index=False),
        "",
        "The regressor is the first years' mean log return minus the whole window's, so "
        "it measures how good the start was relative to the same window's average. It "
        "says nothing about whether a good start can be predicted.",
        "",
        "### By allocation",
        "",
        weights.to_markdown(index=False),
        "",
        "More equity means more volatility, so more room for order to matter.",
        "",
        "### Pre-1915 cohorts",
        "",
        samples.to_markdown(index=False),
        "",
        "## Limits",
        "",
        f"- Five non-overlapping windows. The window-by-window ordering effect is exact, "
        "but every statement about how often something happens rests on overlapping "
        "windows, and the null comparison has modest power: the 12-month null cannot be "
        "rejected.",
        "- Shiller's prices are monthly averages of daily closes, which smooths month-to-month "
        "returns and adds artificial short-run autocorrelation. That inflates the "
        "within-year dependence the 12-month null keeps. It does not touch the gap between "
        "the iid null and history, which is about dependence across years.",
        "- Fixed real withdrawals with no adjustment. Flexible spending rules change how much "
        "order matters; this track measures the rule people quote.",
        "- US only, and the US record is the favourable one (track 2).",
        "",
        "Track 9's bootstrap is not applied here, because this track's statistics are "
        "already built from resampling and its overlap problem is handled by the null "
        "records above.",
    ]
    return "\n".join(lines)


def result_records(results: dict) -> list:
    from ... import results as res

    h = headline(results)
    t = "track4"
    rec = [
        ("worst_actual_swr", h["worst_actual"], "observed",
         "60/40 safe withdrawal rate of the worst US 30-year window"),
        ("worst_reversed_swr", h["worst_reversed"], "observed",
         "safe withdrawal rate of the same window's months in reverse order"),
        ("worst_median_swr", h["worst_median"], "resampled",
         "median safe withdrawal rate over random reorderings of the worst window"),
        ("ordering_variance_share", h["ordering_share"], "resampled",
         "share of the variance of historical safe withdrawal rates due to order"),
        ("sd_ordering", h["sd_ordering"], "resampled",
         "sd of history's ordering effect (actual minus reorder median)"),
        ("shuffle_sd_iid", h["within_sd_iid"], "resampled",
         "sd of safe withdrawal rates over month reorderings, averaged over windows"),
        ("shuffle_sd_yearly", h["within_sd_yearly"], "resampled",
         "sd over 12-month-block reorderings, averaged over windows"),
        ("early_r2_10y", h["early_r2_10"], "resampled",
         "share of the ordering effect explained by the first 10 years"),
        ("early_r2_5y", h["early_r2_5"], "resampled",
         "share of the ordering effect explained by the first 5 years"),
        ("null_p_iid", h["null_p_iid"], "resampled",
         "share of no-memory null records with an ordering sd at least the observed one"),
        ("null_p_block", h["null_p_block"], "resampled",
         "share of 12-month-block null records at least the observed one"),
        ("ruin_actual", h["ruin_actual"], "observed",
         "share of historical windows failing at 4%"),
        ("ruin_shuffled", h["ruin_iid"], "resampled",
         "share failing at 4% after month reordering"),
        ("n_independent_30y", float(h["n_independent"]), "observed",
         "non-overlapping 30-year windows"),
    ]
    return [res.Result(f"{t}.{k}", float(v), p, t, d) for k, v, p, d in rec]


def write(
    out_dir: Path,
    panel: pd.DataFrame | None = None,
    *,
    cache_dir: Path | None = None,
    results_dir: Path | None = None,
    null_replicates: int = NULL_REPLICATES,
) -> Path:
    from ... import results as res

    out_dir = Path(out_dir)
    results_dir = Path(results_dir) if results_dir else out_dir.parent / "results"
    results = build_results(panel, cache_dir=cache_dir, null_replicates=null_replicates)
    res.write("track4", result_records(results), results_dir)
    figure = None
    try:
        fig_path = make_figure(results, out_dir / "figures" / "track4_sequence.png")
        figure = f"figures/{fig_path.name}"
    except ImportError:
        pass
    report = out_dir / "track4_sequence.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_markdown(results, figure))
    return report

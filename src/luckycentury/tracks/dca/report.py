"""Report, figure and results for track 3."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ...panel import build_panel
from ...sources import goyal_welch
from ..cash import window_matrix
from . import (
    DEFAULT_DCA_MONTHS,
    DEFAULT_HORIZON_YEARS,
    HEADLINE_DCA_MONTHS,
    MONTHS_PER_YEAR,
    aligned,
    cash_credit_effect,
    dca_terminal,
    lump_sum_terminal,
    sweep,
)

CRSP_START = "1926-01-01"


def build_results(
    panel: pd.DataFrame | None = None,
    *,
    alt_panel: pd.DataFrame | None = None,
    cache_dir: Path | None = None,
) -> dict:
    panel = build_panel(cache_dir=cache_dir) if panel is None else panel
    if alt_panel is None:
        alt_panel = goyal_welch.build_alternative_us(cache_dir=cache_dir)
    full = sweep(panel)
    return {
        "sweep": full,
        "post1915": sweep(panel, start="1915-01-01", idle_cash_modes=("bills",), label="1915+"),
        "shiller_1926": sweep(
            panel, start=CRSP_START, idle_cash_modes=("bills",), label="Shiller, 1926+"
        ),
        "crsp": sweep(alt_panel, idle_cash_modes=("bills",), label="CRSP month-end, 1926+"),
        "cash_effect": cash_credit_effect(full),
        "paths": _paths(panel),
    }


def _paths(panel: pd.DataFrame) -> pd.DataFrame:
    """Per-start-month outcomes at the headline DCA length, for the figure."""
    both = aligned(panel)
    h = DEFAULT_HORIZON_YEARS * MONTHS_PER_YEAR
    eq_w = window_matrix(both["equity"].to_numpy(), h)
    cash_w = window_matrix(both["bills"].to_numpy(), h)
    lump = lump_sum_terminal(eq_w)
    dca, _ = dca_terminal(eq_w, cash_w, HEADLINE_DCA_MONTHS)
    return pd.DataFrame(
        {"start": both.index[: len(lump)], "lump": lump, "dca": dca, "gap": lump / dca - 1.0}
    )


def _row(frame: pd.DataFrame, months: int, cash: str = "bills") -> pd.Series:
    return frame[(frame["idle_cash"] == cash) & (frame["dca_months"] == months)].iloc[0]


def headline(results: dict) -> dict:
    s = results["sweep"]
    row = _row(s, HEADLINE_DCA_MONTHS)
    zero = _row(s, HEADLINE_DCA_MONTHS, "zero")
    long_ = _row(s, max(DEFAULT_DCA_MONTHS))
    return {
        **row.to_dict(),
        "zero_mean_gap": float(zero["mean_gap"]),
        "zero_ls_win_rate": float(zero["ls_win_rate"]),
        "cash_credit_shift": float(zero["mean_gap"] - row["mean_gap"]),
        "long_dca_months": int(long_["dca_months"]),
        "long_ls_win_rate": float(long_["ls_win_rate"]),
        "long_mean_gap": float(long_["mean_gap"]),
        "crsp_mean_gap": float(_row(results["crsp"], HEADLINE_DCA_MONTHS)["mean_gap"]),
        "crsp_matched_gap": float(
            _row(results["crsp"], HEADLINE_DCA_MONTHS)["dca_vs_matched_mean_gap"]
        ),
    }


def make_figure(results: dict, path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    paths = results["paths"]
    s = results["sweep"]
    b = s[s["idle_cash"] == "bills"].sort_values("dca_months")
    win = _row(s, HEADLINE_DCA_MONTHS)["ls_win_rate"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))

    ax1.plot(paths["start"], paths["gap"] * 100, lw=0.8)
    ax1.axhline(0, color="black", lw=1)
    ax1.set_ylabel("lump sum ahead of 12-month DCA after 10 years, %")
    ax1.set_title(
        f"Lump sum vs 12-month DCA by start month\nlump sum ahead in {win * 100:.0f}% "
        "of start months; DCA's wins cluster at crashes",
        fontsize=11,
    )
    ax1.grid(alpha=0.25)

    stds = [b["ls_std"].iloc[0]] + list(b["dca_std"])
    means = [b["ls_mean"].iloc[0]] + list(b["dca_mean"])
    labels = ["lump sum"] + [f"DCA {int(m)}m" for m in b["dca_months"]]
    ax2.plot(stds, means, "o-", label="lump sum, then DCA over 6/12/24/36 months")
    for x, y, lab in zip(stds, means, labels):
        ax2.annotate(lab, (x, y), textcoords="offset points", xytext=(5, -11), fontsize=8)
    ax2.plot(
        b["matched_std"], b["matched_mean"], "s--", label="static equity/cash mix, same spread"
    )
    ax2.set_xlabel("spread of 10-year real outcomes across start months (std)")
    ax2.set_ylabel("mean 10-year real outcome per dollar")
    ax2.set_title(
        "Holding less equity lowers mean and spread together\n"
        "DCA trades them at about the rate a static mix does",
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
    s = results["sweep"]
    b = s[s["idle_cash"] == "bills"].sort_values("dca_months")
    paths = results["paths"]
    dca_best = paths.loc[paths["gap"].idxmin()]
    ls_best = paths.loc[paths["gap"].idxmax()]

    main = pd.DataFrame(
        {
            "DCA over": [f"{int(m)} months" for m in b["dca_months"]],
            "lump sum ahead, % of start months": (b["ls_win_rate"] * 100).round(1),
            "mean gap, % of wealth": (b["mean_gap"] * 100).round(2),
            "median gap, pp/yr": (b["median_gap_annualized"] * 100).round(2),
            "lump sum margin when it wins, %": (b["ls_margin_when_ls_wins"] * 100).round(1),
            "DCA margin when it wins, %": (b["dca_margin_when_dca_wins"] * 100).round(1),
        }
    )
    dispersion = pd.DataFrame(
        {
            "DCA over": [f"{int(m)} months" for m in b["dca_months"]],
            "time in equities, %": (b["dca_avg_equity_share"] * 100).round(1),
            "mean cut, %": (b["mean_reduction"] * 100).round(2),
            "spread cut, %": (b["std_reduction"] * 100).round(2),
            "5th pct, lump sum": b["ls_p5"].round(3),
            "5th pct, DCA": b["dca_p5"].round(3),
            "same-spread mix, % equity": (b["matched_weight"] * 100).round(1),
            "DCA mean vs that mix, %": (b["dca_vs_matched_mean_gap"] * 100).round(2),
        }
    )
    cash = results["cash_effect"].copy()
    cash = pd.DataFrame(
        {
            "DCA months": cash["dca_months"].astype(int),
            "mean gap, cash earns bills, %": (cash["mean_gap_bills"] * 100).round(2),
            "mean gap, cash earns zero, %": (cash["mean_gap_zero"] * 100).round(2),
            "overstatement from zero, pp": (cash["mean_gap_shift"] * 100).round(2),
            "lump sum ahead, bills, %": (cash["ls_win_rate_bills"] * 100).round(1),
            "lump sum ahead, zero, %": (cash["ls_win_rate_zero"] * 100).round(1),
        }
    )

    samples = []
    for frame in (s, results["post1915"], results["shiller_1926"], results["crsp"]):
        r = _row(frame, HEADLINE_DCA_MONTHS)
        samples.append(
            {
                "sample": r["sample"],
                "start months": int(r["n_windows"]),
                "independent windows": int(r["n_independent_windows"]),
                "lump sum ahead, %": round(r["ls_win_rate"] * 100, 1),
                "mean gap, %": round(r["mean_gap"] * 100, 2),
                "spread cut, %": round(r["std_reduction"] * 100, 2),
                "DCA vs same-spread mix, %": round(r["dca_vs_matched_mean_gap"] * 100, 2),
            }
        )

    lines = [
        "# Track 3: dollar-cost averaging versus a lump sum",
        "",
        f"**Investing at once beat phasing in over 12 months in {_pct(h['ls_win_rate'], 0)} "
        f"of start months, by {_pct(h['mean_gap'], 1)} of ending wealth on average. DCA "
        "bought a narrower spread of outcomes with that return, at about the price any "
        "other way of holding less equity would have charged.**",
        "",
        f"For every start month from {pd.Timestamp(h['first_start']):%B %Y} to "
        f"{pd.Timestamp(h['last_start']):%B %Y}, this track compares investing 1 real "
        "dollar in US equities at once against phasing it in over 6, 12, 24 or 36 months, "
        f"and measures both {DEFAULT_HORIZON_YEARS} years after the start. Money waiting "
        "to be invested earns the real bill return.",
        "",
        f"Those {int(h['n_windows']):,} start months contain **{int(h['n_independent_windows'])} "
        f"non-overlapping 10-year windows** (overlap ratio {h['overlap_ratio']:.0f}). The "
        f"percentages below describe the shape of {int(h['n_independent_windows'])} histories. "
        "Track 9 puts intervals on the headline.",
        "",
        "## How often, and by how much",
        "",
        main.to_markdown(index=False),
        "",
        f"At 12 months the lump sum was ahead in {_pct(h['ls_win_rate'], 0)} of start months, "
        f"and the median gap was {h['median_gap_annualized'] * 100:.2f} percentage points a "
        "year. The longer the phase-in, the more often and the further the lump sum wins: "
        f"against {h['long_dca_months']} months it was ahead in "
        f"{_pct(h['long_ls_win_rate'], 0)} of start months, by {_pct(h['long_mean_gap'], 1)} "
        "on average.",
        "",
        "**The win rate hides a symmetry.** When the lump sum wins, it wins by about as much "
        "as DCA wins by when DCA wins. The lump sum's edge is how often it wins, not by how "
        "much: equities beat cash in most stretches, and DCA spends those stretches partly "
        "in cash. DCA wins when the first months after the start contain a crash. Its best "
        f"start month was {pd.Timestamp(dca_best['start']):%B %Y} (lump sum behind by "
        f"{abs(dca_best['gap']) * 100:.1f}% ten years later); the lump sum's best was "
        f"{pd.Timestamp(ls_best['start']):%B %Y} (ahead by {ls_best['gap'] * 100:.1f}%).",
        "",
        "## Mean and spread are one result",
        "",
        dispersion.to_markdown(index=False),
        "",
        f"Phasing in over 12 months is in equities {h['dca_avg_equity_share'] * 100:.1f}% of "
        "the ten years. That one number drives both columns: it cut the mean outcome by "
        f"{_pct(h['mean_reduction'], 1)} and the spread of outcomes by "
        f"{_pct(h['std_reduction'], 1)}. DCA does not lower risk and lower return as two "
        "separate effects. It holds less equity, and both follow.",
        "",
        "Which raises the question the usual framing skips: **is DCA a good way to buy that "
        "lower spread?** The comparison is a lump sum invested on day one in a fixed "
        "equity/cash mix, rebalanced monthly, whose spread of 10-year outcomes across all "
        "start months equals DCA's. At 12 months that mix is "
        f"{h['matched_weight'] * 100:.1f}% equity, and DCA's mean outcome was "
        f"{_pct(abs(h['dca_vs_matched_mean_gap']), 2)} "
        f"{'below' if h['dca_vs_matched_mean_gap'] < 0 else 'above'} it over the full "
        f"record. On the CRSP 1926+ basis the gap is {h['crsp_matched_gap'] * 100:+.2f}%.",
        "",
        "> A first reading of the full-record number was that DCA is a worse way to hold "
        "less equity than simply holding less equity. Track 9's interval on that gap "
        "contains zero, and the gap nearly vanishes after 1926, so that reading is "
        "withdrawn. It is kept here so the correction can be inspected.",
        "",
        "What survives is the weaker statement: **DCA lowered the spread of outcomes at "
        "about the same price, in mean return, as a static allocation with the same "
        "spread.** Nothing here suggests it buys risk reduction at a discount.",
        "",
        "## Crediting the idle cash",
        "",
        cash.to_markdown(index=False),
        "",
        "Leaving the waiting cash at a zero real return, as many published comparisons "
        "implicitly do, would have overstated the lump sum's 12-month advantage by "
        f"{h['cash_credit_shift'] * 100:.2f} points, about "
        f"{h['cash_credit_shift'] / h['mean_gap'] * 100:.0f}% of the gap, and the "
        "overstatement grows with the length of the phase-in. The direction of the result "
        "does not depend on it; its size does.",
        "",
        "## Across samples and data bases",
        "",
        "12-month DCA, cash earning bills.",
        "",
        pd.DataFrame(samples).to_markdown(index=False),
        "",
        "The lump sum's advantage is a little larger after 1915 and on both 1926+ bases. "
        "The two 1926+ rows cover the same months on independently built indexes, so their "
        "agreement makes an artifact of Shiller's monthly averaging unlikely. The comparison "
        "against a same-spread mix is the part that moves between samples.",
        "",
        "## What this means",
        "",
        "DCA is not a return strategy. Historically it cost a little in most start months "
        "and saved a lot in a few, and the average favoured the lump sum. It is a way to "
        "hold less equity for a while, priced about like any other way of holding less "
        "equity. If the reason to phase in is that a crash right after investing would be "
        "hard to live with, that is a legitimate reason, and this is its price. It is a "
        "behavioral risk decision, not a forecast.",
        "",
        "## Limits of this result",
        "",
        f"- **{int(h['n_independent_windows'])} independent windows.** Every percentage "
        "above is a shape, not a sample statistic.",
        "- **One asset.** The money goes into US equities only. Phasing into a 60/40 "
        "portfolio would narrow every gap here, because what is phased into is less "
        "volatile.",
        "- **The same-spread mix is chosen ex post.** Its equity weight is fixed across all "
        "start months but found by looking at the whole record. It answers whether DCA's "
        "trade-off was fair, not what anyone should have done.",
        "- **Spread across start months is one measure of risk**, the one the track spec "
        "asked for. It mixes regimes and says nothing about the path inside a window; the "
        "5th percentile columns are there for the downside.",
        "- **Bills before the 1920s are a constructed short-rate series** in the "
        "Goyal-Welch file, not traded Treasury bills. They matter only for the cash credit.",
        "- **No fees or taxes.** In a taxable account the waiting cash's interest is taxed "
        "as income, which makes DCA slightly worse.",
        "",
        "## Reproduce",
        "",
        "```",
        "luckycentury dca",
        "```",
    ]
    if figure:
        lines += ["", f"![Lump sum against DCA]({figure})"]
    return "\n".join(lines)


def result_records(results: dict) -> list:
    from ... import results as res

    h = headline(results)
    t = "track3"
    return [
        res.Result("track3.ls_win_rate_12m", h["ls_win_rate"], "observed", t,
                   "share of start months in which the lump sum beat 12-month DCA after 10 years"),
        res.Result("track3.mean_gap_12m", h["mean_gap"], "observed", t,
                   "mean lump-sum advantage over 12-month DCA, share of DCA's terminal wealth"),
        res.Result("track3.median_gap_annualized_12m", h["median_gap_annualized"], "observed", t,
                   "median lump-sum advantage over 12-month DCA, per year"),
        res.Result("track3.ls_margin_when_wins_12m", h["ls_margin_when_ls_wins"], "observed", t,
                   "mean lump-sum margin in the start months it won"),
        res.Result("track3.dca_margin_when_wins_12m", h["dca_margin_when_dca_wins"], "observed", t,
                   "mean DCA margin in the start months it won"),
        res.Result("track3.mean_reduction_12m", h["mean_reduction"], "observed", t,
                   "cut in the mean outcome from 12-month DCA"),
        res.Result("track3.std_reduction_12m", h["std_reduction"], "observed", t,
                   "cut in the cross-start-month spread of outcomes from 12-month DCA"),
        res.Result("track3.matched_weight_12m", h["matched_weight"], "observed", t,
                   "equity weight of the static mix with DCA's spread"),
        res.Result("track3.matched_gap_12m", h["dca_vs_matched_mean_gap"], "observed", t,
                   "DCA mean outcome relative to the same-spread static mix"),
        res.Result("track3.cash_credit_shift_12m", h["cash_credit_shift"], "observed", t,
                   "overstatement of the mean gap if idle cash earned zero"),
        res.Result("track3.ls_win_rate_36m", h["long_ls_win_rate"], "observed", t,
                   "share of start months in which the lump sum beat 36-month DCA"),
        res.Result("track3.mean_gap_36m", h["long_mean_gap"], "observed", t,
                   "mean lump-sum advantage over 36-month DCA"),
        res.Result("track3.crsp_mean_gap_12m", h["crsp_mean_gap"], "observed", t,
                   "mean lump-sum advantage over 12-month DCA, CRSP month-end basis, 1926+"),
        res.Result("track3.n_independent_10y", float(h["n_independent_windows"]), "observed", t,
                   "non-overlapping 10-year windows behind the distribution"),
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
    # results live beside the reports directory, as in track 9, so a test run
    # into a temporary directory cannot overwrite the committed results
    results_dir = Path(results_dir) if results_dir else out_dir.parent / "results"
    results = build_results(panel, cache_dir=cache_dir)
    res.write("track3", result_records(results), results_dir)
    figure = None
    try:
        fig_path = make_figure(results, out_dir / "figures" / "track3_dca.png")
        figure = f"figures/{fig_path.name}"
    except ImportError:
        pass
    report = out_dir / "track3_dca.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_markdown(results, figure))
    return report

"""Report, figure and results for track 6."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ...panel import build_panel
from . import (
    DEFAULT_EXTRAS,
    DEFAULT_HORIZONS_YEARS,
    HEADLINE_EXTRA,
    HEADLINE_WEIGHT,
    aligned,
    by_decade,
    run,
    summarise,
    treasury_spread,
)

MAIN_HORIZON = 10


def build_results(panel: pd.DataFrame | None = None, *, cache_dir: Path | None = None,
                  frame: pd.DataFrame | None = None, spread: pd.Series | None = None) -> dict:
    if frame is None:
        panel = build_panel(cache_dir=cache_dir) if panel is None else panel
        frame = aligned(panel, cache_dir=cache_dir)
    spread = treasury_spread(frame, cache_dir=cache_dir) if spread is None else spread
    grid = []
    rows = {}
    for h in DEFAULT_HORIZONS_YEARS:
        for taxed in (False, True):
            for weight in (HEADLINE_WEIGHT, 1.0, "bills"):
                for extra in DEFAULT_EXTRAS:
                    if (weight != HEADLINE_WEIGHT or taxed) and extra != HEADLINE_EXTRA:
                        continue
                    r = run(frame, horizon_years=h, extra_share=extra, weight=weight, taxed=taxed)
                    s = summarise(r, h)
                    key = (h, taxed, weight, extra)
                    rows[key] = r
                    grid.append({"horizon": h, "taxed": taxed, "weight": weight,
                                 "extra": extra, **s})
    return {"frame": frame, "rows": rows, "grid": pd.DataFrame(grid), "spread": spread}


def _get(results, h, taxed=False, weight=HEADLINE_WEIGHT, extra=HEADLINE_EXTRA) -> pd.Series:
    g = results["grid"]
    return g[(g["horizon"] == h) & (g["taxed"] == taxed) & (g["weight"].astype(str) == str(weight))
             & (g["extra"] == extra)].iloc[0]


def _contiguous_through(years, last) -> bool:
    """True when `years` is an unbroken run of calendar years ending at `last`.

    Comparing the index with a `range` raised a broadcast error whenever there
    was a gap (the case this flag exists to report), and pandas 4 will treat a
    range operand as a scalar, which would make every comparison False.
    """
    ys = sorted(int(y) for y in years)
    return bool(ys) and ys == list(range(ys[0], ys[-1] + 1)) and ys[-1] == int(last)


def headline(results: dict) -> dict:
    m = _get(results, MAIN_HORIZON)
    mt = _get(results, MAIN_HORIZON, taxed=True)
    f = _get(results, 30)
    ft = _get(results, 30, taxed=True)
    b = _get(results, MAIN_HORIZON, weight="bills")
    sp = results["spread"]
    r30 = results["rows"][(30, False, HEADLINE_WEIGHT, HEADLINE_EXTRA)]
    yearly = r30.groupby(r30["start"].dt.year)["invest_wins"].mean()
    all_inv = yearly[yearly == 1.0].index
    all_pre = yearly[yearly == 0.0].index
    rb = results["rows"][(MAIN_HORIZON, False, "bills", HEADLINE_EXTRA)]
    return {
        "last_all_invest_year": int(all_inv.max()),
        "first_all_prepay_year": int(all_pre.min()),
        "prepay_years_contiguous": _contiguous_through(all_pre, yearly.index.max()),
        "last_bills_win_year": int(rb.loc[rb["invest_wins"], "start"].dt.year.max()),
        "win_10y": float(m["invest_win_rate"]),
        "median_gap_10y": float(m["median_gap"]),
        "worst_gap_10y": float(m["worst_gap"]),
        "worst_start_10y": m["worst_start"],
        "loss_when_loses_10y": float(m["mean_loss_when_loses"]),
        "win_10y_taxed": float(mt["invest_win_rate"]),
        "win_30y": float(f["invest_win_rate"]),
        "median_gap_30y": float(f["median_gap"]),
        "win_30y_taxed": float(ft["invest_win_rate"]),
        "median_gap_30y_taxed": float(ft["median_gap"]),
        "n_starts_10y": int(m["n_starts"]),
        "n_starts_30y": int(f["n_starts"]),
        "n_independent_10y": int(m["n_independent"]),
        "n_independent_30y": int(f["n_independent"]),
        "last_start_30y": f["last_start"],
        "bills_win_10y": float(b["invest_win_rate"]),
        "min_spread": float(sp.min()),
        "median_spread": float(sp.median()),
    }


def make_figure(results: dict, path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(11, 5.5))
    for h, style in ((10, "-"), (20, "--"), (30, ":")):
        r = results["rows"][(h, False, HEADLINE_WEIGHT, HEADLINE_EXTRA)]
        ax.plot(r["start"], r["gap_per_extra"], style, lw=1.1, label=f"{h}-year horizon")
    ax.axhline(0, color="black", lw=0.8)
    ax.set_ylabel("investing minus paydown, per dollar of extra payment")
    ax.set_xlabel("month the mortgage started")
    ax2 = ax.twinx()
    f = results["frame"]
    ax2.plot(f.index, f["mortgage"] * 100, color="grey", lw=0.8, alpha=0.6)
    ax2.set_ylabel("30-year mortgage rate at the start, % (grey)")
    ax.set_title(
        "Invest the extra or prepay? 60/40, extra = 20% of the payment, pre-tax\n"
        "Above zero investing ended ahead; the high-rate loans of 1979-85 favoured prepaying",
        fontsize=11,
    )
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _pct(v: float, dp: int = 0) -> str:
    return f"{v * 100:.{dp}f}%"


def _money(v: float) -> str:
    return f"{v:+.2f}"


def render_markdown(results: dict, figure: str | None = None) -> str:
    hd = headline(results)
    g = results["grid"]

    def table(sub: pd.DataFrame, label_cols) -> str:
        out = pd.DataFrame(
            {
                **{k: fn(sub) for k, fn in label_cols},
                "start months": sub["n_starts"].astype(int),
                "independent": sub["n_independent"].astype(int),
                "investing ahead, %": (sub["invest_win_rate"] * 100).round(0).astype(int),
                "median gap per extra $": sub["median_gap"].round(2),
                "worst gap per extra $": sub["worst_gap"].round(2),
                "mean loss when investing lost": sub["mean_loss_when_loses"].round(2),
            }
        )
        return out.to_markdown(index=False)

    base = g[(g["weight"].astype(str) == str(HEADLINE_WEIGHT)) & (g["extra"] == HEADLINE_EXTRA)]
    horizons = table(
        base.sort_values(["taxed", "horizon"]),
        [("horizon, years", lambda s: s["horizon"]),
         ("taxes", lambda s: np.where(s["taxed"], "24% deduction, 15% gains", "none"))],
    )
    extras = table(
        g[(g["weight"].astype(str) == str(HEADLINE_WEIGHT)) & ~g["taxed"]
          & (g["horizon"].isin([10, 30]))].sort_values(["horizon", "extra"]),
        [("horizon, years", lambda s: s["horizon"]),
         ("extra, % of payment", lambda s: (s["extra"] * 100).round(0).astype(int))],
    )
    weights = table(
        g[~g["taxed"] & (g["extra"] == HEADLINE_EXTRA) & g["horizon"].isin([10, 30])]
        .sort_values(["horizon"]),
        [("horizon, years", lambda s: s["horizon"]),
         ("invested in", lambda s: s["weight"].map(
             lambda w: "bills" if w == "bills" else f"{int(round(float(w) * 100))}/"
             f"{int(round((1 - float(w)) * 100))}"))],
    )
    d10 = by_decade(results["rows"][(10, False, HEADLINE_WEIGHT, HEADLINE_EXTRA)]).round(2)
    d30 = by_decade(results["rows"][(30, False, HEADLINE_WEIGHT, HEADLINE_EXTRA)]).round(2)

    lines = [
        "# Track 6: pay down the mortgage, or invest the difference?",
        "",
        "**Prepaying a mortgage is a guaranteed return at the loan's rate; investing the "
        "same money is not, so the two cannot be ranked on averages.** With that said "
        f"first: investing an extra 20% of the payment in a 60/40 portfolio ended ahead "
        f"of prepaying in {_pct(hd['win_10y'])} of US start months over 10 years "
        f"(median {_money(hd['median_gap_10y'])} per dollar of extra payment). When it "
        f"lost, it lost {abs(hd['loss_when_loses_10y']):.2f} per dollar on average, and on "
        f"a loan taken in {hd['worst_start_10y']:%B %Y} it lost "
        f"{abs(hd['worst_gap_10y']):.2f}.",
        "",
        f"Over the full 30-year term, investing ended ahead in only "
        f"{_pct(hd['win_30y'])} of start months, but that figure covers loans started "
        f"from 1971 to {hd['last_start_30y']:%Y} and rests on **"
        f"{hd['n_independent_30y']} non-overlapping 30-year history**. It is one story, "
        f"the disinflation of the 1980s, told {hd['n_starts_30y']} times. The 10-year figures rest on "
        f"{hd['n_independent_10y']} non-overlapping windows.",
        "",
        "**Taxes move the answer toward investing.** With a 24% mortgage interest deduction and "
        f"15% capital gains tax, investing ended ahead in {_pct(hd['win_30y_taxed'])} of "
        f"30-year start months instead of {_pct(hd['win_30y'])}, and in "
        f"{_pct(hd['win_10y_taxed'])} of 10-year ones. The deduction cuts the effective "
        "cost of the debt, so it favours keeping the loan. Most households no longer "
        "itemise, which is why the pre-tax case is the base.",
        "",
        "**What it depends on is when the loan started, and the full-term record splits "
        f"cleanly.** Every 30-year loan started through {hd['last_all_invest_year']} "
        f"favoured investing; every one started from {hd['first_all_prepay_year']} on "
        "favoured prepaying. The 1970s borrowers locked rates that the inflation of the "
        "next decade made cheap; the 1980s borrowers locked 12% to 18% for the life of "
        "the loan. At the 10-year horizon the pattern is different again: loans from the "
        "1990s favoured prepaying, because their windows ended in the bear markets of "
        "2000 to 2009.",
        "",
        "**The risk-adjusted view.** The riskless way to earn something like the "
        "prepayment return is to hold Treasuries. At origination the mortgage rate "
        f"exceeded the 10-year Treasury yield in every month of the sample, by "
        f"{hd['min_spread'] * 100:.2f} pp at the narrowest and "
        f"{hd['median_spread'] * 100:.2f} pp at the median. Investing the extra in bills "
        f"instead beat prepaying in {_pct(hd['bills_win_10y'])} of 10-year start months, "
        f"all of them loans started from 1971 to {hd['last_bills_win_year']}, whose fixed "
        "rate was overtaken by the bill rates of 1979 to 1981. For a household that wants a guaranteed return, prepaying "
        "beat the guaranteed alternatives on offer outside the 1970s.",
        "",
        "**What track 9 adds** (`reports/track9_later_tracks.md`). None of the shares above "
        "is pinned down. Under a block bootstrap the 10-year share where investing won "
        "could be well under or well over one half, and so could the full-term shares, "
        "with or without taxes. What survives is the riskless comparison: prepaying beat "
        "bills in most start months, which follows from the mortgage rate sitting above "
        "the bill rate. The full-term split by decade is one history and cannot be "
        "resampled, because it was decided by the decade of falling rates after 1981.",
        "",
    ]
    if figure:
        lines += [f"![track 6]({figure})", ""]
    lines += [
        "## Method",
        "",
        "Two households take the same 30-year fixed loan at the average Freddie Mac rate "
        "of their start month and spend the same amount every month: the scheduled "
        "payment plus an extra 20% of it. One invests the extra. The other prepays, and "
        "once its loan is gone it invests the whole freed payment, so neither household "
        "ever holds idle money. At the horizon each one's net worth is its portfolio "
        "less what it still owes. The gap is expressed per dollar of extra payment made "
        "over the horizon, in nominal dollars. Payments and contributions happen at the "
        "end of each month. No refinancing, no fees, no points.",
        "",
        "Investments use Shiller's nominal US equity and 10-year bond returns, "
        "rebalanced monthly. The mortgage series is FRED's MORTGAGE30US, which starts "
        "in April 1971; nothing before it is backfilled. Returns run to June 2023, so "
        "the last full-term loan started in mid-1993.",
        "",
        "## Results",
        "",
        "### By horizon, with and without taxes",
        "",
        horizons,
        "",
        "### By size of the extra payment",
        "",
        extras,
        "",
        "### By what the investing arm holds",
        "",
        weights,
        "",
        "### By decade the loan started, 10-year horizon",
        "",
        d10.to_markdown(index=False),
        "",
        "### By decade the loan started, full 30-year term",
        "",
        d30.to_markdown(index=False),
        "",
        "## Limits",
        "",
        "- One independent full-term history and five 10-year ones, all from a period "
        "with one great inflation and one long disinflation. Every rate below the "
        "1971 start is out of sample.",
        "- No refinancing. Real households refinanced the 1980s loans that look worst "
        "for investing here, which would have shrunk the prepayment advantage those "
        "cohorts show.",
        "- The tax sensitivity taxes gains only at the horizon. Annual tax on bond "
        "interest and dividends would lower the investing arm, so the taxed case "
        "flatters investing.",
        "- Track 9's bootstrap is not applied. The mortgage rate is not a return series "
        "that can be resampled without changing what the loans cost, and with one "
        "independent full-term window a resampled interval would describe the model, "
        "not the data.",
    ]
    return "\n".join(lines)


def result_records(results: dict) -> list:
    from ... import results as res

    h = headline(results)
    t = "track6"
    rec = [
        ("invest_win_rate_10y", h["win_10y"], "share of 10-year start months where investing ended ahead"),
        ("median_gap_10y", h["median_gap_10y"], "median gap per dollar of extra payment, 10 years"),
        ("worst_gap_10y", h["worst_gap_10y"], "worst gap per dollar of extra payment, 10 years"),
        ("loss_when_loses_10y", h["loss_when_loses_10y"], "mean gap when investing lost, 10 years"),
        ("invest_win_rate_10y_taxed", h["win_10y_taxed"], "10-year win rate with the tax sensitivity"),
        ("invest_win_rate_30y", h["win_30y"], "share of full-term start months where investing ended ahead"),
        ("median_gap_30y", h["median_gap_30y"], "median full-term gap per dollar of extra payment"),
        ("invest_win_rate_30y_taxed", h["win_30y_taxed"], "full-term win rate with the tax sensitivity"),
        ("bills_win_rate_10y", h["bills_win_10y"], "10-year win rate when the extra is held in bills"),
        ("min_treasury_spread", h["min_spread"], "smallest mortgage minus 10-year Treasury spread"),
        ("n_independent_10y", float(h["n_independent_10y"]), "non-overlapping 10-year windows"),
        ("n_independent_30y", float(h["n_independent_30y"]), "non-overlapping 30-year windows"),
    ]
    return [res.Result(f"{t}.{k}", float(v), "observed", t, d) for k, v, d in rec]


def write(out_dir: Path, panel: pd.DataFrame | None = None, *, cache_dir: Path | None = None,
          results_dir: Path | None = None) -> Path:
    from ... import results as res

    out_dir = Path(out_dir)
    results_dir = Path(results_dir) if results_dir else out_dir.parent / "results"
    results = build_results(panel, cache_dir=cache_dir)
    res.write("track6", result_records(results), results_dir)
    figure = None
    try:
        figure = "figures/" + make_figure(results, out_dir / "figures" / "track6_mortgage.png").name
    except ImportError:
        pass
    report = out_dir / "track6_mortgage.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_markdown(results, figure))
    return report

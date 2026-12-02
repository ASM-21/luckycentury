"""Report, figure and results for track 8."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ...panel import build_panel
from ...sources import jst
from . import (
    ERAS,
    HEADLINE_INTL,
    INTL_WEIGHTS,
    WAR_COUNTRIES,
    WINDOWS,
    era_interval,
    era_table,
    frame,
    rolling,
    rolling_summary,
)

VARIANTS = (
    ("gdp", "usd", ()),
    ("gdp", "usd", WAR_COUNTRIES),
    ("equal", "usd", ()),
    ("equal", "usd", WAR_COUNTRIES),
    ("gdp", "local", ()),
    ("gdp", "local", WAR_COUNTRIES),
)
BOOT_REPLICATES = 1000


def _vlabel(v) -> str:
    w, c, ex = v
    parts = ["GDP" if w == "gdp" else "equal", "dollars" if c == "usd" else "local currency"]
    if ex:
        parts.append("ex Germany and Japan")
    return ", ".join(parts)


def build_results(panel: pd.DataFrame | None = None, *, cache_dir: Path | None = None,
                  macro: pd.DataFrame | None = None, replicates: int = BOOT_REPLICATES) -> dict:
    panel = build_panel(cache_dir=cache_dir) if panel is None else panel
    macro = jst.load_fx_gdp(cache_dir=cache_dir) if macro is None else macro
    frames = {v: frame(panel, macro, weighting=v[0], currency=v[1], exclude=v[2]) for v in VARIANTS}
    head = frames[VARIANTS[0]]
    ex = frames[VARIANTS[1]]
    summaries = pd.DataFrame(
        [{"variant": _vlabel(v), **rolling_summary(f, w)} for v, f in frames.items() for w in WINDOWS]
    )
    by_weight = pd.DataFrame(
        [{"international share": w, **rolling_summary(head, 20, w_intl=w)}
         for w in INTL_WEIGHTS if w > 0]
    )
    eras = era_table(head)
    intervals = []
    for k, era in enumerate(ERAS):
        n = len(head.loc[era[0]: era[1]])
        block = max(1, int(round(n ** (1 / 3))))
        lo, hi = era_interval(head, era, replicates=replicates, mean_block=block, seed=20 + k)
        intervals.append((lo, hi, block))
    eras["ci_low"] = [i[0] for i in intervals]
    eras["ci_high"] = [i[1] for i in intervals]
    eras["block"] = [i[2] for i in intervals]
    return {
        "frames": frames,
        "head": head,
        "summaries": summaries,
        "by_weight": by_weight,
        "eras": eras,
        "eras_ex": era_table(ex),
        "rolling20": rolling(head, 20),
        "rolling20_ex": rolling(ex, 20),
    }


def _s(results, variant, window) -> pd.Series:
    s = results["summaries"]
    return s[(s["variant"] == _vlabel(variant)) & (s["window"] == window)].iloc[0]


def headline(results: dict) -> dict:
    h20, h30 = _s(results, VARIANTS[0], 20), _s(results, VARIANTS[0], 30)
    x20, x30 = _s(results, VARIANTS[1], 20), _s(results, VARIANTS[1], 30)
    e = results["eras"]
    ee = results["eras_ex"]
    survives = e[e["ci_low"] > 0]
    bw = e[e["era"] == "1946-1972"].iloc[0]
    bwx = ee[ee["era"] == "1946-1972"].iloc[0]
    last = e.iloc[-1]
    return {
        "better_20": float(h20["blend_better"]),
        "better_30": float(h30["blend_better"]),
        "median_delta_20": float(h20["median_delta"]),
        "home_won_20": float(h20["home_won"]),
        "home_won_30": float(h30["home_won"]),
        "better_20_ex": float(x20["blend_better"]),
        "better_30_ex": float(x30["blend_better"]),
        "median_delta_20_ex": float(x20["median_delta"]),
        "home_won_20_ex": float(x20["home_won"]),
        "n_independent_20": int(h20["n_independent"]),
        "n_independent_30": int(h30["n_independent"]),
        "n_windows_20": int(h20["n_windows"]),
        "eras_surviving": list(survives["era"]),
        "n_eras": len(e),
        "n_positive": int((e["delta_sharpe"] > 0).sum()),
        "bw_intl_geo": float(bw["intl_geo"]),
        "bw_us_geo": float(bw["us_geo"]),
        "bw_intl_geo_ex": float(bwx["intl_geo"]),
        "corr_last": float(last["correlation"]),
        "us_sd_last": float(last["us_sd"]),
        "blend_sd_last": float(last["blend_sd"]),
        "first_year": int(results["head"].index[0]),
        "last_year": int(results["head"].index[-1]),
    }


def make_figure(results: dict, path: Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    r, rx = results["rolling20"], results["rolling20_ex"]
    e = results["eras"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))
    ax1.plot(r["end"], r["delta_sharpe"], label="all 15 countries")
    ax1.plot(rx["end"], rx["delta_sharpe"], "--", label="without Germany and Japan")
    ax1.axhline(0, color="black", lw=0.8)
    ax1.set_xlabel("last year of the 20-year window")
    ax1.set_ylabel("Sharpe ratio gain from 40% international")
    ax1.set_title("Rolling 20-year diversification benefit, GDP weights, US dollars\n"
                  "above zero the blend beat US-only on risk-adjusted return", fontsize=11)
    ax1.legend(fontsize=9)
    ax1.grid(alpha=0.25)
    x = np.arange(len(e))
    ax2.bar(x, e["delta_sharpe"], color="tab:blue", alpha=0.7)
    ax2.errorbar(x, e["delta_sharpe"], yerr=[e["delta_sharpe"] - e["ci_low"], e["ci_high"] - e["delta_sharpe"]],
                 fmt="none", color="black", capsize=4)
    ax2.axhline(0, color="black", lw=0.8)
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"{a}\n{n}" for a, n in zip(e["era"], e["name"])], fontsize=8)
    ax2.set_ylabel("Sharpe ratio gain, 90% bootstrap interval")
    n_pos = int((e["delta_sharpe"] > 0).sum())
    n_sig = int((e["ci_low"] > 0).sum())
    ax2.set_title(f"By era: positive in {n_pos} of {len(e)}, distinguishable from zero in {n_sig}",
                  fontsize=11)
    ax2.grid(alpha=0.25, axis="y")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def _pct(v: float, dp: int = 0) -> str:
    return f"{v * 100:.{dp}f}%"


def render_markdown(results: dict, figure: str | None = None) -> str:
    hd = headline(results)
    e = results["eras"]
    eras = pd.DataFrame(
        {
            "era": e["era"] + " (" + e["name"] + ")",
            "years": e["years"],
            "US real return, %/yr": (e["us_geo"] * 100).round(1),
            "international, %/yr": (e["intl_geo"] * 100).round(1),
            "Sharpe, US": e["us_sharpe"].round(2),
            "Sharpe, 60% US 40% intl": e["blend_sharpe"].round(2),
            "gain": e["delta_sharpe"].round(3),
            "90% interval": [f"[{a:+.2f}, {b:+.2f}]" for a, b in zip(e["ci_low"], e["ci_high"])],
            "correlation": e["correlation"].round(2),
        }
    )
    ee = results["eras_ex"]
    eras_ex = pd.DataFrame(
        {
            "era": ee["era"],
            "US real return, %/yr": (ee["us_geo"] * 100).round(1),
            "international ex DEU/JPN, %/yr": (ee["intl_geo"] * 100).round(1),
            "gain": ee["delta_sharpe"].round(3),
        }
    )
    s = results["summaries"]
    variants = pd.DataFrame(
        {
            "basket": s["variant"],
            "window, years": s["window"],
            "windows": s["n_windows"],
            "independent": s["n_independent"],
            "blend's Sharpe higher, %": (s["blend_better"] * 100).round(0).astype(int),
            "median gain": s["median_delta"].round(3),
            "US out-returned the basket, %": (s["home_won"] * 100).round(0).astype(int),
        }
    )
    bw = results["by_weight"]
    weights = pd.DataFrame(
        {
            "international share": (bw["international share"] * 100).astype(int),
            "Sharpe higher than US-only, % of 20-year windows": (bw["blend_better"] * 100).round(0).astype(int),
            "median gain": bw["median_delta"].round(3),
            "lower volatility, % of windows": (bw["vol_cut_share"] * 100).round(0).astype(int),
        }
    )
    surv = hd["eras_surviving"]
    surv_text = ("only " + ", ".join(surv)) if surv else "none of them"

    lines = [
        "# Track 8: international diversification",
        "",
        "**It depends on the period, and on two countries.** Moving 40% of a US equity "
        "portfolio into the rest of the developed world (GDP-weighted, unhedged, in real "
        f"dollars) raised the Sharpe ratio in {_pct(hd['better_20'])} of rolling 20-year "
        f"windows from {hd['first_year']} to {hd['last_year']} and in "
        f"{_pct(hd['better_30'])} of 30-year ones, but by a median of only "
        f"{hd['median_delta_20']:.2f}. Without Germany and Japan the share falls to "
        f"{_pct(hd['better_20_ex'])} and the median gain to {hd['median_delta_20_ex']:.2f}.",
        "",
        ("**Home bias won on raw return about as often as it lost.** "
         if 0.4 <= hd["home_won_20"] <= 0.6 else
         ("**Home bias usually won on raw return.** " if hd["home_won_20"] > 0.6
          else "**Home bias usually lost on raw return.** "))
        + "US equities "
        f"out-returned the international basket in {_pct(hd['home_won_20'])} of 20-year "
        f"windows, and in {_pct(hd['home_won_20_ex'])} once Germany and Japan are left "
        "out. The postwar era is the clearest case: the basket beat the US by "
        f"{(hd['bw_intl_geo'] - hd['bw_us_geo']) * 100:.1f} points a year from 1946 to "
        f"1972, and without Germany and Japan it trailed by "
        f"{(hd['bw_us_geo'] - hd['bw_intl_geo_ex']) * 100:.1f}. Much of what looks like "
        "the case for diversifying abroad is two economies rebuilding from defeat.",
        "",
        f"**By era, the gain is positive in {hd['n_positive']} of {hd['n_eras']} and "
        f"distinguishable from zero in {surv_text}.** A block bootstrap within each era "
        "gives intervals that include zero everywhere else. Since 2000 the US and the "
        f"basket have moved together (correlation {hd['corr_last']:.2f}), and the blend "
        + ("was more volatile than US-only" if hd["blend_sd_last"] > hd["us_sd_last"]
           else "was barely less volatile than US-only")
        + f" ({hd['blend_sd_last'] * 100:.1f}% against {hd['us_sd_last'] * 100:.1f}%), so "
        "the volatility reduction that drove the benefit in earlier eras is gone.",
        "",
        f"Annual data: {hd['n_windows_20']} overlapping 20-year windows contain "
        f"**{hd['n_independent_20']} non-overlapping** ones, and there are "
        f"**{hd['n_independent_30']}** non-overlapping 30-year windows. Read the window "
        "shares as the shape of a few histories, not as odds.",
        "",
        "**What track 9 adds** (`reports/track9_later_tracks.md`). Resampling the whole "
        "record confirms that warning. The share of 20-year windows in which the blend "
        "had the higher Sharpe ratio is not established to be above one half, with or "
        "without Germany and Japan, and the interval on the median gain contains zero. "
        "That home bias won about as often as it lost survives.",
        "",
    ]
    if figure:
        lines += [f"![track 8]({figure})", ""]
    lines += [
        "## Method",
        "",
        "- **Returns:** JST annual real equity total returns for 15 countries (Canada has "
        "none in release 4), converted to US dollars through the change in the real "
        "exchange rate, so they are what an unhedged American investor earned. Local "
        "real returns, which approximate a hedged position, are a sensitivity.",
        "- **Basket:** every country except the US with a return that year. GDP weights "
        "use the previous year's real GDP at purchasing power parity (Maddison GDP per "
        "head times population); JST's nominal GDP is in units that differ by country and "
        "cannot be used. Equal weights are the alternative. Neither is neutral, and "
        "neither is market-cap weighting, which the data cannot supply.",
        "- **Risk-adjusted return:** Sharpe ratio of annual returns in excess of the JST "
        "US real bill return, within each window. Blends rebalance annually.",
        "- **Eras:** gold standard (1872-1913), world wars (1914-1945), Bretton Woods "
        "(1946-1972), floating rates (1973-1999), since 2000 (to 2015). Each era's "
        "interval is a 90% stationary bootstrap over its years, block length by the "
        "n^(1/3) rule, 1,000 replicates.",
        "",
        "## Results",
        "",
        "### By era",
        "",
        eras.to_markdown(index=False),
        "",
        "### By era, without Germany and Japan",
        "",
        eras_ex.to_markdown(index=False),
        "",
        "### Every weighting and currency choice",
        "",
        variants.to_markdown(index=False),
        "",
        "### How much to hold abroad",
        "",
        weights.to_markdown(index=False),
        "",
        "All international is not better than all US: the gain comes from mixing, which "
        "is what diversification predicts.",
        "",
        "## Limits",
        "",
        "- A country with no return in a year drops out of that year's basket. Most gaps "
        "are series that start late, but Germany has none for 1945-46 and Japan none for "
        "1946-47, so the basket skips two of the worst national outcomes on record. The "
        "international figures are an upper bound for that reason.",
        "- JST does not say whether its exchange rates are year-end or year-average. A few "
        "converted wartime returns (Japan 1945, Germany 1923 and 1949) look implausible "
        "for that reason. They are kept, and the ex-Germany-and-Japan rows show how much "
        "rests on them.",
        "- 16 developed countries, chosen by the database. No emerging markets, so the "
        "survivorship is in the country list as well as in the years.",
        "- The data end in 2015. The US outperformance since then is not in the sample.",
    ]
    return "\n".join(lines)


def result_records(results: dict) -> list:
    from ... import results as res

    h = headline(results)
    e = results["eras"]
    t = "track8"
    rec = [
        ("blend_better_20y", h["better_20"], "observed", "share of 20-year windows where 40% international raised the Sharpe ratio"),
        ("blend_better_30y", h["better_30"], "observed", "same, 30-year windows"),
        ("median_delta_20y", h["median_delta_20"], "observed", "median Sharpe gain, 20-year windows"),
        ("blend_better_20y_ex_deu_jpn", h["better_20_ex"], "observed", "share of 20-year windows, without Germany and Japan"),
        ("median_delta_20y_ex_deu_jpn", h["median_delta_20_ex"], "observed", "median Sharpe gain without Germany and Japan"),
        ("home_won_20y", h["home_won_20"], "observed", "share of 20-year windows where US out-returned the basket"),
        ("home_won_20y_ex_deu_jpn", h["home_won_20_ex"], "observed", "same, without Germany and Japan"),
        ("corr_since_2000", h["corr_last"], "observed", "US/basket correlation, 2000-2015"),
        ("n_eras_surviving", float(len(h["eras_surviving"])), "resampled", "eras whose 90% interval excludes zero"),
        ("n_independent_20y", float(h["n_independent_20"]), "observed", "non-overlapping 20-year windows"),
        ("n_independent_30y", float(h["n_independent_30"]), "observed", "non-overlapping 30-year windows"),
    ]
    for _, row in e.iterrows():
        k = row["era"].replace("-", "_")
        rec.append((f"era_{k}_ci_low", row["ci_low"], "resampled", f"5th pct of the Sharpe gain, {row['era']}"))
        rec.append((f"era_{k}_ci_high", row["ci_high"], "resampled", f"95th pct of the Sharpe gain, {row['era']}"))
    return [res.Result(f"{t}.{k}", float(v), p, t, d) for k, v, p, d in rec]


def write(out_dir: Path, panel: pd.DataFrame | None = None, *, cache_dir: Path | None = None,
          results_dir: Path | None = None) -> Path:
    from ... import results as res

    out_dir = Path(out_dir)
    results_dir = Path(results_dir) if results_dir else out_dir.parent / "results"
    results = build_results(panel, cache_dir=cache_dir)
    res.write("track8", result_records(results), results_dir)
    figure = None
    try:
        figure = "figures/" + make_figure(results, out_dir / "figures" / "track8_international.png").name
    except ImportError:
        pass
    report = out_dir / "track8_international.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(render_markdown(results, figure))
    return report

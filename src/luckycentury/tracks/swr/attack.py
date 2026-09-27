"""Report for the headline attack. See :mod:`luckycentury.tracks.swr.robustness`."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ... import results as res
from ...panel import build_panel
from . import robustness as R


def run(panel: pd.DataFrame | None = None, *, replicates: int = 300) -> dict:
    panel = build_panel() if panel is None else panel
    grid = R.sweep(panel)
    boot = R.bootstrap_failure(panel, replicates=replicates)
    return {
        "grid": grid,
        "baseline": R.baseline_row(grid),
        "oat": R.one_at_a_time(grid),
        "summary": R.summarize_grid(grid),
        "boot": boot,
        "expected": R.expected_failures(boot),
        "denmark": R.country_floor(
            panel, "DNK", equity_weight=0.6, horizon=30, fixed_income="long_bond", gap_rule="drop"
        )["rates"].min(),
    }


def result_records(out: dict) -> list[res.Result]:
    s, b, e = out["summary"], out["baseline"], out["expected"]
    t = "headline"
    return [
        res.Result("headline.n_configs", s.n_configs, "observed", t, "analyst configurations swept"),
        res.Result("headline.share_configs_majority_fail", s.share_majority_fail, "observed", t,
                   "share of configurations in which a majority of countries fail"),
        res.Result("headline.min_share_fail", s.min_share_fail, "observed", t, "lowest failing share in the grid"),
        res.Result("headline.max_share_fail", s.max_share_fail, "observed", t, "highest failing share in the grid"),
        res.Result("headline.share_configs_us_fails", s.share_us_fails, "observed", t,
                   "share of configurations in which the US fails"),
        res.Result("headline.share_configs_us_top_quartile", s.share_us_top_quartile, "observed", t,
                   "share of configurations with the US in the top quartile"),
        res.Result("headline.us_rank_worst", s.us_rank_max, "observed", t, "worst US rank in the grid"),
        res.Result("headline.baseline_n_fail", int(b["n_fail"]), "observed", t, "countries failing at baseline"),
        res.Result("headline.baseline_n_countries", int(b["n_eligible"]), "observed", t, "countries at baseline"),
        res.Result("headline.denmark_floor", float(out["denmark"]), "observed", t,
                   "Denmark's baseline floor, the only survivor"),
        res.Result("headline.boot_expected_fail", e["expected"], "resampled", t,
                   "expected failing countries under the block bootstrap"),
        res.Result("headline.boot_fail_ci_low", e["ci_low"], "resampled", t, "bootstrap 2.5% failing count"),
        res.Result("headline.boot_fail_ci_high", e["ci_high"], "resampled", t, "bootstrap 97.5% failing count"),
        res.Result("headline.boot_p_majority", e["p_majority"], "resampled", t,
                   "bootstrap probability that a majority fails"),
    ]


def _pct(x: float, d: int = 2) -> str:
    return f"{x * 100:.{d}f}%"


def render_markdown(out: dict) -> str:
    s, b, e, boot = out["summary"], out["baseline"], out["expected"], out["boot"]
    oat = out["oat"].copy()
    oat["median_floor"] = (oat["median_floor"] * 100).round(2)
    oat["value"] = oat["value"].astype(str)
    breaks = out["grid"][out["grid"]["share_fail"] <= 0.5]
    # Computed outside the f-string: a backslash inside an f-string expression
    # is a SyntaxError before Python 3.12, which broke import on 3.10 and 3.11.
    grid = out["grid"]
    refused_at_40 = grid[(grid["horizon"] == 40) & (grid["gap_rule"] == "drop")]["refused"].iloc[0]
    lines = [
        "# The headline, attacked",
        "",
        "> Claim under attack: at a 60/40 allocation over 30 years, a 4% withdrawal failed at "
        f"least once in {int(b['n_fail'])} of {int(b['n_eligible'])} countries.",
        "",
        "That count rests on six choices "
        "made once: a 60/40 allocation, a 30-year horizon, a 4% threshold, long government bonds "
        "as the fixed-income sleeve, dropping windows that span a hole in the data, and the "
        "\"failed at least once\" criterion. This report varies every one of them and records "
        "what happened, including where the claim breaks.",
        "",
        "## Verdict",
        "",
        f"**The direction survives. The precise count does not.** A majority of countries failed in "
        f"{s.share_majority_fail * 100:.1f}% of {s.n_configs} configurations, and the failing share "
        f"ranged from {s.min_share_fail * 100:.1f}% to {s.max_share_fail * 100:.0f}%. Under a block "
        f"bootstrap the expected number of failing countries is {e['expected']:.1f}, with a 95% "
        f"range of {e['ci_low']} to {e['ci_high']}. The US sat in the top quartile of all countries "
        f"in {s.share_us_top_quartile * 100:.0f}% of configurations, never ranking worse than "
        f"{s.us_rank_max}th, and failed 4% in only {s.share_us_fails * 100:.0f}% of them.",
        "",
        f"\"{int(b['n_fail'])} of {int(b['n_eligible'])}\" should not be quoted without that range. "
        f"The one surviving country at baseline, Denmark, clears 4% at {_pct(out['denmark'], 3)}, "
        "by less than half a basis point, so the difference between 15 and 16 is noise.",
        "",
        "The most robust statement in this repository is therefore the one about the US, not the "
        "one about the world: **the US floor is near the top of the international distribution "
        "under every analyst choice tested.**",
        "",
        "## One choice at a time",
        "",
        "Each row changes one choice and holds the rest at baseline.",
        "",
        oat.rename(columns={"median_floor": "median floor %"}).to_markdown(index=False),
        "",
        "## Where the claim breaks",
        "",
        f"A majority fails in all but {len(breaks)} of {s.n_configs} configurations. Every one "
        "of the exceptions combines a short retirement (20 or 25 years) with a low threshold "
        "(3% or 3.5%):",
        "",
        breaks[["equity_weight", "horizon", "fixed_income", "gap_rule", "threshold", "n_fail", "n_eligible"]]
        .to_markdown(index=False),
        "",
        "Scope condition, stated plainly: the claim is about retirements of 30 years or more, or "
        "withdrawal rates of 3.5% or more. A 20-year retirement drawing 3% would have survived in "
        "roughly half the countries.",
        "",
        "## Resampled",
        "",
        "Stationary block bootstrap of each country's longest contiguous run, mean block "
        "`round(n^(1/3))` years. `p_fail` is the share of resampled histories that contain at "
        "least one failing 30-year window.",
        "",
        boot.assign(
            observed_floor=(boot["observed_floor"] * 100).round(2),
            floor_ci_low=(boot["floor_ci_low"] * 100).round(2),
            floor_ci_high=(boot["floor_ci_high"] * 100).round(2),
            p_fail=boot["p_fail"].round(2),
        ).to_markdown(index=False),
        "",
        "Countries are resampled independently. World wars hit many countries in the same years, "
        "so independent resampling understates how often failures cluster; the true range on the "
        "count is probably wider at the top than shown.",
        "",
        "## Choices whose sweep is vacuous",
        "",
        "The gap-handling rule can only matter for a country with missing years. Six countries "
        "have them (Belgium, Denmark, Germany, Japan, Spain, Switzerland). For the other ten, "
        "sweeping the rule changes nothing, and those rows are not counted as evidence that the "
        "claim is robust to gap handling. For the six it can affect, bridging missing years with "
        "a zero real return is still optimistic: the missing years are wars and currency reforms. "
        "It does settle one question: Denmark, the only country to survive at baseline, keeps "
        "exactly the same floor when its 1915 gap is bridged, so its survival is not an artifact "
        "of the dropped windows.",
        "",
        "## Independent units",
        "",
        f"A country enters the count only if its contiguous history holds at least "
        f"{R.MIN_INDEPENDENT_WINDOWS} non-overlapping windows at the horizon tested. Otherwise the "
        "analysis refuses to score it. At the 40-year horizon with gaps dropped this excludes "
        f"one country ({refused_at_40}), "
        "which is why that row reads 15 rather than 16; bridging its gap restores it.",
        "",
        "## Reproduce",
        "",
        "```",
        "luckycentury attack",
        "```",
    ]
    return "\n".join(lines)


def write(out_dir: Path, panel: pd.DataFrame | None = None, *, results_dir: Path | None = None) -> Path:
    out = run(panel)
    results_dir = Path(results_dir) if results_dir else Path(out_dir).parent / "results"
    path = Path(out_dir) / "headline_attack.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(out))
    res.write("headline", result_records(out), results_dir)
    return path

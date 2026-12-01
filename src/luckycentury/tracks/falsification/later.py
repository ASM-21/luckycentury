"""Track 9 against tracks 4, 6 and 8.

The same two attacks track 9 makes on tracks 2, 3, 5 and 7, applied to the
three tracks built after it, plus the CRSP month-end basis where it applies:

1. **Block bootstrap.** Resample the history in blocks (stationary bootstrap,
   mean block by the n^(1/3) rule), recompute the track's headline statistics,
   and read an interval off the spread.
2. **IID null.** The same with block length 1. A statistic just as large here
   does not depend on any time-series structure.
3. **Alternative basis** (tracks 4 and 6). Recompute on CRSP month-end returns.

Verdict rules, fixed in code before the intervals were read into the prose
----------------------------------------------------------------------------
- A claim that something happens in **most** windows or start months survives
  only if the whole 95% interval is above one half. It is mechanical if the iid
  null's interval is above one half too.
- A claim that something happens in **fewer than half** survives only if the
  whole interval is below one half, and is mechanical on the same terms.
- A claim of **about as often as not** survives if the interval contains one
  half.
- A claim about a **sign** survives if the interval excludes zero.
- A claim that history is **more extreme than a memoryless market** survives if
  the observed value is above the iid null's 97.5th percentile.

What the bootstrap cannot test
------------------------------
Track 6's full-term split (every loan through 1978 favoured investing, every
loan from 1980 on favoured prepaying) is a statement about one history: a
loan's rate is set in its start month, and what decided the full-term record
was the decade of falling rates that followed the 1981 peak. A resampled history
joins a start month's rate to returns from other decades after about one block,
so it does not reproduce that link. The interval on the full-term share says how
little one history pins down the rate; it does not say the split was chance.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from ...panel import build_panel
from ...sources import goyal_welch, jst
from .. import international as intl
from .. import mortgage as mg
from .. import sequence as seq
from . import (
    BootstrapResult,
    FalsificationReport,
    Verdict,
    _paired_series,
    optimal_block_length,
    stationary_bootstrap_indices,
)
from .analysis import MECHANICAL, NOT_SUPPORTED, SURVIVES, null_percentile

DEFAULT_REPLICATES = 400
SEQUENCE_STEP = 12
SEQUENCE_SHUFFLES = 20

T4_ORDER = "the order of returns accounts for most of the variance in 30-year safe withdrawal rates"
T4_EARLY = "the first 10 years explain most of the ordering effect"
T4_EXCESS = "a single-month shuffle understates the ordering effect"
T6_WIN10 = "investing the extra beats prepaying in most 10-year start months"
T6_WIN30 = "investing the extra beats prepaying in fewer than half of full-term loans"
T6_TAX = "with the tax sensitivity, investing beats prepaying in most full-term loans"
T6_BILLS = "holding bills beats prepaying in fewer than half of 10-year start months"
T8_BETTER = "40% abroad raises the Sharpe ratio in most 20-year windows"
T8_GAIN = "the median 20-year Sharpe gain from 40% abroad is positive"
T8_EX = "without Germany and Japan, 40% abroad raises the Sharpe ratio in most 20-year windows"
T8_HOME = "US equities out-return the basket in about half of 20-year windows"


# ---------------------------------------------------------------- statistics


def sequence_statistics(data: np.ndarray, *, seed: int = 0) -> dict[str, float]:
    """Track 4's headline numbers on a history of monthly portfolio returns.

    Every 12th 30-year window and 20 shuffles each, so 400 replicates run in
    seconds. The observed values therefore differ slightly from track 4's,
    which use every window and 1,000 shuffles; the verdicts compare like with
    like.
    """
    r = np.asarray(data, dtype=float).reshape(-1)
    w = seq.windows(r, seq.DEFAULT_HORIZON_YEARS * 12)[::SEQUENCE_STEP]
    actual = seq.safe_withdrawal_rows(w)
    shuffled = seq.reshuffle_distribution(w, n_shuffles=SEQUENCE_SHUFFLES, seed=seed)
    d = seq.decompose(actual, shuffled)
    dev = actual - np.median(shuffled, axis=1)
    return {
        "ordering_share": d["ordering_variance_share"],
        "early_r2_10y": seq.early_return_r2(w, dev, 10),
        "ordering_excess": d["sd_ordering"] - d["within_sd"],
    }


MORTGAGE_COLUMNS = ("equity", "bond", "bills", "inflation", "mortgage")


def mortgage_statistics(data: np.ndarray) -> dict[str, float]:
    """Track 6's headline numbers on a history with the columns of ``mortgage.aligned``.

    Rows are resampled whole, so each start month keeps its own mortgage rate
    beside its own returns.
    """
    frame = pd.DataFrame(np.asarray(data, dtype=float), columns=MORTGAGE_COLUMNS)
    ten = mg.run(frame, horizon_years=10)
    return {
        "win_10y": float(ten["invest_wins"].mean()),
        "median_gap_10y": float(ten["gap_per_extra"].median()),
        "win_30y": float(mg.run(frame, horizon_years=30)["invest_wins"].mean()),
        "win_30y_taxed": float(mg.run(frame, horizon_years=30, taxed=True)["invest_wins"].mean()),
        "bills_win_10y": float(mg.run(frame, horizon_years=10, weight="bills")["invest_wins"].mean()),
    }


def _rolling_arrays(us, ex, rf, window: int, w_intl: float):
    """Vectorised :func:`international.rolling`: Sharpe gain and home win per window."""
    view = np.lib.stride_tricks.sliding_window_view
    u, x, f = view(us, window), view(ex, window), view(rf, window)
    b = (1.0 - w_intl) * u + w_intl * x

    def sharpe(r):
        e = r - f
        return e.mean(axis=1) / e.std(axis=1, ddof=1)

    delta = sharpe(b) - sharpe(u)
    home = np.log1p(u).mean(axis=1) > np.log1p(x).mean(axis=1)
    return delta, home


def international_statistics(data: np.ndarray, *, w_intl: float = intl.HEADLINE_INTL) -> dict[str, float]:
    """Track 8's headline numbers on an annual history with columns us, intl, rf."""
    a = np.asarray(data, dtype=float)
    us, ex, rf = a[:, 0], a[:, 1], a[:, 2]
    d20, h20 = _rolling_arrays(us, ex, rf, 20, w_intl)
    d30, _ = _rolling_arrays(us, ex, rf, 30, w_intl)
    return {
        "better_20y": float(np.mean(d20 > 0)),
        "median_gain_20y": float(np.median(d20)),
        "home_won_20y": float(np.mean(h20)),
        "better_30y": float(np.mean(d30 > 0)),
    }


# ----------------------------------------------------------------- bootstrap


def bootstrap_rows(
    data: np.ndarray,
    statistic_fn,
    *,
    replicates: int = DEFAULT_REPLICATES,
    mean_block: int | None = None,
    seed: int = 0,
    label: str = "block bootstrap",
    pass_seed: bool = False,
) -> dict[str, BootstrapResult]:
    """Resample whole rows of ``data`` (one row per period) and recompute.

    Every column of a row moves together, which keeps each period's assets,
    inflation and rates aligned. ``pass_seed`` hands each replicate its own
    seed for statistics that draw random numbers themselves (track 4's shuffles).
    """
    a = np.asarray(data, dtype=float)
    n = len(a)
    block = optimal_block_length(n) if mean_block is None else mean_block
    rng = np.random.default_rng(seed)
    observed = statistic_fn(a, seed=seed) if pass_seed else statistic_fn(a)
    draws: dict[str, list[float]] = {k: [] for k in observed}
    for k in range(replicates):
        idx = stationary_bootstrap_indices(n, block, rng)
        stats = statistic_fn(a[idx], seed=seed + 1 + k) if pass_seed else statistic_fn(a[idx])
        for key, v in stats.items():
            draws[key].append(v)
    return {
        key: BootstrapResult(statistic=key, observed=observed[key], replicates=np.asarray(v),
                             mean_block=block, label=label)
        for key, v in draws.items()
    }


def _pair(data, fn, *, replicates, seed, pass_seed=False):
    boot = bootstrap_rows(data, fn, replicates=replicates, seed=seed, pass_seed=pass_seed)
    null = bootstrap_rows(data, fn, replicates=replicates, mean_block=1, seed=seed + 1,
                          label="iid null", pass_seed=pass_seed)
    return boot, null


# -------------------------------------------------------------------- inputs


def sequence_input(panel: pd.DataFrame) -> np.ndarray:
    e, b = _paired_series(panel)
    w = seq.HEADLINE_WEIGHT
    return (w * e + (1.0 - w) * b)[:, None]


def mortgage_input(panel: pd.DataFrame, *, cache_dir=None) -> np.ndarray:
    return mg.aligned(panel, cache_dir=cache_dir)[list(MORTGAGE_COLUMNS)].to_numpy()


def international_input(panel: pd.DataFrame, macro: pd.DataFrame, *, exclude=()) -> np.ndarray:
    return intl.frame(panel, macro, exclude=exclude)[["us", "intl", "rf"]].to_numpy()


# ----------------------------------------------------------------------- run


def run(
    panel: pd.DataFrame | None = None,
    *,
    replicates: int = DEFAULT_REPLICATES,
    seed: int = 400,
    cache_dir: Path | None = None,
) -> FalsificationReport:
    panel = build_panel(cache_dir=cache_dir) if panel is None else panel
    alt = goyal_welch.build_alternative_us(cache_dir=cache_dir)
    macro = jst.load_fx_gdp(cache_dir=cache_dir)

    s_data = sequence_input(panel)
    m_data = mortgage_input(panel, cache_dir=cache_dir)
    i_data = international_input(panel, macro)
    i_ex = international_input(panel, macro, exclude=intl.WAR_COUNTRIES)

    seq_boot, seq_null = _pair(s_data, sequence_statistics, replicates=replicates, seed=seed,
                               pass_seed=True)
    mort_boot, mort_null = _pair(m_data, mortgage_statistics, replicates=replicates, seed=seed + 10)
    intl_boot, intl_null = _pair(i_data, international_statistics, replicates=replicates,
                                 seed=seed + 20)
    ex_boot, ex_null = _pair(i_ex, international_statistics, replicates=replicates, seed=seed + 30)

    report = FalsificationReport()
    report.extras = {
        "replicates": replicates,
        "seq_boot": seq_boot,
        "seq_null": seq_null,
        "mort_boot": mort_boot,
        "mort_null": mort_null,
        "intl_boot": intl_boot,
        "intl_null": intl_null,
        "ex_boot": ex_boot,
        "ex_null": ex_null,
        "alt_seq": sequence_statistics(sequence_input(alt), seed=seed),
        "alt_mort": mortgage_statistics(mortgage_input(alt, cache_dir=cache_dir)),
        "excess_null_percentile": null_percentile(seq_boot["ordering_excess"].observed,
                                                  seq_null["ordering_excess"]),
        "blocks": {
            "track 4": optimal_block_length(len(s_data)),
            "track 6": optimal_block_length(len(m_data)),
            "track 8": optimal_block_length(len(i_data)),
        },
        "n": {"track 4": len(s_data), "track 6": len(m_data), "track 8": len(i_data)},
    }
    _verdicts(report)
    return report


# ------------------------------------------------------------------ verdicts


def _most(claim, track, boot, null, note_yes, note_no) -> Verdict:
    lo, hi = boot.ci
    if lo > 0.5:
        verdict = MECHANICAL if null.ci[0] > 0.5 else SURVIVES
        note = note_yes
    else:
        verdict, note = NOT_SUPPORTED, note_no
    return Verdict(claim, track, boot.observed, lo, hi, verdict, note)


def _fewer(claim, track, boot, null, note_yes, note_no) -> Verdict:
    lo, hi = boot.ci
    if hi < 0.5:
        verdict = MECHANICAL if null.ci[1] < 0.5 else SURVIVES
        note = note_yes
    else:
        verdict, note = NOT_SUPPORTED, note_no
    return Verdict(claim, track, boot.observed, lo, hi, verdict, note)


def _pct(v: float) -> str:
    return f"{v * 100:.0f}%"


def _range(res: BootstrapResult) -> str:
    lo, hi = res.ci
    return f"{_pct(lo)} to {_pct(hi)}"


def _verdicts(report: FalsificationReport) -> None:
    x = report.extras
    sb, sn = x["seq_boot"], x["seq_null"]
    mb, mn = x["mort_boot"], x["mort_null"]
    ib, inn = x["intl_boot"], x["intl_null"]
    eb, en = x["ex_boot"], x["ex_null"]
    v = report.verdicts

    # ---------------------------------------------------------------- track 4
    share, share_null = sb["ordering_share"], sn["ordering_share"]
    v.append(_most(
        T4_ORDER, "4", share, share_null,
        "The interval stays above one half.",
        f"The interval runs from {_range(share)}, and the iid null centres on "
        f"{_pct(np.median(share_null.replicates))}. Order matters a great deal, but how much "
        "of the variance it carries is not pinned to a figure like 60%: one history "
        "of five independent windows cannot say whether it is a quarter or two thirds. "
        "Ordering carries as much in a memoryless market, because it is the arithmetic "
        "of withdrawing a fixed amount from a volatile portfolio.",
    ))
    early, early_null = sb["early_r2_10y"], sn["early_r2_10y"]
    v.append(_most(
        T4_EARLY, "4", early, early_null,
        f"The interval runs from {_range(early)} and the iid null gives the same answer "
        f"(centre {_pct(np.median(early_null.replicates))}): a bad first decade does most of "
        "the damage in any market.",
        f"The interval runs from {_range(early)}, so the first decade's share is not "
        "established to be a majority.",
    ))
    excess, excess_null = sb["ordering_excess"], sn["ordering_excess"]
    pct = null_percentile(excess.observed, excess_null)
    lo, hi = excess.ci
    v.append(Verdict(
        T4_EXCESS, "4", excess.observed, lo, hi,
        SURVIVES if pct > 0.975 else NOT_SUPPORTED,
        (f"History's excess over a shuffle sits at the {pct * 100:.1f}th percentile of the "
         "iid null, so a memoryless market rarely produces it. How large the excess is "
         f"is not pinned down: the block-bootstrap interval runs from {lo * 100:+.2f} to "
         f"{hi * 100:+.2f} points of withdrawal rate.")
        if pct > 0.975 else
        (f"History's excess sits at the {pct * 100:.1f}th percentile of the iid null, not above "
         "the pre-set 97.5th, so on this coarser test a memoryless market produces it about "
         "as often as the bar allows. Track 4's own null, with every window and more "
         "shuffles, found it beyond every null record; the two tests together make it "
         "likely, not established."),
    ))

    # ---------------------------------------------------------------- track 6
    rate_link = (" The bootstrap joins each start month's rate to returns from other "
                 "decades, so this interval measures how little one history pins down the "
                 "share, not whether the split by decade was chance.")
    v.append(_most(
        T6_WIN10, "6", mb["win_10y"], mn["win_10y"],
        "The interval stays above one half.",
        f"The interval runs from {_range(mb['win_10y'])}. With 5 non-overlapping 10-year "
        "windows, investing winning more often than not is not established; nor is its "
        f"median gain (interval {mb['median_gap_10y'].ci[0]:+.2f} to "
        f"{mb['median_gap_10y'].ci[1]:+.2f} per extra dollar).",
    ))
    v.append(_fewer(
        T6_WIN30, "6", mb["win_30y"], mn["win_30y"],
        "The interval stays below one half.",
        f"The interval runs from {_range(mb['win_30y'])}, centred on "
        f"{_pct(np.median(mb['win_30y'].replicates))}." + rate_link,
    ))
    v.append(_most(
        T6_TAX, "6", mb["win_30y_taxed"], mn["win_30y_taxed"],
        "The interval stays above one half.",
        f"The interval runs from {_range(mb['win_30y_taxed'])}." + rate_link,
    ))
    v.append(_fewer(
        T6_BILLS, "6", mb["bills_win_10y"], mn["bills_win_10y"],
        f"The interval runs from {_range(mb['bills_win_10y'])}, and the iid null "
        f"({_range(mn['bills_win_10y'])}) agrees: the mortgage rate sits above the bill rate "
        "in almost every month, so prepaying beats the riskless alternative by arithmetic.",
        f"The interval runs from {_range(mb['bills_win_10y'])}, reaching one half.",
    ))

    # ---------------------------------------------------------------- track 8
    v.append(_most(
        T8_BETTER, "8", ib["better_20y"], inn["better_20y"],
        "The interval stays above one half.",
        f"The interval runs from {_range(ib['better_20y'])}. With 7 non-overlapping 20-year "
        "windows, the share of windows in which diversifying helped is not pinned down, "
        "and the history cannot rule out that it helped in fewer than half.",
    ))
    gain = ib["median_gain_20y"]
    lo, hi = gain.ci
    v.append(Verdict(
        T8_GAIN, "8", gain.observed, lo, hi,
        SURVIVES if gain.sign_is_stable else NOT_SUPPORTED,
        "The interval excludes zero." if gain.sign_is_stable else
        f"The interval runs from {lo:+.3f} to {hi:+.3f} and contains zero.",
    ))
    v.append(_most(
        T8_EX, "8", eb["better_20y"], en["better_20y"],
        "The interval stays above one half.",
        f"The interval runs from {_range(eb['better_20y'])}.",
    ))
    home = ib["home_won_20y"]
    lo, hi = home.ci
    contains = lo <= 0.5 <= hi
    v.append(Verdict(
        T8_HOME, "8", home.observed, lo, hi,
        SURVIVES if contains else NOT_SUPPORTED,
        f"The interval runs from {_range(home)} and contains one half." if contains else
        f"The interval runs from {_range(home)} and excludes one half.",
    ))


# -------------------------------------------------------------------- report


def _interval_rows(report: FalsificationReport) -> pd.DataFrame:
    x = report.extras
    rows = []
    for track, boot, null in (
        ("4", x["seq_boot"], x["seq_null"]),
        ("6", x["mort_boot"], x["mort_null"]),
        ("8", x["intl_boot"], x["intl_null"]),
        ("8, ex Germany and Japan", x["ex_boot"], x["ex_null"]),
    ):
        for key, res in boot.items():
            lo, hi = res.ci
            nlo, nhi = null[key].ci
            rows.append({
                "track": track, "statistic": key, "observed": round(res.observed, 3),
                "95% interval": f"[{lo:.3f}, {hi:.3f}]",
                "iid null median": round(float(np.median(null[key].replicates)), 3),
                "iid null interval": f"[{nlo:.3f}, {nhi:.3f}]",
            })
    return pd.DataFrame(rows)


def render_markdown(report: FalsificationReport) -> str:
    x = report.extras
    frame = report.frame()
    n_withdrawn = int((frame["verdict"] == NOT_SUPPORTED).sum())
    verdict_table = frame.assign(
        observed=frame["observed"].round(3),
        interval=[f"[{a:.3f}, {b:.3f}]" for a, b in zip(frame["ci_low"], frame["ci_high"])],
    )[["track", "claim", "observed", "interval", "verdict"]]
    alt_rows = pd.DataFrame([
        {"statistic": "ordering share, track 4", "Shiller": x["seq_boot"]["ordering_share"].observed,
         "CRSP month-end": x["alt_seq"]["ordering_share"]},
        {"statistic": "first-10-year R², track 4", "Shiller": x["seq_boot"]["early_r2_10y"].observed,
         "CRSP month-end": x["alt_seq"]["early_r2_10y"]},
        {"statistic": "investing ahead, 10 years, track 6", "Shiller": x["mort_boot"]["win_10y"].observed,
         "CRSP month-end": x["alt_mort"]["win_10y"]},
        {"statistic": "investing ahead, full term, track 6", "Shiller": x["mort_boot"]["win_30y"].observed,
         "CRSP month-end": x["alt_mort"]["win_30y"]},
        {"statistic": "investing ahead, full term, taxed, track 6",
         "Shiller": x["mort_boot"]["win_30y_taxed"].observed,
         "CRSP month-end": x["alt_mort"]["win_30y_taxed"]},
    ]).round(3)
    shares = frame[frame["claim"].isin([T6_WIN10, T6_WIN30, T6_TAX, T8_BETTER, T8_EX])]
    failed_shares = shares[shares["verdict"] == NOT_SUPPORTED]
    widths = (failed_shares["ci_high"] - failed_shares["ci_low"]) * 100
    kept = frame[frame["verdict"] != NOT_SUPPORTED]
    excess = report.by_claim(T4_EXCESS)
    pct = x["excess_null_percentile"]
    lines = [
        "# Track 9, continued: how much of tracks 4, 6 and 8 survives",
        "",
        f"**{n_withdrawn} of {len(frame)} claims are not supported.**"
        + (
            f" {len(failed_shares)} of the {len(shares)} claims that something happened \"in "
            "most\" or \"fewer than half\" of the windows in tracks 6 and 8 fail the block "
            f"bootstrap, with intervals {widths.min():.0f} to {widths.max():.0f} points wide, "
            "because each share rests on 1 to 7 non-overlapping windows."
            if len(failed_shares) else ""
        ),
        "",
        "What survives: " + "; ".join(f"{c} ({vv})" for c, vv in zip(kept["claim"], kept["verdict"]))
        + ".",
        "",
        (
            "Track 4's finding that a single-month shuffle understates sequence risk survives: "
            f"history's ordering effect sits at the {pct * 100:.1f}th percentile of the iid null."
            if excess.verdict != NOT_SUPPORTED else
            "Track 4's finding that a single-month shuffle understates sequence risk is on the "
            f"boundary here: history's ordering effect sits at the {pct * 100:.1f}th percentile "
            "of this coarser iid null, against a pre-set bar of the 97.5th. Track 4's own null, "
            "which uses every window and more shuffles, puts it beyond every null record. "
            "Read it as likely, not established."
        ),
        "",
        "Claims that failed are rewritten in place in the track reports, FINDINGS.md and the "
        "README, with the earlier wording kept as a quoted correction.",
        "",
        "## Verdicts",
        "",
        verdict_table.to_markdown(index=False),
        "",
    ]
    for item in report.verdicts:
        lines += [f"- **{item.claim}** (track {item.track}): {item.verdict}. {item.note}"]
    lines += [
        "",
        "## Method",
        "",
        f"- **Block bootstrap:** stationary bootstrap, {x['replicates']} replicates, mean block "
        "by the n^(1/3) rule: "
        + ", ".join(f"{k} {b} {'years' if k == 'track 8' else 'months'} of {x['n'][k]}"
                    for k, b in x["blocks"].items())
        + ". 95% intervals. Rows are resampled whole, so each period keeps its own assets, "
        "inflation and, for track 6, its own mortgage rate.",
        "- **IID null:** the same with block length 1.",
        f"- **Track 4** is computed on every {SEQUENCE_STEP}th 30-year window with "
        f"{SEQUENCE_SHUFFLES} shuffles each, so its observed values differ slightly from the "
        "track 4 report, which uses every window. Verdicts compare like with like.",
        "- **Track 6's full-term rows** cannot be tested this way: a resampled history joins a "
        "loan's rate to returns from other decades, and the full-term record was decided by "
        "the decade of falling rates after 1981. Their intervals show how little one history "
        "pins down the share; they do not show that the split by decade was chance.",
        "- **Verdict rules** are fixed in `src/luckycentury/tracks/falsification/later.py`: a "
        "\"most\" claim needs the whole interval above one half, a \"fewer than half\" claim "
        "the whole interval below, and a claim is mechanical when the iid null agrees.",
        "",
        "## Every interval",
        "",
        _interval_rows(report).to_markdown(index=False),
        "",
        "## On CRSP month-end returns",
        "",
        "Track 8 uses JST, which has no second basis here; its local-currency rows in the "
        "track 8 report are the nearest sensitivity.",
        "",
        alt_rows.to_markdown(index=False),
        "",
    ]
    return "\n".join(lines)


def result_records(report: FalsificationReport) -> list:
    from ... import results as res

    x = report.extras
    t = "track9"
    out = []

    def add(key, value, desc, prov="resampled"):
        out.append(res.Result(f"track9.{key}", float(value), prov, t, desc))

    for name, group in (("t4", x["seq_boot"]), ("t6", x["mort_boot"]), ("t8", x["intl_boot"]),
                        ("t8_ex", x["ex_boot"])):
        for stat, r in group.items():
            lo, hi = r.ci
            add(f"{name}_{stat}_ci_low", lo, f"2.5% bound on {stat} ({name})")
            add(f"{name}_{stat}_ci_high", hi, f"97.5% bound on {stat} ({name})")
    add("t4_excess_null_percentile", x["excess_null_percentile"],
        "share of iid-null replicates at or below history's ordering excess")
    add("t6_alt_basis_win_30y_taxed", x["alt_mort"]["win_30y_taxed"],
        "full-term taxed win rate on the CRSP month-end basis", "observed")
    frame = report.frame()
    add("later_n_claims", len(frame), "claims tested on tracks 4, 6 and 8", "observed")
    add("later_n_not_supported", int((frame["verdict"] == NOT_SUPPORTED).sum()),
        "claims on tracks 4, 6 and 8 not supported", "resampled")
    return out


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
    results_dir = Path(results_dir) if results_dir else out_dir.parent / "results"
    report = run(panel, replicates=replicates, cache_dir=cache_dir)
    res.write("track9_later", result_records(report), results_dir)
    path = out_dir / "track9_later_tracks.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_markdown(report))
    return path


__all__ = [
    "international_statistics",
    "mortgage_statistics",
    "render_markdown",
    "result_records",
    "run",
    "sequence_statistics",
    "write",
]

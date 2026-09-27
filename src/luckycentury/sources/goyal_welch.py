"""Monthly US series from the Goyal-Welch predictor dataset.

Added in the second build pass to close three gaps the roadmap had listed as
open. All three turned out to be closeable from one file.

1. A MONTHLY CASH SERIES. The panel previously had no monthly bills, so tracks 3
   and 7 would have had to de-annualize the JST annual bill rate. ``Rfree`` here
   is a monthly risk-free return running 1871-02 to 2024-12, which covers the
   whole monthly layer. The interpolation is no longer needed.

2. A GENUINELY INDEPENDENT EQUITY SERIES. Track 1 added the RORE file hoping for
   an independent check on the international layer and got a byte-identical copy
   of JST instead. ``CRSP_SPvw`` is not that: it is the CRSP value-weighted S&P
   total return, built from month-end closes by a different group from different
   underlying records. It agrees with our Shiller series on the long run and
   disagrees sharply month to month, which is exactly the kind of check the repo
   was missing.

3. A MONTH-END-CLOSE PRICE BASIS. Shiller's prices are monthly averages of daily
   closes. The roadmap wanted a month-end series to measure how much that
   smoothing matters rather than only flagging it. CRSP is that series, and
   :func:`smoothing_comparison` measures it.

``ltr`` is a long-term (roughly 20-year) government bond total return, so it is
NOT a like-for-like check on our constant-maturity 10-year construction. It has
more duration and therefore more volatility and a higher long-run return. It is
reported as a cross-check with that caveat attached, not as a replication
target.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..registry import fetch
from ..schema import AssetClass, Frequency, make_panel, validate_panel

SOURCE_ID = "goyal_welch"

SHEET = "Monthly"

_COLUMNS = {
    "yyyymm": "yyyymm",
    "Index": "price",
    "D12": "dividend",
    "tbl": "tbill_rate",
    "Rfree": "rf_return",
    "infl": "gw_inflation",
    "ltr": "long_bond_return",
    "CRSP_SPvw": "crsp_equity_return",
}


def load_raw(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    path = path or fetch("goyal_welch", cache_dir=cache_dir)
    raw = pd.read_excel(path, sheet_name=SHEET)
    missing = [c for c in _COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"Goyal-Welch sheet is missing expected columns: {missing}")
    df = raw[list(_COLUMNS)].rename(columns=_COLUMNS)
    df["yyyymm"] = df["yyyymm"].astype(int)
    df["date"] = pd.to_datetime(df["yyyymm"].astype(str), format="%Y%m")
    for col in df.columns:
        if col not in ("date", "yyyymm"):
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.drop(columns=["yyyymm"]).sort_values("date").reset_index(drop=True)


def _shiller_inflation(cache_dir: Path | None = None) -> pd.Series:
    """Inflation from the Shiller layer, so bills sit on the same deflator as
    everything else in the panel.

    Goyal-Welch ships its own ``infl`` column, which matches Shiller's exactly
    (correlation 1.0 on the overlap, pinned in the validation report), but it
    only starts in 1913. Using Shiller's keeps the monthly cash series running
    from 1871 alongside equities and bonds.
    """
    from .shiller import build as shiller_build

    panel = shiller_build(cache_dir=cache_dir)
    eq = panel[panel["asset_class"] == AssetClass.EQUITY.value]
    return eq.set_index("date")["inflation"]


def build_bills(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    """Monthly USA bills slice of the shared panel.

    Deflated with the Shiller CPI so the series is directly comparable to the
    equity and bond series already in the panel, and truncated to the months
    where that CPI exists.
    """
    df = load_raw(path, cache_dir=cache_dir)
    inflation = _shiller_inflation(cache_dir)
    joined = (
        df.set_index("date")[["rf_return"]]
        .join(inflation.rename("inflation"), how="inner")
        .dropna()
    )
    if joined.empty:
        raise ValueError("no overlapping months between Goyal-Welch bills and Shiller CPI")
    return make_panel(
        joined.index,
        "USA",
        AssetClass.BILLS,
        Frequency.MONTHLY,
        joined["rf_return"].to_numpy(),
        joined["inflation"].to_numpy(),
        SOURCE_ID,
    )


def build_alternative_us(
    path: Path | None = None, *, cache_dir: Path | None = None
) -> pd.DataFrame:
    """A second, independently sourced USA monthly panel.

    Equity is CRSP value-weighted month-end total return, bonds are the
    long-term government bond return, bills are the risk-free return. Starts
    1926 because CRSP does.

    This is NOT merged into :func:`luckycentury.panel.build_panel`. It is a parallel
    panel that robustness runs swap in, so that any result computed on the
    Shiller basis can be recomputed on a month-end basis without changing a line
    of track code. Track 9 uses it; :mod:`luckycentury.tracks.swr.robustness` is the
    worked example.
    """
    df = load_raw(path, cache_dir=cache_dir)
    inflation = _shiller_inflation(cache_dir)
    joined = df.set_index("date").join(inflation.rename("inflation"), how="inner")

    frames = []
    for col, asset in (
        ("crsp_equity_return", AssetClass.EQUITY),
        ("long_bond_return", AssetClass.LONG_BOND),
        ("rf_return", AssetClass.BILLS),
    ):
        sub = joined[[col, "inflation"]].dropna()
        if sub.empty:
            continue
        frames.append(
            make_panel(
                sub.index,
                "USA",
                asset,
                Frequency.MONTHLY,
                sub[col].to_numpy(),
                sub["inflation"].to_numpy(),
                SOURCE_ID,
            )
        )
    if not frames:
        raise ValueError("Goyal-Welch alternative panel produced no series")
    panel = validate_panel(pd.concat(frames, ignore_index=True))
    # every series must span the same months, or a portfolio backtest on this
    # panel would silently compare different periods across sleeves
    common = None
    for asset in panel["asset_class"].unique():
        dates = set(panel.loc[panel["asset_class"] == asset, "date"])
        common = dates if common is None else (common & dates)
    return panel[panel["date"].isin(common)].reset_index(drop=True)


def reference_frame(path: Path | None = None, *, cache_dir: Path | None = None) -> pd.DataFrame:
    """Aligned frame of Goyal-Welch series next to ours, for validation."""
    from ..panel import build_panel

    gw = load_raw(path, cache_dir=cache_dir).set_index("date")
    panel = build_panel(cache_dir=cache_dir)
    ours = panel[
        (panel["country"] == "USA") & (panel["frequency"] == Frequency.MONTHLY.value)
    ]
    out = pd.DataFrame(
        {
            "our_equity": ours[ours["asset_class"] == "equity"].set_index("date")[
                "nominal_return"
            ],
            "our_bond": ours[ours["asset_class"] == "long_bond"].set_index("date")[
                "nominal_return"
            ],
            "our_inflation": ours[ours["asset_class"] == "equity"].set_index("date")[
                "inflation"
            ],
        }
    )
    return out.join(
        gw[["crsp_equity_return", "long_bond_return", "gw_inflation", "rf_return"]],
        how="inner",
    )


def smoothing_comparison(
    path: Path | None = None, *, cache_dir: Path | None = None
) -> dict[str, float]:
    """Measure how much Shiller's monthly averaging distorts monthly returns.

    The headline pair: monthly correlation against annual correlation. If the
    first is much lower than the second, the averaging is destroying
    within-year timing while preserving the longer-horizon record, which is
    precisely the situation where a drawdown-triggered strategy study run on
    Shiller data would be measuring an artifact.
    """
    ref = reference_frame(path, cache_dir=cache_dir)
    both = ref[["our_equity", "crsp_equity_return"]].dropna()
    annual = both.groupby(both.index.year).apply(
        lambda g: pd.Series(
            {
                "ours": float(np.prod(1 + g["our_equity"]) - 1),
                "crsp": float(np.prod(1 + g["crsp_equity_return"]) - 1),
            }
        )
    )
    n = len(both)
    worst_ours = both["our_equity"].idxmin()
    worst_crsp = both["crsp_equity_return"].idxmin()
    return {
        "n_months": float(n),
        "monthly_correlation": float(both["our_equity"].corr(both["crsp_equity_return"])),
        "annual_correlation": float(annual["ours"].corr(annual["crsp"])),
        "our_cagr": float(np.prod(1 + both["our_equity"]) ** (12 / n) - 1),
        "crsp_cagr": float(np.prod(1 + both["crsp_equity_return"]) ** (12 / n) - 1),
        "our_worst_month_year": float(worst_ours.year),
        "our_worst_month_return": float(both["our_equity"].min()),
        "crsp_worst_month_year": float(worst_crsp.year),
        "crsp_worst_month_return": float(both["crsp_equity_return"].min()),
        "our_monthly_vol": float(both["our_equity"].std(ddof=1) * np.sqrt(12)),
        "crsp_monthly_vol": float(both["crsp_equity_return"].std(ddof=1) * np.sqrt(12)),
    }

"""Assembly and alignment of the shared panel.

Downstream tracks call :func:`build_panel` once and then slice it. The alignment
helpers here exist so that no track has to reimplement "line these series up",
which is where quiet off-by-one errors come from.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .schema import AssetClass, Frequency, SchemaError, validate_panel
from .sources import goyal_welch, jst, shiller

DEFAULT_PANEL_FILENAME = "panel.parquet"


def build_panel(*, cache_dir: Path | None = None) -> pd.DataFrame:
    """Build the full shared panel from all primary sources.

    Primary sources are Shiller (monthly USA equity and bonds), Goyal-Welch
    (monthly USA bills), and JST (annual, 16 countries).

    Deliberately not included: RORE, which is a byte-identical copy of JST, and
    the Goyal-Welch CRSP equity and long-bond series, which duplicate asset
    classes Shiller already supplies. Both are cross-checks, not inputs. The
    CRSP-based series are available as a parallel panel via
    :func:`luckycentury.sources.goyal_welch.build_alternative_us` for robustness runs.
    """
    parts = [
        shiller.build(cache_dir=cache_dir),
        goyal_welch.build_bills(cache_dir=cache_dir),
        jst.build(cache_dir=cache_dir),
    ]
    return validate_panel(pd.concat(parts, ignore_index=True))


def save_panel(panel: pd.DataFrame, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(path, index=False)
    return path


def load_panel(path: Path) -> pd.DataFrame:
    return validate_panel(pd.read_parquet(path))


def series(
    panel: pd.DataFrame,
    country: str,
    asset_class: AssetClass | str,
    frequency: Frequency | str,
    *,
    real: bool = True,
    start: str | pd.Timestamp | None = None,
    end: str | pd.Timestamp | None = None,
) -> pd.Series:
    """Extract one return series as a date-indexed Series.

    Raises rather than returning empty when the requested combination does not
    exist, so a typo in a country code fails loudly instead of producing a
    backtest over zero observations.
    """
    asset = AssetClass(asset_class).value
    freq = Frequency(frequency).value
    sub = panel[
        (panel["country"] == country)
        & (panel["asset_class"] == asset)
        & (panel["frequency"] == freq)
    ]
    if sub.empty:
        raise SchemaError(f"no series for country={country} asset={asset} frequency={freq}")
    if start is not None:
        sub = sub[sub["date"] >= pd.Timestamp(start)]
    if end is not None:
        sub = sub[sub["date"] <= pd.Timestamp(end)]
    col = "real_return" if real else "nominal_return"
    return sub.set_index("date")[col].sort_index().rename(f"{country}:{asset}:{col}")


def wide(
    panel: pd.DataFrame,
    frequency: Frequency | str,
    *,
    countries: list[str] | None = None,
    asset_classes: list[AssetClass | str] | None = None,
    real: bool = True,
    how: str = "inner",
) -> pd.DataFrame:
    """Aligned wide frame of several series, one column per country/asset.

    ``how="inner"`` (the default) restricts to dates where every requested
    series is present. That is the honest default for portfolio backtests: a
    60/40 portfolio cannot be simulated over a period where the bond series does
    not exist, and an outer join would silently fill those periods with NaN and
    then drop them somewhere less visible.
    """
    freq = Frequency(frequency).value
    sub = panel[panel["frequency"] == freq].copy()
    if countries is not None:
        sub = sub[sub["country"].isin(countries)]
    if asset_classes is not None:
        wanted = [AssetClass(a).value for a in asset_classes]
        sub = sub[sub["asset_class"].isin(wanted)]
    if sub.empty:
        raise SchemaError("no rows match the requested filters")
    col = "real_return" if real else "nominal_return"
    sub["series"] = sub["country"] + ":" + sub["asset_class"]
    out = sub.pivot_table(index="date", columns="series", values=col)
    if how == "inner":
        out = out.dropna(how="any")
    return out.sort_index()


def to_annual(panel: pd.DataFrame, *, country: str = "USA") -> pd.DataFrame:
    """Compound the monthly slice of the panel into calendar-year returns.

    Only complete calendar years survive. Inflation is compounded the same way
    and the real return is then rebuilt from the compounded nominal and
    compounded inflation, which is not the same as compounding the monthly real
    returns... except that it is, exactly, because the Fisher relation is
    multiplicative. The test suite pins that identity so a future refactor that
    switches to the additive approximation fails.
    """
    sub = panel[
        (panel["frequency"] == Frequency.MONTHLY.value) & (panel["country"] == country)
    ]
    if sub.empty:
        raise SchemaError(f"no monthly data for {country}")
    frames = []
    for asset, g in sub.groupby("asset_class", sort=True):
        g = g.sort_values("date")
        g = g.assign(year=g["date"].dt.year)
        counts = g.groupby("year").size()
        complete = counts[counts == 12].index
        g = g[g["year"].isin(complete)]
        agg = g.groupby("year").agg(
            nominal_return=("nominal_return", lambda x: float(np.prod(1.0 + x) - 1.0)),
            inflation=("inflation", lambda x: float(np.prod(1.0 + x) - 1.0)),
        )
        agg["real_return"] = (1.0 + agg["nominal_return"]) / (1.0 + agg["inflation"]) - 1.0
        agg = agg.reset_index()
        frames.append(
            pd.DataFrame(
                {
                    "date": pd.to_datetime(dict(year=agg["year"], month=1, day=1)),
                    "country": country,
                    "asset_class": asset,
                    "frequency": Frequency.ANNUAL.value,
                    "nominal_return": agg["nominal_return"],
                    "inflation": agg["inflation"],
                    "real_return": agg["real_return"],
                    "source": "shiller_annualized",
                    "provenance": "constructed",
                }
            )
        )
    return validate_panel(pd.concat(frames, ignore_index=True))


def independent_window_count(n_periods: int, window_periods: int) -> int:
    """Number of NON-overlapping windows of a given length in a sample.

    Exposed here, in the shared layer, on purpose. Tracks 2, 3, 5 and 7 all
    simulate "every historical start date", which produces hundreds of windows
    from a handful of independent ones. Any track reporting a distribution over
    start dates must also report this number next to it.
    """
    if window_periods <= 0:
        raise ValueError("window must be positive")
    return max(0, n_periods // window_periods)


def overlap_ratio(n_periods: int, window_periods: int) -> float:
    """Overlapping windows per independent window. 1.0 means no overlap."""
    n_overlapping = max(0, n_periods - window_periods + 1)
    n_independent = independent_window_count(n_periods, window_periods)
    if n_independent == 0:
        return float("inf")
    return n_overlapping / n_independent

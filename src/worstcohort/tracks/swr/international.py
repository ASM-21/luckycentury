"""Track 2, extension: the same question asked outside the United States.

The 4% rule is a US finding. Every popular version of it is calibrated on the
single most favorable major equity market of the last century, and then quoted
as though it were a fact about retirement portfolios in general.

The annual layer of the panel lets us ask the same question of 16 countries.
The answer is not close.

A caveat that cuts the wrong way, stated up front
--------------------------------------------------
Several countries have missing years in the JST data around the world wars.
Germany is missing 1944-1948; Japan 1946-1947; Spain 1937-1940; Switzerland
1915. A 30-year window spanning a gap is not a 30-year window, so those windows
are DROPPED rather than bridged.

That means the worst 30-year retirements in German and Japanese history are
excluded from these results, because the data stops precisely where the disaster
happens. The international numbers below are therefore too kind to exactly the
countries where retirement went worst. :func:`gap_report` prints how many
windows each country loses, so the size of the omission is visible rather than
implied.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ...schema import Frequency
from . import DEFAULT_HORIZON_YEARS, max_sustainable_withdrawal, portfolio_returns

DEFAULT_EQUITY_WEIGHT = 0.60


def _country_frame(panel: pd.DataFrame, country: str) -> pd.DataFrame:
    sub = panel[(panel["country"] == country) & (panel["frequency"] == Frequency.ANNUAL.value)]
    equity = sub[sub["asset_class"] == "equity"]
    bond = sub[sub["asset_class"] == "long_bond"]
    frame = pd.concat(
        [
            pd.Series(equity["real_return"].to_numpy(), index=equity["date"].dt.year, name="equity"),
            pd.Series(bond["real_return"].to_numpy(), index=bond["date"].dt.year, name="bond"),
        ],
        axis=1,
    ).dropna()
    return frame.sort_index()


def _windows(years: np.ndarray, horizon: int) -> tuple[list[int], int]:
    """Indices of contiguous windows, and how many were dropped for having a gap."""
    keep, dropped = [], 0
    for i in range(len(years) - horizon + 1):
        if years[i + horizon - 1] - years[i] == horizon - 1:
            keep.append(i)
        else:
            dropped += 1
    return keep, dropped


def sweep_countries(
    panel: pd.DataFrame,
    *,
    equity_weight: float = DEFAULT_EQUITY_WEIGHT,
    horizon_years: int = DEFAULT_HORIZON_YEARS,
    min_windows: int = 20,
) -> pd.DataFrame:
    """Safe withdrawal rate from every contiguous start year, for every country.

    Annual data, so withdrawals are annual by necessity. The US row is therefore
    directly comparable to the ``withdraw_every=12`` column of the main sweep,
    not to its monthly headline.
    """
    rows = []
    countries = sorted(
        panel.loc[panel["frequency"] == Frequency.ANNUAL.value, "country"].unique()
    )
    for country in countries:
        frame = _country_frame(panel, country)
        if len(frame) < horizon_years:
            continue
        years = frame.index.to_numpy()
        equity = frame["equity"].to_numpy()
        bond = frame["bond"].to_numpy()
        keep, _ = _windows(years, horizon_years)
        for i in keep:
            path = portfolio_returns(
                equity[i : i + horizon_years], bond[i : i + horizon_years], equity_weight
            )
            rows.append(
                {
                    "country": country,
                    "start_year": int(years[i]),
                    "swr_annual": max_sustainable_withdrawal(path),
                }
            )
    out = pd.DataFrame(rows)
    counts = out.groupby("country")["swr_annual"].count()
    return out[out["country"].isin(counts[counts >= min_windows].index)].reset_index(drop=True)


def gap_report(
    panel: pd.DataFrame, *, horizon_years: int = DEFAULT_HORIZON_YEARS
) -> pd.DataFrame:
    """Per-country missing years and the number of 30-year windows they destroy.

    The point of this table is that the dropped windows are not random. They are
    the wars.
    """
    rows = []
    countries = sorted(
        panel.loc[panel["frequency"] == Frequency.ANNUAL.value, "country"].unique()
    )
    for country in countries:
        frame = _country_frame(panel, country)
        if len(frame) < horizon_years:
            continue
        years = frame.index.to_numpy()
        gaps = [
            f"{years[i] + 1}-{years[i + 1] - 1}"
            for i in np.where(np.diff(years) > 1)[0]
        ]
        keep, dropped = _windows(years, horizon_years)
        rows.append(
            {
                "country": country,
                "first_year": int(years.min()),
                "last_year": int(years.max()),
                "missing_years": ", ".join(gaps) if gaps else "",
                "usable_windows": len(keep),
                "windows_lost_to_gaps": dropped,
            }
        )
    return pd.DataFrame(rows).sort_values("windows_lost_to_gaps", ascending=False).reset_index(
        drop=True
    )


def summarize_countries(sweep: pd.DataFrame) -> pd.DataFrame:
    out = (
        sweep.groupby("country")["swr_annual"]
        .agg(
            n_windows="count",
            worst="min",
            p25=lambda s: s.quantile(0.25),
            median="median",
            best="max",
        )
        .reset_index()
    )
    worst_start = sweep.loc[sweep.groupby("country")["swr_annual"].idxmin()]
    out = out.merge(
        worst_start[["country", "start_year"]].rename(columns={"start_year": "worst_start"}),
        on="country",
    )
    out["share_below_4pct"] = (
        sweep.assign(below=sweep["swr_annual"] < 0.04)
        .groupby("country")["below"]
        .mean()
        .to_numpy()
    )
    return out.sort_values("worst").reset_index(drop=True)


def us_rank(summary: pd.DataFrame) -> dict[str, float]:
    """Where the US sits in the cross-country distribution of worst cases."""
    ordered = summary.sort_values("worst", ascending=False).reset_index(drop=True)
    idx = int(ordered.index[ordered["country"] == "USA"][0])
    return {
        "rank_from_best": idx + 1,
        "n_countries": len(ordered),
        "us_worst": float(ordered.loc[idx, "worst"]),
        "median_country_worst": float(ordered["worst"].median()),
        "countries_where_4pct_ever_failed": int((ordered["worst"] < 0.04).sum()),
    }

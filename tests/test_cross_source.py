"""Cross-source checks. These are the tests that can catch a construction error
we did not anticipate, as opposed to one we already thought to guard against.
"""

import numpy as np
import pandas as pd
import pytest

from luckycentury.panel import to_annual
from luckycentury.returns import cagr, constant_maturity_bond_returns
from luckycentury.schema import Frequency
from luckycentury.sources import jst, rore, shiller


@pytest.fixture(scope="module")
def bond_comparison(shiller_xls, cache_dir):
    ref = shiller.load_reference_xls(shiller_xls, cache_dir=cache_dir)
    ours = constant_maturity_bond_returns(ref["gs10"].to_numpy() / 100.0, periods_per_year=12)
    df = pd.DataFrame(
        {
            "date": ref["date"],
            "ours_backward": ours,
            "shiller_forward": ref["shiller_bond_return"],
        }
    )
    df["ours_forward"] = df["ours_backward"].shift(-1)
    return df.dropna(subset=["ours_forward", "shiller_forward"])


def test_our_bond_construction_reproduces_shillers(bond_comparison):
    corr = bond_comparison["ours_forward"].corr(bond_comparison["shiller_forward"])
    assert corr > 0.9999


def test_bond_construction_differences_are_rounding_scale(bond_comparison):
    diff = (bond_comparison["ours_forward"] - bond_comparison["shiller_forward"]).abs()
    assert diff.max() < 0.005
    assert diff.median() < 5e-5


def test_bond_dating_convention_is_load_bearing(bond_comparison):
    """If our series matched Shiller's without the shift, the check would be vacuous."""
    aligned = bond_comparison["ours_forward"].corr(bond_comparison["shiller_forward"])
    misaligned = bond_comparison["ours_backward"].corr(bond_comparison["shiller_forward"])
    assert aligned > 0.9999
    assert misaligned < 0.6


def test_bond_cagr_matches_shillers(bond_comparison):
    ours = cagr(bond_comparison["ours_forward"], 12)
    theirs = cagr(bond_comparison["shiller_forward"], 12)
    assert abs(ours - theirs) < 5e-4


@pytest.fixture(scope="module")
def us_annual_comparison(panel):
    annual = to_annual(panel)
    a = annual[annual["asset_class"] == "equity"]
    ours = pd.Series(a["real_return"].to_numpy(), index=a["date"].dt.year)
    j = panel[
        (panel["country"] == "USA")
        & (panel["asset_class"] == "equity")
        & (panel["frequency"] == Frequency.ANNUAL.value)
    ]
    theirs = pd.Series(j["real_return"].to_numpy(), index=j["date"].dt.year)
    return pd.DataFrame({"shiller": ours, "jst": theirs}).dropna()


def test_us_equity_sources_agree_on_the_long_run(us_annual_comparison):
    gap = abs(
        cagr(us_annual_comparison["shiller"], 1) - cagr(us_annual_comparison["jst"], 1)
    )
    assert gap < 0.005


def test_us_equity_sources_correlate_year_by_year(us_annual_comparison):
    assert us_annual_comparison["shiller"].corr(us_annual_comparison["jst"]) > 0.95


def test_early_us_history_is_source_dependent(us_annual_comparison):
    """Documented limitation, asserted so it cannot quietly disappear.

    Pre-1915 the two constructions disagree by several percentage points a year.
    Any track making claims about specific 19th-century cohorts inherits that.
    """
    pre = us_annual_comparison[us_annual_comparison.index < 1915]
    post = us_annual_comparison[us_annual_comparison.index >= 1915]
    mad_pre = (pre["shiller"] - pre["jst"]).abs().mean()
    mad_post = (post["shiller"] - post["jst"]).abs().mean()
    assert mad_pre > 0.03
    assert mad_post < 0.03
    assert mad_pre > 2 * mad_post


def test_modern_us_history_agrees_closely(us_annual_comparison):
    modern = us_annual_comparison[us_annual_comparison.index >= 1950]
    assert (modern["shiller"] - modern["jst"]).abs().max() < 0.10
    assert modern["shiller"].corr(modern["jst"]) > 0.99


def test_rore_is_identical_to_jst_not_independent(jst_xlsx, rore_parquet, cache_dir):
    """The RORE replication file carries the same numbers as JST release 4.

    Recorded as a test so that nobody later cites RORE agreement as independent
    corroboration of the underlying history. It corroborates our parsers only.
    """
    raw = jst.load_raw(jst_xlsx).drop(columns=["country"]).rename(columns={"iso": "country"})
    frames = []
    for col, asset in (("eq_tr", "equity"), ("bond_tr", "long_bond"), ("bill_rate", "bills")):
        sub = raw[["year", "country", col]].dropna().rename(columns={col: "jst"})
        sub["asset_class"] = asset
        frames.append(sub)
    merged = pd.concat(frames, ignore_index=True).merge(
        rore.nominal_long(rore_parquet, cache_dir=cache_dir).rename(
            columns={"nominal_return": "rore"}
        ),
        on=["year", "country", "asset_class"],
    )
    assert len(merged) > 5000
    assert (merged["jst"] - merged["rore"]).abs().max() < 1e-9


def test_rore_country_mapping_is_complete(rore_parquet, cache_dir):
    raw = rore.load_raw(rore_parquet, cache_dir=cache_dir)
    assert raw["country"].notna().all()
    assert raw["country"].str.len().eq(3).all()

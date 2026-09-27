"""`luckycentury replicate`: the one-command path for testing the headline elsewhere."""

import numpy as np
import pandas as pd
import pytest

from luckycentury.tracks.swr import replicate

EXAMPLE = "examples/format_only_synthetic.csv"


def _frame(panel, countries=("USA", "GBR", "FRA")):
    a = panel[panel["frequency"] == "annual"]
    rows = []
    for c in countries:
        s = a[a["country"] == c]
        e = s[s["asset_class"] == "equity"].set_index(s[s["asset_class"] == "equity"]["date"].dt.year)["real_return"]
        b = s[s["asset_class"] == "long_bond"].set_index(s[s["asset_class"] == "long_bond"]["date"].dt.year)["real_return"]
        d = pd.concat([e.rename("equity_real"), b.rename("bond_real")], axis=1).dropna()
        d = d.rename_axis("year").reset_index()
        d.insert(0, "country", c)
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def test_replicate_reproduces_the_repositorys_own_floors(panel, tmp_path):
    """Fed the repo's own JST data, it must give the repo's own answer."""
    from luckycentury.tracks.swr import robustness as R

    out = replicate.score(_frame(panel)).set_index("country")
    for c in ("USA", "GBR", "FRA"):
        ref = R.country_floor(panel, c, equity_weight=0.6, horizon=30, fixed_income="long_bond", gap_rule="drop")
        assert out.loc[c, "worst"] == pytest.approx(ref["rates"].min(), abs=1e-12)
    assert out.loc["FRA", "fails"]


def test_a_single_retirement_is_refused_not_scored():
    df = pd.DataFrame({
        "country": "XXX", "year": range(1950, 1990),
        "equity_real": 0.05, "bond_real": 0.01,
    })
    out = replicate.score(df)
    assert out.iloc[0]["status"] == "refused"
    assert np.isnan(out.iloc[0]["worst"])


def test_missing_columns_are_rejected(tmp_path):
    p = tmp_path / "bad.csv"
    pd.DataFrame({"country": ["A"], "year": [1900]}).to_csv(p, index=False)
    with pytest.raises(replicate.ReplicationInputError, match="missing columns"):
        replicate.load(p)


def test_percents_instead_of_decimals_are_rejected(tmp_path):
    p = tmp_path / "pct.csv"
    pd.DataFrame({"country": ["A"], "year": [1900], "equity_real": [7.0], "bond_real": [2.0]}).to_csv(p, index=False)
    with pytest.raises(replicate.ReplicationInputError, match="decimals"):
        replicate.load(p)


def test_total_loss_is_rejected(tmp_path):
    p = tmp_path / "loss.csv"
    pd.DataFrame({"country": ["A"], "year": [1900], "equity_real": [-1.0], "bond_real": [0.0]}).to_csv(p, index=False)
    with pytest.raises(replicate.ReplicationInputError, match="-100%"):
        replicate.load(p)


def test_duplicate_rows_are_rejected(tmp_path):
    p = tmp_path / "dup.csv"
    pd.DataFrame({"country": ["A", "A"], "year": [1900, 1900], "equity_real": [0.1, 0.1], "bond_real": [0.0, 0.0]}).to_csv(p, index=False)
    with pytest.raises(replicate.ReplicationInputError, match="duplicate"):
        replicate.load(p)


def test_the_example_file_is_labelled_synthetic():
    assert replicate.is_synthetic(EXAMPLE)
    raw = pd.read_csv(EXAMPLE)
    assert set(raw["provenance"]) == {"synthetic"}


def test_main_runs_on_the_example_and_flags_it(capsys):
    assert replicate.main(EXAMPLE) == 0
    out = capsys.readouterr().out
    assert "SYNTHETIC INPUT" in out
    assert "not evidence" in out


def test_main_returns_nonzero_on_bad_input(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("a,b\n1,2\n")
    assert replicate.main(p) == 2

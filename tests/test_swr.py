import numpy as np
import pandas as pd
import pytest

from luckycentury.tracks import swr


# ---------------------------------------------------------------- solver

def test_zero_return_path_gives_exactly_one_over_n():
    """With no returns at all, N months of withdrawals split the balance evenly."""
    r = np.zeros(120)
    assert swr.max_sustainable_withdrawal(r) == pytest.approx(1 / 120, abs=1e-12)


def test_annual_withdrawals_on_zero_returns():
    r = np.zeros(120)
    per_event = swr.max_sustainable_withdrawal(r, withdraw_every=12)
    assert per_event == pytest.approx(1 / 10, abs=1e-12)
    assert swr.annualize_withdrawal(per_event, 12) == pytest.approx(0.10)


def test_single_month_path_allows_the_whole_balance():
    assert swr.max_sustainable_withdrawal(np.zeros(1)) == pytest.approx(1.0)


def test_positive_returns_permit_more_than_the_zero_return_rate():
    n = 120
    assert swr.max_sustainable_withdrawal(np.full(n, 0.005)) > 1 / n


def test_negative_returns_permit_less():
    n = 120
    assert swr.max_sustainable_withdrawal(np.full(n, -0.005)) < 1 / n


@pytest.mark.parametrize("withdraw_every", [1, 12])
@pytest.mark.parametrize("seed", [0, 1, 2, 3, 4])
def test_exact_solver_matches_bisection(seed, withdraw_every):
    """The closed form is the whole reason this track runs in seconds."""
    rng = np.random.default_rng(seed)
    r = rng.normal(0.004, 0.04, 360)
    exact = swr.max_sustainable_withdrawal(r, withdraw_every=withdraw_every)
    brute = swr.max_sustainable_withdrawal_bruteforce(r, withdraw_every=withdraw_every)
    assert exact == pytest.approx(brute, abs=1e-9)


def test_solved_rate_survives_and_a_hair_more_does_not():
    rng = np.random.default_rng(7)
    r = rng.normal(0.004, 0.04, 360)
    w = swr.max_sustainable_withdrawal(r)

    def final_min_balance(rate):
        bal, worst = 1.0, np.inf
        for ret in r:
            bal -= rate
            worst = min(worst, bal)
            bal *= 1 + ret
        return worst

    assert final_min_balance(w) >= -1e-9
    assert final_min_balance(w * 1.001) < 0


def test_solver_rejects_empty_and_non_finite():
    with pytest.raises(ValueError, match="empty"):
        swr.max_sustainable_withdrawal(np.array([]))
    with pytest.raises(ValueError, match="non-finite"):
        swr.max_sustainable_withdrawal(np.array([0.1, np.nan]))
    with pytest.raises(ValueError, match="withdraw_every"):
        swr.max_sustainable_withdrawal(np.zeros(12), withdraw_every=0)


# ------------------------------------------------------- portfolio construction

def test_monthly_rebalancing_is_a_plain_blend():
    eq = np.array([0.10, -0.05])
    bd = np.array([0.01, 0.02])
    got = swr.portfolio_returns(eq, bd, 0.6)
    assert got == pytest.approx(0.6 * eq + 0.4 * bd)


def test_all_equity_and_all_bond_are_pass_throughs():
    eq = np.array([0.10, -0.05, 0.03])
    bd = np.array([0.01, 0.02, -0.01])
    for rebalance in swr.REBALANCE_FREQUENCIES:
        assert swr.portfolio_returns(eq, bd, 1.0, rebalance=rebalance) == pytest.approx(eq)
        assert swr.portfolio_returns(eq, bd, 0.0, rebalance=rebalance) == pytest.approx(bd)


def test_drift_portfolio_diverges_from_the_rebalanced_one():
    rng = np.random.default_rng(3)
    eq = rng.normal(0.006, 0.045, 240)
    bd = rng.normal(0.002, 0.015, 240)
    monthly = swr.portfolio_returns(eq, bd, 0.6, rebalance="monthly")
    never = swr.portfolio_returns(eq, bd, 0.6, rebalance="never")
    assert monthly[0] == pytest.approx(never[0])
    assert not np.allclose(monthly, never)


def test_annual_rebalancing_resets_the_weight_each_year():
    rng = np.random.default_rng(4)
    eq = rng.normal(0.006, 0.045, 240)
    bd = rng.normal(0.002, 0.015, 240)
    annual = swr.portfolio_returns(eq, bd, 0.6, rebalance="annual")
    monthly = swr.portfolio_returns(eq, bd, 0.6, rebalance="monthly")
    # the first month of each year is back at the target weight
    assert annual[12] == pytest.approx(monthly[12])
    assert annual[24] == pytest.approx(monthly[24])
    assert annual[13] != pytest.approx(monthly[13])


def test_mismatched_series_lengths_rejected():
    with pytest.raises(ValueError, match="same length"):
        swr.portfolio_returns(np.zeros(3), np.zeros(4), 0.6)


def test_unknown_rebalance_rule_rejected():
    with pytest.raises(ValueError, match="unknown rebalance"):
        swr.portfolio_returns(np.zeros(3), np.zeros(3), 0.6, rebalance="quarterly")


def test_pro_rata_withdrawal_leaves_weights_untouched():
    """The assumption the closed-form solver depends on.

    If withdrawals were taken from one sleeve first, the return path would
    depend on the withdrawal amount and the linearity would break.
    """
    rng = np.random.default_rng(5)
    eq = rng.normal(0.006, 0.045, 120)
    bd = rng.normal(0.002, 0.015, 120)
    a = swr.simulate_path(eq, bd, 0.6, 0.02, rebalance="never")
    b = swr.simulate_path(eq, bd, 0.6, 0.05, rebalance="never")
    assert a["equity_weight"].to_numpy() == pytest.approx(b["equity_weight"].to_numpy())


def test_simulated_balance_matches_the_solver():
    rng = np.random.default_rng(6)
    eq = rng.normal(0.006, 0.045, 360)
    bd = rng.normal(0.002, 0.015, 360)
    path = swr.portfolio_returns(eq, bd, 0.6)
    rate = swr.annualize_withdrawal(swr.max_sustainable_withdrawal(path), 1)
    sim = swr.simulate_path(eq, bd, 0.6, rate)
    assert not sim["ruined"].any()
    too_much = swr.simulate_path(eq, bd, 0.6, rate * 1.05)
    assert too_much["ruined"].any()


# ---------------------------------------------------------------- config

def test_config_label():
    assert swr.SWRConfig(0.6).label == "60/40"
    assert swr.SWRConfig(1.0).label == "100/0"


def test_config_horizon_months():
    assert swr.SWRConfig(0.6, horizon_years=30).horizon_months == 360


@pytest.mark.parametrize(
    "kwargs,match",
    [
        (dict(equity_weight=1.5), "equity_weight"),
        (dict(equity_weight=0.6, horizon_years=0), "horizon_years"),
        (dict(equity_weight=0.6, rebalance="daily"), "rebalance"),
        (dict(equity_weight=0.6, withdraw_every=3), "withdraw_every"),
    ],
)
def test_config_validation(kwargs, match):
    with pytest.raises(ValueError, match=match):
        swr.SWRConfig(**kwargs)


# ---------------------------------------------------------------- sweep

@pytest.fixture(scope="module")
def results(panel):
    """Every configuration this track reports on, computed once for the whole module."""
    return swr.report.build_results(panel)


@pytest.fixture(scope="module")
def sweep(results):
    return results["base"]


@pytest.fixture(scope="module")
def summary(results):
    return results["summary"].set_index("allocation")


def test_sweep_uses_only_complete_horizons(panel, sweep):
    from luckycentury.panel import series

    n_months = len(series(panel, "USA", "equity", "monthly"))
    per_alloc = len(sweep) // sweep["allocation"].nunique()
    assert per_alloc == n_months - 360 + 1
    assert per_alloc == 1470


def test_every_window_ends_exactly_30_years_after_it_starts(sweep):
    span = (sweep["end_date"] - sweep["start_date"]).dt.days
    assert span.min() > 360 * 30 - 40
    assert span.max() < 360 * 30 + 400


def test_sweep_rejects_a_horizon_longer_than_the_data(panel):
    with pytest.raises(ValueError, match="need at least"):
        swr.sweep_allocations(panel, horizon_years=200)


def test_independent_window_count_is_carried_in_the_summary(summary):
    """The headline caveat has to travel with the headline number."""
    assert (summary["n_independent_windows"] == 5).all()
    assert (summary["n_overlapping_windows"] == 1470).all()
    assert summary["overlap_ratio"].round(0).eq(294).all()


@pytest.mark.parametrize(
    "allocation,worst,median",
    [
        ("100/0", 0.0308, 0.0736),
        ("75/25", 0.0378, 0.0671),
        ("60/40", 0.0373, 0.0626),
        ("50/50", 0.0367, 0.0591),
        ("25/75", 0.0348, 0.0481),
        ("0/100", 0.0240, 0.0402),
    ],
)
def test_headline_swr_numbers_are_pinned(summary, allocation, worst, median):
    assert summary.loc[allocation, "worst"] == pytest.approx(worst, abs=0.0005)
    assert summary.loc[allocation, "median"] == pytest.approx(median, abs=0.0010)


def test_the_worst_cohort_started_in_the_mid_1960s(sweep):
    """Not 1929. The inflation cohort, not the crash cohort."""
    for allocation in ("75/25", "60/40", "50/50"):
        g = sweep[sweep["allocation"] == allocation]
        worst = g.loc[g["swr_annual"].idxmin(), "start_date"]
        assert 1964 <= worst.year <= 1969, f"{allocation} worst start was {worst}"


def test_all_equity_has_the_lowest_floor_and_the_highest_median(summary):
    assert summary.loc["100/0", "worst"] < summary.loc["60/40", "worst"]
    assert summary.loc["100/0", "median"] > summary.loc["60/40", "median"]


def test_the_floor_is_maximized_at_a_balanced_allocation(summary):
    best = summary["worst"].idxmax()
    assert best in ("75/25", "60/40")


def test_four_percent_does_not_survive_the_worst_60_40_cohort(summary):
    """The rule's actual margin, stated as a number rather than a vibe.

    It is NEGATIVE. A 4% withdrawal would have failed the mid-1960s cohort. An
    earlier draft of the track 2 report described this margin as the rule
    holding "barely"; the sign was wrong and this test is named so that the
    mistake cannot come back.
    """
    margin = summary.loc["60/40", "worst"] - 0.04
    assert -0.004 < margin < 0.0


def test_the_four_percent_failures_are_one_cluster_not_many(sweep):
    """46 failing start months at 60/40, all inside a five-year span. That is
    one bad retirement observed 46 times, not 46 independent failures."""
    failed = sweep[(sweep["allocation"] == "60/40") & (sweep["swr_annual"] < 0.04)]
    assert 20 < len(failed) < 80
    span = failed["start_date"].max() - failed["start_date"].min()
    assert span.days < 6 * 365
    assert failed["start_date"].min().year == 1964


def test_four_percent_failure_rate_is_small_for_balanced_portfolios(sweep):
    fail = swr.four_percent_failure_rate(sweep).set_index("allocation")
    assert fail.loc["60/40", "failure_share"] < 0.05
    assert fail.loc["0/100", "failure_share"] > 0.40


def test_bond_only_portfolios_fail_four_percent_about_half_the_time(summary):
    assert 0.40 < summary.loc["0/100", "share_below_4pct"] < 0.60


def test_percentiles_are_ordered(summary):
    for allocation in summary.index:
        row = summary.loc[allocation]
        assert row["worst"] <= row["p5"] <= row["median"] <= row["p95"] <= row["best"]


def test_worst_cohorts_reports_by_decade_not_by_month(sweep):
    out = swr.worst_cohorts(sweep, allocation="60/40")
    assert "decade" in out.columns
    assert out["decade"].is_unique
    assert out.iloc[0]["decade"] == 1960


def test_worst_cohorts_rejects_an_unknown_allocation(sweep):
    with pytest.raises(ValueError, match="not in sweep"):
        swr.worst_cohorts(sweep, allocation="90/10")


# ------------------------------------------------------------ sensitivities

def test_annual_withdrawals_lower_the_sustainable_rate(results, summary):
    """Taking the whole year up front means the money spends less time invested."""
    annual = results["annual_withdrawal"].set_index("allocation")
    assert annual.loc["60/40", "median"] < summary.loc["60/40", "median"]
    # but the effect is small, which is itself the finding
    assert abs(annual.loc["60/40", "worst"] - summary.loc["60/40", "worst"]) < 0.001


def test_not_rebalancing_raises_the_median_and_lowers_the_floor(results, summary):
    """Rebalancing is a risk control, not a return enhancer. Track 5 tests this directly."""
    never = results["rebalance_never"].set_index("allocation")
    assert never.loc["60/40", "median"] > summary.loc["60/40", "median"]
    assert never.loc["60/40", "worst"] < summary.loc["60/40", "worst"]


def test_restricting_to_1915_does_not_change_the_worst_case(results, summary):
    """The binding cohort is from the 1960s, so dropping the shaky early data is free."""
    modern = results["since_1915"].set_index("allocation")
    assert modern.loc["60/40", "worst"] == pytest.approx(
        summary.loc["60/40", "worst"], abs=1e-9
    )
    assert modern.loc["60/40", "n_independent_windows"] == 3


def test_longer_horizons_lower_the_sustainable_rate(results, summary):
    twenty = results["horizon_20"].set_index("allocation")
    forty = results["horizon_40"].set_index("allocation")
    assert (
        forty.loc["60/40", "worst"]
        < summary.loc["60/40", "worst"]
        < twenty.loc["60/40", "worst"]
    )


def test_horizon_moves_the_answer_more_than_any_convention(results):
    """If a convention mattered more than the horizon, the study would be about the convention."""
    table = swr.report.sensitivity_table(results).set_index("choice")
    conventions = table.drop(index=["20-year horizon", "40-year horizon"])
    assert conventions["worst_shift_pp"].abs().max() < 0.15
    assert table.loc["20-year horizon", "worst_shift_pp"] > 0.5


# ---------------------------------------------------------------- report

def test_report_renders(results):
    text = swr.report.render_markdown(results)
    assert text.startswith("# Track 2: safe withdrawal rate stress test")
    assert "5 non-overlapping 30-year" in text
    assert "3.73%" in text
    assert "February 1966" in text


def test_report_states_its_own_limits(results):
    text = swr.report.render_markdown(results)
    for required in ("No fees, no taxes", "US only", "Five independent windows"):
        assert required in text


def test_report_writes_files(panel, tmp_path):
    path = swr.report.write(tmp_path / "reports", panel)  # exercises the full write path end to end
    assert path.exists()
    assert (tmp_path / "reports" / "figures" / "track2_swr_by_start_year.png").exists()


# ------------------------------------------------------------ international

@pytest.fixture(scope="module")
def world(results):
    return results["international"].set_index("country")


@pytest.fixture(scope="module")
def gaps(results):
    return results["gaps"].set_index("country")


def test_international_sweep_covers_most_of_the_annual_layer(world):
    assert len(world) >= 15
    for country in ("USA", "GBR", "JPN", "DEU", "FRA", "SWE", "AUS"):
        assert country in world.index


def test_annual_us_result_reconciles_with_the_monthly_layer(world, results):
    """Two independently constructed layers, same question, same answer.

    The annual layer withdraws annually by necessity, so the right comparison is
    against the annual-withdrawal sweep of the monthly layer, not the headline.
    """
    monthly_annualized = results["annual_withdrawal"].set_index("allocation").loc["60/40", "worst"]
    assert world.loc["USA", "worst"] == pytest.approx(monthly_annualized, abs=0.004)


def test_the_us_is_near_the_top_of_the_international_distribution(results):
    rank = swr.international.us_rank(results["international"])
    assert rank["rank_from_best"] <= 4
    assert rank["n_countries"] >= 15
    assert rank["us_worst"] > rank["median_country_worst"] * 1.3


def test_four_percent_failed_somewhere_in_almost_every_country(results):
    """The single most important number in this track."""
    rank = swr.international.us_rank(results["international"])
    assert rank["countries_where_4pct_ever_failed"] >= rank["n_countries"] - 1


def test_france_is_the_worst_case_in_the_record(world):
    assert world["worst"].idxmin() == "FRA"
    assert world.loc["FRA", "worst"] < 0.01
    assert world.loc["FRA", "worst_start"] in range(1940, 1946)


def test_the_us_worst_cohort_is_1966_in_the_annual_layer_too(world):
    assert world.loc["USA", "worst_start"] == 1966


def test_most_countries_have_a_lower_floor_than_the_us(world):
    below = (world["worst"] < world.loc["USA", "worst"]).sum()
    assert below >= 12


def test_gap_report_identifies_the_wars(gaps):
    assert "1944" in gaps.loc["DEU", "missing_years"]
    assert "1946" in gaps.loc["JPN", "missing_years"]
    assert gaps.loc["USA", "missing_years"] == ""


def test_countries_with_gaps_lose_windows(gaps):
    """The dropped windows are not random, they are the catastrophes."""
    assert gaps.loc["DEU", "windows_lost_to_gaps"] > 0
    assert gaps.loc["JPN", "windows_lost_to_gaps"] > 0
    assert gaps.loc["USA", "windows_lost_to_gaps"] == 0


def test_japans_floor_is_an_artifact_of_missing_years(world, gaps):
    """Japan reads as one of the safest markets only because 1946-47 is missing.

    Pinned so that nobody later quotes the Japanese number as a finding.
    """
    assert world.loc["JPN", "worst"] > world.loc["USA", "worst"]
    assert gaps.loc["JPN", "windows_lost_to_gaps"] >= 20


def test_windows_never_span_a_gap(panel):
    frame = swr.international._country_frame(panel, "DEU")
    years = frame.index.to_numpy()
    keep, dropped = swr.international._windows(years, 30)
    assert dropped > 0
    for i in keep:
        assert years[i + 29] - years[i] == 29


def test_countries_with_too_little_data_are_excluded(panel):
    sweep = swr.international.sweep_countries(panel, min_windows=200)
    assert sweep.empty


def test_international_summary_percentiles_are_ordered(world):
    for country in world.index:
        row = world.loc[country]
        assert row["worst"] <= row["p25"] <= row["median"] <= row["best"]


def test_report_includes_the_international_verdict(results):
    text = swr.report.render_markdown(results)
    assert "asked outside the United States" in text
    assert "too kind to the worst cases" in text
    assert "15 of 16 countries" in text

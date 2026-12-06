# luckycentury: the 4% retirement rule fails in most of 16 countries, and its US margin is inside the noise

[![DOI](https://zenodo.org/badge/1393020910.svg)](https://zenodo.org/badge/latest-doi/1393020910)

**luckycentury** finds the worst retirement cohort in 150 years of real returns
across 16 countries, then attacks that result until only what survives is left.

The sharpest result: a 4% inflation-adjusted withdrawal from a 60/40 portfolio
ran out of money within 30 years at least once in **15 of 16** countries. That
exact count is fragile, so it was swept across **400** analyst configurations; a
majority of countries failed in **95.2%** of them, and a block bootstrap puts the
number of failing countries at **12 to 16**. In the US the worst cohort, which
retired in **1966**, could have withdrawn **3.73%**, but the data cannot pin that
down to better than **[2.07%, 4.67%]**.

This replicates Pfau (2010) on independent data. The contribution is not the
discovery; it is the measurement of how much of it holds up.

**Why the name.** Of everything this repository tested, the result that held
up best is about the US: its floor stayed in the top quartile of 16 countries
under every one of 400 analyst choices. The 4% rule was calibrated on the
country that had the luckiest century in the sample.

```bash
pip install -e ".[dev]"   # 1. install
luckycentury fetch         # 2. download the six source datasets, pinned by commit and sha256
luckycentury attack        # 3. reproduce the headline and every attack on it
```

Python 3.10+. No API keys. The first fetch downloads about 5 MB.

## What it found

Eleven findings, each with its scope, are in [FINDINGS.md](FINDINGS.md). In brief:

1. **The US worst case is 3.73%, with an interval of [2.07%, 4.67%].** The worst
   30-year American retirement started in 1966, not 1929. The data cannot
   distinguish 3% from 4.5%.
2. **That rests on 5 non-overlapping 30-year histories.** 1,829 months of data
   contain 1,470 overlapping windows. Every distribution here reports that.
3. **Outside the US, 4% failed in most countries.** 15 of 16 at the baseline;
   a majority in 95.2% of 400 configurations; 12 to 16 under resampling. The
   claim breaks only for 20 to 25 year retirements drawing 3% to 3.5%.
4. **The US is near the top of that distribution under every choice.** It never
   ranked worse than 4th of 16. The 4% rule is calibrated on one of the luckiest
   countries in the sample.
5. **Rebalancing reduces volatility.** Its effects on return are the known
   diversification return and appear equally in data with no memory at all.
6. **Dollar-cost averaging and buying the dip cost the equity premium.** A lump
   sum beat phasing in over 12 months in 63.7% of US start months, by 2.48% of
   ending wealth after 10 years. Buying 20% dips with half of each contribution
   held back trailed staying the course by 5.93% after 20 years. Both costs
   reappear in data with no memory, so they are the price of holding cash, not
   evidence about timing. DCA does buy a narrower spread of outcomes. How often
   buying the dip wins is not established: anywhere from 5% to 61% of windows
   under resampling.

7. **The order of returns matters about as much as their average.** The same
   months that gave the 1966 retiree 3.73% support 8.31% in reverse. Ordering
   carries 60% of the variance in US safe withdrawal rates on this history and
   24% to 74% under resampling, just as much with no memory in the market: it
   is arithmetic.
8. **History does not settle prepaying a mortgage versus investing.** Investing
   the extra won in 62% of 10-year start months, but resampling puts that
   anywhere from 34% to 86%. Prepaying did beat holding bills, because the
   mortgage rate sits above the bill rate.
9. **Neither does it settle holding 40% abroad.** It raised the Sharpe ratio in
   82% of 20-year windows, 44% to 94% under resampling, and only one of five
   eras is distinguishable from zero.

Findings 5 and 6 point the same way. What rebalancing, DCA and dip-buying
change is how much equity risk is held along the way, and their effects on
return follow from that by arithmetic. None of them is a return strategy.

International figures are an **upper bound**: the source data has holes where
the wars were, and the windows and years that span them are dropped.

## How it builds on prior work

The international failure of the 4% rule was shown by **Pfau (2010)** with
Dimson-Marsh-Staunton data. The closed form for the maximum withdrawal is
Suarez, Suarez and Walz (2015). The 1966 cohort is Bengen (1994). The
rebalancing result is Booth and Fama's (1992) diversification return.

What this repository adds: an independent dataset (JST Macrohistory, 1870 to
2015); a sweep of every analyst choice behind the headline count; a bootstrap
interval on the historical worst case itself; an explicit accounting of the
windows lost to wartime gaps; and machinery that keeps the prose honest when
the numbers move. [LITERATURE.md](LITERATURE.md) lists what was searched, what
it changed, and what it did not settle.

## Why you can trust the numbers

- **Pinned data.** Every source is fetched from a fixed upstream commit and
  checked against a sha256. A changed file fails the fetch.
- **27 validation checks** against published reference values, including a
  reconstruction of Shiller's bond series to a correlation above 0.9999.
- **A falsification track** (track 9) whose only job is to attack the other
  tracks. It weakened the US headline, reclassified both rebalancing return
  effects and the cost of DCA and dip-buying as mechanical, and withdrew a
  claim that DCA overpays for its lower risk.
- **Provenance in the schema.** Every value is labelled observed, constructed,
  resampled or synthetic. The shared data layer refuses synthetic data, and the
  findings page refuses synthetic results.
- **A prose guard.** `luckycentury claims` recomputes every figure in this README
  and in FINDINGS.md from `results/*.json`, and fails the build on drift, on a
  deleted caveat, or on a withdrawn claim appearing outside a quoted
  correction. Each check is tested by injecting the failure it catches.

## Test it on your own data

The most useful thing anyone can do is run the headline on a dataset that is
not JST: Dimson-Marsh-Staunton, a later JST release, or a country JST lacks.

```bash
luckycentury replicate your_returns.csv
```

The CSV needs four columns: `country, year, equity_real, bond_real`. The format
is documented in `src/luckycentury/tracks/swr/replicate.py`, and
`examples/format_only_synthetic.csv` is a synthetic file that exercises it.

## What is not done

Everything blocked, why, and what would unblock it is in one place:
[BLOCKERS.md](BLOCKERS.md). Briefly: newer international data sits on a host the
build environment cannot reach, and the wartime gaps need proprietary data. All
nine tracks are built, and track 9 attacks every one of them.

## All commands

```
luckycentury fetch         download and verify source data
luckycentury validate      the 27 data-layer checks
luckycentury swr           track 2: safe withdrawal rates, US and 16 countries
luckycentury attack        the headline, swept across 400 configurations
luckycentury dca           track 3: dollar-cost averaging versus a lump sum
luckycentury rebalancing   track 5: the rebalancing bonus
luckycentury dip           track 7: buying the dip versus staying the course
luckycentury sequence      track 4: sequence-of-returns risk
luckycentury mortgage      track 6: prepay the mortgage or invest the difference
luckycentury international track 8: international diversification
luckycentury falsify       track 9: bootstrap, iid null, alternative data, control
luckycentury falsify-later track 9 against tracks 4, 6 and 8
luckycentury claims        check that the prose still matches the results
luckycentury replicate     run the headline on your own CSV
```

## Layout

```
src/luckycentury/
  schema.py, panel.py      the shared return panel and its provenance field
  registry.py, sources/    commit-pinned data sources
  results.py               results files, labelled by provenance
  claims.py                the prose guard
  tracks/swr/              safe withdrawal rates, headline attack, replicate
  tracks/dca/              track 3
  tracks/rebalancing/      track 5
  tracks/dip/              track 7
  tracks/sequence/         track 4
  tracks/mortgage/         track 6
  tracks/international/    track 8
  tracks/cash.py           idle-cash credit shared by tracks 3 and 7
  tracks/falsification/    track 9
reports/                   generated reports and figures
results/                   generated results, the source of every quoted figure
tests/                     the test suite
```

## Not financial advice

This is historical research, not a recommendation. It measures what fixed
withdrawal rules would have done in past data; it does not say what rate is
safe for anyone today. The maintainer is not a licensed financial adviser, and
every figure here assumes no fees, no taxes and no change in spending.

## Cite

Use the metadata in [CITATION.cff](CITATION.cff), and cite the data sources
listed in [NOTICE](NOTICE). Code is Apache-2.0; two of the data sources are
non-commercial and are downloaded at run time rather than redistributed.

Maintained by Andrew Morrissey ([ASM-21](https://github.com/ASM-21),
ORCID [0009-0004-8758-2687](https://orcid.org/0009-0004-8758-2687)).

# Roadmap

## Done

- **Track 1: historical returns database + schema.** Shared panel (monthly USA
  1871-2023 equity, long bond and bills; annual 16 countries 1871-2015),
  27 validation checks.
- **Track 2: safe withdrawal rate stress test.** Closed-form solver, six
  allocations, six sensitivity configurations, and a 16-country extension that
  turned out to be the stronger half of the track.
- **Track 5: the rebalancing bonus.** Raw and matched-risk comparisons across
  frequencies and allocations, with transaction-cost sensitivity.
- **Track 9: falsification.** Block bootstrap, iid null, an alternative data
  basis, and a positive control. It weakened track 2's headline and reclassified
  both of track 5's return findings as mechanical.
- **Track 3: DCA vs lump sum.** Lump sum against 6 to 36 month phase-ins, idle
  cash credited with the real bill return, and a same-spread static mix as the
  benchmark for DCA's lower risk.
- **Track 7: buy the dip.** A 21-cell grid of drawdown triggers and reserve
  sizes, idle cash charged the bill return, and the Shiller averaging artifact
  measured against CRSP month-end returns on the same months.
- **Track 9 re-run against tracks 3 and 7.** Both average costs are mechanical;
  the dip-buyer's odds and DCA's supposed overpayment for lower risk are not
  supported.
- **Track 4: sequence-of-returns risk.** Within-window reshuffles (single
  months and whole years) and a mean-matched block bootstrap, compared, plus a
  null over whole synthetic records to ask whether history's ordering is
  unusual.
- **Track 6: mortgage payoff vs invest.** Matched cash flows, 10, 20 and 30-year
  horizons, the pre-committed tax sensitivity, and bills as the riskless
  alternative. Scoped to loans from 1971.
- **Track 8: international diversification.** Unhedged real dollar returns for
  15 countries, GDP and equal weights, by era with bootstrap intervals, and
  every result again without Germany and Japan.
- **Headline attack.** The international count swept across 400 analyst
  configurations and bootstrapped per country (`luckycentury attack`).

## Closed since the first pass

- ~~A US monthly bill/T-bill series.~~ The Goyal-Welch predictor dataset supplies
  a monthly risk-free return from 1871-02. It is in the panel; tracks 3 and 7 no
  longer need to de-annualize an annual rate.
- ~~A month-end-close US price series alongside Shiller's monthly averages.~~ The
  same source supplies CRSP month-end returns from 1926, available as a parallel
  panel via `goyal_welch.build_alternative_us` and used as track 9's third attack.
- ~~Run track 9 against tracks 4, 6 and 8.~~ `luckycentury falsify-later`. Nine
  of 11 claims did not survive and are withdrawn in place.

## Next

- Settle track 4's excess over a single-month shuffle, which sits exactly on
  the iid null's 97.5th percentile: more replicates, or a finer window step.

- Resample more than the pre-committed cell of tracks 3 and 7, and bootstrap the
  dip-buyer's better 5th percentile, which is the risk half of the behavioral
  reading and is not yet attacked.

## Still open

Full detail, including what was tried, is in BLOCKERS.md.

- **Post-2015 international data.** The annual layer ends in 2015, before a
  decade most readers care about.
- **The wartime holes in the German, Japanese and Spanish series.** Track 2's
  international comparison drops the 30-year windows spanning those gaps, which
  removes exactly the worst retirements in exactly the countries where retirement
  went worst. Every international number in this repo is an upper bound because
  of it.
- **A mortgage rate series before 1971.** Track 6 starts with the Freddie Mac
  survey in April 1971, so it has one full-term history and no pre-1971 loans.

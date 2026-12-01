# Tracks

All nine tracks are built. Each spec is kept as it was written; where a built track departs from it, the departure is noted under the spec.

Changes from the first draft of this spec, all of which are load-bearing:

1. **Track 9 added** as the falsification track. Tracks 2, 3, 5 and 7 all simulate "every historical start date", which manufactures hundreds of windows out of about five independent ones. Track 9 re-runs their headline numbers under a block bootstrap and reports how much of each result survives.
2. **Track 3 now credits the DCA arm's uninvested cash** with a bill return, mirroring the cash-drag charge track 7 applies to the dip-buyer. Same assumption, opposite sign, one shared helper.
3. **Track 5 gains a matched-risk arm.** A drift portfolio ends at a much higher equity weight than a rebalanced one, so any raw "bonus" is partly just a different terminal risk exposure.
4. **Track 8 is scoped to the annual layer** (16 countries, 1871-2015, roughly 145 observations per country). Better than the 1970 MSCI window originally feared, but annual, so no monthly resolution.
5. **Track 6 declares its tax treatment** as an explicit constraint rather than leaving it open.

Shared rules for every track:

- Consume `luckycentury.build_panel()`. Never parse a source file.
- Report `luckycentury.panel.overlap_ratio(n, window)` next to any distribution over start dates.
- Report real returns. Nominal results are a diagnostic, not a finding.
- Restrict to 1915+ or report under both sources when a result is driven by pre-1915 cohorts (see NOTICE).
- Pin every headline number in a test.

---

## Track 2: safe withdrawal rate stress test

**Built.** See [reports/track2_swr.md](reports/track2_swr.md). Two departures from the prompt below, both of which improved the track:

- The withdrawal-timing convention was implemented as a *parameter* rather than a stated assumption, so the report measures its effect (under 0.06 points on the worst case) instead of asserting it matters.
- An international extension was added that the prompt did not ask for. It uses the annual layer to run the same question across 16 countries, and it turned out to be the stronger half of the track.

```
QUESTION: does the "4% rule" hold across every historical 30-year retirement start
date, or only the favorable ones, and what is the actual worst-case safe
withdrawal rate in the full record?

DATA: luckycentury.build_panel(), USA monthly equity and long_bond, real returns.

METHOD: simulate a fixed real-dollar withdrawal starting from every historical
month, across allocations 100/0, 75/25, 60/40, 50/50, 25/75. For each start date
and allocation, solve for the maximum withdrawal rate surviving 30 years. Report
the full distribution across start dates, plus the worst case, the 5th
percentile, and the median.

MANDATORY: alongside the distribution, report the number of NON-OVERLAPPING
30-year windows (5) and the overlap ratio (294). A distribution over 1,470
overlapping windows is not 1,470 independent observations and the writeup must
not read as though it is.

DELIVERABLES: simulation module, tests pinning worst-case and median SWR per
allocation, figure of SWR by start year showing the late-1960s cohort, table of
results under both the full record and 1915+ only.

STANDARDS: report the full distribution, not a single number. Withdrawals happen
monthly, at the start of the month, before returns. State that convention
explicitly; annual-withdrawal versions of this study report systematically
different numbers and the difference is a modeling choice, not a finding.
```

## Track 3: dollar-cost averaging vs lump-sum

```
QUESTION: does spreading a lump sum over N months beat investing it immediately,
or does it just feel safer while underperforming on average?

METHOD: for every historical start month, simulate lump-sum against DCA over
6, 12, 24 and 36 months, same total capital, comparing terminal value at a fixed
10-year horizon.

MANDATORY: the DCA arm's uninvested balance MUST earn the bill return, not zero.
Track 7 charges the dip-buyer for idle cash; the mirror image of that assumption
is crediting the DCA arm for it. Failing to do so understates DCA by roughly the
cash return times average idle balance and is the single most common error in
published versions of this comparison. The USA monthly layer has no bill series,
so use the annual JST USA bill rate de-annualized via
luckycentury.returns.bill_returns_from_annual_rate, and document the interpolation.

DELIVERABLES: simulation module, tests, win rate AND magnitude of the difference
in each direction, plus the standard deviation of outcomes under each strategy.

STANDARDS: report expected value and dispersion together. DCA reducing the
variance of outcomes while reducing the mean is one result, not two competing
ones, and the writeup should present it that way.
```

## Track 4: sequence-of-returns risk

```
QUESTION: how much does the ORDERING of returns in the first 5-10 years of
retirement affect ruin probability, holding the long-run average constant?

METHOD: isolate the ordering effect from the average-return effect. Two
approaches, both required so they can be compared: (a) within-sample reshuffling
of an actual 30-year historical path, which holds the average EXACTLY constant
by construction, and (b) stationary block bootstrap with matched sample means.
Report both. If they disagree, the disagreement is the finding.

DELIVERABLES: module isolating sequence effect, tests, figure showing identical
30-year average returns producing different survival outcomes.

STANDARDS: be explicit about how the matching is constructed. This is the track
most prone to a subtle statistical error, and the specific trap is that naive
reshuffling destroys the serial correlation that partly CAUSES sequence risk, so
a reshuffled null is not a neutral baseline. Say what your null actually assumes.
Budget review time here.
```

**As built.** Approach (a) is run twice, shuffling single months and shuffling
whole 12-month blocks, because the trap the spec names is exactly the gap
between them. Approach (b) is run with and without volatility matching. The two
approaches agree to within a tenth of a point of withdrawal rate, so there is no
disagreement to report; the finding is instead that the single-month version of
either one understates the ordering effect. Whether history's ordering is
unusual is tested against a block bootstrap of whole synthetic records with the
same overlap as the real one. The report states what each null assumes.

## Track 5: the rebalancing bonus

```
QUESTION: does periodic rebalancing add measurable excess return over buy-and-hold
drift, and how sensitive is the effect to frequency and allocation?

METHOD: for target allocations 80/20 through 20/80 and frequencies never,
annual, quarterly, monthly, and 5%/10% threshold bands, simulate from every
historical start date over 10, 20 and 30-year horizons.

MANDATORY: a raw rebalanced-vs-drift comparison is confounded by construction. A
60/40 drift portfolio ends a 30-year run at roughly 80/20, so it is a riskier
portfolio, and part of any return difference is compensation for that. Include a
MATCHED-RISK arm: a drift portfolio whose starting equity weight is chosen so
that its realized volatility over the window matches the rebalanced portfolio's.
Report the raw and matched-risk numbers side by side. The headline is whichever
is smaller.

DELIVERABLES: module, tests pinning the bonus by frequency under both
comparisons, figure of bonus vs frequency, sensitivity to transaction costs and
taxes (a 20 bps round-trip cost applied quarterly is enough to erase a bonus of
the size usually claimed).

STANDARDS: report return AND volatility effects. Let the data say whether
rebalancing is a return enhancer or a risk control.
```

## Track 6: mortgage payoff vs invest the difference

```
QUESTION: across historical decades and rate environments, would extra principal
payments or investing the same money have left a household better off, and how
much does the answer depend on when you bought?

DATA: needs a 30-year mortgage rate series. FRED MORTGAGE30US starts in 1971;
look for a GitHub mirror since fred.stlouisfed.org is not reachable from the
build environment. If no pre-1971 series is found, scope the track to 1971+ and
say so rather than backfilling from the 10-year Treasury plus an assumed spread.

CONSTRAINT (decided, not open): model this PRE-TAX in the base case, and run one
sensitivity with the mortgage interest deduction at a 24% marginal rate plus 15%
long-term capital gains on the invested arm. Tax treatment can flip the sign of
this comparison in some decades, so it cannot be left unstated. The base case is
pre-tax because post-2017 standard deduction changes mean most households no
longer itemize, which makes the pre-tax case the more representative one.

METHOD: for each historical start year, simulate a household with a fixed extra
monthly payment, comparing principal paydown against a 60/40 portfolio over the
remaining term. Match cashflows over a COMMON horizon: once the accelerated
mortgage is paid off, the freed payment must be invested in the paydown arm, or
the comparison silently favors the investing arm.

DELIVERABLES: module, tests, decade-by-decade table, explicit risk-adjusted
discussion.

STANDARDS: do not present this as "invest always wins" even if the average
favors investing. Debt paydown is a guaranteed return; the two arms are not
comparable on expected value alone, and the writeup should say that in the
headline rather than in a footnote.
```

**As built.** The series is MORTGAGE30US from a pinned GitHub mirror, checked
against two others; the track covers loans from April 1971 and backfills
nothing. The extra payment is a share of the scheduled payment (20%, with 10%
and 50% as sensitivities) rather than a fixed dollar amount, so loans from
different decades are comparable, and gaps are reported per dollar of extra
payment. Results are nominal: the mortgage is a nominal contract and both arms
have identical cash flows, so deflating both would not change which one ended
ahead. Because the sample holds only one non-overlapping 30-year history, 10 and
20-year horizons are reported alongside the full term, each netting off what is
still owed.

## Track 7: buy the dip vs stay the course

```
QUESTION: does deploying reserved cash after a drawdown beat continuing regular
contributions, once the reserve's opportunity cost is charged?

METHOD: simulate dip-buying (hold a cash reserve, deploy on 10%/20%/30%
drawdown triggers) against fixed-schedule contributions with the same total
capital, across the full record.

MANDATORY: charge the reserve the bill return, not zero, and make the charge a
single explicit, testable parameter rather than something buried in the loop.

ALSO MANDATORY: Shiller's price series is a monthly AVERAGE of daily closes, so
drawdown depth and timing are smoothed. A 20% trigger on this data does not fire
where a 20% trigger on daily closes would. Quantify the sensitivity: report how
the result changes when triggers are set 5 percentage points looser and tighter,
and state that the smoothing biases the study in an unknown direction rather than
claiming it does not matter.

DELIVERABLES: module, tests, headline comparison with cash drag, figure of
sensitivity to trigger threshold and reserve size.

STANDARDS: the whole value of this track is charging the cash correctly and
being honest about the trigger-timing artifact.
```

## Track 8: international diversification

```
QUESTION: has adding international equities to a US-only portfolio improved
risk-adjusted returns, or has home-country bias been the better bet, and has the
answer changed across eras?

DATA: the ANNUAL layer, 16 countries, 1871-2015. This is annual, not monthly, so
roughly 145 observations per country. GDP or equal weighting must be stated;
neither is neutral.

METHOD: compare US-only against US/international blends on real risk-adjusted
return over rolling 20 and 30-year windows. Use the JST bill series as the
risk-free rate rather than assuming zero.

MANDATORY: report by era and rolling window, never as a single full-sample
number. Also report the result excluding Germany and Japan, whose mid-century
observations dominate any full-sample international average, so the reader can
see how much of the answer rests on two wartime episodes.

DELIVERABLES: module, tests, figure of the diversification benefit by era.

STANDARDS: expect and report a nuanced, era-dependent result. If the honest
answer is "it depends on the period", that is the finding, and it should be
stated as a conclusion rather than apologized for.
```

**As built.** 15 countries have equity returns (Canada has none in release 4).
Returns are converted to real US dollars through the real exchange rate, with
local real returns as the hedged sensitivity. GDP weights use the prior year's
PPP GDP from the Maddison series in JST, because JST's nominal GDP is in units
that differ by country. The risk-free rate is the JST US real bill.

## Track 9: how much of this survives the overlapping-window problem

```
QUESTION: tracks 2, 3, 5 and 7 each report a distribution over historical start
dates. Those distributions are built from windows that overlap almost completely.
How much of each headline result survives once the effective sample size is
accounted for, and which of them are indistinguishable from what a null model
would produce?

This is the falsification track. Its job is to attack the other tracks' results,
not to add a new rule of thumb.

METHOD:
1. For each of tracks 2, 3, 5, 7, recompute the headline statistic and report the
   number of independent windows behind it (luckycentury.panel.independent_window_count).
2. Stationary block bootstrap on the monthly real return series, with block
   length chosen by a documented rule and reported, not hand-picked. Generate
   confidence intervals for each headline statistic.
3. Null comparison: generate return paths with the same mean, volatility and
   serial correlation but no other structure, and check whether each track's
   headline effect appears in the null at similar magnitude. A rebalancing bonus
   that shows up just as strongly in the null is a statistical artifact of
   volatility and mean reversion, not evidence about rebalancing.
4. Report, for each track, one of: survives, survives with a materially wider
   interval than the track claimed, or indistinguishable from the null.

DELIVERABLES: module, tests, a single summary table with one row per attacked
track, and a written verdict for each.

STANDARDS: this track is allowed to conclude that another track's headline is not
supported. If it never does, check that it has any power at all before believing
it. Run it against a deliberately fabricated effect as a positive control and
confirm it detects one.
```

## Build order

1. Track 1 (done)
2. Track 2 (done)
3. Track 5, which track 2 already previewed: never rebalancing raised the median safe withdrawal rate and lowered the floor
4. Track 9 against tracks 2 and 5, before building anything else. If the falsification track finds that these results dissolve, that changes how tracks 3, 4, 6, 7 and 8 should be written.
5. Tracks 3, 7, 8
6. Tracks 4 and 6 last, both being the most error-prone and the most modeling-assumption-heavy
7. Re-run track 9 against everything (done for all; 4, 6 and 8 by `luckycentury falsify-later`)

## Note for track 9

Track 2 handed track 9 a concrete target: produce an interval around the 3.73% figure, with the pre-committed rule that a wide interval would force a rewrite of track 2's framing.

**That trigger fired.** The interval came back at [2.07%, 4.67%]. The precision claim was withdrawn from the README, FINDINGS.md and the track 2 report, and `luckycentury claims` now fails the build if it reappears. Pre-committing to the trigger before seeing the number is the only reason the correction actually happened rather than being rationalised away.

## Cross-repo thread to watch

Several of these rules (DCA, rebalancing, dip-buying) may turn out to be about managing behavioral risk rather than maximizing expected return. If that pattern holds across tracks, say so in the README as a finding, not as a hedge.

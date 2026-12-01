# Findings

The citable results of luckycentury, as a numbered argument. Each finding states
its scope. Every number here is recomputed from `results/*.json` by
`luckycentury claims`, which fails the build if the two disagree. Only results
computed on observed data, or intervals resampled from it, may appear on this
page; anything computed on generated data is refused by that same check.

What the literature already knew, and what these findings add to it, is in
[LITERATURE.md](LITERATURE.md). In short: finding 4 replicates Pfau (2010) on
independent data, finding 8 replicates Vanguard's lump-sum result, finding 11
replicates Asness, Israelov and Liew (2011), and the rest are measured
demonstrations of known mechanisms with their uncertainty made explicit.

## 1. The worst 30-year US retirement could have withdrawn 3.73%, and the data cannot pin that down to better than [2.07%, 4.67%]

The worst cohort started in February 1966, at 60/40, withdrawing a fixed real
amount monthly. A block bootstrap puts a 95% interval of [2.07%, 4.67%] around
it, which cannot distinguish 3% from 4.5%. The direction of the finding holds;
its decimal places do not.

Scope: US only; 10-year constant-maturity Treasuries as the bond sleeve; no
fees, taxes or spending flexibility, so every figure is an upper bound on what a
real retiree could have drawn. The bootstrap is not consistent for a minimum, so
the interval is indicative and probably too narrow.

> An earlier version of this page said the 4% rule "fails by 27 basis points".
> That framing implied a precision the interval above rules out, and it was
> withdrawn after track 9. It is kept here, in a blockquote, so the correction
> can be inspected.

## 2. That US record contains only 5 non-overlapping 30-year retirements

1,829 months of data yield 1,470 overlapping 30-year windows and 5
non-overlapping ones. Every distribution over start dates in this repository
describes the shape of those five histories, not a sample from a population.
The 3.1% of start months in which 4% failed are one bad decade, May 1964 to
January 1969, counted 46 times.

Scope: this is a property of the sample, not an estimate, and it applies to
every US result in the repository.

## 3. The typical US cohort could have withdrawn far more than 4%

The median 30-year cohort at 60/40 could have sustained 6.26%, with a bootstrap
interval of [5.16%, 8.12%]. Interior quantiles are what the bootstrap handles
well, and this one is not in doubt.

Scope: as finding 1. Being the median, it says nothing about what an unlucky
retiree should plan for.

## 4. Outside the US, a 4% withdrawal failed at least once in most countries

At the baseline, 60/40 with a 30-year horizon, 4% failed at least once in 15 of 16
countries in the annual Jorda-Schularick-Taylor data. That count was then
attacked across 400 analyst configurations (allocation, horizon, threshold,
bond or bill sleeve, and how gaps in the data are handled). A majority of
countries failed in 95.2% of them. A per-country block bootstrap puts the
number of failing countries at 12 to 16.

Scope: the claim holds for retirements of 30 years or more, or withdrawal rates
of 3.5% or more. It breaks only when a 20- or 25-year horizon is combined with a
3% or 3.5% threshold. The one surviving country at baseline, Denmark, clears 4%
at 4.003%, by less than half a basis point, so 15 versus 16 is not a meaningful
distinction. International figures are an upper bound: the JST series have holes
where the wars were (Germany 1944-48, Japan 1946-47, Spain 1937-40, Belgium
1914-19, Denmark and Switzerland 1915), and windows spanning a hole are dropped,
which removes the worst retirements in exactly those countries. Denmark's own
survival was checked against this: the 1915 gap costs it 29 windows, but
bridging the gap with a zero real return recovers them and leaves its floor
unchanged.

This replicates Pfau (2010), who found the same with Dimson-Marsh-Staunton data
for 17 countries. It was not a new observation and should not be cited as one.

## 5. The US sits near the top of that distribution under every choice tested

Across all 400 configurations the US never ranked worse than 4th of 16 on its
worst-case floor, and it failed 4% in only 42% of them. At baseline its annual
floor is 3.75%, against 2.52% for the median country. A French retiree starting
in 1943 could have sustained 0.32%.

Scope: annual data, so annual withdrawals; see finding 4 on gaps. This is the
most robust statement in the repository: the 4% rule is calibrated on one of the
luckiest countries in the sample.

## 6. The US worst case does not depend on how the index was constructed

On an independently built month-end basis (CRSP value-weighted equity, from
1926) the US worst case is 3.58%, against 3.73% on Shiller's monthly averages.
Every sign in tracks 2, 3, 5 and 7 agrees between the two.

Scope: CRSP starts in 1926 and so tests a different set of cohorts. Agreement
rules out an artifact of Shiller's averaging; it does not make the two
independent samples of history.

## 7. Rebalancing reduces volatility; its return effects are the known diversification return

Rebalancing a 60/40 portfolio reduced realized volatility under every attack in
track 9. Its effects on return, a small raw penalty against buy-and-hold and a
small bonus once risk is matched, appear at the same size in a null with all
serial correlation destroyed. That is the diversification return described by
Booth and Fama (1992), measured on 150 years of US data; it is not evidence
that rebalancing harvests mean reversion.

Scope: US, stock-bond only, zero trading costs.

## 8. Dollar-cost averaging and buying the dip cost the equity premium, and that is all the data can say about their returns

Investing a lump sum in US equities at once beat phasing it in over 12 months
in 63.7% of start months, by 2.48% of ending wealth after 10 years. Buying
after a 20% drawdown, holding back half of each monthly contribution until
then, trailed staying fully invested by 5.93% of ending wealth after 20 years,
with a bootstrap interval of [-15.96%, -0.56%]. Both costs reappear at full size
in a null with all serial correlation destroyed. Waiting money earns bills
instead of equities in any market, so these are the equity premium, not
evidence that markets punish timing.

What DCA buys is a narrower spread of 10-year outcomes, 3.50% narrower at 12
months, and that survives resampling. Whether it pays more for that than a
static stock/bill mix with the same spread is not settled: the interval on the
difference is [-1.41%, +0.09%].

How often buying the dip wins is not established. It won in 32.4% of 20-year
windows, and resampled histories put that anywhere from 5% to 61%.

Scope: US equities only, real returns, idle cash earning the real bill return.
DCA rests on 15 non-overlapping 10-year windows, and dip-buying on
7 non-overlapping 20-year windows. Each verdict attacks one pre-committed
setting (12-month DCA; a 20% trigger with half held back), not the whole grid.
No taxes or fees, which would widen both costs.

## 9. Over a 30-year retirement, the order of returns mattered about as much as their average, and that is arithmetic

The same 360 months that let a 1966 retiree withdraw 3.73% a year would have
supported 8.31% in reverse order, and 5.75% at the median of random reorderings.
Across every US start month, reordering each window's own returns accounts for
60% of the variance in the safe withdrawal rate on this history. Track 9 puts
that share anywhere from 24% to 74% under a block bootstrap, and finds it just
as large in a market with no memory: it is the arithmetic of withdrawing a fixed
amount from a volatile portfolio, not a property of US markets. How good the
first 10 years were explains 76% of the ordering effect here, with an interval
of 47% to 80%.

A plain month-by-month shuffle probably understates this. History's orderings
sit further from their shuffle medians than none of 100 memoryless synthetic
records reach in track 4's own test; track 9's coarser re-run puts history at
the 97.5th percentile of its null, exactly on its pre-set bar. Shuffling whole
years instead, 16 of 100 records reach it, consistent with dependence that lasts
about a year and nothing longer.

> Withdrawn by track 9: "ordering accounts for most of the variance". The
> interval on the share reaches below one half.

Scope: US, 60/40, monthly real returns, a fixed real withdrawal. The ordering
effect is exact arithmetic on each window; the comparison with the null rests on
5 non-overlapping 30-year windows.

## 10. History does not settle whether to prepay a mortgage or invest the difference; prepaying did beat the riskless alternative

Prepaying is a guaranteed return at the loan's rate and investing is not, so
the two cannot be ranked on averages. On the record: investing an extra 20% of
the payment in a 60/40 portfolio ended ahead of prepaying in 62% of US start
months over 10 years, and over the full 30-year term in 38%. Every loan started
through 1978 favoured investing and every loan from 1980 on favoured prepaying.

None of those shares is pinned down. Track 9 puts the 10-year one anywhere from
34% to 86% and the full-term one from 22% to 93%. The full-term split by decade
is one history, decided by the falling rates after 1981, and cannot be tested by
resampling at all. A 24% interest deduction and 15% capital gains tax move the
full-term share to 55% here, and to 84% on CRSP month-end returns; the direction
follows from the deduction, the size does not travel.

What does hold is the riskless comparison: holding bills instead beat prepaying
in 13% of 10-year start months, all of them loans taken from 1971 to 1977, and
track 9's interval stays below one half. That follows from the mortgage rate
sitting above the bill rate, so it is arithmetic rather than a fact about
markets.

> Withdrawn by track 9: "Investing instead of prepaying a mortgage won over 10
> years more often than not", and "taxes flip the full-term answer". Both
> intervals reach across one half.

Scope: US, 30-year fixed loans at the Freddie Mac average rate, 1971 to 2023,
nominal dollars, no refinancing, fees or points. The 10-year figures rest on
5 non-overlapping windows and the full-term ones on 1 non-overlapping history.

## 11. Holding 40% abroad raised the Sharpe ratio in 82% of 20-year windows, and history cannot establish that it helps more often than not

Moving 40% of a US equity portfolio into the other 15 JST countries (GDP-weighted,
unhedged, real dollars) raised the Sharpe ratio in 82% of rolling 20-year
windows from 1872 to 2015, by a median of 0.05. Without Germany and Japan the
share falls to 60%. Track 9 puts the full share anywhere from 44% to 94%, and the
interval on the median gain, -0.02 to +0.10, contains zero.

What survives is the comparison on raw return: the US beat the basket in 52% of
windows, consistent with home bias winning about as often as it lost (74% once
Germany and Japan are left out). By era the gain is positive in all five, but a
bootstrap separates it from zero only in 1872-1913. Since 2000 the correlation
is 0.86 and the blend was more volatile than US-only.

> Withdrawn by track 9: "Holding 40% abroad raised the Sharpe ratio in most
> 20-year windows". The interval reaches below one half.

Scope: annual data, 15 countries with equity returns (Canada has none in
release 4), 7 non-overlapping 20-year windows. Germany has no return for
1945-46 and Japan none for 1946-47, and the basket skips them, so these figures
are an upper bound on what international equities delivered.

## Not on this page

Track 9 also runs a positive control on generated data, which found that
injecting mean reversion *shrinks* the rebalancing bonus. That result checks the
machinery, may reflect a design confound, and is in tension with the
literature. It lives in the track 9 report and is excluded here by design.

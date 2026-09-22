# Findings

Running log. Track 1 only so far. Numbers regenerate with `pfl validate`.

## Track 1: building the shared return panel

**The US long-run record supports about five independent 30-year experiments.**
1,829 monthly observations contain 1,470 overlapping 30-year windows and 5
non-overlapping ones, a ratio of 294 to 1. Every study that reports "the
distribution of outcomes across all historical retirement start dates" is
describing a resampling of roughly five underlying histories. This is not a
reason to abandon the exercise, but it caps how precise any conclusion from it
can be, and it is why track 9 exists.

**Our constructed bond returns reproduce Shiller's to a correlation above 0.9999,
but only after fixing the dating convention.** Shiller dates his monthly bond
return forward (row t holds the return from t to t+1); everything else in this
repo is dated backward. Compared on the wrong convention the correlation is 0.33,
which is low enough to notice. A subtler construction error would not have
announced itself this loudly, which is the argument for having at least one
externally-published series to check against in every data layer.

**Pre-1915 US equity history is materially source-dependent.** Shiller and JST
disagree by 5.4 percentage points per year on average before 1915 (correlation
0.89) and by 1.6 points after (correlation 0.99). Both rest partly on Cowles-era
reconstructions of a thin market. The long-run CAGRs still agree to within 6 bps
(6.77% vs 6.71%), so aggregate statistics are safe; claims about specific
19th-century cohorts are not.

**The "second source" turned out not to be one.** The Rate of Return on
Everything replication file is numerically identical to JST release 4 on all
6,670 overlapping observations, to floating-point precision. It was added as an
independent cross-check on the international layer and is not one. It now serves
only as a parser check, and the validation report says so explicitly so that no
downstream track cites the agreement as corroboration.

**Shiller's monthly averaging moves the crashes.** His price column is the
monthly average of daily closes, so the worst month in this dataset is November
1929 at -26.2% real, not September 1931, which is the worst month on a
close-to-close basis. Track 7 (buy the dip) keys entirely on drawdown triggers
and inherits this smoothing, so its trigger thresholds cannot be interpreted as
equivalent to daily-close triggers.

**International coverage is better than expected, but annual.** The original
concern was that international equity data would start in 1970, leaving roughly
two independent 25-year windows. The JST layer instead reaches back to 1871 for
16 countries. The cost is that it is annual, so track 8 works with about 145
observations per country and cannot say anything at monthly resolution.

**Canada is missing entirely.** JST release 4 carries no equity, bond or bill
return series for Canada. Reported by `jst.missing_series` rather than silently
dropped, because a track iterating over "all 17 countries" would otherwise
quietly produce results for 16.

## Track 2: the safe withdrawal rate

**The worst 30-year US cohort could have sustained 3.73%.** It started in
February 1966, at 60/40, in real terms, assuming no fees, no taxes, and a
retiree who never adjusts spending.

> **Corrected by track 9.** This finding was originally written as "the 4% rule
> survives the US record by 27 basis points". Track 9's block bootstrap puts an
> interval of [2.07%, 4.67%] around the 3.73% figure, which cannot distinguish
> 3% from 4.5%. The point estimate and its direction stand. The precision does
> not, and the original framing has been withdrawn. `pfl claims` now fails if it
> reappears anywhere in the repo.

**The binding cohort is 1966, not 1929.** Retirees who started at the 1929 peak
were rescued by deflation and then a long recovery. Retirees who started in the
mid-1960s were not: a decade of high inflation eroded a fixed real withdrawal
from both sleeves simultaneously. The famous crash is not the disaster scenario
for a retiree. The famous inflation is.

**The rule does not survive leaving the United States.** Across the 16 countries
in the annual layer, a 4% withdrawal failed at least once in 15 of them. The
median country's floor is 2.52% against the US's 3.75%, and the US ranks third
of sixteen. A French retiree starting in 1943 could have sustained about a third
of one percent. The 4% rule is a statement about the country that won the
century, and it was calibrated by looking only at that country.

**And the international comparison is still too optimistic.** The JST series
have holes where the wars were: Germany is missing 1944-1948, Japan 1946-1947,
Spain 1937-1940. A 30-year window spanning a hole is dropped rather than
bridged, which removes precisely the worst retirements in exactly the countries
where retirement went worst. Japan reads as the second-safest market in the
table, which is an artifact of the missing years, not a fact about Japan. Every
international number in track 2 is an upper bound and the report says so.

**The floor is maximized at a balanced allocation, not at either extreme.**
100/0 has both the lowest floor (3.08%) and the highest median (7.36%). 0/100
fails a 4% withdrawal in half of all historical start dates. The best worst-case
sits around 75/25 to 60/40, which is a point in favor of the conventional
advice.

**Modelling conventions matter much less than the horizon.** Withdrawing
annually instead of monthly, rebalancing annually instead of monthly, and
restricting to 1915+ each move the 60/40 worst case by under a tenth of a
percentage point. Changing the horizon from 30 years to 20 moves it by 0.81
points. If a study of this kind is sensitive to anything, it is to the question
being asked, not to the plumbing.

**A preview of track 5.** Never rebalancing raises the median safe withdrawal
rate by 0.23 points and lowers the worst case by 0.06. That is the cleanest
one-line statement available that rebalancing is a risk control rather than a
return enhancer, and track 5 should test it head on.

**Methodological note.** Because withdrawals are taken pro rata from both
sleeves, the portfolio return path does not depend on the withdrawal amount, so
the balance is linear in it and the maximum sustainable withdrawal has a closed
form. That makes the full sweep exact and about 400x faster than bisection. A
test checks the closed form against a bisection reference on random paths.

## Track 9: what survives

**Track 2's worst-case number is much softer than it read.** The 3.73% figure
carries a block-bootstrap interval of [2.07%, 4.67%]. The data cannot
distinguish 3% from 4.5%. The direction stands, the precision does not, and
`pfl claims` now fails the build if the withdrawn framing reappears.

**The 3.1% failure rate is one event.** All 46 failing start months at 60/40
fall between May 1964 and January 1969. Resampled histories produce anything
from no failures at all to a large fraction of start dates failing. A single bad
decade in a 152-year record is not enough to estimate how often bad decades
happen.

**Rebalancing's return effects are arithmetic, not market behaviour.** Both the
raw penalty and the matched-risk bonus appear at full size in an iid null with
all serial correlation destroyed. Removing memory from the market does not
remove the effects, so they are not caused by mean reversion.

**And injecting mean reversion moves them the wrong way.** The positive control
builds two synthetic equity series from the same shocks at phi=0 and phi=-0.25
and differences the statistics. The harness detects the injection easily
(t = -17 on the matched-risk bonus), but the sign is backwards: adding mean
reversion makes the rebalancing bonus *smaller*. Holding one-period volatility
fixed, negative serial correlation lowers long-horizon variance, which relieves
the buy-and-hold portfolio's variance drag more than it feeds the rebalancer's
buy-low-sell-high. The folk justification for rebalancing fails in both
directions: remove serial correlation from real data and nothing changes; add it
to synthetic data and the bonus shrinks.

**The volatility reduction is the one thing not in doubt.** Positive under the
block bootstrap, under the iid null, and on the CRSP month-end basis.

**A methodological note that made the track possible.** The safe withdrawal rate
has a closed form over all start dates at once. Writing `C[m]` for the
cumulative growth prefix, the `C[i+t]` factor cancels between the numerator and
denominator of the balance constraint, leaving
`SWR_i = 1 / (C[i] * (S[i+h] - S[i]))` where `S` is the prefix sum of `1/C`.
The binding constraint is always the final withdrawal, never an interior one,
which is the same as saying the optimal plan spends the portfolio to exactly
zero on the last day. That collapses a minimum over `t` into one prefix-sum
difference: about 5,000x faster at 1e-12 relative error, which is the difference
between a bootstrap that runs in two minutes and one that does not run at all.

**A note on the positive control itself.** Its first version drew the two arms
independently and compared them once. On some seeds the chance difference
between two independent draws exceeded the effect being injected, so the control
would have passed anything. Common random numbers cut the standard error about
fivefold and made it a real hurdle. A falsification track needs falsifying too.

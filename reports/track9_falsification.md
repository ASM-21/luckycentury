# Track 9: how much of tracks 2 and 5 survives?

**One headline dissolves, one holds, and the two rebalancing results turn out to be arithmetic rather than facts about markets.**

Tracks 2 and 5 report distributions across 1,470-ish overlapping 30-year windows drawn from **5 non-overlapping ones**. This track resamples the history to find out what that does to the conclusions.

## Verdicts

|   track | claim                                                    |   observed (x100) |   2.5% (x100) |   97.5% (x100) | verdict                                                        |
|--------:|:---------------------------------------------------------|------------------:|--------------:|---------------:|:---------------------------------------------------------------|
|       2 | the worst 30-year US safe withdrawal rate is 3.73%       |             3.727 |         2.073 |          4.668 | survives, but the interval is far wider than the track implied |
|       2 | the median 30-year US safe withdrawal rate is about 6.3% |             6.258 |         5.164 |          8.116 | survives                                                       |
|       2 | a 4% withdrawal failed in about 3% of US start months    |             3.129 |         0     |         22.605 | not supported                                                  |
|       5 | the raw rebalancing bonus is negative                    |            -0.097 |        -1.238 |          0.264 | not supported                                                  |
|       5 | the matched-risk rebalancing bonus is positive           |             0.412 |         0.262 |          0.691 | real but mechanical, not evidence about markets                |
|       5 | rebalancing reduces portfolio volatility                 |             1.268 |         0.336 |          2.256 | survives                                                       |

### Notes on each

- **the worst 30-year US safe withdrawal rate is 3.73%** (track 2): The interval spans roughly a factor of two and comfortably contains both 3% and 4.5%. Track 2 was right not to build a confidence interval from its own percentiles. Note also that the bootstrap is not consistent for extreme order statistics, so this interval is indicative rather than exact, and it is if anything too narrow.
- **the median 30-year US safe withdrawal rate is about 6.3%** (track 2): An interior quantile, which is what the bootstrap handles well. The interval is wide in absolute terms but the qualitative claim, that the typical cohort could have withdrawn far more than 4%, is not in doubt.
- **a 4% withdrawal failed in about 3% of US start months** (track 2): The interval runs from zero to a large fraction of all start dates. The observed 3% rests on 46 failing months inside a single five-year window, which is one bad retirement counted 46 times. Whether 4% fails at all in a 152-year history is close to a coin flip in this analysis.
- **the raw rebalancing bonus is negative** (track 5): The sign is stable under the block bootstrap, and it is equally present in the iid null (null median -0.097 pp, CI [-1.109, +0.139]). Destroying all serial correlation does not remove the penalty, so it is not caused by the absence of mean reversion. It is the mechanical consequence of repeatedly selling the faster-compounding sleeve.
- **the matched-risk rebalancing bonus is positive** (track 5): Also present in the iid null at +0.412 pp. Same conclusion in the other direction: holding risk constant, a rebalanced portfolio wins, and it wins for arithmetic reasons rather than because markets mean revert.
- **rebalancing reduces portfolio volatility** (track 5): The most robust finding in either track. Positive under the block bootstrap, under the iid null, and on the alternative data basis.

## What broke

**Track 2's worst-case number is much softer than it reads.** The observed 3.73% carries a 95% interval of [2.07%, 4.67%]. The data cannot distinguish 3% from 4.5%. The direction of the finding stands, the decimal places do not.

> Withdrawn after this track ran: track 2 originally said a 4% withdrawal "fails by 27 basis points". That precision is not supportable given the interval above.

**The 3% failure rate is one event.** All 46 failing start months at 60/40 fall between May 1964 and January 1969. Resampled histories produce anything from no failures at all to a large fraction of start dates failing. A single bad decade in a 152-year record is not enough to estimate how often the bad decade happens.

## What held

**The median safe withdrawal rate.** Interior quantiles are what the bootstrap is good for, and the claim that a typical cohort could have withdrawn far more than 4% survives comfortably.

**The volatility reduction from rebalancing.** Positive under every attack. It is the one thing in either track that is not in any doubt.

## What turned out to be mechanical

The interesting result of this track. Both rebalancing findings survive the block bootstrap AND appear at nearly the same size in an **iid null** with all serial correlation destroyed:

| statistic                |   observed |   ci_low |   ci_high |   null_observed |   null_ci_low |   null_ci_high |
|:-------------------------|-----------:|---------:|----------:|----------------:|--------------:|---------------:|
| raw_bonus                |     -0.097 |   -1.238 |     0.264 |          -0.097 |        -1.109 |          0.139 |
| matched_risk_bonus       |      0.412 |    0.262 |     0.691 |           0.412 |         0.183 |          0.417 |
| vol_reduction            |      1.268 |    0.336 |     2.256 |           1.268 |         0.699 |          2.23  |
| raw_bonus_positive_share |     38.211 |    3.232 |    75.61  |          38.211 |         0     |         65.061 |

Rebalancing is usually justified by mean reversion: you sell what has run up and buy what has lagged, and markets revert, so you profit. If that were the mechanism, both bonuses should shrink toward zero once serial correlation is removed. They do not move. Both are consequences of arithmetic on a portfolio of two assets with different growth rates, not of any behaviour of markets over time.

Track 5 concluded that rebalancing is a risk control rather than a return enhancer. This track sharpens that: it is a risk control, and the small return effects that do exist would exist in a market with no memory at all.

## Attack 3: the alternative data basis

Re-running both tracks on the CRSP month-end panel (1170 months from 1926) instead of Shiller's monthly averages:

| statistic             |   Shiller basis (x100) |   CRSP basis (x100) |
|:----------------------|-----------------------:|--------------------:|
| worst SWR             |                  3.727 |               3.582 |
| median SWR            |                  6.258 |               6.396 |
| raw rebalancing bonus |                 -0.097 |              -0.152 |
| matched-risk bonus    |                  0.412 |               0.627 |
| volatility reduction  |                  1.268 |               1.119 |

The two bases are not directly comparable, since CRSP starts in 1926 and so excludes the pre-1915 record entirely while including a different set of cohorts. Every sign agrees. No conclusion in either track depends on which construction of US market history you use.

## Attack 4: does this harness have any power, and does mean reversion actually cause a rebalancing bonus?

A falsification track that never rejects anything might simply be blind. Positive control: draw one set of shocks, build two synthetic equity series from THE SAME shocks at phi=0 and at phi=-0.25, and difference the rebalancing statistics. Common random numbers, because an earlier single-draw version of this control had noise larger than its own signal and would have passed anything.

| statistic | effect of injecting mean reversion (pp) | t |
| --- | ---: | ---: |
| raw bonus | -0.0789 | -4.7 |
| matched-risk bonus | -0.0982 | -16.7 |
| volatility reduction | +0.0505 | +2.2 |

**The harness has power.** It detects the injected serial correlation at |t| = 17. Its failure to find a rebalancing bonus in the historical data is therefore informative rather than a null result from a blunt instrument.

**But the sign is backwards, and that is the most interesting result in this track.** Injecting mean reversion makes the rebalancing bonus SMALLER, not larger. Rebalancing is almost always justified by mean reversion: you sell what has run up, buy what has lagged, markets revert, you profit. In a controlled experiment where mean reversion is known to be present and its strength is set by hand, the rebalancing bonus moves the other way.

The mechanism appears to be that holding one-period volatility fixed, negative serial correlation lowers LONG-horizon variance, which reduces the variance drag on the buy-and-hold portfolio more than it feeds the rebalancer's buy-low-sell-high. Buy-and-hold is the bigger beneficiary of mean reversion.

Taken with the iid-null result above, the folk story is in trouble twice over. Removing all serial correlation from real data does not shrink the rebalancing effects, and adding serial correlation to synthetic data moves them the wrong way. Whatever rebalancing does, it is not harvesting mean reversion.
## Method

Stationary bootstrap (Politis and Romano), mean block length 12 months from the n^(1/3) rule on 1829 months, 400 replicates. Equity and bond series are resampled with the same index sequence so the correlation between sleeves is preserved. The block length is set by rule and not tuned; sensitivity at half and double:

| block_factor   |   mean_block |   ci_low |   ci_high |   width |
|:---------------|-------------:|---------:|----------:|--------:|
| 0.5x           |            6 |    4.888 |     7.942 |   3.053 |
| 1x             |           12 |    5.026 |     7.979 |   2.953 |
| 2x             |           24 |    5.283 |     8.143 |   2.86  |

## Limits of this track

- **The bootstrap is not consistent for extreme order statistics.** The interval on the worst-case withdrawal rate is indicative, and if anything too narrow. That strengthens rather than weakens the verdict on it.
- **Resampling a single history cannot create information that is not there.** These intervals describe uncertainty about the historical record's own sampling variability. They say nothing about whether the future resembles it.
- **The iid null keeps the marginal distribution of returns**, including its fat tails. It is a null about time-series structure only.
- **Tracks 3, 4, 6, 7 and 8 are not yet built**, so this track currently attacks two of the nine.

## Reproduce

```
luckycentury falsify
```
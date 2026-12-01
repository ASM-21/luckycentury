# Track 4: sequence-of-returns risk

**The same 360 months of returns that let a 1966 retiree draw 3.73% a year would have supported 8.31% in reverse order.** The average return, the volatility and the ending value of an untouched portfolio are identical in both orders. Only the sequence differs.

Across all 1,470 US 30-year windows (60/40, real, monthly withdrawals), the order of returns accounts for about 60% of the variance in safe withdrawal rates. How good a window's first 10 years were, relative to the window's own average, explains 76% of that ordering effect; the first 5 years explain 55%.

The finding the spec asked us to look for is here too: **a plain shuffle understates sequence risk.** History's orderings sit further from their own shuffle medians (sd 1.39 pp) than a world with no memory would produce (null median 0.86 pp; none of 100 null records reach the observed value). Keeping each year's months together brings the null median to 1.19 pp, and 16 of 100 records reach the observed value, so history is consistent with dependence that lasts about a year. Serial correlation in returns is part of what makes a bad start bad.

**What track 9 adds** (`reports/track9_later_tracks.md`). The ordering effect itself is arithmetic and appears just as strongly in a market with no memory. How large a share of the variance it carries is not pinned down: under a block bootstrap the share runs from about a quarter to about three quarters, so the figure above describes this one history, not a constant. The first decade's share is likewise wide. Track 9's coarser re-run puts history's excess over a shuffle right at its pre-set bar, so the understatement is likely, not established.

Every distribution here is over 1,470 overlapping start months containing **5 non-overlapping** 30-year windows (overlap ratio 294). The null comparison above is the part of this track that accounts for that, because its synthetic records overlap in the same way. The ordering effect itself is not an inference across windows: it is exact arithmetic on each window, and it holds window by window.

![track 4](figures/track4_sequence.png)

## How the average is held fixed

Two constructions, as the spec requires, each holding the average exactly constant.

1. **Reshuffling inside each historical window.** A reordering of a window's 360 monthly returns keeps their mean, volatility and product. Any change in the safe withdrawal rate is ordering. Run two ways: single months (an exchangeable, no-memory null) and whole 12-month blocks (keeps dependence inside a year, destroys it across years).
2. **Mean-matched block bootstrap.** 30-year paths are drawn from the whole record and each path's log returns are shifted so its geometric average equals the full-sample average. A further variant also rescales each path to the full-sample volatility.

**What each null assumes.** The single-month shuffle assumes no serial correlation at all. That is not a neutral baseline, because the momentum and multi-year clustering in actual returns are part of what produces a bad first decade. It answers "how much would order matter if returns had no memory", which is the lower bound. The 12-month versions assume dependence lasts within a year and no longer.

## Results

### The two constructions agree once their nulls match

Shuffling months inside each window moves its safe rate with a typical sd of 0.94 pp, and the 5th-to-95th percentile band of reorderings is 2.96 pp wide on average. The iid mean-matched bootstrap gives 0.91 pp. With 12-month structure they give 1.25 pp and 1.17 pp. Matching volatility as well as the mean changes the iid figure to 0.91 pp, so what remains is order, not differences in volatility between paths.

The two approaches do not disagree with each other. Both disagree with history, in the same direction: actual orderings are more extreme than either null produces, the 12-month one less so.

|   mean block, months | averages held fixed         |   sd, pp |   5th pct, % |   below 4%, % of paths |
|---------------------:|:----------------------------|---------:|-------------:|-----------------------:|
|                    1 | unmatched                   |     1.52 |         4.32 |                    2.5 |
|                    1 | mean matched                |     0.91 |         5.17 |                    0.1 |
|                    1 | mean and volatility matched |     0.91 |         5.15 |                    0.1 |
|                   12 | unmatched                   |     1.95 |         3.75 |                    7   |
|                   12 | mean matched                |     1.17 |         4.81 |                    0.5 |
|                   12 | mean and volatility matched |     1.19 |         4.8  |                    0.6 |

Unmatched rows let the average vary too, which is what the matched rows remove. The 4% column is a rate on paths built to have the full-sample average; it is a measure of spread, not a forecast of failure.

### Is history's order unusual?

Observed sd of the ordering effect: 1.39 pp. Each null resamples a whole synthetic 1,829-month record and measures the same statistic on it, 100 records each.

| null                   |   5th pct, pp |   median, pp |   95th pct, pp |   records at or above observed, % |
|:-----------------------|--------------:|-------------:|---------------:|----------------------------------:|
| no memory (iid months) |          0.64 |         0.86 |           1.21 |                                 0 |
| 12-month blocks        |          0.8  |         1.19 |           1.61 |                                16 |

At 4%, 3.1% of historical windows fail. Shuffling their months cuts that to 1.3%; shuffling whole years gives 4.0%. A no-memory model of sequence risk would have told a planner the 4% rule was safer than the record shows.

### The first decade carries most of it

|   first years |   share of the ordering effect explained, % |
|--------------:|--------------------------------------------:|
|             5 |                                          55 |
|            10 |                                          76 |
|            15 |                                          78 |

The regressor is the first years' mean log return minus the whole window's, so it measures how good the start was relative to the same window's average. It says nothing about whether a good start can be predicted.

### By allocation

| portfolio   |   worst safe rate, % |   sd across windows, pp |   sd of the reorder median, pp |   sd of history's ordering effect, pp |   shuffle sd, months, pp |   shuffle sd, years, pp |   variance share from order, % |
|:------------|---------------------:|------------------------:|-------------------------------:|--------------------------------------:|-------------------------:|------------------------:|-------------------------------:|
| 100/0       |                 3.08 |                    2.39 |                           1.19 |                                  2.04 |                     1.69 |                    2.2  |                             72 |
| 60/40       |                 3.73 |                    1.8  |                           0.92 |                                  1.39 |                     0.94 |                    1.25 |                             60 |
| 25/75       |                 3.48 |                    1.69 |                           1.01 |                                  1.11 |                     0.51 |                    0.73 |                             44 |

More equity means more volatility, so more room for order to matter.

### Pre-1915 cohorts

| sample   |   windows |   independent |   worst safe rate, % |   same months reversed, % |   sd of ordering effect, pp |   shuffle sd, pp |   first 10 years explain, % |
|:---------|----------:|--------------:|---------------------:|--------------------------:|----------------------------:|-----------------:|----------------------------:|
| 1871+    |      1470 |             5 |                 3.73 |                      8.31 |                        1.39 |             0.94 |                          76 |
| 1915+    |       943 |             3 |                 3.73 |                      8.31 |                        1.5  |             0.95 |                          78 |

## Limits

- Five non-overlapping windows. The window-by-window ordering effect is exact, but every statement about how often something happens rests on overlapping windows, and the null comparison has modest power: the 12-month null cannot be rejected.
- Shiller's prices are monthly averages of daily closes, which smooths month-to-month returns and adds artificial short-run autocorrelation. That inflates the within-year dependence the 12-month null keeps. It does not touch the gap between the iid null and history, which is about dependence across years.
- Fixed real withdrawals with no adjustment. Flexible spending rules change how much order matters; this track measures the rule people quote.
- US only, and the US record is the favourable one (track 2).

Track 9's bootstrap is not applied here, because this track's statistics are already built from resampling and its overlap problem is handled by the null records above.
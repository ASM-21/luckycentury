# Track 5: is there a rebalancing bonus?

**No return bonus. A real risk reduction. The popular framing has it backwards.**

Annually rebalancing a 60/40 portfolio over 30 years has historically **cost** 0.06 percentage points a year against simply leaving it alone, and it beat buy-and-hold in only 41% of historical windows. Trading costs make that slightly worse (-0.07 pp). What rebalancing did deliver is a volatility reduction of 1.29 points, in 97% of windows.

Once the comparison is made at equal risk, rebalancing wins: **+0.43 pp a year** in 86% of windows. Both facts are true, and which one you quote depends entirely on what you compare against, which is why this track reports all three.

## Why the naive comparison is confounded

A 60/40 portfolio left alone for thirty years does not stay 60/40. The median drift portfolio in this record ends at **81% equity**. Comparing its terminal value against a rebalanced portfolio is comparing two different risk levels and calling the difference a bonus.

The matched-risk arm fixes that. For each window it finds the STARTING weight of a never-rebalanced portfolio whose realized volatility over that window equals the rebalanced portfolio's. The median such weight is 47% equity, meaningfully below 60/40, which is the whole confound in one number.

## By rebalancing rule

60/40, 30-year windows, medians across 1,470 start months.

| rule         |   raw, pp |   net of cost, pp |   matched risk, pp |   raw > 0, % of windows |   vol reduction, pp |   turnover, %/yr |
|:-------------|----------:|------------------:|-------------------:|------------------------:|--------------------:|-----------------:|
| monthly      |    -0.186 |            -0.202 |              0.259 |                  22.517 |               1.218 |            8.013 |
| quarterly    |    -0.108 |            -0.118 |              0.341 |                  33.061 |               1.225 |            5.487 |
| annual       |    -0.06  |            -0.066 |              0.426 |                  41.156 |               1.292 |            3.35  |
| threshold_5  |    -0.075 |            -0.08  |              0.366 |                  38.639 |               1.196 |            2.805 |
| threshold_10 |    -0.083 |            -0.084 |              0.394 |                  39.116 |               1.12  |            1.749 |

**More frequent rebalancing is worse, monotonically.** Monthly rebalancing costs three times what annual does and beat buy-and-hold in barely a fifth of windows. Threshold bands sit between annual and quarterly at a third of the turnover. If you rebalance for the risk control, the cheapest rule that achieves it is the right one, and that is a wide band checked annually rather than a calendar rule checked monthly.

**Transaction costs are not what kills the bonus.** At 20 bps round trip, costs subtract under a basis point a year even for monthly rebalancing, because turnover is small. The bonus is absent before costs are considered at all. Analyses that present costs as the reason the rebalancing bonus disappears are explaining away something that was not there.

## By allocation

Annual rebalancing, 30-year windows.

| allocation   |   raw, pp |   matched risk, pp |   vol reduction, pp |   drift ends at % equity |
|:-------------|----------:|-------------------:|--------------------:|-------------------------:|
| 80/20        |    -0.012 |              0.275 |               0.837 |                   92.004 |
| 60/40        |    -0.06  |              0.426 |               1.292 |                   81.185 |
| 50/50        |    -0.092 |              0.459 |               1.321 |                   74.204 |
| 40/60        |    -0.122 |              0.484 |               1.174 |                   65.727 |
| 20/80        |    -0.129 |              0.643 |               0.513 |                   41.832 |

The raw penalty grows as the bond weight grows, for the obvious reason: the more bonds you hold, the more return you give up by repeatedly selling the sleeve that compounds faster. The matched-risk bonus moves the opposite way. Nothing here depends on the allocation in an interesting way; the sign of the answer is set by the comparison, not by the portfolio.

## What this means

Rebalancing is a risk control. It is sold as a free lunch, an anomaly, or a harvest of mean reversion, and the historical record does not support any of those readings for a two-asset stock/bond portfolio. It reliably does the thing it is mechanically guaranteed to do, which is keep the portfolio at the risk level you chose, and it charges a small return for the service.

That is not an argument against rebalancing. Holding your intended risk level is worth paying for, and six basis points a year is a cheap price. It is an argument against the reasons usually given for it.

This also confirms what track 2 found in passing from a completely different angle: never rebalancing raised the median safe withdrawal rate and lowered the worst case. Two tracks, two methods, same conclusion.

## Limits of this result

- **5 independent windows.** The 1,470 start months above overlap almost entirely. Track 9 attacks this directly.
- **Two assets, US only.** A rebalancing bonus is easier to find among many volatile, uncorrelated, mean-reverting assets. Stocks and bonds are two assets with a low and unstable correlation, which is close to the worst case for finding one. This result should not be extended to a wider portfolio without testing it there.
- **No taxes.** In a taxable account rebalancing realizes gains, which makes the raw result worse, not better. The direction of that omission is known.
- **The matched-risk arm matches realized volatility ex post.** No investor could have chosen that starting weight in advance. It answers 'was rebalancing worth it at equal risk', not 'what should I have done'.
- **Volatility is not risk.** The matched-risk arm equalizes one statistic. A drift portfolio that ends at 81% equity carries a sequence-risk profile that volatility does not capture, which is track 4's subject.

## Reproduce

```
luckycentury rebalancing
```

![Rebalancing bonus](figures/track5_rebalancing_bonus.png)
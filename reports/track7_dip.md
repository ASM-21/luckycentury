# Track 7: buy the dip versus stay the course

**Holding back half of each contribution and deploying it after a 20% drawdown left the investor behind in 68% of 20-year windows, by 5.9% of ending wealth on average. The mean gap was negative in 168 of 168 configurations tested.**

Two investors put 1 real dollar a month into US equities for 20 years, starting in every month of the record. One invests each dollar on arrival. The other invests part of each dollar and keeps the rest in a cash reserve earning the real bill rate; whenever the market closed the previous month at least the trigger below its all-time high, it invests the whole reserve. Both put in the same money; undeployed cash at the end still counts.

The 1,590 start months contain **7 non-overlapping 20-year windows** (overlap ratio 227). Track 9 puts an interval on the headline: the average cost holds under resampling, and so does its sign in a market with no memory, but the share of windows lost does not. Read the win rates below as the shape of 7 histories, not as odds.

## The headline, and what it costs

At a 20% trigger with half of each contribution held back, the dip-buyer was ahead in 32% of windows. When it won, it won by 3.8% on average; when it lost, it lost by 10.6%. It held 17.8% of its wealth in cash on average, and in 3.6% of windows the trigger never fired at all, so the reserve simply sat in bills for 20 years.

That is the whole mechanism. The dip-buyer's edge, buying at lower prices, is real when a drawdown comes. Its cost, holding cash while the market rises, is paid every month a drawdown does not come, and in this record that is most months.

## By trigger and reserve size

Mean gap, dip-buyer minus stay-the-course, % of ending wealth:

|     |   reserve 25% |   reserve 50% |   reserve 100% |
|:----|--------------:|--------------:|---------------:|
| 5%  |          -1   |          -1.9 |           -3.8 |
| 10% |          -1.7 |          -3.4 |           -6.8 |
| 15% |          -2.3 |          -4.7 |           -9.4 |
| 20% |          -3   |          -5.9 |          -11.9 |
| 25% |          -3.8 |          -7.5 |          -15   |
| 30% |          -6.3 |         -12.7 |          -25.3 |
| 35% |          -6.7 |         -13.4 |          -26.8 |

Share of windows in which the dip-buyer finished ahead, %:

|     |   reserve 25% |   reserve 50% |   reserve 100% |
|:----|--------------:|--------------:|---------------:|
| 5%  |            33 |            33 |             33 |
| 10% |            27 |            27 |             27 |
| 15% |            31 |            31 |             31 |
| 20% |            32 |            32 |             32 |
| 25% |            32 |            32 |             32 |
| 30% |            19 |            19 |             19 |
| 35% |            18 |            18 |             18 |

21 of 21 cells have a negative mean gap. The least bad was a 5% trigger with a 25% reserve, at -0.95%, which is the smallest possible bet on the strategy. A bigger reserve and a deeper trigger are both worse, because both mean more cash for longer. No cell had the dip-buyer ahead in more than 33% of windows.

**The reserve size sets the size of the bet, not its odds.** The win rate is identical in every column, and the gap scales exactly with the reserve. That is arithmetic, not a coincidence: a dip-buyer holding back a fraction f of each contribution has exactly the wealth of a portfolio that is (1 - f) stay-the-course and f all-in dip-buyer, so its gap is f times the all-in gap. Only the trigger changes the odds.

## Sensitivity to the trigger, and the smoothing artifact

The spec requires the result at triggers 5 percentage points looser and tighter than the headline, because Shiller's prices are monthly averages of daily closes and a 20% trigger on them does not fire where one on daily closes would.

| trigger   |   months the trigger held, % |   dip-buyer ahead, % |   mean gap, % |   median gap, % |   average wealth in cash, % |   windows never deployed, % |
|:----------|-----------------------------:|---------------------:|--------------:|----------------:|----------------------------:|----------------------------:|
| 15%       |                         22.5 |                 30.9 |         -4.68 |           -3.42 |                        12.8 |                         0   |
| 20%       |                         15   |                 32.4 |         -5.93 |           -4.12 |                        17.8 |                         3.6 |
| 25%       |                         11.3 |                 31.8 |         -7.52 |           -5.74 |                        21.9 |                         9.6 |

Re-running on CRSP month-end closes over exactly the same months:

| trigger   |   months triggered, Shiller % |   months triggered, CRSP % |   mean gap, Shiller % |   mean gap, CRSP % |
|:----------|------------------------------:|---------------------------:|----------------------:|-------------------:|
| 5%        |                          42.7 |                       47.7 |                 -2.72 |              -1.19 |
| 10%       |                          33.8 |                       35.8 |                 -4.55 |              -4.18 |
| 15%       |                          26.3 |                       28.5 |                 -7.35 |              -4.63 |
| 20%       |                          19.7 |                       22.6 |                 -9.81 |              -8.89 |
| 25%       |                          16.4 |                       18   |                -10.89 |             -10.4  |
| 30%       |                          14   |                       15.3 |                -13.53 |             -13.12 |
| 35%       |                          11.4 |                       13.5 |                -11.96 |             -12.88 |

Month-end closes reached the trigger in more months than monthly averages at 7 of 7 triggers. The dip-buyer did better on CRSP at 6 of 7 triggers, so on this evidence Shiller's smoothing biases the comparison slightly AGAINST dip-buying. Daily closes would fire earlier still, and this track cannot measure that, so the direction of the remaining bias is unknown. What it can say is that the sign of the result is the same on both constructions at every trigger.

## Charging the reserve

| trigger   |   mean gap, reserve earns bills % |   mean gap, reserve earns zero % |   dip ahead, bills % |   dip ahead, zero % |
|:----------|----------------------------------:|---------------------------------:|---------------------:|--------------------:|
| 10%       |                             -3.41 |                            -3.99 |                 26.9 |                14.1 |
| 20%       |                             -5.93 |                            -7.75 |                 32.4 |                21.1 |
| 30%       |                            -12.66 |                           -15.78 |                 19.2 |                15.4 |

Letting the reserve earn nothing, rather than the bill rate, would have made the headline gap 1.82 points worse. The correct charge for holding the reserve is the equity return given up minus the bill return earned; charging the whole equity return overstates the case against dip-buying. With the reserve credited correctly, it still loses.

## Robustness

| configuration         |   independent windows |   headline cell, mean gap % |   headline cell, dip ahead % | cells with a negative mean gap   |
|:----------------------|----------------------:|----------------------------:|-----------------------------:|:---------------------------------|
| 10y, nominal trigger  |                    15 |                       -4.65 |                         44.3 | 21 of 21                         |
| 10y, real trigger     |                    15 |                       -3.88 |                         40.2 | 21 of 21                         |
| 20y, nominal trigger  |                     7 |                       -5.93 |                         32.4 | 21 of 21                         |
| 20y, real trigger     |                     7 |                       -3.86 |                         30.8 | 21 of 21                         |
| 30y, nominal trigger  |                     5 |                       -7.25 |                         22.2 | 21 of 21                         |
| 30y, real trigger     |                     5 |                       -4.18 |                         20.7 | 21 of 21                         |
| 1915+                 |                     5 |                       -9.61 |                         17.1 | 21 of 21                         |
| CRSP month-end, 1926+ |                     4 |                       -8.89 |                         13.7 | 21 of 21                         |

Across horizons, trigger bases, samples and both index constructions, the mean gap was negative in 168 of 168 trigger and reserve configurations.

## What this means

Waiting for a dip is a bet that a drawdown arrives soon enough, and deep enough, to repay the return given up while waiting. Historically it usually did not. At the headline setting the dip-buyer's 5th-percentile outcome was +3.7% against stay-the-course's, while its mean was 5.9% lower, because the reserve is cash. That is the same shape as track 3: a strategy that holds more cash trades away mean for a slightly better floor. As a way to beat the market it fails; as a way to feel ready for a crash it is a risk decision with a measurable price.

## Limits of this result

- **7 independent windows.** Every percentage is a shape, not a sample statistic. Track 9 attacks the headline.
- **The trigger is measured on a total-return index**, not a price index, because the panel carries returns. Dividends make drawdowns somewhat shallower, so each trigger fires a little less than the same trigger on a price chart.
- **Monthly data.** Daily closes reach each trigger earlier and more often than either monthly basis here. The CRSP comparison measures one step of that smoothing, not all of it.
- **One rule.** The dip-buyer deploys everything at once and re-arms immediately. Staged deployment, or a trigger relative to a recent rather than all-time high, are different strategies and are not tested.
- **No fees or taxes.** The reserve's interest would be taxed as income, which makes dip-buying slightly worse.

## Reproduce

```
luckycentury dip
```

![Buy the dip against stay the course](figures/track7_dip.png)
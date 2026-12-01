# Track 8: international diversification

**It depends on the period, and on two countries.** Moving 40% of a US equity portfolio into the rest of the developed world (GDP-weighted, unhedged, in real dollars) raised the Sharpe ratio in 82% of rolling 20-year windows from 1872 to 2015 and in 93% of 30-year ones, but by a median of only 0.05. Without Germany and Japan the share falls to 60% and the median gain to 0.02.

**Home bias won on raw return about as often as it lost.** US equities out-returned the international basket in 52% of 20-year windows, and in 74% once Germany and Japan are left out. The postwar era is the clearest case: the basket beat the US by 1.7 points a year from 1946 to 1972, and without Germany and Japan it trailed by 3.4. Much of what looks like the case for diversifying abroad is two economies rebuilding from defeat.

**By era, the gain is positive in 5 of 5 and distinguishable from zero in only 1872-1913.** A block bootstrap within each era gives intervals that include zero everywhere else. Since 2000 the US and the basket have moved together (correlation 0.86), and the blend was more volatile than US-only (18.9% against 18.3%), so the volatility reduction that drove the benefit in earlier eras is gone.

Annual data: 125 overlapping 20-year windows contain **7 non-overlapping** ones, and there are **4** non-overlapping 30-year windows. Read the window shares as the shape of a few histories, not as odds.

**What track 9 adds** (`reports/track9_later_tracks.md`). Resampling the whole record confirms that warning. The share of 20-year windows in which the blend had the higher Sharpe ratio is not established to be above one half, with or without Germany and Japan, and the interval on the median gain contains zero. That home bias won about as often as it lost survives.

![track 8](figures/track8_international.png)

## Method

- **Returns:** JST annual real equity total returns for 15 countries (Canada has none in release 4), converted to US dollars through the change in the real exchange rate, so they are what an unhedged American investor earned. Local real returns, which approximate a hedged position, are a sensitivity.
- **Basket:** every country except the US with a return that year. GDP weights use the previous year's real GDP at purchasing power parity (Maddison GDP per head times population); JST's nominal GDP is in units that differ by country and cannot be used. Equal weights are the alternative. Neither is neutral, and neither is market-cap weighting, which the data cannot supply.
- **Risk-adjusted return:** Sharpe ratio of annual returns in excess of the JST US real bill return, within each window. Blends rebalance annually.
- **Eras:** gold standard (1872-1913), world wars (1914-1945), Bretton Woods (1946-1972), floating rates (1973-1999), since 2000 (to 2015). Each era's interval is a 90% stationary bootstrap over its years, block length by the n^(1/3) rule, 1,000 replicates.

## Results

### By era

| era                        |   years |   US real return, %/yr |   international, %/yr |   Sharpe, US |   Sharpe, 60% US 40% intl |   gain | 90% interval   |   correlation |
|:---------------------------|--------:|-----------------------:|----------------------:|-------------:|--------------------------:|-------:|:---------------|--------------:|
| 1872-1913 (gold standard)  |      42 |                    6.8 |                   6.5 |         0.21 |                      0.26 |  0.055 | [+0.01, +0.12] |          0.43 |
| 1914-1945 (world wars)     |      32 |                    6.3 |                   5.5 |         0.33 |                      0.36 |  0.029 | [-0.09, +0.14] |          0.28 |
| 1946-1972 (Bretton Woods)  |      27 |                    8.3 |                  10   |         0.6  |                      0.68 |  0.085 | [-0.05, +0.21] |          0.54 |
| 1973-1999 (floating rates) |      27 |                    8.3 |                   8.6 |         0.44 |                      0.49 |  0.05  | [-0.10, +0.19] |          0.43 |
| 2000-2015 (since 2000)     |      16 |                    2   |                   1.8 |         0.21 |                      0.21 |  0.003 | [-0.14, +0.13] |          0.86 |

### By era, without Germany and Japan

| era       |   US real return, %/yr |   international ex DEU/JPN, %/yr |   gain |
|:----------|-----------------------:|---------------------------------:|-------:|
| 1872-1913 |                    6.8 |                              6   |  0.034 |
| 1914-1945 |                    6.3 |                              3.1 | -0.016 |
| 1946-1972 |                    8.3 |                              4.9 | -0.019 |
| 1973-1999 |                    8.3 |                              8.7 |  0.015 |
| 2000-2015 |                    2   |                              1.9 |  0.008 |

### Every weighting and currency choice

| basket                                    |   window, years |   windows |   independent |   blend's Sharpe higher, % |   median gain |   US out-returned the basket, % |
|:------------------------------------------|----------------:|----------:|--------------:|---------------------------:|--------------:|--------------------------------:|
| GDP, dollars                              |              20 |       125 |             7 |                         82 |         0.053 |                              52 |
| GDP, dollars                              |              30 |       115 |             4 |                         93 |         0.061 |                              43 |
| GDP, dollars, ex Germany and Japan        |              20 |       125 |             7 |                         60 |         0.018 |                              74 |
| GDP, dollars, ex Germany and Japan        |              30 |       115 |             4 |                         62 |         0.009 |                              75 |
| equal, dollars                            |              20 |       125 |             7 |                         87 |         0.057 |                              51 |
| equal, dollars                            |              30 |       115 |             4 |                         98 |         0.059 |                              51 |
| equal, dollars, ex Germany and Japan      |              20 |       125 |             7 |                         72 |         0.049 |                              58 |
| equal, dollars, ex Germany and Japan      |              30 |       115 |             4 |                         80 |         0.044 |                              69 |
| GDP, local currency                       |              20 |       125 |             7 |                         76 |         0.035 |                              80 |
| GDP, local currency                       |              30 |       115 |             4 |                         94 |         0.038 |                              85 |
| GDP, local currency, ex Germany and Japan |              20 |       125 |             7 |                         54 |         0.004 |                              81 |
| GDP, local currency, ex Germany and Japan |              30 |       115 |             4 |                         57 |         0.006 |                              90 |

### How much to hold abroad

|   international share |   Sharpe higher than US-only, % of 20-year windows |   median gain |   lower volatility, % of windows |
|----------------------:|---------------------------------------------------:|--------------:|---------------------------------:|
|                    20 |                                                 88 |         0.039 |                               96 |
|                    40 |                                                 82 |         0.053 |                               71 |
|                    60 |                                                 69 |         0.059 |                               60 |
|                   100 |                                                 46 |        -0.022 |                               45 |

All international is not better than all US: the gain comes from mixing, which is what diversification predicts.

## Limits

- A country with no return in a year drops out of that year's basket. Most gaps are series that start late, but Germany has none for 1945-46 and Japan none for 1946-47, so the basket skips two of the worst national outcomes on record. The international figures are an upper bound for that reason.
- JST does not say whether its exchange rates are year-end or year-average. A few converted wartime returns (Japan 1945, Germany 1923 and 1949) look implausible for that reason. They are kept, and the ex-Germany-and-Japan rows show how much rests on them.
- 16 developed countries, chosen by the database. No emerging markets, so the survivorship is in the country list as well as in the years.
- The data end in 2015. The US outperformance since then is not in the sample.
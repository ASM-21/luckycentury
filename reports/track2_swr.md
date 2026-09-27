# Track 2: safe withdrawal rate stress test

**Does the 4% rule hold across every historical 30-year retirement start date, or only the favorable ones?**

**It does not hold.** Narrowly, in one cluster of start dates, but it does not.

At 60/40 the worst 30-year cohort in the US record could have sustained **3.73%**, starting February 1966. That is 0.27 percentage points BELOW four percent, and a 4% withdrawal would have exhausted the portfolio in 3.1% of historical start months, all of them clustered in the mid-1960s. The rule is close to right, and 'close to right' is doing real work in that sentence.

> **Read this number with the interval from track 9.** A block bootstrap puts [2.07%, 4.67%] around the 3.73% figure. The data cannot distinguish 3% from 4.5%, so the direction of this finding stands but its decimal places do not, and the 3.1% failure share is one bad decade counted 46 times. An earlier version of this report framed the gap as a resolvable 27 basis points. That framing has been withdrawn. See [track 9](track9_falsification.md).

The median cohort could have sustained **6.26%**, which is not a small gap against the worst: it is the difference between a comfortable retirement and a frightening one, and it is invisible in any presentation that quotes a single number.

The distribution matters more than its minimum. So does how little independent data sits behind it.

And the rule does not survive leaving the United States. Across 16 countries in the annual layer, a 4% withdrawal failed at least once in 15 of them, and the US has the 3rd highest floor of the lot. That section is below, and it is the more important half of this track.

## Distribution by allocation

30-year horizon, monthly withdrawals, monthly rebalancing, real returns, zero fees and taxes.

| allocation   |   worst % |   5th pct % |   median % |   95th pct % |   best % |   4% fails, share of starts % |
|:-------------|----------:|------------:|-----------:|-------------:|---------:|------------------------------:|
| 100/0        |      3.08 |        4.31 |       7.36 |        11.88 |    15.4  |                          2.24 |
| 75/25        |      3.78 |        4.33 |       6.71 |        10.29 |    12.89 |                          2.04 |
| 60/40        |      3.73 |        4.23 |       6.26 |         9.74 |    12.23 |                          3.13 |
| 50/50        |      3.67 |        4.12 |       5.91 |         9.54 |    11.81 |                          3.67 |
| 25/75        |      3.48 |        3.7  |       4.81 |         8.93 |    10.74 |                         17.21 |
| 0/100        |      2.4  |        2.8  |       4.02 |         8.38 |    10.11 |                         49.46 |

Each row is 1,470 overlapping start dates drawn from **5 non-overlapping 30-year windows** (294 overlapping windows per independent one). The percentiles above describe the historical record's shape. They are not a sampling distribution and a confidence interval must not be built from them; that is track 9's job.

## What the table says

**The worst case is not the all-equity portfolio.** 100/0 has the lowest floor (3.08%) and the highest median. Bond-heavy portfolios have a higher floor than all-equity but a much lower ceiling, and 0/100 fails a 4% withdrawal in roughly half of all historical start dates. The floor is maximized somewhere in the 75/25 to 60/40 range, which is where the conventional advice sits, and that is a point in the conventional advice's favor.

**The bad cohorts are not the ones people expect.** The worst 30-year retirements in the US record did not start at the 1929 peak. They started in the mid-1960s, when a decade of high inflation ate a fixed real withdrawal from both sleeves at once. 1929 retirees were rescued by deflation and then by a long recovery; 1966 retirees were not.

|   decade |   worst 60/40 SWR in decade, % |
|---------:|-------------------------------:|
|     1960 |                           3.73 |
|     1900 |                           4.16 |
|     1910 |                           4.22 |
|     1970 |                           4.27 |
|     1920 |                           4.3  |
|     1930 |                           4.38 |
|     1890 |                           4.55 |
|     1950 |                           4.65 |
|     1940 |                           5.25 |
|     1880 |                           5.85 |

Decades rather than months, because ten adjacent worst months are one bad retirement listed ten times.

## How much of this is modelling choice

Shift in the 60/40 result, in percentage points, from changing one assumption:

| choice                          |   worst_shift_pp |   median_shift_pp |
|:--------------------------------|-----------------:|------------------:|
| withdraw annually, not monthly  |           -0.057 |            -0.12  |
| rebalance annually, not monthly |            0.028 |             0.121 |
| never rebalance                 |           -0.06  |             0.229 |
| restrict to 1915 onward         |           -0     |             0.374 |
| 20-year horizon                 |            0.809 |             1.626 |
| 40-year horizon                 |           -0.262 |            -1.039 |

Two things worth noticing. First, the withdrawal-timing convention moves the worst case by less than a tenth of a percentage point, so the common complaint that these studies are sensitive to it is not supported here. Second, **never rebalancing raises the median and lowers the worst case**, which is the cleanest possible statement of what rebalancing actually does: it is a risk control, not a return enhancer. Track 5 tests that directly.

The horizon matters far more than any of it. A 40-year retirement is a different question from a 30-year one and the 4% rule was never an answer to it.

## The same question asked outside the United States

The 4% rule is a US finding quoted as a general one. The annual layer lets us ask the same question of 16 countries at 60/40, 30-year horizon, annual withdrawals.

| country   |   windows |   worst % |   25th pct % |   median % |   worst start |   4% fails, share of starts % |
|:----------|----------:|----------:|-------------:|-----------:|--------------:|------------------------------:|
| FRA       |       116 |      0.32 |         1.69 |       2.62 |          1943 |                         68.1  |
| PRT       |       116 |      0.43 |         1.54 |       4.07 |          1974 |                         49.14 |
| DEU       |        82 |      0.49 |         3.89 |       5.99 |          1914 |                         25.61 |
| ITA       |       116 |      1.06 |         2.23 |       3.31 |          1942 |                         56.9  |
| FIN       |        91 |      1.44 |         2.29 |       5.32 |          1912 |                         40.66 |
| ESP       |        54 |      1.74 |         2.68 |       3.73 |          1974 |                         57.41 |
| SWE       |       116 |      2.32 |         4.56 |       5.66 |          1913 |                         18.97 |
| BEL       |        81 |      2.44 |         3.82 |       4.76 |          1937 |                         32.1  |
| NOR       |       106 |      2.6  |         3.19 |       3.71 |          1912 |                         57.55 |
| GBR       |       116 |      2.93 |         4.01 |       5.03 |          1937 |                         25    |
| CHE       |        71 |      3.19 |         4.69 |       5.73 |          1962 |                          8.45 |
| NLD       |        87 |      3.24 |         3.93 |       4.98 |          1910 |                         29.89 |
| AUS       |        87 |      3.33 |         4.32 |       5.81 |          1970 |                         12.64 |
| USA       |       115 |      3.75 |         4.89 |       6.05 |          1966 |                          3.48 |
| JPN       |        70 |      3.93 |         5.77 |       6.59 |          1897 |                          1.43 |
| DNK       |        84 |      4    |         4.78 |       5.65 |          1917 |                          0    |

**The US ranks 3 of 16 on the worst case.** Its floor of 3.75% is half again the median country's 2.52%. At this baseline a 4% withdrawal failed at least once in 15 of 16 countries, a count whose range across 400 analyst configurations is in [the headline attack](headline_attack.md). A French retiree starting in 1943 could have sustained about a third of one percent.

This does not mean the US result is wrong. It means the 4% rule is a statement about the country that won the century, and it was derived by looking only at that country. If you want it to be a statement about equity portfolios in general, the historical record does not support it.

### And this table is too kind to the worst cases

A 30-year window spanning a hole in the data is not a 30-year window, so those windows are dropped rather than bridged. The holes are the wars:

| country   | missing   |   usable |   dropped |
|:----------|:----------|---------:|----------:|
| BEL       | 1914-1919 |       81 |        29 |
| DEU       | 1944-1948 |       82 |        29 |
| ESP       | 1937-1940 |       54 |        29 |
| DNK       | 1915-1915 |       84 |        29 |
| JPN       | 1946-1947 |       70 |        29 |
| CHE       | 1915-1915 |       71 |        15 |

Germany loses 1944-1948 and Japan loses 1946-1947, which removes precisely the 30-year retirements that went worst in those countries. Japan's floor above reads as the second best in the table, which is an artifact of the missing years and not a fact about Japan. Every international number here should be read as an upper bound.

## Limits of this result

- **Five independent windows.** Everything above rests on roughly five non-overlapping 30-year US histories. Track 9 re-runs this under a block bootstrap; treat the percentiles as provisional until it does.
- **The monthly headline is US only.** The international section above uses the annual layer, which is coarser and ends in 2015. The two are not directly comparable to each other beyond the sign of the result.
- **The international comparison omits the worst episodes**, because the data for Germany and Japan stops during the years the disaster happened.
- **No fees, no taxes.** Every number is an upper bound. A 50 bps fee is roughly a 50 bps reduction in the sustainable rate.
- **Success is defined as not hitting zero.** Ending a 30-year retirement with one dollar counts. Nobody would describe that outcome as a success.
- **Fixed real spending is not how people behave.** Retirees cut spending in bad markets. A rule that permits any flexibility at all sustains more than these numbers, and the whole failure mode this track measures is partly an artifact of assuming none.

## Reproduce

```
luckycentury swr
```

![Safe withdrawal rate by start year](figures/track2_swr_by_start_year.png)
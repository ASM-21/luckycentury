# Track 6: pay down the mortgage, or invest the difference?

**Prepaying a mortgage is a guaranteed return at the loan's rate; investing the same money is not, so the two cannot be ranked on averages.** With that said first: investing an extra 20% of the payment in a 60/40 portfolio ended ahead of prepaying in 62% of US start months over 10 years (median +0.14 per dollar of extra payment). When it lost, it lost 0.20 per dollar on average, and on a loan taken in October 1981 it lost 0.67.

Over the full 30-year term, investing ended ahead in only 38% of start months, but that figure covers loans started from 1971 to 1993 and rests on **1 non-overlapping 30-year history**. It is one story, the disinflation of the 1980s, told 268 times. The 10-year figures rest on 5 non-overlapping windows.

**Taxes move the answer toward investing.** With a 24% mortgage interest deduction and 15% capital gains tax, investing ended ahead in 55% of 30-year start months instead of 38%, and in 72% of 10-year ones. The deduction cuts the effective cost of the debt, so it favours keeping the loan. Most households no longer itemise, which is why the pre-tax case is the base.

**What it depends on is when the loan started, and the full-term record splits cleanly.** Every 30-year loan started through 1978 favoured investing; every one started from 1980 on favoured prepaying. The 1970s borrowers locked rates that the inflation of the next decade made cheap; the 1980s borrowers locked 12% to 18% for the life of the loan. At the 10-year horizon the pattern is different again: loans from the 1990s favoured prepaying, because their windows ended in the bear markets of 2000 to 2009.

**The risk-adjusted view.** The riskless way to earn something like the prepayment return is to hold Treasuries. At origination the mortgage rate exceeded the 10-year Treasury yield in every month of the sample, by 0.53 pp at the narrowest and 1.64 pp at the median. Investing the extra in bills instead beat prepaying in 13% of 10-year start months, all of them loans started from 1971 to 1977, whose fixed rate was overtaken by the bill rates of 1979 to 1981. For a household that wants a guaranteed return, prepaying beat the guaranteed alternatives on offer outside the 1970s.

**What track 9 adds** (`reports/track9_later_tracks.md`). None of the shares above is pinned down. Under a block bootstrap the 10-year share where investing won could be well under or well over one half, and so could the full-term shares, with or without taxes. What survives is the riskless comparison: prepaying beat bills in most start months, which follows from the mortgage rate sitting above the bill rate. The full-term split by decade is one history and cannot be resampled, because it was decided by the decade of falling rates after 1981.

![track 6](figures/track6_mortgage.png)

## Method

Two households take the same 30-year fixed loan at the average Freddie Mac rate of their start month and spend the same amount every month: the scheduled payment plus an extra 20% of it. One invests the extra. The other prepays, and once its loan is gone it invests the whole freed payment, so neither household ever holds idle money. At the horizon each one's net worth is its portfolio less what it still owes. The gap is expressed per dollar of extra payment made over the horizon, in nominal dollars. Payments and contributions happen at the end of each month. No refinancing, no fees, no points.

Investments use Shiller's nominal US equity and 10-year bond returns, rebalanced monthly. The mortgage series is FRED's MORTGAGE30US, which starts in April 1971; nothing before it is backfilled. Returns run to June 2023, so the last full-term loan started in mid-1993.

## Results

### By horizon, with and without taxes

|   horizon, years | taxes                    |   start months |   independent |   investing ahead, % |   median gap per extra $ |   worst gap per extra $ |   mean loss when investing lost |
|-----------------:|:-------------------------|---------------:|--------------:|---------------------:|-------------------------:|------------------------:|--------------------------------:|
|               10 | none                     |            508 |             5 |                   62 |                     0.14 |                   -0.67 |                           -0.2  |
|               20 | none                     |            388 |             2 |                   38 |                    -0.2  |                   -2.43 |                           -0.62 |
|               30 | none                     |            268 |             1 |                   38 |                    -0.95 |                   -3.52 |                           -1.48 |
|               10 | 24% deduction, 15% gains |            508 |             5 |                   72 |                     0.19 |                   -0.39 |                           -0.11 |
|               20 | 24% deduction, 15% gains |            388 |             2 |                   67 |                     0.17 |                   -0.83 |                           -0.27 |
|               30 | 24% deduction, 15% gains |            268 |             1 |                   55 |                     0.15 |                   -1.37 |                           -0.42 |

### By size of the extra payment

|   horizon, years |   extra, % of payment |   start months |   independent |   investing ahead, % |   median gap per extra $ |   worst gap per extra $ |   mean loss when investing lost |
|-----------------:|----------------------:|---------------:|--------------:|---------------------:|-------------------------:|------------------------:|--------------------------------:|
|               10 |                    10 |            508 |             5 |                   62 |                     0.14 |                   -0.67 |                           -0.2  |
|               10 |                    20 |            508 |             5 |                   62 |                     0.14 |                   -0.67 |                           -0.2  |
|               10 |                    50 |            508 |             5 |                   62 |                     0.14 |                   -0.48 |                           -0.18 |
|               30 |                    10 |            268 |             1 |                   39 |                    -1.12 |                   -5.61 |                           -2.37 |
|               30 |                    20 |            268 |             1 |                   38 |                    -0.95 |                   -3.52 |                           -1.48 |
|               30 |                    50 |            268 |             1 |                   43 |                    -0.23 |                   -1.73 |                           -0.66 |

### By what the investing arm holds

|   horizon, years | invested in   |   start months |   independent |   investing ahead, % |   median gap per extra $ |   worst gap per extra $ |   mean loss when investing lost |
|-----------------:|:--------------|---------------:|--------------:|---------------------:|-------------------------:|------------------------:|--------------------------------:|
|               10 | 60/40         |            508 |             5 |                   62 |                     0.14 |                   -0.67 |                           -0.2  |
|               10 | 100/0         |            508 |             5 |                   65 |                     0.3  |                   -0.73 |                           -0.23 |
|               10 | bills         |            508 |             5 |                   13 |                    -0.33 |                   -1.4  |                           -0.4  |
|               30 | 60/40         |            268 |             1 |                   38 |                    -0.95 |                   -3.52 |                           -1.48 |
|               30 | 100/0         |            268 |             1 |                   43 |                    -0.53 |                   -2.69 |                           -1.39 |
|               30 | bills         |            268 |             1 |                    0 |                    -1.62 |                   -3.59 |                           -1.61 |

### By decade the loan started, 10-year horizon

|   decade |   starts |   mean rate, % |   investing ahead, % |   median gap per extra $ |   60/40 minus mortgage rate, pp/yr |
|---------:|---------:|---------------:|---------------------:|-------------------------:|-----------------------------------:|
|     1970 |      105 |           8.9  |                   84 |                     0.36 |                               2.67 |
|     1980 |      120 |          12.7  |                   51 |                     0.01 |                               1.4  |
|     1990 |      120 |           8.12 |                   28 |                    -0.12 |                               1.33 |
|     2000 |      120 |           6.29 |                   74 |                     0.13 |                               0.69 |
|     2010 |       43 |           4.18 |                  100 |                     0.38 |                               5.2  |

### By decade the loan started, full 30-year term

|   decade |   starts |   mean rate, % |   investing ahead, % |   median gap per extra $ |   60/40 minus mortgage rate, pp/yr |
|---------:|---------:|---------------:|---------------------:|-------------------------:|-----------------------------------:|
|     1970 |      105 |           8.9  |                   98 |                     2.91 |                               2.37 |
|     1980 |      120 |          12.7  |                    0 |                    -1.53 |                              -2.56 |
|     1990 |       43 |           8.98 |                    0 |                    -1.26 |                              -0.18 |

## Limits

- One independent full-term history and five 10-year ones, all from a period with one great inflation and one long disinflation. Every rate below the 1971 start is out of sample.
- No refinancing. Real households refinanced the 1980s loans that look worst for investing here, which would have shrunk the prepayment advantage those cohorts show.
- The tax sensitivity taxes gains only at the horizon. Annual tax on bond interest and dividends would lower the investing arm, so the taxed case flatters investing.
- Track 9's bootstrap is not applied. The mortgage rate is not a return series that can be resampled without changing what the loans cost, and with one independent full-term window a resampled interval would describe the model, not the data.
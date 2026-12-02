# Track 9, continued: how much of tracks 4, 6 and 8 survives

**9 of 11 claims are not supported.** 5 of the 5 claims that something happened "in most" or "fewer than half" of the windows in tracks 6 and 8 fail the block bootstrap, with intervals 50 to 71 points wide, because each share rests on 1 to 7 non-overlapping windows.

What survives: holding bills beats prepaying in fewer than half of 10-year start months (real but mechanical, not evidence about markets); US equities out-return the basket in about half of 20-year windows (survives).

Track 4's finding that a single-month shuffle understates sequence risk is on the boundary here: history's ordering effect sits at the 97.5th percentile of this coarser iid null, against a pre-set bar of the 97.5th. Track 4's own null, which uses every window and more shuffles, puts it beyond every null record. Read it as likely, not established.

Claims that failed are rewritten in place in the track reports, FINDINGS.md and the README, with the earlier wording kept as a quoted correction.

## Verdicts

|   track | claim                                                                                   |   observed | interval        | verdict                                         |
|--------:|:----------------------------------------------------------------------------------------|-----------:|:----------------|:------------------------------------------------|
|       4 | the order of returns accounts for most of the variance in 30-year safe withdrawal rates |      0.588 | [0.242, 0.739]  | not supported                                   |
|       4 | the first 10 years explain most of the ordering effect                                  |      0.756 | [0.473, 0.798]  | not supported                                   |
|       4 | a single-month shuffle understates the ordering effect                                  |      0.005 | [-0.001, 0.007] | not supported                                   |
|       6 | investing the extra beats prepaying in most 10-year start months                        |      0.62  | [0.341, 0.858]  | not supported                                   |
|       6 | investing the extra beats prepaying in fewer than half of full-term loans               |      0.384 | [0.224, 0.929]  | not supported                                   |
|       6 | with the tax sensitivity, investing beats prepaying in most full-term loans             |      0.552 | [0.328, 0.989]  | not supported                                   |
|       6 | holding bills beats prepaying in fewer than half of 10-year start months                |      0.134 | [0.055, 0.274]  | real but mechanical, not evidence about markets |
|       8 | 40% abroad raises the Sharpe ratio in most 20-year windows                              |      0.824 | [0.440, 0.944]  | not supported                                   |
|       8 | the median 20-year Sharpe gain from 40% abroad is positive                              |      0.053 | [-0.020, 0.103] | not supported                                   |
|       8 | without Germany and Japan, 40% abroad raises the Sharpe ratio in most 20-year windows   |      0.6   | [0.272, 0.880]  | not supported                                   |
|       8 | US equities out-return the basket in about half of 20-year windows                      |      0.52  | [0.168, 0.824]  | survives                                        |

- **the order of returns accounts for most of the variance in 30-year safe withdrawal rates** (track 4): not supported. The interval runs from 24% to 74%, and the iid null centres on 47%. Order matters a great deal, but how much of the variance it carries is not pinned to a figure like 60%: one history of five independent windows cannot say whether it is a quarter or two thirds. Ordering carries as much in a memoryless market, because it is the arithmetic of withdrawing a fixed amount from a volatile portfolio.
- **the first 10 years explain most of the ordering effect** (track 4): not supported. The interval runs from 47% to 80%, so the first decade's share is not established to be a majority.
- **a single-month shuffle understates the ordering effect** (track 4): not supported. History's excess sits at the 97.5th percentile of the iid null, not above the pre-set 97.5th, so on this coarser test a memoryless market produces it about as often as the bar allows. Track 4's own null, with every window and more shuffles, found it beyond every null record; the two tests together make it likely, not established.
- **investing the extra beats prepaying in most 10-year start months** (track 6): not supported. The interval runs from 34% to 86%. With 5 non-overlapping 10-year windows, investing winning more often than not is not established; nor is its median gain (interval -0.15 to +0.39 per extra dollar).
- **investing the extra beats prepaying in fewer than half of full-term loans** (track 6): not supported. The interval runs from 22% to 93%, centred on 68%. The bootstrap joins each start month's rate to returns from other decades, so this interval measures how little one history pins down the share, not whether the split by decade was chance.
- **with the tax sensitivity, investing beats prepaying in most full-term loans** (track 6): not supported. The interval runs from 33% to 99%. The bootstrap joins each start month's rate to returns from other decades, so this interval measures how little one history pins down the share, not whether the split by decade was chance.
- **holding bills beats prepaying in fewer than half of 10-year start months** (track 6): real but mechanical, not evidence about markets. The interval runs from 6% to 27%, and the iid null (13% to 20%) agrees: the mortgage rate sits above the bill rate in almost every month, so prepaying beats the riskless alternative by arithmetic.
- **40% abroad raises the Sharpe ratio in most 20-year windows** (track 8): not supported. The interval runs from 44% to 94%. With 7 non-overlapping 20-year windows, the share of windows in which diversifying helped is not pinned down, and the history cannot rule out that it helped in fewer than half.
- **the median 20-year Sharpe gain from 40% abroad is positive** (track 8): not supported. The interval runs from -0.020 to +0.103 and contains zero.
- **without Germany and Japan, 40% abroad raises the Sharpe ratio in most 20-year windows** (track 8): not supported. The interval runs from 27% to 88%.
- **US equities out-return the basket in about half of 20-year windows** (track 8): survives. The interval runs from 17% to 82% and contains one half.

## Method

- **Block bootstrap:** stationary bootstrap, 400 replicates, mean block by the n^(1/3) rule: track 4 12 months of 1829, track 6 9 months of 627, track 8 5 years of 144. 95% intervals. Rows are resampled whole, so each period keeps its own assets, inflation and, for track 6, its own mortgage rate.
- **IID null:** the same with block length 1.
- **Track 4** is computed on every 12th 30-year window with 20 shuffles each, so its observed values differ slightly from the track 4 report, which uses every window. Verdicts compare like with like.
- **Track 6's full-term rows** cannot be tested this way: a resampled history joins a loan's rate to returns from other decades, and the full-term record was decided by the decade of falling rates after 1981. Their intervals show how little one history pins down the share; they do not show that the split by decade was chance.
- **Verdict rules** are fixed in `src/luckycentury/tracks/falsification/later.py`: a "most" claim needs the whole interval above one half, a "fewer than half" claim the whole interval below, and a claim is mechanical when the iid null agrees.

## Every interval

| track                   | statistic       |   observed | 95% interval    |   iid null median | iid null interval   |
|:------------------------|:----------------|-----------:|:----------------|------------------:|:--------------------|
| 4                       | ordering_share  |      0.588 | [0.242, 0.739]  |             0.474 | [0.249, 0.780]      |
| 4                       | early_r2_10y    |      0.756 | [0.473, 0.798]  |             0.663 | [0.410, 0.804]      |
| 4                       | ordering_excess |      0.005 | [-0.001, 0.007] |             0     | [-0.002, 0.004]     |
| 6                       | win_10y         |      0.62  | [0.341, 0.858]  |             0.625 | [0.399, 0.811]      |
| 6                       | median_gap_10y  |      0.138 | [-0.151, 0.389] |             0.123 | [-0.094, 0.337]     |
| 6                       | win_30y         |      0.384 | [0.224, 0.929]  |             0.67  | [0.328, 0.873]      |
| 6                       | win_30y_taxed   |      0.552 | [0.328, 0.989]  |             0.847 | [0.496, 0.959]      |
| 6                       | bills_win_10y   |      0.134 | [0.055, 0.274]  |             0.167 | [0.130, 0.203]      |
| 8                       | better_20y      |      0.824 | [0.440, 0.944]  |             0.704 | [0.408, 0.960]      |
| 8                       | median_gain_20y |      0.053 | [-0.020, 0.103] |             0.048 | [-0.023, 0.116]     |
| 8                       | home_won_20y    |      0.52  | [0.168, 0.824]  |             0.492 | [0.208, 0.848]      |
| 8                       | better_30y      |      0.93  | [0.408, 1.000]  |             0.757 | [0.355, 1.000]      |
| 8, ex Germany and Japan | better_20y      |      0.6   | [0.272, 0.880]  |             0.552 | [0.216, 0.864]      |
| 8, ex Germany and Japan | median_gain_20y |      0.018 | [-0.042, 0.062] |             0.008 | [-0.055, 0.075]     |
| 8, ex Germany and Japan | home_won_20y    |      0.736 | [0.368, 0.944]  |             0.672 | [0.360, 0.928]      |
| 8, ex Germany and Japan | better_30y      |      0.617 | [0.173, 0.940]  |             0.557 | [0.147, 0.957]      |

## On CRSP month-end returns

Track 8 uses JST, which has no second basis here; its local-currency rows in the track 8 report are the nearest sensitivity.

| statistic                                  |   Shiller |   CRSP month-end |
|:-------------------------------------------|----------:|-----------------:|
| ordering share, track 4                    |     0.588 |            0.642 |
| first-10-year R², track 4                  |     0.756 |            0.776 |
| investing ahead, 10 years, track 6         |     0.62  |            0.659 |
| investing ahead, full term, track 6        |     0.384 |            0.429 |
| investing ahead, full term, taxed, track 6 |     0.552 |            0.843 |

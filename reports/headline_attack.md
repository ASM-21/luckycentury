# The headline, attacked

> Claim under attack: at a 60/40 allocation over 30 years, a 4% withdrawal failed at least once in 15 of 16 countries.

That count rests on six choices made once: a 60/40 allocation, a 30-year horizon, a 4% threshold, long government bonds as the fixed-income sleeve, dropping windows that span a hole in the data, and the "failed at least once" criterion. This report varies every one of them and records what happened, including where the claim breaks.

## Verdict

**The direction survives. The precise count does not.** A majority of countries failed in 95.2% of 400 configurations, and the failing share ranged from 37.5% to 100%. Under a block bootstrap the expected number of failing countries is 14.0, with a 95% range of 12 to 16. The US sat in the top quartile of all countries in 100% of configurations, never ranking worse than 4th, and failed 4% in only 42% of them.

"15 of 16" should not be quoted without that range. The one surviving country at baseline, Denmark, clears 4% at 4.003%, by less than half a basis point, so the difference between 15 and 16 is noise.

The most robust statement in this repository is therefore the one about the US, not the one about the world: **the US floor is near the top of the international distribution under every analyst choice tested.**

## One choice at a time

Each row changes one choice and holds the rest at baseline.

| choice        | value       | is_baseline   |   n_fail |   n_eligible | us_fails   |   us_rank |   median floor % |
|:--------------|:------------|:--------------|---------:|-------------:|:-----------|----------:|-----------------:|
| equity_weight | 1.0         | False         |       16 |           16 | True       |         1 |             1.98 |
| equity_weight | 0.75        | False         |       16 |           16 | True       |         2 |             2.38 |
| equity_weight | 0.6         | True          |       15 |           16 | True       |         3 |             2.52 |
| equity_weight | 0.5         | False         |       16 |           16 | True       |         3 |             2.53 |
| equity_weight | 0.25        | False         |       16 |           16 | True       |         3 |             2.32 |
| horizon       | 20          | False         |       11 |           16 | False      |         2 |             3.17 |
| horizon       | 25          | False         |       14 |           16 | False      |         2 |             2.76 |
| horizon       | 30          | True          |       15 |           16 | True       |         3 |             2.52 |
| horizon       | 35          | False         |       16 |           16 | True       |         3 |             2.32 |
| horizon       | 40          | False         |       15 |           15 | True       |         2 |             2.23 |
| threshold     | 0.03        | False         |       10 |           16 | False      |         3 |             2.52 |
| threshold     | 0.035       | False         |       13 |           16 | False      |         3 |             2.52 |
| threshold     | 0.04        | True          |       15 |           16 | True       |         3 |             2.52 |
| threshold     | 0.045       | False         |       16 |           16 | True       |         3 |             2.52 |
| fixed_income  | long_bond   | True          |       15 |           16 | True       |         3 |             2.52 |
| fixed_income  | bills       | False         |       13 |           16 | False      |         1 |             2.76 |
| gap_rule      | drop        | True          |       15 |           16 | True       |         3 |             2.52 |
| gap_rule      | bridge_zero | False         |       15 |           16 | True       |         2 |             2.38 |

## Where the claim breaks

A majority fails in all but 19 of 400 configurations. Every one of the exceptions combines a short retirement (20 or 25 years) with a low threshold (3% or 3.5%):

|   equity_weight |   horizon | fixed_income   | gap_rule    |   threshold |   n_fail |   n_eligible |
|----------------:|----------:|:---------------|:------------|------------:|---------:|-------------:|
|            0.75 |        20 | long_bond      | drop        |       0.03  |        7 |           16 |
|            0.75 |        20 | long_bond      | bridge_zero |       0.03  |        8 |           16 |
|            0.75 |        20 | bills          | drop        |       0.03  |        8 |           16 |
|            0.6  |        20 | long_bond      | drop        |       0.03  |        7 |           16 |
|            0.6  |        20 | long_bond      | bridge_zero |       0.03  |        8 |           16 |
|            0.6  |        20 | bills          | drop        |       0.03  |        7 |           16 |
|            0.6  |        20 | bills          | drop        |       0.035 |        8 |           16 |
|            0.6  |        20 | bills          | bridge_zero |       0.03  |        8 |           16 |
|            0.6  |        25 | bills          | drop        |       0.03  |        7 |           16 |
|            0.5  |        20 | long_bond      | drop        |       0.03  |        6 |           16 |
|            0.5  |        20 | long_bond      | bridge_zero |       0.03  |        7 |           16 |
|            0.5  |        20 | bills          | drop        |       0.03  |        7 |           16 |
|            0.5  |        20 | bills          | drop        |       0.035 |        8 |           16 |
|            0.5  |        20 | bills          | bridge_zero |       0.03  |        8 |           16 |
|            0.5  |        25 | bills          | drop        |       0.03  |        7 |           16 |
|            0.25 |        20 | long_bond      | drop        |       0.03  |        8 |           16 |
|            0.25 |        20 | bills          | drop        |       0.03  |        7 |           16 |
|            0.25 |        20 | bills          | bridge_zero |       0.03  |        8 |           16 |
|            0.25 |        25 | bills          | drop        |       0.03  |        8 |           16 |

Scope condition, stated plainly: the claim is about retirements of 30 years or more, or withdrawal rates of 3.5% or more. A 20-year retirement drawing 3% would have survived in roughly half the countries.

## Resampled

Stationary block bootstrap of each country's longest contiguous run, mean block `round(n^(1/3))` years. `p_fail` is the share of resampled histories that contain at least one failing 30-year window.

| country   |   years |   block |   observed_floor | observed_fails   |   p_fail |   floor_ci_low |   floor_ci_high |
|:----------|--------:|--------:|-----------------:|:-----------------|---------:|---------------:|----------------:|
| AUS       |     116 |       5 |             3.33 | True             |     0.78 |           1.77 |            5.3  |
| BEL       |      96 |       5 |             2.44 | True             |     0.95 |           1.26 |            4.44 |
| CHE       |     100 |       5 |             3.19 | True             |     0.83 |           1.77 |            4.69 |
| DEU       |      73 |       4 |             0.49 | True             |     0.88 |           0.08 |            5.19 |
| DNK       |     100 |       5 |             4    | False            |     0.62 |           2.36 |            5.46 |
| ESP       |      75 |       4 |             1.74 | True             |     0.92 |           0.6  |            4.66 |
| FIN       |     120 |       5 |             1.44 | True             |     0.97 |           0.3  |            4.07 |
| FRA       |     145 |       5 |             0.32 | True             |     1    |           0.08 |            2.69 |
| GBR       |     145 |       5 |             2.93 | True             |     0.95 |           1.35 |            4.4  |
| ITA       |     145 |       5 |             1.06 | True             |     0.99 |           0.18 |            3.3  |
| JPN       |      68 |       4 |             4.6  | False            |     0.6  |           2.3  |            6.29 |
| NLD       |     116 |       5 |             3.24 | True             |     0.95 |           1.86 |            4.21 |
| NOR       |     135 |       5 |             2.6  | True             |     0.96 |           1.22 |            4.13 |
| PRT       |     145 |       5 |             0.43 | True             |     0.99 |           0.1  |            3.35 |
| SWE       |     145 |       5 |             2.32 | True             |     0.83 |           0.98 |            4.87 |
| USA       |     144 |       5 |             3.75 | True             |     0.8  |           2.2  |            4.78 |

Countries are resampled independently. World wars hit many countries in the same years, so independent resampling understates how often failures cluster; the true range on the count is probably wider at the top than shown.

## Choices whose sweep is vacuous

The gap-handling rule can only matter for a country with missing years. Six countries have them (Belgium, Denmark, Germany, Japan, Spain, Switzerland). For the other ten, sweeping the rule changes nothing, and those rows are not counted as evidence that the claim is robust to gap handling. For the six it can affect, bridging missing years with a zero real return is still optimistic: the missing years are wars and currency reforms. It does settle one question: Denmark, the only country to survive at baseline, keeps exactly the same floor when its 1915 gap is bridged, so its survival is not an artifact of the dropped windows.

## Independent units

A country enters the count only if its contiguous history holds at least 2 non-overlapping windows at the horizon tested. Otherwise the analysis refuses to score it. At the 40-year horizon with gaps dropped this excludes one country (ESP), which is why that row reads 15 rather than 16; bridging its gap restores it.

## Reproduce

```
luckycentury attack
```
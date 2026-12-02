# What the literature already knew

This search was run **after** the results existed, to find out whether they were
already known. It was. Most of what this repository measures had been noticed
before, and the honest contribution is a measured replication on independent
data with its analyst choices and sampling uncertainty exposed, not a discovery.
This file records what was searched, what was found, and what each finding
changed.

## How the search was done

September 2026, web search over papers, journal pages and practitioner
research, with these queries: the 4% rule internationally; safe withdrawal
rates across developed markets with a block bootstrap; a closed form for the
maximum constant withdrawal; the rebalancing or diversification return under
iid returns and mean reversion; Bengen's worst historical cohort; and the
small-sample problem of overlapping retirement cohorts. There is no regulatory
record for this topic, so none was searched.

November 2026, for tracks 3 and 7 after their results existed: lump-sum
investing against dollar-cost averaging, the theoretical suboptimality of DCA,
and historical tests of buying the dip against regular investing.

## What was found, and what it changed

| This repository's result | Already known from | What that changed here |
| --- | --- | --- |
| A 4% withdrawal failed at least once in most developed countries | **Pfau (2010)**: with Dimson-Marsh-Staunton data for 17 countries, 1900-2008, a 50/50 portfolio failed at some point in all 17, and only 4 of 17 cleared 4% even with a perfect-foresight allocation | The headline went from a finding to a **replication**. What this repository adds is narrower: a different dataset (JST release 4, 1870-2015), a 400-configuration sweep of the analyst choices behind the count, a per-country block bootstrap of the "failed at least once" statistic, and an explicit account of the windows lost to wartime gaps in JST. |
| Bootstrapping historical returns changes the safe rate | **Anarkulova, Cederburg, O'Doherty and Sias (2025)**: 38 developed countries, stationary block bootstrap with a 10-year mean block, a 5%-failure safe rate of 2.26% | Block-bootstrapping withdrawal studies is established practice. This repository's use is different in purpose, not method: it puts an interval around the *historical* US worst case, [2.07%, 4.67%], rather than simulating forward-looking failure probabilities. |
| The maximum withdrawal has a closed form | **Suarez, Suarez and Walz (2015)**: the "perfect withdrawal amount", the PMT formula rederived for time-varying returns | The formula was not new. Earlier versions of this repository presented it as a derivation of its own. It is theirs. What is added here is only an implementation detail: evaluating it for every start date at once with prefix sums, which is what makes a bootstrap over 1,470 windows cheap. |
| The worst US cohort retired in the mid-1960s, not in 1929 | **Bengen (1994)**; the Trinity study, **Cooley, Hubbard and Walz (1998)**, found long corporate bonds pushed 1965-66 slightly below 4% while Bengen's intermediate governments kept it at about 4.15% | Confirms the result and explains why the US lands on either side of 4% depending on the bond series. The headline sweep finds the US fails 4% in 42% of configurations, which is this same sensitivity measured. |
| Overlapping cohorts give far fewer independent observations than they appear to | **Jeske (2016)**, Early Retirement Now, part 3 of the safe withdrawal series | Known in practitioner writing. This repository measures it for its own sample (5 non-overlapping 30-year windows out of 1,470 overlapping) and makes it a field every distribution must report. |
| Rebalancing's return effects appear with no serial correlation at all | **Fernholz and Shay (1982)**, **Booth and Fama (1992)**, **Willenbrock (2011)**: a rebalanced portfolio of iid assets out-grows buy-and-hold, the "diversification return". **Hayley, Cuthbertson, Nitzsche and Hayley (2016)** separate rebalancing returns from diversification returns and warn that infinite-horizon advantages mislead over finite horizons | Track 5 and track 9 are a measured demonstration of this known result on 150 years of US data, not a new mechanism. |
| A lump sum beat 12-month DCA in about two-thirds of start months | **Vanguard (2012)**, "Dollar-cost averaging just means taking risk later", found lump sum ahead about two-thirds of the time, and **Vanguard (2023)** repeated it. **Constantinides (1979)** argued that DCA is suboptimal as an investment policy on an a priori basis | Track 3 is a **replication** of the Vanguard result on a longer US record (from 1871). What it adds: crediting the waiting cash with the bill return, which shrinks the gap by about 30%; a same-spread static mix as the benchmark for DCA's lower risk; and a bootstrap and iid null showing the average cost is the equity premium. |
| DCA overpays for its lower risk compared with a static mix | The Constantinides argument points that way | **Not settled here.** The full-record point estimate points that way, but track 9's interval contains zero and the gap nearly vanishes on the 1926+ bases. The claim was withdrawn. |
| Buying the dip trailed staying invested | **Maggiulli** (Of Dollars and Data, "Even God couldn't beat dollar-cost averaging") found even a perfectly timed dip-buyer usually lost to regular investing; **Bonini, Shohfi and Simaan (2024)** found buy-the-dip does not reliably raise terminal wealth and depends on start conditions | Track 7 is a **replication** of the direction. It adds a full grid of triggers and reserve sizes, the observation that the reserve size scales the bet but cannot change its odds, an iid null showing the average cost is mechanical, and an interval showing the win rate is not pinned down. Bonini et al. report possible risk-adjusted gains; track 7's better 5th percentile points the same way but has not been bootstrapped. |
| Injecting mean reversion into synthetic data *shrinks* the rebalancing bonus | In tension with **Chambers and Zdanowicz (2014)**, who argue any gain in expected value from rebalancing comes from mean reversion | **Not settled, and not a finding.** The experiment holds one-period variance fixed, which also lowers long-horizon variance and so helps buy-and-hold; that confound may explain the sign. It is computed on generated data and is kept out of FINDINGS.md by the provenance guard. |

## What the search did not settle

- Whether an interval on the historical worst case itself, as opposed to a
  forward-looking failure probability, has been published before. None was
  found, but the search was not exhaustive.
- Whether JST and DMS disagree country by country. Pfau's perfect-foresight
  table puts Denmark at 4.1%; here Denmark at 60/40 clears 4% at 4.003%. The
  two agree on the direction and it would be useful to know where they do not.
- Whether the backward sign of the synthetic positive control survives a
  normalization that holds long-horizon variance fixed instead.

## Invitation

The claims most likely to be wrong are the three above, plus the count of
failing countries, which the headline attack shows depends on the horizon and
threshold. Corrections, especially a run of `luckycentury replicate` on DMS or a
later JST release, are the most useful contribution anyone could make. See
CONTRIBUTING.md.

## References

- Anarkulova, A., Cederburg, S., O'Doherty, M. S. and Sias, R. (2025). The safe
  withdrawal rate: Evidence from a broad sample of developed markets. *Journal
  of Pension Economics and Finance* 24(3), 464-500.
- Bengen, W. P. (1994). Determining withdrawal rates using historical data.
  *Journal of Financial Planning* 7, October 1994.
- Booth, D. G. and Fama, E. F. (1992). Diversification returns and asset
  contributions. *Financial Analysts Journal* 48(3), 26-32.
- Bonini, S., Shohfi, T. and Simaan, M. (2024). Buy the dip? *European
  Financial Management*.
- Chambers, D. R. and Zdanowicz, J. S. (2014). The limitations of
  diversification return. *Journal of Portfolio Management*.
- Constantinides, G. M. (1979). A note on the suboptimality of dollar-cost
  averaging as an investment policy. *Journal of Financial and Quantitative
  Analysis* 14(2), 443-450.
- Cooley, P. L., Hubbard, C. M. and Walz, D. T. (1998). Retirement spending:
  Choosing a sustainable withdrawal rate. *AAII Journal*, February 1998.
- Fernholz, R. and Shay, B. (1982). Stochastic portfolio theory and stock
  market equilibrium. *Journal of Finance* 37(2).
- Hayley, S., Cuthbertson, K., Nitzsche, D. and Hayley, M. (2016). What does
  rebalancing really achieve? *International Journal of Finance and Economics*.
- Jeske, K. (2016). The ultimate guide to safe withdrawal rates, part 3.
  earlyretirementnow.com.
- Maggiulli, N. Even God couldn't beat dollar-cost averaging. Of Dollars and
  Data (blog).
- Pfau, W. D. (2010). An international perspective on safe withdrawal rates:
  The demise of the 4 percent rule? *Journal of Financial Planning*, December
  2010.
- Suarez, E. D., Suarez, A. and Walz, D. T. (2015). The perfect withdrawal
  amount: A methodology for creating retirement account distribution
  strategies. *Financial Services Review* 24, 331-357.
- Vanguard (2012). Dollar-cost averaging just means taking risk later.
  Vanguard research.
- Vanguard (2023). Cost averaging: Invest now or temporarily hold your cash?
  Vanguard research.
- Willenbrock, S. (2011). Diversification return, portfolio rebalancing, and
  the commodity return puzzle. *Financial Analysts Journal* 67(4), 42-49.

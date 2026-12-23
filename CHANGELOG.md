# Changelog

Superseded wording is kept in git history on purpose. `git show v1.0.0:README.md`
shows exactly what this repository used to claim before the changes below.

## Unreleased

**Fixed**

- Track 6's `prepay_years_contiguous` flag compared an index with a `range`,
  which raised a broadcast error whenever the all-prepay years had a gap (the
  case the flag exists to report) and is deprecated in pandas 4. It now returns
  False for a gap. The committed result is unchanged (the years are contiguous).
- Track 6's mortgage-minus-Treasury spread now asks `pd.concat` to sort dates
  explicitly; pandas 4 stops sorting by default. No figure changes.
- `reports/validation.md` was missing the `mortgage30us` source row that a fresh
  `luckycentury validate` writes.
- CI uses Node 24 versions of the GitHub Actions it calls.

## 1.2.0 (2026-12-04)

**Added**

- Track 4, sequence-of-returns risk (`luckycentury sequence`). The 1966
  window's 3.73% becomes 8.31% with the same months reversed; ordering accounts
  for about 60% of the variance in US safe withdrawal rates, and a
  single-month shuffle understates it.
- Track 6, prepaying a mortgage or investing the difference
  (`luckycentury mortgage`), with a new pinned source, `mortgage30us`. Investing
  won in 62% of 10-year start months; over the full term, loans through 1978
  favoured investing and loans from 1980 favoured prepaying.
- Track 8, international diversification (`luckycentury international`).
  Holding 40% abroad raised the Sharpe ratio in 82% of 20-year windows, 60%
  without Germany and Japan, and is distinguishable from zero in one era of five.
- Findings 9 to 11 in FINDINGS.md.
- Track 3, dollar-cost averaging versus a lump sum (`luckycentury dca`). A lump
  sum beat 12-month DCA in 63.7% of US start months, by 2.48% of ending wealth
  after 10 years. Idle cash earns the real bill return; leaving it at zero
  would have overstated the gap by about 30%.
- Track 7, buying the dip versus staying the course (`luckycentury dip`). At a
  20% trigger with half of each contribution held back, the dip-buyer trailed
  by 5.93% after 20 years, and every one of 21 grid cells and 168 robustness
  configurations trailed on average.
- Track 9 now attacks tracks 3 and 7. Both average costs survive the bootstrap
  and reappear in the iid null, so they are classified as mechanical. The
  dip-buyer's win rate and median gap are not supported.
- Finding 8 in FINDINGS.md, and LITERATURE.md entries for both tracks.
- Track 9 now attacks tracks 4, 6 and 8 (`luckycentury falsify-later`,
  `reports/track9_later_tracks.md`). Of 11 claims, 9 are not supported, one is
  mechanical (holding bills lost to prepaying) and one survives (US equities
  out-returned the basket in about half of 20-year windows).

**Claims withdrawn in place**

- Track 4: "ordering accounts for most of the variance in safe withdrawal
  rates" and "the first 10 years explain most of the ordering effect". The
  intervals run from 24% to 74% and 47% to 80%, and the iid null's median
  share is 47%, so the share is close to what independent returns give. The
  excess over a single-month shuffle sits exactly at the null's 97.5th
  percentile and is reported as likely, not established.
- Track 6: "investing won over 10 years more often than not" and "taxes flip
  the full-term answer". The 10-year share's interval runs from 34% to 86%;
  the full-term shares, taxed or not, straddle one half. The report heading is
  now "Taxes move the answer toward investing". Prepaying beating bills
  survives but is mechanical.
- Track 8: "40% abroad raised the Sharpe ratio in most 20-year windows",
  with and without Germany and Japan, and a positive median gain. The
  intervals run from 44% to 94% and, for the median gain, -0.02 to +0.10. The
  82% is kept as the observed share, next to its interval.

- "DCA is a worse way to hold less equity than simply holding less equity."
  The track 9 interval on DCA against a same-spread static mix contains zero.
  Kept as a quoted correction in the track 3 report; `luckycentury claims`
  fails if it appears anywhere else.

**Fixed**

- Track 9 printed the iid null's "median" using the statistic on the
  unresampled data, so the null column always equalled the observed column.
  It now reports the median of the null replicates. No verdict changed; the
  rebalancing notes now quote the true null medians (for the raw bonus,
  -0.326 pp rather than -0.097 pp).
- Track 9's note on the raw rebalancing bonus said its sign was stable under the
  block bootstrap while its verdict, correctly, said it was not. The note now
  follows the interval.

## 1.1.0 (2026-09-21)

Publication pass. Renamed from personal-finance-lab to luckycentury (briefly
`worstcohort` during preparation; that name was never published).

**Claims rescoped in place**

- "A 4% withdrawal failed at least once in 15 of 16 countries" now travels with
  its range: a majority failed in 95.2% of 400 analyst configurations, and a
  block bootstrap puts the count at 12 to 16. The one survivor, Denmark, clears
  4% by less than half a basis point. (`luckycentury attack`)
- The international result is described as a replication of Pfau (2010), not a
  discovery. The closed-form withdrawal is attributed to Suarez, Suarez and
  Walz (2015). See LITERATURE.md.
- The synthetic positive control is removed from FINDINGS.md and kept in the
  track 9 report, because findings may not cite generated results.

**Fixed**

- A fresh clone could not fetch its data. The Shiller mirror republishes
  monthly, so the pinned hash failed, and `fetch` reported the failure as a
  warning and exited 0. Every source URL is now pinned to an upstream commit,
  and a failed fetch fails the command.
- A docstring referred to a robustness module that did not exist. It now does.
- BLOCKERS and FINDINGS listed three countries with wartime gaps; there are six.
- The headline attack report used a backslash inside an f-string expression,
  which is a SyntaxError before Python 3.12. The package declares Python 3.10+
  and could not be imported on 3.10 or 3.11. Found by running the suite on 3.10
  before launch; CI would have failed on the first push.
- README now states that the repository is historical research, not financial
  advice.

**Added**

- Headline attack: 400 configurations, per-country bootstrap, independent-unit
  refusal, and a check that Denmark's survival is not an artifact of its gap.
- `luckycentury replicate`: run the headline on any CSV of country returns.
- A provenance field in the panel schema that refuses synthetic data, and
  provenance labels on every result.
- A prose guard that recomputes every quoted figure from `results/`, and fails
  on deleted caveats and on withdrawn claims outside a blockquote.
- LITERATURE.md, BLOCKERS.md, PUBLISHING.md.

## 1.0.0 (2026-08-30)

Tracks 1, 2, 5 and 9. Never published.

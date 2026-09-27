# Changelog

Superseded wording is kept in git history on purpose. `git show v1.0.0:README.md`
shows exactly what this repository used to claim before the changes below.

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

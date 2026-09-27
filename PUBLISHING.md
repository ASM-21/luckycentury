# Publishing luckycentury

Everything needed to put this repository on GitHub, in one place.

## Repository settings

- **Name:** `luckycentury`
- **Description** (138 characters, under the 160 that search results show):

  > The 4% retirement rule fails in most of 16 countries over 150 years, and its US margin is inside the noise. Bootstrapped and reproducible.

- **Topics:** `safe-withdrawal-rate` `4-percent-rule` `retirement-planning`
  `historical-returns` `block-bootstrap` `robustness-analysis` `replication`
  `falsification` `reproducible-research` `quantitative-finance`
  `personal-finance` `macrohistory` `shiller-data` `python`
- **Social preview:** upload `.github/social-preview.png` under Settings, General.
- **Website:** leave blank, or point at FINDINGS.md.

## Push

This repository was built without git credentials, so it has never been pushed.
From the unzipped folder:

```bash
git remote add origin https://github.com/ASM-21/luckycentury.git
git push -u origin main --tags
```

Commits are authored as `Andrew Morrissey <77601626+ASM-21@users.noreply.github.com>`,
the address the ASM-21 account attributes. Check with `git log --format='%an <%ae>'`
before pushing; fixing authorship after a push means rewriting public history.

## After pushing

1. Confirm CI passes on the first push (it runs fetch, tests, validate and claims).
2. Create a GitHub release from tag `v1.1.0` so Zenodo, if connected, mints a DOI.
3. Open the five first-contribution issues listed in CONTRIBUTING.md.

# Contributing to luckycentury

## First contributions

Each of these can be done without any of the blocked data in BLOCKERS.md. Each
has a file to start in and a finish line.

**1. Run the headline on a dataset that is not JST. This is the most valuable
contribution by a wide margin.** The international result rests on a single
source. A second one either strengthens it or shows where it depends on JST.

- Start in: `src/luckycentury/tracks/swr/replicate.py` (the input format is in
  its docstring).
- Do: convert Dimson-Marsh-Staunton, a later JST release, or any long-run
  country series to four columns and run `luckycentury replicate your.csv`.
- Finish line: an issue containing the output table for at least five
  countries, and the name and version of the source. No code change required.

**2. Resample countries jointly in the international bootstrap.**

- Start in: `bootstrap_failure` in `src/luckycentury/tracks/swr/robustness.py`.
- Why: countries are resampled independently now, which understates how often
  wars and depressions hit many of them at once.
- Finish line: the range on the failing-country count under joint calendar-year
  resampling is reported next to the independent one in the headline attack.

**3. Test the sign of the positive control.**

- Start in: `inject_mean_reversion` in
  `src/luckycentury/tracks/falsification/__init__.py`.
- Why: the control holds one-period variance fixed, which also lowers
  long-horizon variance and may explain why injected mean reversion shrinks the
  rebalancing bonus. See LITERATURE.md.
- Finish line: the sign reported under both normalizations.

**4. Put an interval on track 6's win rates.**

- Start in: `run` in `src/luckycentury/tracks/mortgage/__init__.py`, and the
  block bootstrap in `src/luckycentury/tracks/falsification/__init__.py`.
- Why: the 10-year and full-term shares of start months where investing beat
  prepaying rest on 5 and 1 non-overlapping windows, and have no interval yet.
- Finish line: a track 9 row for each, with the interval quoted in the track 6
  report.

## The bar for any change

A track is done when someone who disagrees with its conclusion can find the
assumption they disagree with in one file, change it, and re-run.

1. **Every quoted number comes from `results/`.** Tracks write their headline
   figures with `luckycentury.results.write`, labelled observed, resampled or
   synthetic. Register any new figure quoted in README.md or FINDINGS.md in
   `FIGURES` in `src/luckycentury/claims.py`.
2. **`luckycentury claims` must pass.** It fails on drift between prose and
   results, on a deleted caveat, and on a withdrawn claim outside a blockquote.
   When a claim is corrected, rewrite it in place and keep the old wording in a
   `>` blockquote that says why it was withdrawn.
3. **Nothing generated reaches FINDINGS.md.** Synthetic results belong in
   reports, clearly labelled.
4. **Refuse rather than degrade.** If a source cannot answer a question, the
   analysis should raise, not return a zero-width interval. Count independent
   units, not rows.
5. **Every modelling choice that could flip a sign is a named parameter**, not
   a constant inside a loop.

## Adding a data source

Add it to `src/luckycentury/registry.py` with a URL pinned to an upstream
commit, never a branch, its sha256, its licence, and whether it may be
redistributed. Write a parser in `src/luckycentury/sources/` that returns
`make_panel(...)` with an honest `provenance`.

## Running things

```
pip install -e ".[dev]"
luckycentury fetch
pytest
luckycentury claims
```

Tests skip rather than fail when a source file is not cached. Set
`LUCKYCENTURY_DATA_DIR` to change the cache location.

## Do not

- Winsorize the tails. Germany 1923 is a real observation.
- Use `nominal - inflation`. The schema rejects it.
- Commit data files. Two sources are non-commercial.

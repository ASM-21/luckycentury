# Contributing

## The bar

A track is done when someone who disagrees with its conclusion can find the
assumption they disagree with in one file, change it, and re-run.

Concretely:

1. **Every headline number is pinned by a test.** If a number appears in a
   README, a report or a figure caption, a test asserts it. Upstream mirrors
   drift; results should not move silently.
2. **Every modeling choice that could flip a sign is a named parameter**, not a
   constant inside a loop. Cash drag, tax rates, withdrawal timing, rebalancing
   thresholds.
3. **Report the sample size that matters.** Any distribution over start dates
   ships with `pfl.panel.overlap_ratio` next to it.
4. **Limitations go in NOTICE**, not in a comment. If you discover something
   about a source that would change how a result should be read, it belongs
   there the same day you find it.
5. **Findings go in FINDINGS.md as you get them**, including the ones that make
   an earlier decision look wrong. The RORE entry is the model: it records that
   a source added for independent validation turned out to provide none.

## Adding a source

Add it to `src/pfl/registry.py` with a pinned sha256, the upstream license, and
whether it may be redistributed. Write a parser in `src/pfl/sources/` that ends
by returning `make_panel(...)`. Never let a parser return a frame that has not
passed `validate_panel`.

## Running things

```
pip install -e ".[dev]"
pfl fetch
pytest
pfl validate --out reports/validation.md
```

Tests skip rather than fail when a source file is not cached, so the suite runs
offline against a warm cache.

## What not to do

- Do not winsorize the tails. Germany 1923 is a real observation and it is
  supposed to hurt.
- Do not use `nominal - inflation`. The schema will reject it.
- Do not add a source's own "real return" column to the panel. Real returns are
  derived so that a units or alignment error shows up as an inconsistency.

# What is blocked, and why

This is the one place that lists everything this repository could not do,
what was tried, and what would unblock it. Last re-tested September 2026.

## 1. Later international data (JST release 6)

- **Blocked:** the international layer is JST release 4, which ends in 2015.
  Release 6 runs to 2020.
- **Why:** the only source is macrohistory.net, which the build environment's
  network policy refuses ("Host not in allowlist", HTTP 403).
- **Tried:** GitHub repository search for `JSTdatasetR6`, `JST macrohistory R6`
  and the database's authors; web search for the file name. The one hit,
  adiyatcoto/jst-dashboard, downloads the file from macrohistory.net at run
  time and does not ship it. No PyPI package vendors it.
- **Unblocks it:** anyone with ordinary internet access. Download R6, convert
  it to the four-column format in `src/luckycentury/tracks/swr/replicate.py`,
  and run `luckycentury replicate`. That tests the headline on newer data
  without changing any code.

## 2. The wartime holes in six countries' series

- **Blocked:** JST has no bond returns for Germany 1944-48, Japan 1946-47,
  Spain 1937-40, Belgium 1914-19, Denmark 1915 or Switzerland 1915. Each gap
  removes 29 thirty-year windows from its country (15 for Switzerland), so
  every international figure is an upper bound.
- **Why:** the data does not exist in JST. Dimson-Marsh-Staunton fills these
  years, but it is proprietary and licensed commercially.
- **Tried:** the headline attack bridges the holes with a zero real return as
  a sensitivity. That is still optimistic, because the missing years are wars
  and currency reforms.
- **Unblocks it:** a licensed DMS run through `luckycentury replicate`.

## 3. A US mortgage rate series (track 6)

- **Blocked:** track 6, mortgage payoff versus investing, needs a 30-year
  mortgage rate. FRED's MORTGAGE30US is the standard series.
- **Why:** fred.stlouisfed.org is not reachable from the build environment.
- **Tried:** GitHub search for `MORTGAGE30US` and variants. The one hit,
  erichz-644/MORTGAGE30US-FORECAST, reads a local CSV that it does not ship.
  The datahub mirrors datasets/bond-yields-us-10y and datasets/house-prices-us
  were checked and contain no mortgage series.
- **Unblocks it:** any reachable copy of the series. Track 6 stays unbuilt
  until then.

## 4. Sources that were reachable and deliberately not redistributed

The repository fetches these at run time, pins each to an upstream commit and a
sha256, and never commits them:

| Source | Why it is not bundled |
| --- | --- |
| JST Macrohistory release 4 | CC-BY-NC-SA-4.0, non-commercial; incompatible with an Apache-2.0 bundle |
| Rate of Return on Everything replication file | Same licence; also numerically identical to JST, so used only as a parser check |
| Shiller `ie_data.xls` | No explicit licence upstream |
| Goyal-Welch predictor data | No explicit licence upstream |

The Case-Shiller house price mirror (datasets/house-prices-us) was reachable and
is unused because it is out of scope, not because of licensing.

## 5. Publication

- **Blocked:** this repository has no public URL yet.
- **Why:** it was built in an environment with no git credentials.
- **Unblocks it:** `git push` from a machine with access; see PUBLISHING.md.

## Not blocked, just not built

Tracks 3 (dollar-cost averaging), 4 (sequence risk), 7 (buy the dip) and 8
(international diversification) have everything they need. Tracks 3 and 7 are
the first contributions listed in CONTRIBUTING.md.

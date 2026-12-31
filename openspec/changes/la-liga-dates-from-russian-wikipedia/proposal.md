# Proposal

## Why

La Liga's 1930-31 to 2011-12 seasons come from English Wikipedia's results grids, so their 22,216 matches have no date: 79% of the league's Wikipedia matches. Russian Wikipedia's season articles give each grid cell a tooltip with its matchday and date, for every season from 1930-31 to 1999-00 but 1986-87.

## What Changes

- **Russian dated grids:** `wikipedia_dates` reads a results grid with numbered columns whose cells' tooltips give the matchday and date (`15-й тур, 17 декабря 1950`).
- **Dates only where the scores agree:** a match takes the Russian date only when the Russian cell's score is the grid's; the others stay undated, and are logged.
- **66 La Liga seasons dated:** 17,232 of their 17,260 matches; 28 score differently and stay undated.
- **1964-65 Las Palmas:** English Wikipedia's grid links the Las Palmas row to CD Málaga; the season maps it back.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Russian dated grids as a dating page; dates only where the scores agree.
- `catalog`: La Liga 1930-31 to 1999-00 dated.
- `matches`, `standings`: examples of seasons without dates move to La Liga 2005-06.

## Impact

- **Code:** `parse_dated_grids`, the `dated_grids` layout, and its reader in the season.
- **Seeds:** `wikipedia_dates` on 66 La Liga seasons, with the clubs Russian Wikipedia links otherwise; the 1964-65 row fix; Russian titles in the title seed.
- **Data:** La Liga's undated Wikipedia matches go from 22,216 to 4,984; 1964-65's 30 Las Palmas matches move from CD Málaga to Las Palmas.
- **Docs:** README coverage and sources.

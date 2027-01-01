# Proposal

## Why

A league season read from a Wikipedia results grid was never checked against anything but, in four leagues, a second Wikipedia's grid. Its own page also gives the season's final table, compiled apart from the grid, and the two disagree in 44 of 275 seasons: a grid cell one goal out (First Division 1963-64, Liverpool 91 goals against the table's 92), a cell wrong altogether (Arsenal 8–2 West Ham in 1926-27, 2–2 in the table, RSSSF and the Ukrainian grid), a match the grid leaves out, or a result the table counts otherwise (an awarded match).

## What Changes

- **Table check:** `just table-check` compares every Wikipedia league season's results, as the sync reads them, with the final table on the season's own pages: played, won, drawn, lost, goals for and against per club. For each season that differs it lists the clubs, the single score changes that would make them agree, and whether a second page the seeds already pin (cross-check or dating page) adds up to the table. Report only, written to `docs/table-check.md`.
- **Corrections:** the differences a second Wikipedia page settles, where RSSSF sides with it, are corrected with `wikipedia_corrections`, as in settle-wikipedia-differences.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: a check of Wikipedia seasons against their own tables.

## Impact

- **Code:** `football_api.table_check`, `just table-check`; nothing the sync or the API runs.
- **Seeds:** `wikipedia_corrections` on the seasons settled.
- **Data:** the corrected scores; those seasons' tables then match their pages'.
- **Docs:** `docs/table-check.md`; README sources.

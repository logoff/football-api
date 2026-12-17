# Proposal

## Why

The Bundesliga 1963-64 to 2009-10 and the Eredivisie 1956-57 to 2017-18 come from English Wikipedia's results grids, which give no dates. Italian Wikipedia's season articles for both leagues use the paired matchday tables that Serie A already reads (`serie-a-from-italian-wikipedia`), with every match's date.

A spike on 2026-12-17 read every one of those seasons from Italian Wikipedia and compared it match by match with the English grid:

- **Bundesliga:** all 47 seasons agree in every score (14,324 matches).
- **Eredivisie:** 41 of 62 seasons agree in every score (12,282 matches). In the other 21, the Italian tables leave out a matchday or a club's matches (8 seasons), disagree in one to nine scores (12), or name a club the comparison can't place (2000-01); 2016-17 has no tables.

Spanish and French Wikipedia's articles for La Liga and Ligue 1 have results grids only, with no dates, and Portuguese Wikipedia was rate-limiting the spike; those leagues aren't part of this change.

## What Changes

- **Bundesliga from Italian Wikipedia:** the 47 seasons move to the Italian articles, `wikipedia_layout: paired_lists`.
- **Eredivisie from Italian Wikipedia:** the 41 seasons that agree move; the other 21 stay on the English grids, and the README lists them.
- **Opening month:** a paired season's year is inferred from the month it opens in. That month is now read from the whole first matchday, not its first row, so a round opened the evening before (the Bundesliga's 1987-88 on 31 July, a day before the rest) stays in the season's first year.
- **Club names:** the Italian tables name clubs in Italian (`Colonia`, `Stoccarda`, `Monaco 1860`) or with forms the page doesn't link (`AFC Ajax`, `AZ '67 Alkmaar`), and some names link a city or a club's season article. Every season pins its names to the seeded clubs in `wikipedia_row_qids`, matched by reproducing every score of the English grid, so no title is looked up.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: the opening month of paired lists.
- `catalog`: the Bundesliga's and the Eredivisie's dated seasons.

## Impact

- **Code:** the opening month of paired lists; the reader is otherwise the Serie A one.
- **Seeds:** 88 seasons re-pinned on `it`, each with its `wikipedia_row_qids`.
- **Data:** dates and matchdays for 26,606 matches; no score changes.
- **Docs:** README coverage and sources.
- **PRs:** this proposal, the opening month, the Bundesliga, the Eredivisie, the archive.

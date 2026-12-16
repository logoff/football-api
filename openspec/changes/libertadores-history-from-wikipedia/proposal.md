# Proposal

## Why

The Copa Libertadores, South America's club championship since 1960, only reaches back to 2012 in the catalog, the first edition openfootball has. The Intercontinental Cup already lists South America's champions from 1960, but not the competition they won. openfootball has nothing earlier, so the older editions come from English Wikipedia, as the European Cup's, the Cup Winners' Cup's and the AFCON's did.

A spike on 2026-12-16 read every edition article from 1960 to 2011 (`<year> Copa Libertadores` and the sub-articles it links) at its current revision. The infobox's `Matches played` was used as the expected count.

- **15 editions are complete.** 1960–1966, 1968, 1995, 1996 and 2007–2011 have a match box with a date for every match the infobox counts, 1,183 boxes in all. In 1963 and 1965 one more box is a group match that wasn't played; it has no score and becomes `CANCELLED`, as the AFCON's do.
- **37 editions are not.** For 1967, 1969–1994 and 1997–2006 the group stages are only standings tables, and the knockout rounds two-legged tables without dates. As with the editions of other tournaments whose matches lack dates, they are left out and the README names them as a known gap.
- **Three reader gaps, each small.** (1) The 2007 and 2008 first-stage boxes write their date as a bare `2007-01-30`, which the reader doesn't parse. (2) The 2009–2011 boxes sit under one heading per tie (`Match G1`, `Match A`, `Match S1`), which names no stage. (3) The final is boxed both in the edition's article and in its `… Finals` sub-article, linking a club by two titles (`Peñarol` and `C.A. Peñarol`), or with the sides swapped for a play-off at a neutral venue, so it would be read twice.
- **18 new clubs**, mostly Venezuelan, Ecuadorian and Bolivian. One box links the University of San Martín de Porres for its club.

The Copa Sudamericana before 2012 stays out: its edition articles give only bracket tables without dates (afcon-and-copa-sudamericana).

## What Changes

- **Reader:**
  - A box dated as a bare ISO date (`2007-01-30`) is read with that date.
  - A heading that names a single tie (`Match A`, `Match G1`, `Match S4`) names no stage, so the round above it decides.
  - A match boxed on two of a season's pages, with the same date and the same two clubs, is read once, even when the pages link a club by different titles or swap the sides.
- **Data:** the Copa Libertadores gains the 15 editions above, pinned by revision. Its seasons become 1960–1966, 1968, 1995, 1996 and 2007–2026: 30 seasons. Two points for a win until 1994, three from 1995.
- **Seeds:** 18 new clubs in `seeds/teams.yaml`, and the university's QID listed under Universidad San Martín's `reference_wikidata`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: bare ISO dates in match boxes, tie headings, and a match boxed on two pages read once.
- `catalog`: the Copa Libertadores' seasons from 1960.

## Impact

- **Code:** `src/football_api/ingestion/wikipedia.py` (box dates) and `src/football_api/ingestion/wikipedia_season.py` (tie headings, duplicate boxes), with tests. No change to any stored season: every pinned season today has every box dated, and none has tie headings or the same match boxed twice.
- **Seeds:** `seeds/competitions.yaml`, `seeds/teams.yaml`, `seeds/wikipedia_qids.yaml`.
- **Docs:** README (competition table, coverage paragraph, known gaps, sources and licences) and the `openspec/config.yaml` context.
- **Clients:** 15 more Libertadores seasons, CC BY-SA like the other Wikipedia seasons.

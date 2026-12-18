# Proposal

## Why

The Primeira Liga's 1934-35 to 2017-18 seasons come from English Wikipedia's results grids. The local-language Wikipedia should be the source a season is read from by default, and Portuguese Wikipedia has a season article for each of them.

A spike on 2026-12-18 read every one of those articles and compared its grid with the English one, score by score:

- **No dates:** the Portuguese articles have results grids too, no dated match lists. Eleven have no grid at all: 1975-76 to 1979-80, 2001-02, 2003-04, 2005-06, 2007-08, 2008-09 and 2010-11.
- **Same scores:** 57 of the 73 seasons with a grid agree in every score.
- **Different scores:** 23 matches differ in the other 16 seasons. Each was settled with both Wikipedias' final tables, then match reports (ESPN, RSSSF, worldfootball.net). The Portuguese grid is right in 9 of them and the English one in 14, among them Belenenses 0–4 Sporting in 2009-10, which the Portuguese grid reverses.

Reading every season from Portuguese Wikipedia would fix 9 scores and break 14. Choosing each season's source by which grid is right fixes 8 and breaks 1, in 1995-96, where each grid has one wrong score.

## What Changes

- **Primeira Liga from Portuguese Wikipedia:** 64 seasons move to the Portuguese articles. These are the 57 that agree, the 6 where only the English grid is wrong (1952-53, 1972-73, 1985-86, 1989-90, 1994-95, 2004-05), and 1995-96, where each grid has one wrong score and the local one is kept.
- **English Wikipedia stays** for the 11 seasons without a Portuguese grid, for the 8 where the Portuguese grid is wrong and the English one isn't (1954-55, 1960-61, 1986-87, 1988-89, 1992-93, 2006-07, 2009-10, 2017-18), and for 1990-91, where the Portuguese grid has two wrong scores and the English one has one.
- **Scores:** seven stored scores change to the right ones, and in 1995-96 one wrong score is swapped for another. Two wrong scores remain, one in 1990-91 and one in 1995-96, and the README lists them.
- **Grid headings:** Portuguese articles put the grid under `Resultados`, `Calendário` or `Tabela de resultados`. Those headings only wrap the league's grid, like `Results`.
- **Club names:** every moved season pins all its row names to the seeded clubs in `wikipedia_row_qids`. The names were matched by reproducing the English grid's scores, so no title is looked up.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Portuguese headings over a league's grid.
- `catalog`: where the Primeira Liga's older seasons come from.

## Impact

- **Code:** three headings that wrap a league's grid.
- **Seeds:** 64 seasons re-pinned on `pt`, each with its `wikipedia_row_qids`.
- **Data:** seven scores corrected, one swapped for another in 1995-96; no clubs or match counts change. Final tables match Wikipedia's in 70 of 93 seasons, up from 67.
- **Docs:** README coverage, sources and known score errors.
- **PRs:** this proposal, the headings, the seasons, the archive.

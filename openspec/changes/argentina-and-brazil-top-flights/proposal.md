# Proposal

## Why

The catalog holds the Copa Libertadores, the Copa Sudamericana and the Club World Cup, but none of the leagues their clubs play in. Brazil's Série A and Argentina's Primera División are the two South American top flights with the most clubs in those cups. openfootball's `south-america` repository has both leagues from 2018, with dates, and English Wikipedia has results grids for some earlier seasons.

A spike on 2026-12-17 read every candidate season article at its current revision with the existing grid reader. It also matched each openfootball spelling to a club by comparing the file's results with the same season's Wikipedia grid.

| League                        | Articles read | With a results grid                                 | Usable before openfootball                             |
| ----------------------------- | ------------: | --------------------------------------------------- | ------------------------------------------------------ |
| Campeonato Brasileiro Série A |            59 | 1993 (a phase), 2003, 2006, 2007, 2009–2017         | 2003, 2006, 2007, 2009–2017: 12 seasons, 4,732 matches |
| Argentine Primera División    |           123 | 1893, 1974 (phases), 2008-09, 2009-10, 2014–2017-18 | 2014, 2015, 2016-17, 2017-18: 4 seasons, 1,468 matches |

- **Brazil** has a double round-robin league from 2003. Before that, the championship mixed groups and knockouts, and English Wikipedia has no grids for it. The 2004, 2005 and 2008 articles have no grid either, only the final table.
- **Argentina's** articles before 2014 give only final tables, apart from 2008-09 and 2009-10. Those two hold an Apertura and a Clausura grid each: two championships a season, which this catalog doesn't model. 2016 was played in two zones of 15, so its one grid doesn't give its two tables. From 2014, the seasons are one championship with one table, but most are a single round-robin: the grid has a cell for every pair, and half of them are blank or `—`. Today the reader stores a blank cell as a `CANCELLED` match.
- **openfootball** has Série A 2018 to 2026 and the Primera División from 2018-19. Two Argentine files aren't a league season: 2020 is the Copa Diego Maradona (groups, then two phases), and 2025 has only the first half-year's zone phase, with neither the play-offs nor the second half. Every spelling in the other files resolves to exactly one club.

## What Changes

- **A season can read a partial grid.** A new `wikipedia_partial_grid: true` on a grid season means that a blank or dash cell is no match at all, not a cancelled one. Without it, nothing changes.
- **Two more league grid headings.** `Result table` and `Fixtures and results`, which Série A's 2006 and 2015 to 2017 articles use, read as the league, as `Results` does.
- **A cell that reads `C` is a cancelled match**, in any grid: Série A 2016's Chapecoense v Atlético Mineiro, called off after the club's air disaster.
- **New competition: Campeonato Brasileiro Série A** (Q206813), `CLUB`, `DOMESTIC`, `LEAGUE`, `BR`, with 21 seasons:
  - 2003, 2006, 2007 and 2009 to 2017 from the Wikipedia grids, without dates
  - 2018 to 2026 from openfootball. The 2026 file stops at 277 results with 102 matches still scheduled and one postponed, though the season ended on 2 December: it's stored as the source gives it, `IN_PROGRESS`, until openfootball catches up.
- **New competition: Argentine Primera División** (Q223170), `CLUB`, `DOMESTIC`, `LEAGUE`, `AR`, with 10 seasons:
  - 2014, 2015, 2016-17 and 2017-18 from the Wikipedia grids, without dates, read as partial grids
  - 2018-19, 2019-20, 2021, 2022, 2023 and 2024 from openfootball
- **Left out, and listed in the README:** Brazil before 2003 and 2004, 2005, 2008; Argentina before 2014, 2016, 2020 and 2025.
- **Standings:** three points for a win in every season. Each league PR settles its tiebreakers from a table check against Wikipedia's league tables and lists the tables that still differ.
- **Teams:** 24 new clubs in `seeds/teams.yaml` by Wikidata QID (10 Brazilian, 14 Argentine), and the league files' spellings added to the clubs they name.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `catalog`: two new competitions and their seasons.
- `ingestion`: partial grids, cells marked cancelled, and two more league grid headings.

## Impact

- **Seeds:** `competitions.yaml` gets two competitions and 31 seasons, `teams.yaml` 24 clubs and the spellings, `standings.yaml` what the table checks need, `wikipedia_qids.yaml` the titles the new pins link.
- **Code:** the grid reader reads `wikipedia_partial_grid` and the two headings.
- **Sources:** the `south-america` openfootball repository, which the Copa Libertadores already reads.
- **Data:** about 6,200 matches without dates and about 5,500 with dates.
- **Docs:** README coverage table and known gaps.
- **PRs:** this proposal, then the code, then Série A, then the Primera División, then the archive.

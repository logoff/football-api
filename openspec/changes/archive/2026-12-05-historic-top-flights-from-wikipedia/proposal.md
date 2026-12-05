# Proposal

## Why

La Liga goes back to 1929, but the other four big leagues start where openfootball does: the Premier League in 1992-93, the Bundesliga in 2010-11, Serie A in 2013-14 and Ligue 1 in 2014-15. This is backlog item 3, after players as persons and name resolution: the same Wikipedia results grids that gave La Liga its history (`la-liga-history-from-wikipedia`) can give these leagues theirs.

A spike on 2026-12-04 read every candidate season article at its current revision with the existing grid reader:

| League                                  | Seasons | Results grid                                                               | Matches | New clubs |
| --------------------------------------- | ------: | -------------------------------------------------------------------------- | ------: | --------: |
| English First Division, 1888-89–1991-92 |      93 | 93; 5 also in openfootball, with dates                                     |  37,858 |        32 |
| Bundesliga, 1963-64–2009-10             |      47 | 47                                                                         |  14,324 |         6 |
| Serie A, 1929-30–2012-13                |      82 | 81: 1945-46 has no article; it was split into northern and southern groups |  23,956 |        13 |
| Division 1 / Ligue 1, 1932-33–2013-14   |      76 | 76; two grids each miss one result                                         |  25,452 |        20 |

That's about 101,600 matches and 71 clubs to seed. Every grid cell links a club article with a Wikidata QID, except one spelling of Venezia.

## What Changes

- **New competition: Football League First Division** (Q754839), `CLUB`, `DOMESTIC`, `LEAGUE`, `GB-ENG`, with 93 seasons from 1888-89 to 1991-92.
  - The Premier League (Q9448) is a separate competition that replaced it in 1992, and Wikidata models it so. La Liga, the Bundesliga, Serie A and Ligue 1 are each one competition under their names across the years, so their history joins the existing competition.
  - **1888-89 to 1892-93:** read from openfootball's `england/archive` files, which have dates, and verified against the Wikipedia grids.
  - **1893-94 onwards:** read from the Wikipedia grids. Most season articles cover the whole Football League, one grid per division: 67 of the 93 have more than one grid. The First Division grid is chosen with `wikipedia_grids`, and pins name the article the `… First Division` title redirects to.
- **Bundesliga 1963-64 to 2009-10, Serie A 1929-30 to 2012-13 (without 1945-46), Division 1 1932-33 to 2013-14:** from the Wikipedia grids, joining each competition's existing seasons.
- **War years are left out**, as they are no championship: England 1915–19 and 1939–46, and France 1939–45. The 1939-40 English season was abandoned after three matchdays and expunged.
- **Division 1 1932-33** was played in two groups and a final. Its grids give the groups, and the final comes from the season's one match box. League seasons today read only grids, so this adds reading the boxes of a grid season.
- **No dates.** As with La Liga, grid seasons have matches without a date (`kickoff_utc: null`), and these seasons aren't verified, since Wikipedia is their source. Each computed final table is checked once against Wikipedia's league table (a check, not a source), and the results go in the PR.
- **Standings eras** for each league:
  - two points for a win until 1981-82 (England), 1994-95 (Italy, France) and 1995-96 (Germany)
  - goal average before goal difference (England until 1975-76, Germany until 1969-70)
  - title and relegation play-offs, through `seeds/standings.yaml`
- **France's bonus point.** From 1973-74 to 1975-76, a win by three or more goals earned an extra point. The points model has no way to say that, so it gains an optional bonus.
- **Point deductions and awarded orders** that the table check reveals (such as Serie A 2005-06, Calciopoli) go into `seeds/standings.yaml` with sources.
- **Teams:** 71 new clubs in `seeds/teams.yaml`, by Wikipedia QID.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `catalog`: a new competition (the First Division) and the historic seasons of four leagues.
- `standings`: the bonus point for a win by a margin.
- `ingestion`: a grid season also reads the match boxes of the sections it lists (Division 1 1932-33), and selected sections wrap their grid.

## Impact

- **Seeds:** `competitions.yaml` gets about 300 seasons with pins, `teams.yaml` 71 clubs, and `standings.yaml` eras, play-offs and deductions.
- **Code:** a small change in the grid season reader (boxes too), and a bonus field in the points model and table computation.
- **Data:** about 101,600 matches without dates. The database grows by about a third.
- **Docs:** README coverage table and known gaps.
- **PRs:** this proposal, then the code (reader and bonus point), then one PR per league with its seasons, clubs and eras: England, Germany, Italy, France.

# Design

## Context

League seasons before openfootball are read from Wikipedia results grids (`read_grid_season`): rows and columns pair by position, and each row's club is the QID of the article its link names, from `seeds/wikipedia_qids.yaml`, or from the season's `wikipedia_qids` map, which overrides a title. The reader checks that a row and its column resolve to the same club. It doesn't check that two rows resolve to different clubs, and a row is known only by the article it links (`SeasonGrid.rows` holds titles).

The spike (see proposal.md) read all 146 seasons with the code as it is. Four need `wikipedia_grids` to pick their section, which needs no code. Six Dutch seasons merge two clubs, which does.

## Goals / Non-Goals

**Goals:**

- Both leagues complete from their first season to 2026-27, as one competition each.
- No grid season can store a club playing itself.

**Non-Goals:**

- Match dates before 2018-19.
- The championships before each league (the Dutch regional play-offs, the Campeonato de Portugal).
- Second divisions, and the domestic cups of either country.

## Decisions

### D1. Two new competitions, one QID each

The Eredivisie (Q167541) and the Primeira Liga (Q182994) are each one competition across their names (Primeira Divisão until 1999, Campeonato da Liga until 1938), as La Liga and Ligue 1 are. Seasons up to 2017-18 come from `wikipedia_source` pins, and seasons from 2018-19 come from `europe/netherlands/<season>_nl1.txt` and `europe/portugal/<season>_pt1.txt`, with `tz: Europe/Amsterdam` and `Europe/Lisbon`.

- *Alternative:* start both leagues at 2018-19 from openfootball and add the history later. Rejected: the code PR is the only blocker, and the history is the point of this change.

### D2. Two rows resolving to one club fail the season

After resolving a grid's rows, the reader SHALL fail if two positions resolve to the same club, naming the page, the revision and both rows. That is how 1958-59 surfaced. A merged club breaks the table, the match count and the club's own fixtures. It is always an error in the source or in the title map, so failing is better than logging.

The check runs after `seeded` maps `reference_wikidata` QIDs to their team, since two QIDs of one seeded team are the same club.

### D3. `wikipedia_row_qids`: a row's QID by its displayed name

`SeasonGrid` gains `row_names`: the text each row's header shows, such as `Fortuna '54`. A season seed's `wikipedia_row_qids: {name: QID}` gives the QID of the row showing that name, and of the column at the same position (columns show abbreviations such as `F54`, so they're paired by position as today). It comes before `wikipedia_qids` and the title map. A name that no row shows fails the season, as a stale `wikipedia_qids` title does.

- *Alternative:* key `wikipedia_qids` by displayed name as well as by title. Rejected: one map would mean two things, and a name can also be a title.
- *Alternative:* key by row position. Rejected: a position says nothing to a reader of the seed, and it moves if the grid is reordered between revisions.

### D4. Standings

Both leagues give two points for a win until 1994-95 and three from 1995-96. The tiebreakers for each era are settled from the table check, as in `historic-top-flights-from-wikipedia`. The check computes each table, compares it with Wikipedia's league table through `verify_standings`, then deletes the verification rows. It is a check, not a source. Title play-offs, deductions and awarded orders go into `seeds/standings.yaml` with sources. Each league PR lists the tables that still differ, and why.

### D5. The 2018-19 onwards spellings

The openfootball spellings (`Feyenoord Rotterdam`, `FC Twente '65`, `Sporting CP`, …) go on the clubs the grids already resolve by QID. That way one club is one team across both sources, which the sync checks (an unknown spelling fails it).

## Risks / Trade-offs

- [Wikipedia grids with errors] → stored as the grid gives them and listed in the league PR's table check, as for the other leagues.
- [The table check needs rules we don't model] → the league PR documents the table and leaves it unmatched.
- [Many new pins hit Wikipedia's rate limits (the spike saw HTTP 429 twice)] → pins are fetched once and cached under their revision, and the client retries once. A run that still fails is rerun.
- [2019-20 Eredivisie has no champion] → its 74 cancelled fixtures are stored `CANCELLED`, and the season is `COMPLETED`, like Ligue 1 2019-20.

## Migration Plan

Seeds only, apart from the reader. Each PR is synced locally with `just sync-competition <qid>` and passes `just test` and `just typecheck`. Rollback is reverting the PR.

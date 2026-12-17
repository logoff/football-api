# Design

## Context

League seasons before openfootball are read from Wikipedia results grids (`read_grid_season`): one match per cell off the diagonal, the row's club at home. A blank or dash cell is stored `CANCELLED`, because in a double round-robin it means a fixture that was never played or was annulled (La Liga 1979-80).

Argentina's seasons from 2014 to 2017-18 are single round-robins, with a derby round in 2015 and 2016-17. Their grids are square, so every pair has two cells, and the unplayed direction is blank or `—`. Read as they are, 2014 would get 190 matches and 190 cancelled ones.

## Goals / Non-Goals

**Goals:**

- Both leagues for every season that is one championship with one table and has a source: a results grid or an openfootball file.

**Non-Goals:**

- Match dates before openfootball.
- Brazil before 2003 (group and knockout formats) and Argentina's split seasons (Apertura and Clausura, Metropolitano and Nacional, the 2016 zones, the 2020 Copa Diego Maradona).
- The Copa de la Liga Profesional, the Copa do Brasil and the state championships.

## Decisions

### D1. Two new competitions, one QID each

Série A (Q206813) and the Primera División (Q223170) are one competition each. Seasons up to 2017 come from `wikipedia_source` pins, and later seasons from `south-america/brazil/<year>_br1.txt` and `south-america/argentina/<season>_ar1.txt`, with `tz: America/Sao_Paulo` and `America/Argentina/Buenos_Aires`. Labels follow the season: `2003` and `2014`, then `2016-17` to `2019-20` for Argentina's two-year seasons, then `2021` again.

### D2. `wikipedia_partial_grid`

A grid season seeded with `wikipedia_partial_grid: true` SHALL store no match for a blank or dash cell. A score is a match as before, and any other text still fails the season. The flag is the seed's statement that the season didn't play every pair both ways, so a missing fixture can't be told from a cancelled one: in those seasons, a cancelled match would have to come from the seed, like awarded matches.

- *Alternative:* infer it when about half the cells are blank. Rejected: a guess that a seed states better, and a double round-robin with many annulled matches would pass silently.
- *Alternative:* `wikipedia_single_round`. Rejected: 2015 and 2016-17 also have a derby round, so some pairs meet twice.

### D3. Spellings by results

Each openfootball spelling goes on the club whose Wikipedia grid results match the file's: the spike matched every team's home and away scores against the grid of the same season, and each spelling met exactly one QID. That avoids guessing between `Atlético Mineiro`, `CA Mineiro` and `América Mineiro`.

### D4. Standings

Three points for a win in every season. The tiebreakers are settled from the table check, as in `eredivisie-and-primeira-liga`: the check computes each table, compares it with Wikipedia's through `verify_standings`, then deletes the verification rows. Brazil ranks equal points by wins first. Each league PR lists the tables that still differ, and why.

## Risks / Trade-offs

- [Wikipedia grids with errors] → stored as the grid gives them and listed in the league PR, as for the other leagues.
- [openfootball's 2026 Série A file is behind] → stored as the source gives it; the nightly sync picks up the rest when it lands.
- [Gaps in a run of seasons (Brazil 2004, 2005, 2008)] → listed in the README's known gaps; a later change can add them if the articles get grids.

## Migration Plan

Seeds only, apart from the reader. Each PR is synced locally with `just sync-competition <qid>` and passes `just test` and `just typecheck`. Rollback is reverting the PR.

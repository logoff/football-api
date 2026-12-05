## ADDED Requirements

### Requirement: Results tables

A Wikipedia season whose seed sets `wikipedia_tables: true` SHALL also read the results tables of its pinned pages: tables whose header names a home and an away column and either a score column or a first-leg and a second-leg column. A score row is one match with the first side at home. A two-leg row is two matches, the first at the first side's ground. A row marked `Replay` is a replay of its round's tie. A `Date` column gives the date; without one, matches have none.

#### Scenario: English cup table with a replay

- **GIVEN** a third round table with `Tie no | Home team | Score | Away team | Date`, a 1–1 row and a `Replay` row
- **WHEN** the season is read with `wikipedia_tables: true`
- **THEN** it has both matches in the third round, with their dates

#### Scenario: Two-legged ties without dates

- **GIVEN** a quarter-final table with `Team 1 | Agg. | Team 2 | 1st leg | 2nd leg` and a row `Espanyol | 1–2 | Valencia | 1–0 | 0–2`
- **WHEN** it is read
- **THEN** there are two matches without a date: Espanyol 1–0 Valencia, and Valencia 2–0 Espanyol

#### Scenario: Tables are opt-in

- **GIVEN** a season with match boxes and a standings table, without `wikipedia_tables`
- **WHEN** it is read
- **THEN** only its boxes are read

### Requirement: Boxes and tables together

A table row SHALL be dropped when a match box of the same round has the same home and away clubs, and either the row has no date or the dates agree. Extra time and shoot-outs in table scores SHALL be read as in match boxes. In such a season a box without a date is a match without a date, and takes the date of a table row that repeats it.

#### Scenario: A final in a table and a box

- **GIVEN** a season whose final appears as a table row without a date and as a match box
- **WHEN** it is read
- **THEN** it has one final, from the box

### Requirement: Kept rounds and the bracket check

A season with `wikipedia_from` SHALL keep only that round and the later ones. Clubs of the rounds it drops SHALL NOT need a QID. The reader SHALL check that, from that round to the final, each round's ties (distinct pairs of clubs) number exactly as many as the round's clubs that play the next round, leaving out a third-place match, and SHALL fail the season, naming the round and both counts, when they don't.

#### Scenario: A missing tie

- **GIVEN** a season kept from the fourth round, whose fifth round table lacks one tie
- **WHEN** it is read
- **THEN** the season fails, naming the fourth round: 8 ties but 7 of its clubs in the fifth round

#### Scenario: Earlier rounds dropped

- **GIVEN** a season with `wikipedia_from: Round of 16` whose article also lists part of the first round
- **WHEN** it is read
- **THEN** it has no first-round matches

### Requirement: Cup round labels

In a season with `wikipedia_tables: true`, round labels SHALL drop wrapper headings (`Results`, `Ties`, `Matches`, `Final rounds`, `Match details`, `Bracket`, `First stage`, `Final stage`, `Elimination rounds`), numbered replays (`2nd Replays`), regional parts (`Northern section`, `North-East`, `Section 1`, `Zone A`) and a trailing `proper`. They SHALL read `Sixth round` to `Tenth round` as numbered rounds and `Last 32` as `Round of 32`. Other seasons' labels SHALL be unchanged.

#### Scenario: Proper rounds

- **GIVEN** an FA Cup table under `Results / First round proper` and one under `Sixth round proper`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 1 and `ROUND` with matchday 6

#### Scenario: Replays and regional sections

- **GIVEN** EFL Cup tables under `Third round / 2nd Replays` and `First round / Northern section`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 3 and `ROUND` with matchday 1

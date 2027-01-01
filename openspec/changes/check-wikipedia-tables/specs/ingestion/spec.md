## ADDED Requirements

### Requirement: Check against the season's own table

`just table-check` SHALL read each Wikipedia league season as the sync reads it and compare each club's played, won, drawn, lost, goals for and goals against with its row in the final table of the same clubs on the season's pinned pages. For each season that differs it SHALL list the differing clubs and every single score change, between two of them, that makes them all agree. It SHALL store and change nothing.

#### Scenario: A cell one goal out

- **GIVEN** a grid giving Alpha v Beta as 6–0, and the page's table giving Alpha one goal more and Beta one more conceded
- **WHEN** `just table-check` runs
- **THEN** it lists Alpha and Beta, and `Alpha v Beta: 6–0 → 7–0` among the changes that explain them

#### Scenario: No table of the season's clubs

- **GIVEN** a season whose pages have no table with exactly its clubs
- **WHEN** `just table-check` runs
- **THEN** that season is reported as not compared

### Requirement: A second page that adds up

For a season that differs and has a second page pinned, as a cross-check page or a dating page with scores, `just table-check` SHALL say whether the lines computed with that page's scores agree with the table, and list the scores of the differing clubs it gives otherwise.

#### Scenario: The other Wikipedia has the table's score

- **GIVEN** a season whose table wants Alpha v Beta 2–2, and a cross-check page giving 2–2 where the grid gives 8–2
- **WHEN** `just table-check` runs
- **THEN** it reports that the cross-check page adds up to the table, with `Alpha v Beta 8–2 there 2–2`

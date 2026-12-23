## ADDED Requirements

### Requirement: Dates from another page

A league season read from results grids MAY name another page in `wikipedia_dates`, read as Dutch match boxes or Italian paired tables. Each of the season's matches SHALL take the date, kickoff and matchday of the one match that page gives with the same home and away club, and keep the grid's score. A match the page lacks or gives twice, or a match on the page the grid lacks, SHALL fail the season. The page's abandoned matches SHALL be left out.

#### Scenario: Grid score, page date

- **GIVEN** a grid giving Alpha v Beta as 2–1, and a Dutch page giving it as `3 – 1` under `Speelronde 1` on `4 augustus 1979` at `20:00`
- **WHEN** the season is read
- **THEN** Alpha v Beta is 2–1, on matchday 1, kicking off at 20:00 Amsterdam time on 4 August 1979

#### Scenario: Fixture the page lacks

- **GIVEN** a dating page without Gamma v Alpha, which the grid gives
- **WHEN** the season is read
- **THEN** it fails, naming the page and the fixture

#### Scenario: Fixture the grid lacks

- **GIVEN** a season seeded with `wikipedia_partial_grid`, whose grid leaves Gamma v Alpha blank, and a dating page that gives it
- **WHEN** the season is read
- **THEN** it fails, naming the fixture

#### Scenario: Only for grid seasons

- **GIVEN** a season seeded with `wikipedia_layout: boxes` and `wikipedia_dates`
- **WHEN** the seed is loaded
- **THEN** it is rejected

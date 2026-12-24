## MODIFIED Requirements

### Requirement: Scorer coverage

A scorer tally SHALL give `coverage.seasons`, the number of seasons of the completed matches selected by `competition_id`, `season_id` and `team_id` (the team's matches), `coverage.seasons_with_scorers`, how many of them list every match's scorers, and `coverage.seasons_with_partial_scorers`, how many list the scorers of some matches only (scorer coverage `partial`). Goals of matches whose scorers aren't listed aren't counted.

#### Scenario: Seasons without scorers

- **GIVEN** a competition with scorers listed in some seasons only
- **WHEN** a client GETs `/v1/scorers?competition_id={it}`
- **THEN** `coverage.seasons_with_scorers` is lower than `coverage.seasons`

#### Scenario: Seasons with some matches' scorers

- **WHEN** a client GETs `/v1/scorers?competition_id={bundesliga}`
- **THEN** `coverage.seasons_with_partial_scorers` counts the seasons with some matches' goals not adding up to their scores (matches: Goal scorers)

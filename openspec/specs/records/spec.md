# records Specification

## Purpose

Add up matches and goals in the database: team records, head-to-head and scorer tallies, each saying what it can and cannot count.

## Requirements

### Requirement: Team record

The system SHALL serve `GET /v1/teams/{id}/record`, totalling the team's completed matches that have a score: `played`, `won`, `drawn`, `lost`, `goals_for`, `goals_against`, `won_on_penalties`, `lost_on_penalties` and `awarded`, as `total`, `home` and `away`. Results SHALL follow the final score after extra time; a match decided on penalties SHALL count as drawn and as a shoot-out won or lost. An awarded match SHALL count with its recorded score. The record SHALL give the first and last match's kickoff, null when undated, and the number of seasons the matches span. It SHALL take the filters `opponent_id`, `competition_id`, `season_id`, `stage`, `from` and `to`, with the meaning they have for `GET /v1/matches`. An unknown team SHALL be HTTP 404.

#### Scenario: Head-to-head

- **WHEN** a client GETs `/v1/teams/{argentina}/record?opponent_id={france}`
- **THEN** `total.played` is the number of completed matches between the two, and the 2022 World Cup final, 3–3 and won by Argentina on penalties, counts as drawn and as a shoot-out won

#### Scenario: Totals add up

- **WHEN** a client GETs any team's record
- **THEN** `won + drawn + lost` equals `played`, and `total` is the sum of `home` and `away`

### Requirement: Scorer tallies

The system SHALL serve `GET /v1/scorers`, ranking scorers by goals over the goals of completed matches selected by `competition_id` and `season_id`, scored for `team_id`'s team and by `player_id`'s player when given. Own goals and goals without a scorer's name SHALL be left out. Goals linked to a player SHALL be one scorer across teams; other goals SHALL be grouped by the name as written and the team. Each scorer SHALL give `player` (null when unlinked), `name`, `teams`, `goals`, `penalties` and `matches`. Scorers SHALL be ordered by goals, highest first, then by fewer penalties, then by name. `limit` SHALL default to 20 and be at most 200.

#### Scenario: A season's top scorers

- **WHEN** a client GETs `/v1/scorers?season_id={world-cup-2022}&limit=1`
- **THEN** the first scorer is Kylian Mbappé, with 8 goals

#### Scenario: Own goals don't count

- **GIVEN** a match with an own goal
- **WHEN** a client GETs the season's scorers
- **THEN** no scorer is credited with it

### Requirement: Scorer coverage

A scorer tally SHALL give `coverage.seasons`, the number of seasons of the completed matches selected by `competition_id`, `season_id` and `team_id` (the team's matches), `coverage.seasons_with_scorers`, how many of them list every match's scorers, and `coverage.seasons_with_partial_scorers`, how many list the scorers of some matches only (scorer coverage `partial`). Goals of matches whose scorers aren't listed aren't counted.

#### Scenario: Seasons without scorers

- **GIVEN** a competition with scorers listed in some seasons only
- **WHEN** a client GETs `/v1/scorers?competition_id={it}`
- **THEN** `coverage.seasons_with_scorers` is lower than `coverage.seasons`

#### Scenario: Seasons with some matches' scorers

- **WHEN** a client GETs `/v1/scorers?competition_id={bundesliga}`
- **THEN** `coverage.seasons_with_partial_scorers` counts the seasons with some matches' goals not adding up to their scores (matches: Goal scorers)

### Requirement: Head-to-head matches

`GET /v1/matches` SHALL take `opponent_id`, which with `team_id` selects the matches between the two teams, whichever is at home. `opponent_id` without `team_id` SHALL be refused with HTTP 422.

#### Scenario: Matches between two teams

- **WHEN** a client GETs `/v1/matches?team_id={argentina}&opponent_id={france}`
- **THEN** every match has the two teams, one at home and one away

### Requirement: Records through GraphQL

GraphQL SHALL serve the same totals: `Team.record` with the record's filters, a top-level `scorers` with the tally's filters and `first`, and `matches(opponentId)`.

#### Scenario: Same record through both APIs

- **WHEN** a client queries `team(id:) { record(opponentId:) { total { played won } } }` and GETs the REST record
- **THEN** the values are the same

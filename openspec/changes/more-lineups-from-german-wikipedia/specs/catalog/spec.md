## MODIFIED Requirements

### Requirement: Players coverage of squads from line-ups

A season's `players` coverage SHALL be `full` when its squads come from squad files or a squads article, `appeared` when they come from its line-ups (ingestion: Squads from line-ups) or from its line-up templates (ingestion: Squads from line-up templates), and `none` otherwise. With `appeared`, a team-season's players are those who appeared in the matches whose line-ups the season stores; players registered who never appeared aren't listed.

#### Scenario: Squad of the players who appeared

- **WHEN** a client GETs `/v1/players?team_id={liverpool}&season_id={premier-league-2025-26}`
- **THEN** the list has the players named in Liverpool's 2025-26 line-ups, substitutions and cards
- **AND** `coverage.players` is `appeared`

#### Scenario: Squad of a final's players

- **WHEN** a client GETs `/v1/players?team_id={liverpool}&season_id={champions-league-2018-19}`
- **THEN** the list has the players of Liverpool's line-up in the final
- **AND** `coverage.players` is `appeared` and `coverage.lineups` is `partial`

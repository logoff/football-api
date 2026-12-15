## MODIFIED Requirements

### Requirement: Top-level queries

The schema SHALL offer a lookup by UUID for each resource (`competition`, `season`, `team`, `player`, `coach`, `venue`, `match`) and a list for each REST list endpoint, taking the same filters with the same meaning: `competitions(format)`, `seasons(competitionId)`, `teams(competitionId, seasonId, kind)`, `players(teamId, seasonId, competitionId)`, `coaches(teamId, seasonId, competitionId)`, `venues`, and `matches(competitionId, seasonId, teamId, stage, from, to, verification, eventsVerification)`. A lookup of an unknown UUID SHALL return `null`.

#### Scenario: Filtered matches

- **WHEN** a client queries `matches(seasonId: <La Liga 2024-25>, verification: MISMATCH)`
- **THEN** it gets the same matches, in the same order, as `/v1/matches?season_id=…&verification=MISMATCH`

#### Scenario: Unknown match

- **WHEN** a client queries `match(id: "<a UUID that matches nothing>")`
- **THEN** `data.match` is `null` and there is no error

#### Scenario: Coaches of a season

- **WHEN** a client queries `coaches(teamId: <France>, seasonId: <World Cup 2022>)`
- **THEN** it gets the same coaches, in the same order, as `/v1/coaches?team_id=…&season_id=…`

### Requirement: Related objects

Objects SHALL link to their related objects instead of only carrying their UUIDs: a competition to its seasons; a season to its competition, teams, matches, standings (taking `asOf`) and coaches; a match to its season, home and away teams, venue, scorers, line-ups, substitutions and cards; a team to its seasons and players; a player to its squads, each with its team and season; a coach to its coaching entries, each with its team and season; a player to the same person as a coach, and a coach to the same person as a player, or `null` when the person has no such role; a player, goal, line-up entry, substitution or card to its player when the REST response names one.

#### Scenario: From a competition down to the events

- **WHEN** a client queries `competition(id:) { seasons(first: 1) { edges { node { matches(first: 5) { edges { node { homeTeam { name } cards { kind player { displayName } } } } } } } } }`
- **THEN** it gets each match's home team and cards in one response, with the values the REST endpoints serve

#### Scenario: Standings as of a date

- **WHEN** a client queries a season's `standings(asOf: "2025-01-01")`
- **THEN** the tables are the ones `/v1/seasons/{id}/standings?as_of=2025-01-01` serves

#### Scenario: A player's squads

- **WHEN** a client queries `player(id:) { displayName squads { team { name } season { label } shirtNumber nationality } }`
- **THEN** it gets every team-season the player was in, with the values `/v1/players/{id}?expand=squads` serves

#### Scenario: From a player to their coaching career

- **WHEN** a client queries `player(id: <Deschamps>) { coach { coaching { team { name } season { label } role } } }`
- **THEN** it gets every team-season Deschamps coached, with the values `/v1/coaches/{id}` serves

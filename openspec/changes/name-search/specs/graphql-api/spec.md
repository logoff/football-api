## MODIFIED Requirements

### Requirement: Top-level queries

The schema SHALL offer a lookup by UUID for each resource (`competition`, `season`, `team`, `player`, `venue`, `match`) and a list for each REST list endpoint, taking the same filters with the same meaning: `competitions(format)`, `seasons(competitionId)`, `teams(competitionId, seasonId, kind)`, `players(teamId, seasonId, competitionId)`, `venues`, and `matches(competitionId, seasonId, teamId, stage, from, to, verification, eventsVerification)`. A lookup of an unknown UUID SHALL return `null`. `search(q, kinds, first)` SHALL return the hits of `/v1/search` for the same `q`, kinds and limit, in the same order, each with the REST hit's fields and its competition, team, player or coach as `node`.

#### Scenario: Filtered matches

- **WHEN** a client queries `matches(seasonId: <La Liga 2024-25>, verification: MISMATCH)`
- **THEN** it gets the same matches, in the same order, as `/v1/matches?season_id=…&verification=MISMATCH`

#### Scenario: Unknown match

- **WHEN** a client queries `match(id: "<a UUID that matches nothing>")`
- **THEN** `data.match` is `null` and there is no error

#### Scenario: Search to a team's seasons

- **WHEN** a client queries `search(q: "ajax", kinds: [team], first: 1) { name node { ... on Team { seasons { label } } } }`
- **THEN** it gets AFC Ajax and its seasons, as `/v1/search?q=ajax&kind=team&limit=1` and `/v1/teams/{id}?expand=seasons` give them

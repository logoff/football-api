## MODIFIED Requirements

### Requirement: Related objects

Objects SHALL link to their related objects instead of only carrying their UUIDs: a competition to its seasons; a season to its competition, teams, matches and standings (taking `asOf`); a match to its season, home and away teams, venue, scorers, line-ups, substitutions and cards; a team to its seasons and players; a player to its squads, each with its team and season; a player, goal, line-up entry, substitution or card to its player when the REST response names one.

#### Scenario: From a competition down to the events

- **WHEN** a client queries `competition(id:) { seasons(first: 1) { edges { node { matches(first: 5) { edges { node { homeTeam { name } cards { kind player { displayName } } } } } } } } }`
- **THEN** it gets each match's home team and cards in one response, with the values the REST endpoints serve

#### Scenario: Standings as of a date

- **WHEN** a client queries a season's `standings(asOf: "2025-01-01")`
- **THEN** the tables are the ones `/v1/seasons/{id}/standings?as_of=2025-01-01` serves

#### Scenario: A player's squads

- **WHEN** a client queries `player(id:) { displayName squads { team { name } season { label } shirtNumber nationality } }`
- **THEN** it gets every team-season the player was in, with the values `/v1/players/{id}?expand=squads` serves

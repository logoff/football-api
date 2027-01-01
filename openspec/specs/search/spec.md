# search Specification

## Purpose

Let clients find competitions, teams, players and coaches from a name as a person types it, since every other lookup is by UUID.

## Requirements

### Requirement: Name search

The system SHALL serve `GET /v1/search?q=…`, returning the competitions, teams, players and coaches with a name that matches `q`. Matching SHALL ignore case and accents and SHALL tolerate small spelling differences, matching `q` against the closest part of a name. `q` SHALL be trimmed and have 2 to 100 characters, otherwise the request is refused with HTTP 422. `kind` SHALL take a comma-separated list of `competition`, `team`, `player` and `coach`, limiting hits to those kinds. `limit` SHALL default to 10 and be at most 50. The response SHALL be `{"data": [...]}` with no cursor.

#### Scenario: Part of a name

- **WHEN** a client GETs `/v1/search?q=ajax`
- **THEN** the first hit is the team AFC Ajax

#### Scenario: Without accents and with a typo

- **WHEN** a client GETs `/v1/search?q=atletico madrid` or `/v1/search?q=feyenord`
- **THEN** the first hit is Atlético Madrid or Feyenoord Rotterdam

#### Scenario: Filtered by kind

- **WHEN** a client GETs `/v1/search?q=van gaal&kind=coach`
- **THEN** every hit has `kind` `coach`

#### Scenario: Too short

- **WHEN** a client GETs `/v1/search?q=a`
- **THEN** the response is HTTP 422

### Requirement: Names searched

A competition SHALL be found by its name. A team SHALL be found by its name and by every spelling the openfootball sources gave it, without a trailing country code. A player SHALL be found by the person's display and full names and by every squad entry's listed and Wikipedia names, and a player of goals alone (catalog: Player catalog) by their display name. A player's seasons, first and last year SHALL count the seasons of their squads and of their goals' matches together. A coach SHALL be found by the person's display name and every coaching entry's listed name. A person who played and coached SHALL be found as a player and as a coach, with the same id.

#### Scenario: A source's spelling

- **GIVEN** openfootball names Inter Milan `Inter (ITA)` in some seasons
- **WHEN** a client searches `inter`
- **THEN** a hit is Inter Milan, with `matched_name` `Inter`

#### Scenario: A scorer without a squad

- **GIVEN** Gerd Müller, a player of goals alone, with goals in 9 seasons
- **WHEN** a client searches `gerd muller`
- **THEN** a hit is that player, with `seasons` 9

### Requirement: Hits and their order

Each hit SHALL give `kind`, `id`, `name` (the entity's own name), `matched_name` (the name that matched), `score` (0 to 1, the closeness of the match), `country` (a competition's or team's country, a person's nationality), `seasons` (how many seasons the entity has in the data), `first_year` and `last_year` (the year its first season starts and its last ends; a season without dates SHALL count the years its label gives, so `1991-92` starts in 1991 and ends in 1992). An entity SHALL appear once per kind, scored by its best-matching name. Hits SHALL be ordered by `score`, then with a name equal to `q` (ignoring case and accents) first, then by `seasons`, highest first, then by `name` and `id`.

#### Scenario: More seasons first

- **WHEN** a client searches `real`
- **THEN** Real Madrid comes before Real Sociedad, both with `score` 1

#### Scenario: A whole name first

- **WHEN** a client searches `france`
- **THEN** the team France comes before Racing Club de France, both with `score` 1, though the club has more seasons

### Requirement: Search follows the data

The names searched SHALL be those of the data as of the last sync: every sync run SHALL rebuild the search index once it has written its data, without making API reads wait.

#### Scenario: A new team after a sync

- **GIVEN** a sync that adds a team
- **WHEN** the sync completes and a client searches the team's name
- **THEN** the team is a hit

## MODIFIED Requirements

### Requirement: Player catalog

The system SHALL maintain a catalog of players, created **only** from Open Football squad files. A player is a person: one record for every squad entry the identity rule (ingestion: Player identity) finds to be the same person, across teams, seasons and competitions.

A player has:

- a UUID
- a `display_name`: the Wikipedia spelling of the person's most recent squad entry that has one (ingestion: Wikipedia squad articles); without one, the spelling with diacritics when the person's squad entries differ only in accents, case or punctuation, and otherwise the spelling of their most recent squad entry, as the source writes it
- optional `full_name`, `given_name`, `family_name` — filled only where the source marks the surname (capitals) or from Wikidata; never by guessing a split, and null when the shown spelling doesn't match the squad entry that marks them
- an optional birth year and date of birth, from Wikipedia when any of the person's squad entries has a Wikipedia date, and otherwise from the squad files
- an optional nationality and primary position, taken from the person's most recent squad entry
- an optional `wikidata_id`, the QID of the article their Wikipedia rows link

A squad entry is one person in one team-season. It has the team, the season, the name as that squad file writes it, an optional shirt number, a position, an optional nationality, and, when a Wikipedia row matched it, the name as Wikipedia writes it.

External identifiers for a player are stored exclusively in `external_ref`.

Player coverage is:

- **complete** for every FIFA World Cup (1930–2026) and FIFA Club World Cup (2000–2025), and for Euro 2021 and 2024 and Copa América 2021 and 2024: Open Football publishes full squad lists for them.
- **none** for the other seasons, including every domestic league and cup: Open Football publishes no squads for them.

#### Scenario: Listing players for a team-season

- **WHEN** a client GETs `/v1/players?team_id={spain}&season_id={euro-2024}`
- **THEN** the API responds 200 with players who appeared in that team-season, each once

#### Scenario: One person across competitions

- **GIVEN** Lionel Messi's squad entries at the 2022 World Cup, the 2024 Copa América and the 2025 Club World Cup
- **WHEN** a client GETs `/v1/players/{id}?expand=squads` with the UUID of any of them
- **THEN** the response is one player whose `squads` lists all three team-seasons

#### Scenario: Spellings that differ only in accents

- **GIVEN** squad entries `Luka Modric` (World Cup 2022) and `Luka Modrić` (Euro 2024), both born in 1985 and both for Croatia
- **WHEN** the squads are ingested
- **THEN** they are one player whose `display_name` is `Luka Modrić`
- **AND** each squad entry keeps the name its file writes

#### Scenario: Wikipedia spelling shown

- **GIVEN** a player whose only squad entry, `Kim Teaho` for Jeonbuk Hyundai Motors at the 2016 Club World Cup, matched the Wikipedia row `Kim Tae-ho`
- **WHEN** a client GETs `/v1/players/{id}?expand=squads`
- **THEN** `display_name` is `Kim Tae-ho`
- **AND** the squad entry has `listed_name` `Kim Teaho` and `wikipedia_name` `Kim Tae-ho`

#### Scenario: Wikipedia date of birth wins

- **GIVEN** the 1930 World Cup squad entry `Guillermo Stabile` for Argentina, born 1906-01-17 by the squad file and 1905-01-17 by the pinned Wikipedia row
- **WHEN** a client GETs `/v1/players/{id}`
- **THEN** `dob` is `1905-01-17` and `birth_year` is 1905

#### Scenario: Nationality per squad

- **GIVEN** Ferenc Puskás's squad entries for Hungary (1954) and Spain (1962), with the same date of birth
- **WHEN** a client GETs `/v1/players/{id}?expand=squads`
- **THEN** the player's `nationality` is `ES`, from the most recent squad entry
- **AND** the 1954 squad entry has nationality `HU` and the 1962 one `ES`

#### Scenario: Names are not split by guessing

- **GIVEN** a squad line `Frenkie de Jong, MF`
- **WHEN** the player is ingested
- **THEN** `display_name` is `Frenkie de Jong`
- **AND** `given_name` and `family_name` are null

#### Scenario: Capitalised surname marks the split

- **GIVEN** a Club World Cup squad line `Lionel MESSI`, matched to the Wikipedia row `Lionel Messi`
- **WHEN** the player is ingested
- **THEN** `display_name` is `Lionel Messi`, `given_name` is `Lionel`, `family_name` is `Messi`
- **AND** no stored name field contains the source capitalisation

#### Scenario: Fully capitalised name is a known-as name

- **GIVEN** a Club World Cup squad line `MARQUINHOS (BRA)`
- **WHEN** the player is ingested
- **THEN** `display_name` is `Marquinhos`
- **AND** `given_name` and `family_name` are null

#### Scenario: Documented missing coverage

- **WHEN** a client GETs `/v1/players?team_id={manchester-united}&season_id={premier-league-2024-25}`
- **THEN** the API responds 200 with an empty list
- **AND** the response includes a `coverage` field indicating `players: "none"`

#### Scenario: Squad list without shirt numbers

- **GIVEN** the 1930 World Cup squad line `Jimmy DOUGLAS, GK, b. 1898/01/12`, with no shirt number
- **WHEN** the squads are ingested
- **THEN** a player `Jimmy Douglas` exists with a squad entry for the United States in 1930, with goalkeeper as position and no shirt number

#### Scenario: Player QID

- **WHEN** a client GETs `/v1/players/{id}` for Thomas Müller
- **THEN** `wikidata_id` is `Q43666`

## ADDED Requirements

### Requirement: Coach catalog

The system SHALL maintain a catalog of coaches, created **only** from the coach lines of pinned Wikipedia squad articles. A coach is a person with at least one coaching entry, and the same person, with the same UUID, as the player they were when both roles link the same QID. A coach has a UUID, a `display_name`, an optional `wikidata_id`, and a `coaching` list in season order with the team, season, role (`HEAD_COACH` or `CARETAKER`) and listed name.

#### Scenario: A coach who was a player

- **GIVEN** Didier Deschamps, a France player in 1998 and France's coach in 2018
- **WHEN** a client GETs `/v1/coaches/{id}` with his player UUID
- **THEN** the response is the coach with that same `id`, whose `coaching` lists France 2014, 2018, 2022 and 2026

### Requirement: Coach endpoints

`GET /v1/coaches` SHALL list coaches, filtered by `team_id` and `season_id` together or by `competition_id`, each person once. `GET /v1/coaches/{id}` SHALL return one, resolving a merged-away UUID as for players. Coach coverage is complete for the seasons whose squads have a pinned Wikipedia article and none for the others, in the same `coverage` field as players.

#### Scenario: Coaches of a team-season

- **WHEN** a client GETs `/v1/coaches?team_id={argentina}&season_id={world-cup-1930}`
- **THEN** the API responds 200 with Francisco Olazar and Juan José Tramutola, each with a `coaching` item for Argentina 1930 with role `HEAD_COACH`

#### Scenario: No coaches for a league season

- **WHEN** a client GETs `/v1/coaches?team_id={real-madrid}&season_id={la-liga-2024-25}`
- **THEN** the API responds 200 with an empty list and `coverage` `coaches: "none"`

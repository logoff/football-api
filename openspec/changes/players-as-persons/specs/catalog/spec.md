## MODIFIED Requirements

### Requirement: Player catalog

The system SHALL maintain a catalog of players, created **only** from Open Football squad files. A player is a person: one record for every squad entry the identity rule (ingestion: Player identity) finds to be the same person, across teams, seasons and competitions.

A player has:

- a UUID
- a `display_name`: the spelling with diacritics when the person's squad entries differ only in accents, case or punctuation, and otherwise the spelling of their most recent squad entry, as the source writes it
- optional `full_name`, `given_name`, `family_name` — filled only where the source marks the surname (capitals) or from Wikidata; never by guessing a split
- an optional birth year and date of birth
- an optional nationality and primary position, taken from the person's most recent squad entry

A squad entry is one person in one team-season. It has the team, the season, the name as that squad file writes it, an optional shirt number, a position and an optional nationality.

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

- **GIVEN** a Club World Cup squad line `Lionel MESSI`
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

### Requirement: Stable identifiers across sources

Every entity row SHALL be addressable by a server-generated UUID that is the sole canonical identifier for that entity. The system SHALL maintain an `external_ref` mapping that links each canonical UUID to zero or more identifiers in external sources.

No external source SHALL be privileged in the schema: `external_ref.source` is a freeform label (initially `wikidata`, `openfootball`; extensible without schema changes).

When player records are merged into one person, the person SHALL keep the oldest of their UUIDs, and every other UUID SHALL remain an alias of it: a lookup by an alias returns the person, with the surviving UUID as its `id`. Lists and filters SHALL accept only surviving UUIDs.

#### Scenario: Re-ingestion uses external refs to avoid duplicates

- **GIVEN** a team was previously ingested and has `external_ref(source=wikidata, source_id=Q8682)`
- **WHEN** the same team is encountered in a subsequent sync (from any source that supplies a known external ID)
- **THEN** the existing canonical UUID is reused, the row is updated in place rather than duplicated

#### Scenario: New source adds an external ID to an existing entity

- **GIVEN** a team already exists with `external_ref(source=wikidata, source_id=Q8682)`
- **WHEN** ingestion from Open Football encounters `Real Madrid CF`, listed as an alias of that team in `seeds/teams.yaml`
- **THEN** an `external_ref(source=openfootball, source_id="Real Madrid CF")` row exists pointing at the same canonical UUID
- **AND** no new team row is created

#### Scenario: Lookup by a merged player's old UUID

- **GIVEN** two player records, `A` (older) and `B`, merged into one person
- **WHEN** a client GETs `/v1/players/{B}`, or queries GraphQL `player(id: B)`
- **THEN** the response is the person, with `id` `A`

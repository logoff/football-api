## MODIFIED Requirements

### Requirement: Player catalog

The system SHALL maintain a catalog of players, created **only** from Open Football squad files, for seasons without them from their pinned Wikipedia squads articles, and from the Wikidata QIDs of Wikipedia box scorers (ingestion: Scorers by QID). A player is a person: one record for every squad entry the identity rule (ingestion: Player identity) finds to be the same person, across teams, seasons and competitions, together with the goals whose scorer has that person's QID; a player no squad lists is a person of their goals alone.

A player has:

- a UUID
- a `display_name`: the Wikipedia spelling of the person's most recent squad entry that has one (ingestion: Wikipedia squad articles); without one, the spelling with diacritics when the person's squad entries differ only in accents, case or punctuation, and otherwise the spelling of their most recent squad entry, as the source writes it
- optional `full_name`, `given_name`, `family_name` — filled only where the source marks the surname (capitals) or from Wikidata; never by guessing a split, and null when the shown spelling doesn't match the squad entry that marks them
- an optional birth year and date of birth, from Wikipedia when any of the person's squad entries has a Wikipedia date, and otherwise from the squad files
- an optional nationality and primary position, taken from the person's most recent squad entry
- an optional `wikidata_id`, the QID of the article their Wikipedia rows link

A squad entry is one person in one team-season. It has the team, the season, the name as that squad file writes it (followed by the shirt number in parentheses when the squad lists that name for two players), an optional shirt number, an optional position, an optional nationality, and, when a Wikipedia row matched it, the name as Wikipedia writes it.

External identifiers for a player are stored exclusively in `external_ref`.

Player coverage is:

- **complete** for every FIFA World Cup (1930–2026) and FIFA Club World Cup (2000–2025), and for Euro 2021 and 2024 and Copa América 2021 and 2024: Open Football publishes full squad lists for them.
- **complete** for every other Euro (1960–2016) and Copa América (1916–2019), and every Africa Cup of Nations (1957–2025): their squads come from English Wikipedia's squads articles.
- **none** for the other seasons, including every domestic league and cup: neither source has squads for them.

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

#### Scenario: Squad line without a birth date

- **GIVEN** the 1930 World Cup squad line `Alberto DENEGRI, MF,`, with no birth date
- **WHEN** the squads are ingested
- **THEN** Peru's 1930 squad has the entry `Alberto Denegri`, with midfielder as position and no birth year

#### Scenario: Manager line before 1954

- **GIVEN** the 1934 World Cup squad line `James McREA (SCO), MG, b. 1894/09/02` for Egypt
- **WHEN** the squads are ingested
- **THEN** Egypt's 1934 squad has no entry for him

#### Scenario: One name for two players of a squad

- **GIVEN** the 2010 World Cup squad lines `14, PAK Nam Chol, DF, b. 1988/10/03` and `4, PAK Nam Chol, MF, b. 1985/07/02` for North Korea
- **WHEN** the squads are ingested
- **THEN** North Korea's 2010 squad has the entries `Pak Nam Chol (14)` and `Pak Nam Chol (4)`, two people

#### Scenario: A player of goals alone

- **GIVEN** box goals of the European Cup and the Cup Winners' Cup linked to Gerd Müller's article, and no squad entry with its QID
- **WHEN** a client GETs `/v1/players/{id}?expand=squads` with his UUID
- **THEN** the player is `Gerd Müller` with an empty `squads` list, and every one of those goals references him

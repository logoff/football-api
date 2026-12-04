## MODIFIED Requirements

### Requirement: Idempotency

All ingestion writes SHALL be idempotent: re-running sync with no source-data changes SHALL produce a database state byte-for-byte equivalent to the prior state for the rows it manages.

Reconciliation order — when ingesting an entity from a source record carrying `(source, source_id)`:

1. **Look up by `external_ref(source, source_id)`.** If a canonical UUID is found, reuse it.
1. **Else look up by the entity's natural key** (below). If found, reuse the canonical UUID and write a new `external_ref` row linking the source to it.
1. **Else create a new canonical row** and write the `external_ref` row.

Natural keys for step 2:

- competitions — none beyond step 1: competitions are created only from `seeds/competitions.yaml` and matched through their Wikidata QID
- seasons — `(competition_id, label)`
- teams — none beyond step 1: teams are created only from `seeds/teams.yaml` and matched through their Open Football spellings and Wikidata QID. A spelling listed under one entry that still points at the team another entry claims through its QID has moved: its reference is released first, so the entry it moved to resolves to its own team. A team's Wikidata reference is the one its entry names; a corrected QID replaces the old one
- squad entries — `(team_id, season_id, listed name)`, created only from squad files. The player an entry belongs to is decided by the identity pass (Player identity), not by this key
- venues — `(name, city)`
- matches — `(season_id, stage, home_team_id, away_team_id, occurrence)`; kickoff is an attribute, not part of the key. A source match with no row under that key reuses a match of the same season, teams and date (within a day) that this sync hasn't matched yet, so a relabelled round keeps its UUID. Failing that, the match the same source listing (file, stage and spellings) was synced to follows the listing to its new teams, keeping its UUID. After a season syncs, teams that no longer play in it leave the season, and matches of that season the source no longer lists are deleted, with their goals, lineup entries, substitutions, cards, verification status and external references
- goals — `(match_id, ordinal)`; goals have no `external_ref` rows, and ordinals beyond the source's goal count are deleted
- lineup entries, substitutions and cards — `(match_id, side, ordinal)`; like goals, they have no `external_ref` rows, and ordinals beyond the source's count for that side are deleted

No source is privileged in this algorithm: the same reconciliation flow applies whether the inbound record came from Wikidata, Open Football, or any future source.

#### Scenario: Unchanged sources produce an unchanged database

- **GIVEN** a database after a successful sync
- **WHEN** sync runs again with no source-data changes
- **THEN** every managed row, including every UUID, is identical to before

#### Scenario: Goal list shrinks after a source correction

- **GIVEN** a match synced with 3 goals (ordinals 1–3)
- **WHEN** the source is corrected to list 2 goals and sync runs
- **THEN** goals with ordinals 1 and 2 keep their UUIDs and are updated in place
- **AND** the goal with ordinal 3 is deleted

#### Scenario: Round relabelled in the source

- **GIVEN** a synced Coupe de France season whose round headed `10. Runde` (stage `ROUND`) is renamed `Round of 32` in the source
- **WHEN** sync runs
- **THEN** those matches keep their UUIDs, now with stage `R32`
- **AND** the season has the same number of matches as before

#### Scenario: Match removed from the source

- **GIVEN** a synced season and a source correction that removes one match
- **WHEN** sync runs
- **THEN** that match, its goals, its events and its verification status are deleted
- **AND** every other match keeps its UUID

#### Scenario: Spelling moved to its own club

- **GIVEN** a synced database where `Liverpool (URU)` was listed under Liverpool F.C. of England
- **WHEN** `seeds/teams.yaml` moves it to a new entry for Liverpool F.C. (Montevideo) and sync runs
- **THEN** a team row for the Montevideo club exists, and the matches listed with that spelling point at it, keeping their UUIDs
- **AND** Liverpool F.C. of England keeps its UUID, no longer has the moved spelling, and leaves the seasons it only played through it

#### Scenario: Corrected Wikidata QID

- **GIVEN** a team synced with a wrong QID
- **WHEN** its entry is corrected and sync runs
- **THEN** the team keeps its UUID and its only Wikidata reference is the corrected QID

#### Scenario: Unchanged squads keep their people

- **GIVEN** a database after a successful sync, with players merged across competitions
- **WHEN** sync runs again, for every competition or for one, with no source-data changes
- **THEN** every player, squad entry and alias is identical to before, UUIDs included

## ADDED Requirements

### Requirement: Player identity

After every sync, the system SHALL group all squad entries into players with one rule, independent of sync order and scope. Two squad entries SHALL be the same person when:

- their names match ignoring case, accents and punctuation, and
- their birth years are equal, and
- either both dates of birth are known and equal, or at least one is unknown and their nationalities are equal.

An entry that would join more than one person SHALL stay its own.

#### Scenario: Same name, year and date of birth

- **GIVEN** squad entries `Cristiano Ronaldo` at the 2022 World Cup and at Euro 2024 for Portugal, one with date of birth 1985-02-05 and the other with only the year 1985
- **WHEN** the identity pass runs
- **THEN** they are one player

#### Scenario: Different dates of birth are different people

- **GIVEN** squad entries `Danilo` born 1991-07-15 and `Danilo` born 1991-09-09
- **WHEN** the identity pass runs
- **THEN** they are two players

#### Scenario: Same date of birth and surname, different names

- **GIVEN** squad entries `Rene Van De Kerkhof` and `Willy Van De Kerkhof`, both born 1951-09-16
- **WHEN** the identity pass runs
- **THEN** they are two players

#### Scenario: Ambiguous entry without a date of birth

- **GIVEN** two Brazilian players `Danilo` born 1991-07-15 and 1991-09-09, and a Brazil squad entry `Danilo` with only the year 1991
- **WHEN** the identity pass runs
- **THEN** that entry is a third player

#### Scenario: Order of syncs doesn't matter

- **GIVEN** two empty databases
- **WHEN** one syncs the World Cup and then the Euro, and the other the Euro and then the World Cup
- **THEN** both group the same squad entries into the same players

### Requirement: Merged players keep a UUID

Each player the identity pass forms SHALL keep the UUID most of its entries already pointed to, the oldest on a tie; a group none of whose entries had a player gets a new one. A UUID left without entries SHALL become an alias of the player that took most of its entries. Goals, line-up entries, substitutions and cards SHALL point at the surviving player.

#### Scenario: Merge keeps the majority UUID

- **GIVEN** a person with three squad entries, two pointing at player `A` and one at player `B`
- **WHEN** the identity pass joins them
- **THEN** the player is `A`, and `B` is an alias of `A`
- **AND** goals and events that pointed at `B` point at `A`

### Requirement: Player overrides from the seed

`seeds/players.yaml` SHALL list corrections to the identity rule, each with a source: `same` joins squad entries the rule keeps apart (different spellings of one person), and `distinct` keeps apart entries the rule would join. A squad entry SHALL be named by its competition's Wikidata QID, season label, team and listed name. An override naming an entry missing from a season that has squad entries SHALL fail the sync. An entry from a season not in the database is skipped.

#### Scenario: Two spellings of one person

- **GIVEN** squad entries `Willi Schmaus` (Austria, 1934) and `Willibald Schmaus` (Germany, 1938), with the same date of birth, and a `same` override listing both
- **WHEN** the identity pass runs
- **THEN** they are one player

#### Scenario: Override names a missing entry

- **GIVEN** a `same` override naming a squad entry of a synced season that its squad file doesn't list
- **WHEN** sync runs
- **THEN** sync fails, naming the override

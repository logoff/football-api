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
- coaching entries — `(team_id, season_id, ordinal)`, created only from Wikipedia squad articles; ordinals beyond the coaches a section names are deleted. The person an entry belongs to is decided by the identity pass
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
- **THEN** every player, coach, squad entry, coaching entry and alias is identical to before, UUIDs included

### Requirement: Player identity

After every sync, the system SHALL group all squad entries and coaching entries into people with one rule, independent of sync order and scope:

- Entries with the same Wikidata QID SHALL be the same person, and entries with different QIDs SHALL NOT be.
- Two squad entries, at least one without a QID, SHALL be the same person when their names match ignoring case, accents and punctuation, their birth years are equal, and either both dates of birth are known and equal, or at least one is unknown and their nationalities are equal. An entry's date of birth is the one its Wikipedia row gives, or else the one its squad file gives.
- A coaching entry without a QID SHALL be a person of its own.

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

- **GIVEN** two Brazilian players `Danilo` born 1991-07-15 and 1991-09-09, and a Brazil squad entry `Danilo` with only the year 1991 and no QID
- **WHEN** the identity pass runs
- **THEN** that entry is a third player

#### Scenario: Order of syncs doesn't matter

- **GIVEN** two empty databases
- **WHEN** one syncs the World Cup and then the Euro, and the other the Euro and then the World Cup
- **THEN** both group the same squad entries into the same players

#### Scenario: Spellings joined by their QID

- **GIVEN** squad entries `Thomas Mueller` (World Cup 2014) and `Thomas Müller` (Euro 2024), whose Wikipedia rows both link Q43666
- **WHEN** the identity pass runs
- **THEN** they are one player

#### Scenario: Different QIDs stay apart

- **GIVEN** Sweden squad entries `Jan Olsson` at the 1970 and 1974 World Cups, with the same date of birth in the squad files, whose Wikipedia rows link two different articles
- **WHEN** the identity pass runs
- **THEN** they are two players

#### Scenario: A coach who was a player

- **GIVEN** a squad entry `Didier Deschamps` for France in 1998 and a coaching entry for France in 2018, both linked to Q508711
- **WHEN** the identity pass runs
- **THEN** they are one person, who is both a player and a coach, with one UUID

### Requirement: Player overrides from the seed

`seeds/players.yaml` SHALL list corrections to the identity rule and to name resolution, each with a source: `same` joins entries the rule keeps apart (different spellings of one person, or different QIDs of one person), `distinct` keeps apart entries the rule would join, even with the same QID, and `names` maps a spelling that goals and events use in one team-season to the squad entry it names. An entry SHALL be named by its competition's Wikidata QID, season label, team and listed name, with `role: coach` for a coaching entry. An override naming an entry missing from a season that has squad entries SHALL fail the sync. An entry from a season not in the database is skipped.

#### Scenario: Two spellings of one person

- **GIVEN** squad entries `Willi Schmaus` (Austria, 1934) and `Willibald Schmaus` (Germany, 1938), with the same date of birth, and a `same` override listing both
- **WHEN** the identity pass runs
- **THEN** they are one player

#### Scenario: Override names a missing entry

- **GIVEN** a `same` override naming a squad entry of a synced season that its squad file doesn't list
- **WHEN** sync runs
- **THEN** sync fails, naming the override

#### Scenario: A spelling the names don't decide

- **GIVEN** World Cup 1990, whose Belgium squad lists `Marc De Grijse` and `Marc Emmers`, and a `names` override mapping `Marc Degryse` to `Marc De Grijse`
- **WHEN** the match Belgium v South Korea is ingested
- **THEN** the goal by `Marc Degryse` references the squad entry `Marc De Grijse`

#### Scenario: Override against a QID

- **GIVEN** two squad entries whose Wikipedia rows link the same QID, and a `distinct` override naming one of them
- **WHEN** the identity pass runs
- **THEN** they are two players

## ADDED Requirements

### Requirement: Wikipedia squad articles

A season with squads MAY name its English Wikipedia squads article in `squads.wikipedia`, pinned to a revision ID and read only from that revision. Each team section of the article SHALL go to the season's team whose squad entries match most of its rows, if that team is unique, matches at least half the rows, and takes no other section. Otherwise the season's squads read SHALL fail, naming the section, and leave its stored entries as they were.

#### Scenario: Sections find their teams

- **GIVEN** the pinned `2018 FIFA World Cup squads` article and the 32 squads of the 2018 World Cup
- **WHEN** the sync runs
- **THEN** each of the 32 sections annotates the squad entries of its own team

#### Scenario: Section that matches no team

- **GIVEN** a pinned squads article with a section whose rows match no squad of the season
- **WHEN** the sync runs
- **THEN** the season's squads read fails, naming the section, and its stored entries are unchanged

### Requirement: Squad rows annotate entries

Within a team, each article row SHALL annotate the squad entry it matches most strongly by name, date of birth and shirt number, if that entry is unique and not taken by an earlier row. An annotated entry SHALL store the row's name as Wikipedia writes it, its date of birth, and the linked article's Wikidata QID. Leftover rows and entries SHALL be logged. The squad file stays the only source of squad membership.

#### Scenario: Shirt number and a shared name word

- **GIVEN** the 2016 Club World Cup squad entry `Kim Teaho`, shirt 31, for Jeonbuk Hyundai Motors, and the pinned article's row `31 GK Kim Tae-ho`
- **WHEN** the sync runs
- **THEN** the entry has Wikipedia name `Kim Tae-ho`

#### Scenario: Accents and QID from the article

- **GIVEN** the 1998 World Cup squad entry `Lothar Matthaeus`, shirt 8, for Germany, and the pinned `1998 FIFA World Cup squads` row `8 MF Lothar Matthäus`, linked to `Lothar Matthäus`
- **WHEN** the sync runs
- **THEN** the entry keeps `listed_name` `Lothar Matthaeus`, and has Wikipedia name `Lothar Matthäus` and QID Q36386

#### Scenario: Date of birth for a squad file that gives only the year

- **GIVEN** the Euro 2024 squad entry `Manuel Neuer` for Germany, with birth year 1986, and the pinned `UEFA Euro 2024 squads` row giving 1986-03-27
- **WHEN** the sync runs
- **THEN** the entry has Wikipedia date of birth 1986-03-27, and its birth year stays 1986

#### Scenario: Row with no squad entry

- **GIVEN** an article row for a player the squad file doesn't list
- **WHEN** the sync runs
- **THEN** no squad entry is created, and the row is logged

### Requirement: Squad article QIDs are cached

The titles a pinned squads article links SHALL be resolved to Wikidata QIDs once per revision, following redirects, and the resolution kept under `SOURCES_DIR` with the revision. If it can't be fetched, the season's squads read SHALL fail as for an unreachable revision.

#### Scenario: Second sync

- **GIVEN** a sync that read every pinned squads article and resolved its titles
- **WHEN** the sync runs again with the same pins
- **THEN** no request is sent to Wikipedia

#### Scenario: Redirected title

- **GIVEN** rows linking `Billy Wright (footballer born 1924)` and `Billy Wright (footballer, born 1924)`, one a redirect to the other
- **WHEN** the titles are resolved
- **THEN** both rows have the same QID

### Requirement: Coaching entries from squad articles

For each team section matched to a team, the sync SHALL store one coaching entry per coach the section's coach line names (`Head coach`, `Head coaches`, `Coach`, `Manager` or a caretaker label): the name as written, a role (`HEAD_COACH`, or `CARETAKER` for a caretaker label) and the QID of the coach's linked article. Flag links in the line SHALL NOT be taken for coaches.

#### Scenario: Two head coaches

- **GIVEN** the 1930 World Cup article's Argentina section, whose line reads `Head coaches: Francisco Olazar and Juan José Tramutola`, each linked
- **WHEN** the sync runs
- **THEN** Argentina 1930 has two coaching entries with role `HEAD_COACH`, in that order, each with its coach's QID

#### Scenario: Foreign coach with a flag

- **GIVEN** the 1930 Chile section, whose line is a Hungarian flag linking `Hungary` and then `György Orth`
- **WHEN** the sync runs
- **THEN** Chile 1930 has one coaching entry, `György Orth`, with György Orth's QID

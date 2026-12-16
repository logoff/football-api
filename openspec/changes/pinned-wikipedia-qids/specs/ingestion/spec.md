## ADDED Requirements

### Requirement: Linked titles resolve from the seed

The Wikidata QID of every article title that a pinned revision links SHALL be read from `seeds/wikipedia_qids.yaml`, a committed map from title to QID. The sync SHALL NOT look these titles up on Wikipedia. A title the map gives no QID for, and that the season seed doesn't give one for (`wikipedia_qids`), SHALL fail the season (or its squads read), naming the title and the revision.

#### Scenario: Article moved after the pin

- **GIVEN** the 1960–61 European Cup, pinned to a revision linking `Limerick F.C.`, and the map giving `Limerick F.C.: Q1552212`
- **AND** `Limerick F.C.` has since become a disambiguation page with another QID
- **WHEN** the season is synced with an empty `SOURCES_DIR`
- **THEN** Limerick's matches are stored for the team seeded with Q1552212

#### Scenario: New pin links a title not in the map

- **GIVEN** a season whose new pin links `Treaty United F.C.`, which isn't in the map
- **WHEN** the season is synced
- **THEN** the season fails with an error naming `Treaty United F.C.` and the revision, and its stored matches are unchanged

### Requirement: Filling the title map

A command SHALL add to `seeds/wikipedia_qids.yaml` the titles that the pinned revisions link and the map lacks, each with its current QID (following redirects). It SHALL leave the entries already there unchanged.

#### Scenario: Filling the map

- **GIVEN** that same new pin
- **WHEN** the command that fills the map runs
- **THEN** the map gains `Treaty United F.C.` with its current QID, every other entry stays as it was, and the next sync stores the season

## MODIFIED Requirements

### Requirement: Teams resolved by Wikidata QID

A team in a Wikipedia season SHALL resolve through the Wikidata QID of the club article its box links, as `seeds/wikipedia_qids.yaml` gives it (Linked titles resolve from the seed), to the team seeded with that QID or listing it under `reference_wikidata`. A title the season seed gives a QID for (`wikipedia_qids`) SHALL take that QID instead, whether or not the map has the title. Otherwise, a box linking an article with no QID, or a QID that no team is seeded with, SHALL fail the season, as an unknown spelling does.

#### Scenario: Known club

- **GIVEN** a box linking `Real Madrid CF`, whose QID is Q8682
- **WHEN** it is read
- **THEN** the match's team is the team seeded with Q8682, the same one the openfootball seasons use

#### Scenario: Club not seeded

- **GIVEN** a box linking a club whose QID no team in `seeds/teams.yaml` has
- **WHEN** the season is synced
- **THEN** the season fails with an error naming the article and the QID

#### Scenario: Club article that doesn't exist

- **GIVEN** the 1996–97 UEFA Cup, whose box links `Khazri Buzovna`, an article that doesn't exist, and a season seed giving `Khazri Buzovna: Q2338519`
- **WHEN** it is synced
- **THEN** the match's team is the team seeded with Q2338519

### Requirement: Squad article QIDs are cached

The titles a pinned squads article links SHALL resolve to Wikidata QIDs from `seeds/wikipedia_qids.yaml` (Linked titles resolve from the seed), where a redirected title and its target have the same QID. A title missing from the map SHALL fail the season's squads read, leaving its stored entries as they were.

#### Scenario: Second sync

- **GIVEN** a sync that read every pinned squads article
- **WHEN** the sync runs again with the same pins
- **THEN** no request is sent to Wikipedia

#### Scenario: Redirected title

- **GIVEN** rows linking `Billy Wright (footballer born 1924)` and `Billy Wright (footballer, born 1924)`, one a redirect to the other
- **WHEN** the titles are resolved
- **THEN** both rows have the same QID

### Requirement: Unchanged seasons are skipped

A season whose inputs (the code, its seed entries, `seeds/teams.yaml`, every source file it reads, the revision IDs it is pinned to, and the QIDs `seeds/wikipedia_qids.yaml` gives for the titles its pinned revisions link) are unchanged since its last successful sync SHALL NOT be re-synced, and SHALL log one line saying it is unchanged, with its match count. A season that fails to sync SHALL be synced again on the next run.

#### Scenario: Nothing changed

- **GIVEN** a database after a successful sync
- **WHEN** the sync runs again with the same sources, seeds and code
- **THEN** no season is re-synced
- **AND** every season logs that it is unchanged, with its match count
- **AND** the command exits 0

#### Scenario: Upstream correction to one season

- **GIVEN** a database after a successful sync
- **WHEN** openfootball corrects a score in one season's file and the sync runs
- **THEN** only that season is re-synced, and the corrected score is stored

#### Scenario: Seed or code change

- **GIVEN** a database after a successful sync
- **WHEN** `seeds/teams.yaml` or the code changes and the sync runs
- **THEN** every season is re-synced

#### Scenario: Title map entry corrected

- **GIVEN** a database after a successful sync
- **WHEN** the QID of `Limerick F.C.` in `seeds/wikipedia_qids.yaml` changes and the sync runs
- **THEN** only the seasons whose pinned revisions link `Limerick F.C.` are re-synced

#### Scenario: Title map grows

- **GIVEN** a database after a successful sync
- **WHEN** titles are added to `seeds/wikipedia_qids.yaml` for a new pin and the sync runs
- **THEN** only the season with the new pin is re-synced

#### Scenario: Squad or events file changes

- **GIVEN** a season with a squads or events file
- **WHEN** only that file changes and the sync runs
- **THEN** the season is re-synced

#### Scenario: A failed season is retried

- **GIVEN** a season whose sync failed on the previous run
- **WHEN** the sync runs again with the same sources
- **THEN** the season is synced again

#### Scenario: Pin moved

- **GIVEN** a Wikipedia season after a successful sync
- **WHEN** one of its pins moves to another revision and the sync runs
- **THEN** only that season is re-synced

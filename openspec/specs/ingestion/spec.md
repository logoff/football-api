# ingestion Specification

## Purpose

Bring data from external sources into the canonical schema, idempotently and on demand. Match data comes from the `openfootball/*` GitHub repositories and, for seasons they lack, from pinned revisions of English Wikipedia articles; Wikidata seeds entity identifiers.

## Requirements

### Requirement: On-demand sync

The system SHALL provide a single, idempotent sync command that, when invoked, pulls the latest data from configured sources and reconciles it into the database.

The command is `just sync`, which delegates to `python -m football_api.sync`. The recipe is defined in the project's `justfile`.

#### Scenario: First sync on an empty database

- **GIVEN** an empty database
- **WHEN** `just sync` is run
- **THEN** all in-scope competitions, seasons, teams, players, matches, and goals are populated
- **AND** the command exits 0

#### Scenario: Repeat sync on an already-populated database

- **GIVEN** a database previously populated by a successful sync
- **WHEN** `just sync` is run again with no source-data changes
- **THEN** no duplicate rows are created
- **AND** existing rows are unchanged or updated in place

### Requirement: Open Football text-format parser

The system SHALL parse the Open Football text DSL used in the league repositories (e.g. `openfootball/england`).

The parser handles, at minimum:

- matchday headers (`Matchday N`, `Regular Season - N`, `Round of 16`, `Final`, etc.)
- cup round headers (`Round N`, `N. Round`, `N. Runde`, `1st Round`, `First round`, `Preliminary round`, `Quarterfinals`, `Semi-finals`, etc.)
- group headers in English or German (`Group A`, `Gruppe G`, `Gruppe 1`) and placement matches (`Match for fifth place`, `5th Place`, `Bronze final`)
- date markers, with or without a weekday (`Fri Aug 15`, `June 14`, `Jun 14 2016`), on their own line or at the start of a match line, optionally followed by a kickoff time and a venue (`June 10 @ Düsseldorf  West Germany 1-1 Italy`, `Jul 1  21:45  Argentina 1-1 Bolivia`)
- match lines with home team, away team, and final score
- comments (lines starting with `#`) and blank lines
- team-name aliases (e.g. `Man United` → `Manchester United`)

#### Scenario: Unknown team name produces an explicit error

- **GIVEN** a match line referencing a team not present in the alias map nor the database
- **WHEN** the parser processes the line
- **THEN** sync fails with a clear error identifying the file path, line number, and unresolved team name
- **AND** no partial writes are committed for that file

#### Scenario: Numbered round headers

- **WHEN** the headers `Round 3`, `2. Round` and `10. Runde` are parsed
- **THEN** they map to stage `ROUND` with numbers 3, 2 and 10

#### Scenario: Preliminary round

- **WHEN** the header `Preliminary round` is parsed
- **THEN** it maps to stage `PRELIMINARY` with no number

#### Scenario: Unrecognised round header

- **WHEN** a header matches no stage rule
- **THEN** the season's sync fails with an error naming the label, and the other seasons are synced

#### Scenario: Date at the start of a match line

- **GIVEN** the line `June 10 @ Düsseldorf     West Germany     1-1 Italy` in a file for 1988
- **WHEN** it is parsed
- **THEN** it is a match West Germany v Italy on 1988-06-10, 1–1, at venue city Düsseldorf

#### Scenario: German group header

- **WHEN** the header `Gruppe G` is parsed
- **THEN** it maps to stage `GROUP`

#### Scenario: Bronze final

- **WHEN** the header `Bronze final` (World Cup 2026) is parsed
- **THEN** it maps to stage `THIRD_PLACE`, not `FINAL`

### Requirement: Open Football JSON path

The system SHALL prefer reading from Open Football JSON mirrors (when available and current for the target season) over text parsing. A mirror SHALL NOT be current when it lists fewer goals than the season's text file.

#### Scenario: JSON present and current

- **WHEN** a JSON file is found for the target competition-season under `openfootball/football.json` (or equivalent)
- **AND** the JSON file's coverage is current for the requested edition
- **THEN** ingestion reads from JSON in preference to the text DSL

#### Scenario: Text file with scorers

- **GIVEN** Premier League 2025-26, whose text file lists 1,045 goals and whose JSON mirror has every result but no goals
- **WHEN** the season syncs
- **THEN** it is read from the text file, with its goals, and its scorer coverage is `full`
- **AND** a goal the file credits to `MOHAMED SALAH` has `scorer_name` `Mohamed Salah`

### Requirement: Wikidata SPARQL seed

The Wikidata QIDs of competitions and teams SHALL come from the curated seed files and be stored as `external_ref` rows when the seeds are loaded, so entity identity never depends on Wikidata being reachable. The system SHALL then query the public Wikidata SPARQL endpoint to confirm that each seeded QID still exists, and log a warning for any that was deleted or merged. If the endpoint can't be reached or its answer can't be read, the check SHALL be skipped with an error logged, and the sync SHALL go on.

#### Scenario: Wikidata endpoint unavailable

- **GIVEN** the Wikidata SPARQL endpoint returns 5xx, times out or answers with JSON that can't be read
- **WHEN** sync runs
- **THEN** the Wikidata phase logs an error and is skipped
- **AND** subsequent phases (Open Football) proceed using existing `external_ref` rows if any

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

### Requirement: Source attribution

For every entity ingested, the system SHALL record which source(s) contributed to it via `external_ref` rows.

#### Scenario: Auditing where a team came from

- **GIVEN** a team `Real Madrid` ingested first from Wikidata then enriched from Open Football
- **WHEN** an operator queries `external_ref` for that team
- **THEN** rows for both sources are present with their respective source IDs

### Requirement: Competition-scoped sync

The sync command SHALL accept `--competition <Wikidata QID>`, repeatable, to sync only those competitions. Without it, every configured competition is synced. An unknown QID SHALL fail the command before any database write.

#### Scenario: Sync only La Liga

- **WHEN** `python -m football_api.sync --competition Q324867` is run
- **THEN** only La Liga's configured seasons are pulled and reconciled
- **AND** other competitions' rows are unchanged

#### Scenario: Unknown competition

- **WHEN** the sync is run with `--competition Q1`
- **THEN** it exits non-zero with an error naming `Q1`
- **AND** nothing is written to the database

### Requirement: Verification after sync

The sync command SHALL accept `--verify`. With it, the synced competitions that have a verification reference are verified after a successful sync. Competitions without a reference are skipped silently.

#### Scenario: Sync and verify La Liga

- **WHEN** `python -m football_api.sync --competition Q324867 --verify` is run
- **THEN** La Liga is synced and then every configured La Liga season is verified

#### Scenario: Sync and verify several leagues

- **WHEN** the sync is run with `--competition` for the Premier League, Bundesliga, Serie A and Ligue 1, and `--verify`
- **THEN** the four leagues are synced and then every configured season that names an article is verified

#### Scenario: Verify requested for a competition without a reference

- **WHEN** the sync is run with `--competition Q18756 --verify` (UEFA Champions League)
- **THEN** the Champions League is synced and no verification is attempted

### Requirement: Unattended runs

The sync command SHALL be safe to run unattended on a schedule. It SHALL exit 0 when every requested competition synced, even if verification found mismatches or its reference was unavailable. It SHALL exit non-zero when any requested competition failed to sync, after syncing the others. It SHALL log one summary line per competition and season.

#### Scenario: Mismatches don't fail the run

- **GIVEN** verification finds a `MISMATCH`
- **WHEN** the scheduled sync finishes
- **THEN** it exits 0

#### Scenario: One season fails to parse

- **GIVEN** one configured season's source file can't be parsed
- **WHEN** the sync runs
- **THEN** the other seasons are synced and committed
- **AND** the failing season has no partial writes
- **AND** the command exits non-zero

#### Scenario: Database schema behind the code

- **GIVEN** a database whose migrations are older than the running code
- **WHEN** the sync starts
- **THEN** it exits non-zero without writing, with an error saying the schema must be migrated first

#### Scenario: Concurrent runs

- **GIVEN** a sync is already running against the database
- **WHEN** a second sync starts
- **THEN** the second one exits non-zero without writing, with an error saying a sync is in progress

### Requirement: Configurable sources directory

The sync SHALL clone and update sources under the directory set by the `SOURCES_DIR` setting, so a read-only container can point it at a writable volume. The published container image SHALL be able to run the sync.

#### Scenario: Sync from the container image

- **GIVEN** the published image, with `SOURCES_DIR` set to a writable empty directory and `DATABASE_URL` set
- **WHEN** `python -m football_api.sync --competition Q324867 --verify` is run as the container command
- **THEN** sources are cloned into that directory and the sync and verification complete

### Requirement: Year-scoped team spellings

A `seeds/teams.yaml` spelling MAY apply only from or until a season's start year (`{name: "Yugoslavia", until: 1992}`). A source name SHALL resolve to the team of its plain spelling, or else to the one year-scoped spelling of that name whose years cover the season. Spellings of one name SHALL NOT overlap in years, nor be both plain and year-scoped; the seed load fails otherwise.

#### Scenario: Same name, two teams

- **GIVEN** `Yugoslavia` is the 1920–1992 team until 1992 and FR Yugoslavia (Serbia and Montenegro) from 1993
- **WHEN** the 1990 and 1998 World Cups sync
- **THEN** the 1990 matches belong to Yugoslavia and the 1998 matches to Serbia and Montenegro

### Requirement: Listings follow their team

A spelling removed from a `seeds/teams.yaml` entry SHALL no longer name its team. Matches and squad players whose listing then resolves to another team SHALL follow it and keep their UUIDs.

#### Scenario: Matches and players follow a re-scoped spelling

- **GIVEN** the 1998 World Cup synced while `Yugoslavia` was a plain spelling of the 1920–1992 team
- **WHEN** the spelling becomes year-scoped and sync runs
- **THEN** the 1998 Yugoslavia matches and squad players belong to Serbia and Montenegro, with the same UUIDs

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

### Requirement: Forced full sync

The sync command SHALL accept `--full`, which re-syncs every requested season whether or not its inputs changed.

#### Scenario: Forced full run

- **WHEN** the sync is run with `--full`
- **THEN** every requested season is re-synced, whatever its stored fingerprint

### Requirement: Wikipedia season source

A season seeded with `wikipedia_source` SHALL be read from the match boxes, or for a league season the results grids, of the English Wikipedia pages it lists, each pinned to a revision ID, and SHALL NOT be read from the live pages. The pages are the season article and the sub-articles it needs. Each box is used once, and a match boxed on two of the season's pages with the same date, the same two clubs after their titles resolve to teams, and the same goals for each club, is one match: the first page's box is kept, whichever titles or home side the other gives. A box's date is read from its {{Start date}}, or from its text as `14 November 2023`, `November 14, 2023` or `2023-11-14`. A season seeded with both a Wikipedia source and an openfootball file SHALL fail the seed load.

#### Scenario: Season read from pinned revisions

- **GIVEN** European Cup 1955-56 pinned to revision 1384458360 of `1955–56 European Cup`
- **WHEN** the sync runs
- **THEN** the season has the 29 matches of that revision's boxes, each `COMPLETED` with its date and score

#### Scenario: Article edited after pinning

- **GIVEN** a pinned season whose article has since been edited on Wikipedia
- **WHEN** the sync runs
- **THEN** the stored matches still come from the pinned revision

#### Scenario: Unrelated sub-articles

- **GIVEN** the article `1960–61 European Cup`, which links `1960–61 European Cup Winners' Cup`
- **WHEN** its pins are written
- **THEN** the Winners' Cup article is not pinned, and none of its matches are stored in the European Cup season

#### Scenario: League season read from its results grid

- **GIVEN** La Liga 1929 pinned to a revision of `1929 La Liga`, whose results grid has 10 clubs
- **WHEN** the sync runs
- **THEN** the season has 90 `COMPLETED` matches with stage `LEAGUE`, one per filled cell, each with its score and no date
- **AND** the two relegation play-off boxes on the same page are not stored

#### Scenario: Final boxed in the edition and its finals article

- **GIVEN** the 1966 Copa Libertadores pinned with its article, which boxes the final's three matches linking `C.A. Peñarol`, and its `Finals` sub-article, which links `Peñarol` and gives the play-off with the sides swapped
- **WHEN** it is synced
- **THEN** the season has three `FINAL` matches, not six

#### Scenario: Misdated replay

- **GIVEN** the FA Cup 2013-14, whose article dates the Oldham Athletic v Wolverhampton Wanderers first-round match (1–1) and its replay (Wolverhampton Wanderers v Oldham Athletic, 1–2) the same day
- **WHEN** it is synced
- **THEN** both matches are stored

#### Scenario: Box dated with a bare ISO date

- **GIVEN** a 2007 Copa Libertadores first-stage box whose date cell reads `2007-01-30`
- **WHEN** it is read
- **THEN** the match is dated 30 January 2007

### Requirement: Pinned revisions are cached

A pinned revision SHALL be fetched from Wikipedia at most once and kept under `SOURCES_DIR`. If a revision can't be fetched, that season's sync SHALL fail and leave its stored data as it was, as for a source file that can't be parsed.

#### Scenario: Second sync

- **GIVEN** a sync that fetched every pinned revision
- **WHEN** the sync runs again with the same pins
- **THEN** no request is sent to Wikipedia for those revisions

#### Scenario: Wikipedia unreachable

- **GIVEN** a season whose pin moved to a revision that isn't cached
- **WHEN** the sync runs and Wikipedia can't be reached
- **THEN** that season fails, its stored matches are unchanged, and the other seasons sync

### Requirement: Stage from section headings

Each match box SHALL take its stage, and its group or round number where there is one, from the section heading above it: preliminary round, numbered round, group, quarter-finals, semi-finals, third place (`Third place play-off`, `Third-place match`), final (`Final`, `Finals`), and their variants. A replay or play-off of a tie SHALL keep the stage of that tie. A heading that only wraps rounds (`Knockout phase`, `Final phase`, `Final stages`, `Tournament phase`, `Qualifying phase`) SHALL name no stage, so the round under it decides. A heading that names a single tie of its round (`Match A`, `Match G1`, `Match S4`) SHALL name no stage either, so the round above it decides. In a `SUPER_CUP` competition, a box whose headings name no stage once those are set aside (none left, or only `Match`, `Match details` or `Details`) SHALL be the final, at stage `FINAL`. Elsewhere, a box under a heading that maps to no stage SHALL fail the season.

#### Scenario: Numbered rounds and groups

- **GIVEN** boxes under `First round`, `Group B` and `Quarter-finals`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 1, `GROUP` with group `B`, and `QF`

#### Scenario: Unknown heading

- **GIVEN** a box under the heading `Trivia`
- **WHEN** the season is synced
- **THEN** the season fails with an error naming the page, revision and heading

#### Scenario: Round under a phase wrapper

- **GIVEN** the 1999–2000 UEFA Cup box under `Final phase / Third round`
- **WHEN** it is read
- **THEN** its stage is `ROUND` with matchday 3, not `FINAL`

#### Scenario: Two-legged final

- **GIVEN** the 1975 Copa América boxes under `Knockout stage / Finals`: two legs and a play-off
- **WHEN** they are read
- **THEN** all three have stage `FINAL`

#### Scenario: Third-place match

- **GIVEN** the 1993 Copa América box under `Knockout stage / Third-place match`
- **WHEN** it is read
- **THEN** its stage is `THIRD_PLACE`

#### Scenario: Round under the final stages

- **GIVEN** the 2025 Copa Sudamericana boxes under `Final stages / Knockout round play-offs`
- **WHEN** they are read
- **THEN** their stage is `PLAYOFF`, not `FINAL`

#### Scenario: Super cup final under a details heading

- **GIVEN** the 2023 UEFA Super Cup box under `Match / Details`, and the 1987 European Super Cup boxes under `Match details / First leg` and `Match details / Second leg`
- **WHEN** they are read
- **THEN** all three have stage `FINAL`

#### Scenario: Four-team super cup

- **GIVEN** the 2026 Supercopa de España boxes under `Matches / Semi-finals` and `Matches / Final`
- **WHEN** they are read
- **THEN** two have stage `SF` and one `FINAL`

#### Scenario: Details heading outside a super cup

- **GIVEN** a cup season's article with a box under `Match details`
- **WHEN** the season is read
- **THEN** the season fails with an error naming the heading

#### Scenario: Tie headings

- **GIVEN** the 2010 Copa Libertadores boxes under `Round of 16 / Match A` and `Quarterfinals / Match S1`, and its `First Stage` sub-article's boxes under `Matches / Match G1`, seeded with `rounds: {First Stage: Round 1}`
- **WHEN** they are read
- **THEN** their stages are `R16`, `QF` and `ROUND` with matchday 1

### Requirement: Teams resolved by Wikidata QID

A team in a Wikipedia season SHALL resolve through the Wikidata QID of the club article its box links, as `seeds/wikipedia_qids.yaml` gives it (Linked titles resolve from the seed), to the team seeded with that QID or listing it under `reference_wikidata`. A title the season seed gives a QID for (`wikipedia_qids`) SHALL take that QID instead, whether or not the map has the title. A title the map records with no item SHALL resolve to the team whose entry lists its title-map key under `wikipedia` (a Spanish title as `[es] Title`). Otherwise, a box linking an article with no QID, or a QID that no team is seeded with, SHALL fail the season, as an unknown spelling does.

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

#### Scenario: Club named by its title

- **GIVEN** the Copa del Rey 1990-91, whose Spanish box links `Club Deportivo Larramendi`, which has no item, and a team entry listing `[es] Club Deportivo Larramendi` without a QID
- **WHEN** it is synced
- **THEN** the match's team is that entry's team, and every other season linking the title has the same team

#### Scenario: A red link to a club with an item

- **GIVEN** a Spanish box linking `Melilla Club de Fútbol`, which has no item, and Melilla CF's entry (Q109727833) listing `[es] Melilla Club de Fútbol`
- **WHEN** it is synced
- **THEN** the match's team is Melilla CF

### Requirement: Walkovers

A box with no result (`w/o`, `Walkover`, or a tie a club withdrew from) SHALL be stored `CANCELLED` without a score. A box marked awarded SHALL be stored `COMPLETED`, flagged `awarded`, with the score it gives.

#### Scenario: Withdrawal

- **GIVEN** the 1961-62 box Linfield v Vorwärts Berlin (article `1. FC Frankfurt`), which gives no result
- **WHEN** it is read
- **THEN** the match is `CANCELLED` and has no score

#### Scenario: Awarded

- **GIVEN** the 2004-05 box Roma 0–3 Dynamo Kyiv (awd.)
- **WHEN** it is read
- **THEN** the match is `COMPLETED`, `awarded`, 0–3

### Requirement: Results grid cells

Each cell of a results grid SHALL give one match: the club of its row at home, the club of its column away, and the cell's score. Rows and columns SHALL pair by position, so the diagonal is skipped even where a row and its column name the club differently. An empty cell SHALL be stored `CANCELLED` without a score.

#### Scenario: Row and column named differently

- **GIVEN** the 1946-47 grid, whose row says `Atlético Bilbao` and whose column says `Athletic Bilbao`, both resolving to one QID
- **WHEN** it is read
- **THEN** the season has 182 matches and no club plays itself

#### Scenario: Row and column that don't match

- **GIVEN** a grid whose row and column at the same position resolve to different QIDs
- **WHEN** the season is synced
- **THEN** the season fails with an error naming the page, revision and both clubs

#### Scenario: Annulled match

- **GIVEN** the 1979-80 grid, whose Málaga v Salamanca cell is empty
- **WHEN** it is read
- **THEN** that match is `CANCELLED` without a score, and the other 305 are `COMPLETED`

### Requirement: Grid sections

A season read from grids SHALL read the one grid on its pages when there is only one. When there are several, the season seed SHALL name the top-level section of each grid to read, and every grid whose top-level section is named is read. A page with several grids and no sections named, or a named section with no grid, SHALL fail the season. The stage and group SHALL come from the section heading, as for match boxes.

#### Scenario: Second phase in groups

- **GIVEN** La Liga 1986-87 seeded with the sections `Regular season`, `Championship group`, `Intermediate group` and `Relegation group`
- **WHEN** it is synced
- **THEN** the season has 306 `LEAGUE` matches and 90 `GROUP` matches, 30 in each of three groups

#### Scenario: Grid of another competition on the page

- **GIVEN** La Liga 1950-51, whose page also has a relegation group grid with Segunda clubs, seeded with the section `Results` only
- **WHEN** it is synced
- **THEN** the season has the 240 matches of the league grid and none of the relegation group

#### Scenario: Several grids and no sections

- **GIVEN** a season whose pinned page has two grids and whose seed names no section
- **WHEN** the season is synced
- **THEN** the season fails with an error naming the page, revision and the headings of the grids

### Requirement: Awarded matches from the seed

A grid can't mark a match as awarded, and a match box can give the score without saying the match was awarded. In a season read from Wikipedia, a match listed in `seeds/awarded.yaml` SHALL be stored flagged `awarded`, with the score the grid or box gives and the curated `played` value. An entry for a pairing the season doesn't have SHALL fail that season's sync.

#### Scenario: Awarded match from the seed

- **GIVEN** La Liga 1979-80, and an `awarded.yaml` entry for Málaga v Almería curated as `NONE`
- **WHEN** it is synced
- **THEN** that match is `COMPLETED`, `awarded` and `played` `NONE`, with the grid's score

#### Scenario: Box that doesn't say the match was awarded

- **GIVEN** the 1942 South American Championship, whose box for Argentina v Chile reads 0–0 with no mark, and an `awarded.yaml` entry for it curated as `PARTIAL`
- **WHEN** it is synced
- **THEN** that match is `COMPLETED`, `awarded` and `played` `PARTIAL`, with the score 0–0

### Requirement: Sections left out

A Wikipedia season seeded with `wikipedia_skip` SHALL read no box under a section whose heading is one of those listed. A listed section that the pinned pages don't have SHALL fail the season, so a moved pin can't silently stop leaving a round out.

#### Scenario: Qualifying round left out

- **GIVEN** the 1997–98 UEFA Cup seeded with `wikipedia_skip: [First qualifying round, Second qualifying round]`
- **WHEN** it is synced
- **THEN** the season has the matches from the first round to the final, and none of the qualifying rounds

#### Scenario: Section that isn't there

- **GIVEN** a season seeded with `wikipedia_skip: [Preliminary round]` whose pinned pages have no such section
- **WHEN** it is synced
- **THEN** the season fails with an error naming the section

### Requirement: Headings renamed by the seed

A season seeded with `rounds` SHALL read the matches under each listed heading as the round label given for it, and take their stage from that label. Matching is case-insensitive and on a whole heading. For a Wikipedia season a heading is a section heading above a match box, or the suffix of a sub-article named after its round, such as `first stage` in `2025 Copa Sudamericana first stage`. For an openfootball season it is a part of the round label, which joins the file's headings with `/`. A listed heading that no match has SHALL fail the season, so a moved pin or an edited file can't silently stop renaming a round. A season read from results grids SHALL reject the field.

#### Scenario: Tournament played as one round robin

- **GIVEN** the 1916 South American Championship, whose boxes sit under `Results`, seeded with `rounds: {Results: Group stage}`
- **WHEN** it is synced
- **THEN** its matches have stage `GROUP` with no group name, and form one table of four teams

#### Scenario: Final round that is a group

- **GIVEN** the 1989 Copa América, whose four-team final round sits under `Final round`, seeded with `rounds: {Final round: Second group stage}`
- **WHEN** it is synced
- **THEN** those matches have stage `GROUP` in phase 2, not `FINAL`

#### Scenario: openfootball final round that is a group

- **GIVEN** the 1950 World Cup, whose file lists its four-team final round under `Final Round`, seeded with `rounds: {Final Round: Second group stage}`
- **WHEN** it is synced
- **THEN** its six final-round matches have stage `GROUP` in phase 2, and form one table of four teams
- **AND** its first-round groups are unchanged

#### Scenario: Sub-article named after its round

- **GIVEN** the 2025 Copa Sudamericana, whose first-stage boxes sit in the sub-article `2025 Copa Sudamericana first stage` under `Matches`, seeded with `rounds: {First stage: Preliminary round}`
- **WHEN** it is synced
- **THEN** those 16 matches have stage `PRELIMINARY`

#### Scenario: Heading that isn't there

- **GIVEN** a season seeded with `rounds: {Results: Group stage}` that has no `Results` heading
- **WHEN** it is synced
- **THEN** the season fails with an error naming the heading

### Requirement: Abandoned matches replayed

A Wikipedia season seeded with `wikipedia_abandoned` SHALL store each listed match (date, home and away QIDs) as `CANCELLED` without a score, since it was replayed and the replay is the result. A listed match that no box holds SHALL fail the season.

#### Scenario: 1916 Argentina v Uruguay

- **GIVEN** the 1916 South American Championship, whose boxes include Argentina v Uruguay on 16 July, abandoned at 0–0, and its replay on 17 July, with the first listed under `wikipedia_abandoned`
- **WHEN** it is synced
- **THEN** the 16 July match is `CANCELLED` without a score
- **AND** the table counts the 17 July match, so each team has played 3

### Requirement: Player identity

After every sync, the system SHALL group all squad entries and coaching entries into people with one rule, independent of sync order and scope:

- Entries with the same Wikidata QID SHALL be the same person, and entries with different QIDs SHALL NOT be.
- Two squad entries, at least one without a QID, SHALL be the same person when their names match ignoring case, accents and punctuation, their birth years are equal, and either both dates of birth are known and equal, or at least one is unknown and their nationalities are equal. An entry's date of birth is the one its Wikipedia row gives, or else the one its squad file gives.
- A coaching entry without a QID SHALL be a person of its own.
- A squad entry with neither a QID nor a birth year SHALL be the same person as its team's other squad entries with its name, ignoring case, accents and punctuation, in squads at most 10 years apart, when those entries are one person, or when none of them has a QID or a birth year either.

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

#### Scenario: Name alone in two editions

- **GIVEN** Chile's Copa América squads of 1922 and 1926, each listing `Manuel Ramírez` with no linked article and no date of birth, and no other Chile entry of that name
- **WHEN** the identity pass runs
- **THEN** both entries are one person

#### Scenario: Name alone next to two people

- **GIVEN** an entry `Jair` with no QID or birth year in a 1947 squad of Brazil, and Brazil entries `Jair` of two different QIDs in 1945 and 1949
- **WHEN** the identity pass runs
- **THEN** the 1947 entry is a person of its own

### Requirement: Merged players keep a UUID

Each player the identity pass forms SHALL keep the UUID most of its entries already pointed to, the oldest on a tie; a group none of whose entries had a player gets a new one. A UUID left without entries SHALL become an alias of the player that took most of its entries. Goals, line-up entries, substitutions and cards SHALL point at the surviving player.

#### Scenario: Merge keeps the majority UUID

- **GIVEN** a person with three squad entries, two pointing at player `A` and one at player `B`
- **WHEN** the identity pass joins them
- **THEN** the player is `A`, and `B` is an alias of `A`
- **AND** goals and events that pointed at `B` point at `A`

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

### Requirement: Grid seasons with match boxes

A league season read from Wikipedia results grids SHALL also read the match boxes under the sections its seed lists in `wikipedia_boxes`. Each box is one match, at the stage its heading names, in addition to the matches of the grids. Boxes under other sections, such as promotion and relegation play-offs, SHALL NOT be read. A listed section with no box SHALL fail the season.

#### Scenario: Groups in grids and a final in a box

- **GIVEN** the 1932–33 French Division 1 article, with a grid for each of its two groups and a match box headed `Final`, and the season listing `wikipedia_boxes: [Final]`
- **WHEN** the season is synced
- **THEN** it has the groups' matches as `GROUP` matches, and one `FINAL` match, Olympique Lillois v AS Cannes, 4–3

#### Scenario: Play-off boxes are left out

- **GIVEN** a 1987–88 La Liga article with relegation play-off boxes under its grid, and a season that lists no `wikipedia_boxes`
- **WHEN** the season is synced
- **THEN** it has only the grid's matches

### Requirement: Selected sections wrap their grid

When a league season selects grids by section (`wikipedia_grids`), a selected top-level section that names no group SHALL only wrap its grid, which reads as the league. A selected section that names a group reads as that group, as before, and headings such as `Group A` SHALL read as group A.

#### Scenario: First Division in a whole-league article

- **GIVEN** the 1965–66 Football League article, with a grid under `First Division / Results` and one under `Second Division / Results`, and a season with `wikipedia_grids: [First Division]`
- **WHEN** the season is synced
- **THEN** it reads only the First Division grid, as `LEAGUE` matches

### Requirement: Results tables

A Wikipedia season whose seed sets `wikipedia_tables: true` SHALL also read the results tables of its pinned pages: tables whose header names a home and an away column and either a score column or a first-leg and a second-leg column. A score row is one match with the first side at home. A two-leg row is two matches, the first at the first side's ground. A row marked `Replay` is a replay of its round's tie. A `Date` column gives the date; without one, matches have none.

#### Scenario: English cup table with a replay

- **GIVEN** a third round table with `Tie no | Home team | Score | Away team | Date`, a 1–1 row and a `Replay` row
- **WHEN** the season is read with `wikipedia_tables: true`
- **THEN** it has both matches in the third round, with their dates

#### Scenario: Two-legged ties without dates

- **GIVEN** a quarter-final table with `Team 1 | Agg. | Team 2 | 1st leg | 2nd leg` and a row `Espanyol | 1–2 | Valencia | 1–0 | 0–2`
- **WHEN** it is read
- **THEN** there are two matches without a date: Espanyol 1–0 Valencia, and Valencia 2–0 Espanyol

#### Scenario: Tables are opt-in

- **GIVEN** a season with match boxes and a standings table, without `wikipedia_tables`
- **WHEN** it is read
- **THEN** only its boxes are read

### Requirement: Boxes and tables together

A table row SHALL be dropped when a match box of the same round has the same home and away clubs (a box under a leg sub-heading, such as `Finals / 1st leg`, belonging to its round), and either the row has no date or the dates agree. Extra time and shoot-outs in table scores SHALL be read as in match boxes. In such a season a box without a date is a match without a date, and takes the date of a table row that repeats it.

#### Scenario: A final in a table and a box

- **GIVEN** a season whose final appears as a table row without a date and as a match box
- **WHEN** it is read
- **THEN** it has one final, from the box

#### Scenario: A two-legged final in a table and in leg boxes

- **GIVEN** the 1928 Mitropa Cup, whose final is a two-leg table row under `Finals` and two match boxes under `Finals / 1st leg` and `Finals / 2nd leg`
- **WHEN** it is read
- **THEN** it has two final matches, the boxes, with their dates

### Requirement: Kept rounds and the bracket check

A season with `wikipedia_from` SHALL keep only that round and the later ones. Clubs of the rounds it drops SHALL NOT need a QID. The reader SHALL check that, from that round to the final, each round's ties (distinct pairs of clubs) number exactly as many as the round's clubs that play the next round, leaving out a third-place match, and SHALL fail the season, naming the round and both counts, when they don't.

#### Scenario: A missing tie

- **GIVEN** a season kept from the fourth round, whose fifth round table lacks one tie
- **WHEN** it is read
- **THEN** the season fails, naming the fourth round: 8 ties but 7 of its clubs in the fifth round

#### Scenario: Earlier rounds dropped

- **GIVEN** a season with `wikipedia_from: Round of 16` whose article also lists part of the first round
- **WHEN** it is read
- **THEN** it has no first-round matches

### Requirement: Cup round labels

In a season with `wikipedia_tables: true`, round labels SHALL drop the headings that only wrap rounds or split one (by region, section, zone, district, series or replay number) and a trailing `proper`, and SHALL read `Sixth round` to `Tenth round` and `Last 32` as numbered rounds and `Round of 32`. Design D5 of `domestic-cup-history-from-wikipedia` and D2 of `knvb-cup-and-taca-de-portugal` list the headings. Other seasons' labels SHALL be unchanged.

#### Scenario: Proper rounds

- **GIVEN** an FA Cup table under `Results / First round proper` and one under `Sixth round proper`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 1 and `ROUND` with matchday 6

#### Scenario: Replays and regional sections

- **GIVEN** EFL Cup tables under `Third round / 2nd Replays` and `First round / Northern section`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 3 and `ROUND` with matchday 1

#### Scenario: Main tournament, districts and zones

- **GIVEN** a KNVB Cup table under `Main tournament / First round`, one under `First round / Southern District`, and Taça de Portugal tables under `First round / Azores Zone` and `Second round / Série D`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 1, 1, 1 and 2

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

Within a team, each article row SHALL annotate the squad entry it matches most strongly by name, date of birth and shirt number, if that entry is unique and not taken by an earlier row. A row whose shirt number equals the entry's SHALL also match it, as strongly as a shirt number with a shared name word, when a name the seed gives the row's Wikidata item (Item names from the seed) shares a name word with the entry's name. An annotated entry SHALL store the row's name as Wikipedia writes it, its date of birth, and the linked article's Wikidata QID. A QID that rows of more than one section of the article link SHALL be no player's: those rows count as unlinked, whether they annotate entries or are entries (Squads from the squads article alone). Leftover rows and entries SHALL be logged. For a season with squad files, the squad file stays the only source of squad membership.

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

#### Scenario: Redirects back to the squads article

- **GIVEN** the pinned `2000 African Cup of Nations squads` article, whose rows for Eric Ondo and Yves Nza-Boutamba (Gabon) and Abderrafie Gassi (Morocco), among others, link redirects to the article itself, Q286309
- **WHEN** the sync runs
- **THEN** none of those entries has a QID, and each is its own person

#### Scenario: Shirt number and a name of the row's item

- **GIVEN** the 2018 Club World Cup squad entry `Hugo Leonardo`, shirt 4, for Kashima Antlers, the pinned `2018 FIFA Club World Cup squads` row `4 MF Léo Silva` with no date of birth, linked to `Léo Silva` (Q1530829), and the names seed giving Q1530829 `Hugo Leonardo Silva Serejo`
- **WHEN** the sync runs
- **THEN** the entry has Wikipedia name `Léo Silva` and QID Q1530829

#### Scenario: Shirt numbers swapped between the sources

- **GIVEN** the 2000 Club World Championship squad entries `Hadi Sharify`, shirt 21, and `Mohammad Sharifi`, shirt 9, for Al-Nassr, and the pinned rows `9 Hadi Sharify` and `21 Mohammad Sharifi` with no dates of birth, each item named only as its row
- **WHEN** the sync runs
- **THEN** neither entry is annotated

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

### Requirement: Coaching entries from squad articles

For each team section matched to a team, the sync SHALL store one coaching entry per coach the section's coach line names (`Head coach`, `Head coaches`, `Coach`, `Manager` or a caretaker label): the name as written, a role (`HEAD_COACH`, or `CARETAKER` for a caretaker label or a coach noted `(interim)` or `(caretaker)`) and the QID of the coach's linked article. A coach replaced during the tournament, whose note names the replacement (`replaced by …`), SHALL be followed by a coaching entry for the replacement, as `CARETAKER`. Flag links in the line SHALL NOT be taken for coaches. A line whose names, notes aside, are a placeholder for nobody (`n/i`, `n/a`, `unknown`, `none`, a dash or `?`) SHALL give no coaching entry, and neither SHALL a name with the word `committee`.

#### Scenario: Two head coaches

- **GIVEN** the 1930 World Cup article's Argentina section, whose line reads `Head coaches: Francisco Olazar and Juan José Tramutola`, each linked
- **WHEN** the sync runs
- **THEN** Argentina 1930 has two coaching entries with role `HEAD_COACH`, in that order, each with its coach's QID

#### Scenario: Foreign coach with a flag

- **GIVEN** the 1930 Chile section, whose line is a Hungarian flag linking `Hungary` and then `György Orth`
- **WHEN** the sync runs
- **THEN** Chile 1930 has one coaching entry, `György Orth`, with György Orth's QID

#### Scenario: Coach replaced during the tournament

- **GIVEN** the pinned `1998 FIFA World Cup squads` coach line for South Korea, `Head coach: Cha Bum-kun (fired after two matches, replaced by Kim Pyung-seok for the final match)`
- **WHEN** the sync runs
- **THEN** South Korea's 1998 coaching entries are Cha Bum-kun as `HEAD_COACH` and Kim Pyung-seok as `CARETAKER`

#### Scenario: Interim coach

- **GIVEN** the pinned `2025 FIFA Club World Cup squads` coach line for Auckland City, `Manager: Paul Posa / Ivan Vicelich (interim)`
- **WHEN** the sync runs
- **THEN** Paul Posa is `HEAD_COACH` and Ivan Vicelich `CARETAKER`

#### Scenario: Coach line naming nobody

- **GIVEN** the pinned `1921 South American Championship squads` article, whose Argentina section reads `Head Coach: n/i`, and whose 1919 Argentina section names a `Federal Technical Committee`
- **WHEN** the sync runs
- **THEN** Argentina has no coaching entry in either season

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

### Requirement: Squads from the squads article alone

A season seeded with squads of style `wikipedia` SHALL have no squad files, and SHALL take its squads from its pinned squads article. Each row SHALL be a squad entry of its section's team, with the row's name as listed and Wikipedia name, its shirt number, position and date of birth, the team's country, and the linked article's QID. Two rows of one section with one name SHALL be told apart by shirt number. A season read from Wikipedia MAY have squads of this style and no other.

#### Scenario: Euro squads from the article

- **GIVEN** Euro 1984 seeded with squads of style `wikipedia` pinned to `UEFA Euro 1984 squads`
- **WHEN** the sync runs
- **THEN** each of the 8 teams has the squad its section lists, 160 entries, each with its date of birth and QID
- **AND** France's coaching entry is Michel Hidalgo

#### Scenario: Scorer linked through the article's squad

- **GIVEN** Euro 1988, whose openfootball file lists Marco van Basten's goals, with its squads from the article
- **WHEN** the sync runs
- **THEN** his goals link to the person of his Euro 1988 squad entry, who is the same person as his 1990 World Cup entry

### Requirement: Squad sections name their teams

In a season with squads of style `wikipedia`, a section SHALL go to the season's team whose source spelling or name its heading is, unless the seed's `sections` maps the heading to a team QID, or to null for a squad the season leaves out. A heading that names no team of the season, a team an earlier section named, or a `sections` key that no section has, SHALL fail the season's squads read.

#### Scenario: Heading that is a spelling

- **GIVEN** the `UEFA Euro 1980 squads` section `West Germany`, and Germany seeded with the spelling `West Germany`
- **WHEN** the sync runs
- **THEN** the section's rows are Germany's 1980 squad

#### Scenario: Squad of a team that didn't play

- **GIVEN** the `UEFA Euro 1992 squads` article, whose `FR Yugoslavia` section lists the expelled team's squad, seeded with `sections: {FR Yugoslavia: null}`
- **WHEN** the sync runs
- **THEN** the season has the squads of its 8 teams and no other
- **AND** without that seed entry the season's squads read fails, naming the section

### Requirement: Scorers from match boxes

A Wikipedia match box's scorer cells SHALL give the match's goals: each line's scorer, and for each item after its goal icon one goal with its minute and added minute when given, and whether it was a penalty or an own goal. A golden or silver goal SHALL count like any other. A box SHALL give goals only when each side lists as many as its score. An awarded box SHALL give none, and a goalless draw an empty list.

#### Scenario: Minutes, penalties and own goals

- **GIVEN** a 2–1 box whose home cell lists `Alpha 25', 45+2' (pen.)` and whose away cell lists `Beta 17' (o.g.)`
- **WHEN** the box is read
- **THEN** it has three goals: Alpha at 25, Alpha at 45+2 (a penalty), and an away own goal by Beta at 17

#### Scenario: Fewer scorers than goals

- **GIVEN** a 2–0 box whose home cell lists one scorer
- **WHEN** the box is read
- **THEN** it gives no goals

### Requirement: Scorer coverage of a Wikipedia season

A season read from Wikipedia SHALL keep the scorers of its boxes only when every match played that isn't awarded lists them; otherwise no match SHALL keep any, and its `scorers` coverage SHALL be `none`. A cup season read from Italian match boxes SHALL instead keep each box's scorers on its own: its `scorers` coverage SHALL be `partial` when some match played that isn't awarded doesn't list as many as its score, and an awarded or unplayed match SHALL keep none. A match that keeps no scorers SHALL have no goals stored, including any an earlier sync stored. When copies of a match are merged, the scorers SHALL come from the first copy that lists them.

#### Scenario: One box without scorers

- **GIVEN** a cup season whose boxes all list their scorers except one 1–0 match
- **WHEN** the season is synced
- **THEN** none of its matches has goals and its `scorers` coverage is `none`

#### Scenario: Forfeit flagged in the seed

- **GIVEN** the 1989-90 UEFA Cup, whose box for Ajax v Austria Wien gives 0–3 but lists the 1–1 of the abandoned match, and `seeds/awarded.yaml` lists that match
- **WHEN** the season is synced
- **THEN** that match is awarded without goals, and the season's other matches keep their scorers

#### Scenario: Scorers a source stops listing

- **GIVEN** a match synced with its scorers, whose source then lists none
- **WHEN** the season is synced again
- **THEN** the match has no goals

#### Scenario: Italian cup boxes keep their scorers match by match

- **GIVEN** a Coppa Italia season from Italian Wikipedia whose boxes all list their scorers except one 1–0 match
- **WHEN** the season is synced
- **THEN** every other match has its goals, that one has none, and the season's `scorers` coverage is `partial`

### Requirement: One club per grid row

A season read from results grids SHALL fail when two rows of one grid resolve to the same club, after QIDs a seeded team lists under `reference_wikidata` resolve to that team. The error SHALL name the page, the revision and both rows. A row that links a redirect to another club is fixed in the season seed, with `wikipedia_qids` or `wikipedia_row_qids`.

#### Scenario: Redirect to a club of the same season

- **GIVEN** the 1958–59 Eredivisie grid, whose `Scheveningen Holland Sport` row links a redirect to `ADO Den Haag`, which has its own row, and no override in the season seed
- **WHEN** the season is synced
- **THEN** the season fails with an error naming the page, the revision and both rows

#### Scenario: Override that tells them apart

- **GIVEN** the same season seeded with `wikipedia_qids: {Scheveningen Holland Sport: Q2549217}`
- **WHEN** it is synced
- **THEN** the season has 18 clubs and 306 matches, and no club plays itself

### Requirement: Grid row QIDs by displayed name

A season seed MAY give `wikipedia_row_qids`, a map from the name a grid row shows to a Wikidata QID. That row, and the column at the same position, SHALL resolve to that QID, ahead of `wikipedia_qids` and the linked title. A name that no row of the selected grids shows SHALL fail the season, naming it.

#### Scenario: Two rows linking one article

- **GIVEN** the 1964–65 Eredivisie grid, whose `Fortuna '54` and `Sittardia` rows both link `Fortuna Sittard`, seeded with `wikipedia_row_qids: {Fortuna '54: Q14919844, Sittardia: Q2257778}`
- **WHEN** it is synced
- **THEN** the season has 16 clubs and 240 matches, with Fortuna '54 and Sittardia as two teams

#### Scenario: Stale name

- **GIVEN** a season seed whose `wikipedia_row_qids` names `Fortuna 54`, which no row shows
- **WHEN** the season is synced
- **THEN** the season fails with an error naming `Fortuna 54`

### Requirement: Partial grids

A grid season seed MAY set `wikipedia_partial_grid: true`, for a season that didn't play every pair both ways. In such a season, a blank or dash cell SHALL give no match. A scored cell SHALL give a match as in any grid, and a cell with other text SHALL still fail the season. Without the flag, a blank cell SHALL be stored `CANCELLED`, as before.

#### Scenario: Single round-robin

- **GIVEN** the 2014 Argentine Primera División grid, 20 clubs with 190 scored cells and 190 blank ones, seeded with `wikipedia_partial_grid: true`
- **WHEN** it is synced
- **THEN** the season has 190 matches, all `COMPLETED`, and none `CANCELLED`

#### Scenario: Double round-robin without the flag

- **GIVEN** the 1979-80 La Liga grid, whose Málaga v Salamanca cell is empty, seeded without the flag
- **WHEN** it is synced
- **THEN** that match is still `CANCELLED` without a score

#### Scenario: Text that isn't a score

- **GIVEN** a partial grid with a cell that reads `P`
- **WHEN** the season is synced
- **THEN** the season fails with an error naming the cell's clubs and text

### Requirement: Cells marked cancelled

A grid cell that reads `C` SHALL be stored as a `CANCELLED` match without a score, in a partial grid as in any other.

#### Scenario: Match cancelled after an air disaster

- **GIVEN** the 2016 Série A grid, whose Chapecoense v Atlético Mineiro cell reads `C`
- **WHEN** it is synced
- **THEN** that match is `CANCELLED` without a score, and the other 379 are `COMPLETED`

### Requirement: Pins on any Wikipedia

A pinned page MAY name its wiki (`wiki: es`), English by default. Its revision SHALL be fetched from that wiki and cached apart from other wikis' revisions with the same number, and the titles it links SHALL resolve to QIDs through the frozen map's entries for that wiki.

#### Scenario: Same revision number on two wikis

- **GIVEN** an `en` pin and an `es` pin with the same revision number
- **WHEN** both seasons are synced
- **THEN** each reads its own page

#### Scenario: Title frozen per wiki

- **GIVEN** an `es` pin linking `River Plate`, and the map's entry `[es] River Plate`
- **WHEN** the season is synced
- **THEN** the link resolves to that entry's QID, whatever the English entry `River Plate` says

### Requirement: Match lists

A league season seeded with `wikipedia_layout: lists` SHALL read a match from each row of every table whose header row names a home and an away column, when the two differ and the cell between them is a score. A score written `2:3` SHALL count only in a table with a time column of its own. The full-width row above the header SHALL give the round: `Fecha N` or `Rodada N` is matchday N of the league stage. Another caption SHALL fail the season unless the seed's `rounds` names it or `wikipedia_skip` leaves it out.

#### Scenario: One table per matchday

- **GIVEN** the Spanish 1931 article, with 34 tables captioned `Fecha 1` to `Fecha 34`, each with `Local`, `Resultado` and `Visitante` columns
- **WHEN** the season is synced
- **THEN** it has 306 matches, each with its matchday, and no dates

#### Scenario: Unknown caption

- **GIVEN** a list table captioned `Desempate`, and no `rounds` entry for it
- **WHEN** the season is synced
- **THEN** the season fails, naming the caption

#### Scenario: Score written with a colon

- **GIVEN** La Liga 1929-30's list, with a `Hora` column and results written `2:1`
- **WHEN** the season is read
- **THEN** each of those matches has its score

#### Scenario: Kickoff in the result cell

- **GIVEN** a list without a time column whose result cell reads `20:45`
- **WHEN** the season is read
- **THEN** that cell is not a score, and the season fails naming it

### Requirement: Dates in match lists

In a match list, a date column SHALL give each match's day and a time column its kickoff, in the season's time zone. A time cell that is empty or a dash SHALL give no kickoff. A date without a year SHALL take the season's start year, or the next year when the season spans two and the month comes before the first match's. A date or time that doesn't read SHALL fail the season.

#### Scenario: Date merged over a day's matches

- **GIVEN** a table whose `Fecha` cell `31 de mayo` spans three rows of a 2014 season
- **WHEN** it is read
- **THEN** the three matches are on 31 May 2014, each at the kickoff its `Hora` cell gives

#### Scenario: Season across two years

- **GIVEN** the 2016-17 list, whose first match is on `26 de agosto` and a later one on `4 de marzo`
- **WHEN** it is read
- **THEN** those matches are on 26 August 2016 and 4 March 2017

#### Scenario: Match without a kickoff

- **GIVEN** La Liga 1929's list, whose `Hora` column reads `—` for most matches and a time for two
- **WHEN** it is read
- **THEN** only those two matches have a kickoff

### Requirement: Club names without links

A club shown by name in a list, or in a grid row of a season seeded with `wikipedia_layout: unlinked_grids`, SHALL resolve through the season seed's `wikipedia_row_qids` first, then through a link in its own cells whose text is the name, then through links on the same revision whose text is exactly the name. When those give several items and exactly one is a seeded club, that one SHALL be taken. A name that resolves to no item, or to several, SHALL fail the season, naming it.

#### Scenario: Name linked elsewhere on the page

- **GIVEN** a list whose rows say `Huracán` as plain text, and the final table linking `Huracán` to `Club Atlético Huracán`
- **WHEN** the season is synced
- **THEN** Huracán's matches belong to that article's club

#### Scenario: Name the page never links

- **GIVEN** a list with `Gimnasia (LP)`, which no link on the page shows, and no seed entry
- **WHEN** the season is synced
- **THEN** the season fails, naming `Gimnasia (LP)`

#### Scenario: Name linked to a town and a club

- **GIVEN** a list with `Banfield`, which the page links both to the town's article and to Club Atlético Banfield, a seeded club
- **WHEN** the season is synced
- **THEN** Banfield's matches belong to the club

### Requirement: Paired lists

A league season seeded with `wikipedia_layout: paired_lists` SHALL read every table whose first row names `andata (Nª)` and `ritorno (Mª)`. Each row SHALL give two matches: the fixture `Home-Away` with the first score on matchday N, and its return leg, Away v Home, with the second score turned round, on matchday M. Bye rows (`Riposa: X`) SHALL be skipped. A date without a year SHALL take its year as in match lists, with the month the season opens in being the first matchday's first day's month, or the month before when another day of that matchday falls in it.

#### Scenario: Both legs from one row

- **GIVEN** the row `6 ott. | 3-1 | Alessandria-Roma | 1-1 | 23 feb.` under `andata (1ª)` and `ritorno (18ª)` in 1929-30
- **WHEN** the season is synced
- **THEN** Alessandria v Roma is 3–1 on matchday 1, 6 October 1929
- **AND** Roma v Alessandria is 1–1 on matchday 18, 23 February 1930

#### Scenario: Merged date over an empty row

- **GIVEN** a date cell spanning two rows, the second of which Parsoid left empty
- **WHEN** the season is read
- **THEN** the match after the empty row takes the merged date

#### Scenario: Round opened the evening before

- **GIVEN** the 1987-88 Bundesliga's first matchday, listed with `1 ago.` first and three matches on `31 lug.`
- **WHEN** the season is read
- **THEN** those three matches are on 31 July 1987, and the rest of the round on 1 August 1987

### Requirement: Fixture split

A paired list's fixture cell SHALL be split at the one hyphen whose two sides are both names the page links or the season seeds. A cell with no such hyphen, or more than one, SHALL fail the season, naming it.

#### Scenario: Name with a hyphen

- **GIVEN** the fixture `Ambrosiana-Inter-Juventus`, with `Ambrosiana-Inter` and `Juventus` linked on the page
- **WHEN** the season is read
- **THEN** the match is Ambrosiana-Inter v Juventus

### Requirement: Portuguese league grid headings

A league season's grid under the heading `Resultados`, `Calendário` or `Tabela de resultados` SHALL read as the league, as under `Results` or `Confrontos`: those headings only wrap the grid and name no group.

#### Scenario: Grid under Calendário

- **GIVEN** Portuguese Wikipedia's Primeira Divisão 1960-61 article, whose only grid sits under `Calendário`
- **WHEN** the season is read
- **THEN** its 182 matches are `LEAGUE` matches with no group

#### Scenario: Other headings still name a group or fail

- **GIVEN** a grid under a heading that neither wraps a league's grid nor names a group, such as `Trivia`
- **WHEN** the season is read
- **THEN** the season fails, naming the heading

### Requirement: Box leagues

A league season seeded with `wikipedia_layout: boxes` SHALL read every `{{Footballbox2}}` on its pinned pages from the template's parameters, footnotes dropped: its clubs from the articles `team1` and `team2` link, its date in Dutch, its local kickoff time in the season's `tz`, its score, scorers, attendance and referee. Any score that isn't `N – N`, and isn't one of those below, SHALL fail the season.

#### Scenario: Box with its details

- **GIVEN** the box `8 augustus 2015`, `20:45`, `[[Feyenoord]]`, `3 – 2`, `[[FC Utrecht]]`, attendance `47.500`, referee `[[Kevin Blom|Blom]]`, in a season seeded with `tz: Europe/Amsterdam`
- **WHEN** the season is synced
- **THEN** Feyenoord v FC Utrecht is 3–2, kicking off at 18:45 UTC on 8 August 2015, with attendance 47500 and referee Kevin Blom

### Requirement: Box rounds

A box under `Speelronde N` or `Inhaalronde N` SHALL be on matchday N; under another heading it SHALL take the label the season's `rounds` gives, or fail the season. A box whose score reads `Afgelast` or `Uitgesteld` SHALL be no match, and a later box with its clubs SHALL follow, or the season fails. A box whose score reads `Gestaakt` or `Gest.`, or that `wikipedia_abandoned` names, SHALL be a `CANCELLED` match without a score.

#### Scenario: Match called off and played later

- **GIVEN** Ajax v PSV under `Speelronde 1` reading `Afgelast`, and again under `Inhaalronde 1` reading `2 – 1` on 2 October
- **WHEN** the season is read
- **THEN** the season has one Ajax v PSV, 2–1 on matchday 1, dated 2 October

#### Scenario: Abandoned match and its remainder

- **GIVEN** Go Ahead Eagles v Heracles Almelo 2013-14 under `Speelronde 12` reading `Gestaakt 19' (0 – 0)` on 3 November, and under `Inhaalronde 12` reading `1 – 1` on 4 December
- **WHEN** the season is synced
- **THEN** it has a `CANCELLED` match on 3 November without a score, then the 1–1 on 4 December, both on matchday 12

#### Scenario: Score in italics

- **GIVEN** a box whose score reads `''0 – 0''`, not named in `wikipedia_abandoned`
- **WHEN** the season is read
- **THEN** it fails, naming the box and its score

#### Scenario: Replays under a heading without a matchday

- **GIVEN** the Eredivisie 1999-00, whose page lists replays from several rounds under a bare `Inhaalronde`, seeded with `rounds: {"Inhaalronde": "League"}`
- **WHEN** the season is synced
- **THEN** those twelve matches are `LEAGUE` matches without a matchday

### Requirement: Box scorers

A box's `goals1` and `goals2` SHALL give one scorer a line, named by the article the line links without a disambiguation, or by its plain text, with `{{goal|…}}` alternating minutes and notes: `pen.` or `p` a penalty, `e.d.` or `o.g.` an own goal, `–` or nothing an unknown minute. A line naming no scorer SHALL list no goal. A box SHALL list its goals only when each side has as many as the score.

#### Scenario: Minutes and notes

- **GIVEN** a home line `[[Dirk Kuijt]] {{goal|81|pen.|90+2}}` and an away line `{{goal|74||90+6|p}} [[Sébastien Haller (voetballer)|Haller]]`
- **WHEN** the box is read
- **THEN** Dirk Kuijt scores a penalty at 81 and a goal at 90+2, and Sébastien Haller a goal at 74 and a penalty at 90+6

#### Scenario: Goal icon without a scorer

- **GIVEN** a 1–0 box whose home goals read `{{goal|}}`
- **WHEN** the box is read
- **THEN** it lists no goals, so its season keeps no scorers

### Requirement: Box venues

A box league's match SHALL take as its venue the stadium its box's `stadium` links, identified by the article's Wikidata QID, with the name, city and country `seeds/venues.yaml` gives that QID. A box with an empty `stadium` SHALL have no venue. A stadium that doesn't link, whose article has no QID, or whose QID the venue seed lacks SHALL fail the season.

#### Scenario: Ground under two names

- **GIVEN** Den Haag boxes linking `[[Kyocera Stadion]]` in 2013-14 and `[[Cars Jeans Stadion]]` in 2017-18, both Q720978, and the venue seed giving Q720978 the name `Cars Jeans Stadion` in `Den Haag`
- **WHEN** both seasons are synced
- **THEN** their ADO Den Haag home matches reference one venue, named `Cars Jeans Stadion` in `Den Haag`

#### Scenario: Ground missing from the seed

- **GIVEN** a box linking a stadium whose QID `seeds/venues.yaml` lacks
- **WHEN** the season is read
- **THEN** it fails, naming the stadium and its QID

### Requirement: Box sendings-off

A box league's `{{rode kaart|N|…}}` in a scorer line SHALL be read as `{{sent off}}`: `0` a red card, `2` a yellow and a second yellow, `1` a yellow and a red, each at the minute the template gives it, for that line's player and the box's side. A card whose minute is missing SHALL be left out. A season SHALL keep its boxes' cards only when it keeps their scorers, with `cards` coverage `dismissals`; otherwise it SHALL keep none.

#### Scenario: Second yellow

- **GIVEN** a 2010-11 box whose `goals2` holds `{{rode kaart|2|48|68}} [[Jens Janse|Janse]]`
- **WHEN** the season is synced
- **THEN** the match has an away `YELLOW` card for Jens Janse at 48 and a `SECOND_YELLOW` at 68
- **AND** the season's `cards` coverage is `dismissals`

#### Scenario: Season without scorers

- **GIVEN** the 1956-57 boxes, which don't list every match's scorers
- **WHEN** the season is synced
- **THEN** none of its matches has cards and its `cards` coverage is `none`

### Requirement: Dates from another page

A league season read from results grids MAY name another page in `wikipedia_dates`, read as Dutch match boxes, Italian paired tables or Russian dated grids. Each of the season's matches SHALL take the date, kickoff and matchday of the one match that page gives with the same home and away club, and keep the grid's score. A match the page lacks or gives twice, or a match on the page the grid lacks, SHALL fail the season. The page's abandoned matches SHALL be left out.

#### Scenario: Grid score, page date

- **GIVEN** a grid giving Alpha v Beta as 2–1, and a Dutch page giving it as `3 – 1` under `Speelronde 1` on `4 augustus 1979` at `20:00`
- **WHEN** the season is read
- **THEN** Alpha v Beta is 2–1, on matchday 1, kicking off at 20:00 Amsterdam time on 4 August 1979

#### Scenario: Fixture the page lacks

- **GIVEN** a dating page without Gamma v Alpha, which the grid gives
- **WHEN** the season is read
- **THEN** it fails, naming the page and the fixture

#### Scenario: Fixture the grid lacks

- **GIVEN** a season seeded with `wikipedia_partial_grid`, whose grid leaves Gamma v Alpha blank, and a dating page that gives it
- **WHEN** the season is read
- **THEN** it fails, naming the fixture

#### Scenario: Only for grid seasons

- **GIVEN** a season seeded with `wikipedia_layout: boxes` and `wikipedia_dates`
- **WHEN** the seed is loaded
- **THEN** it is rejected

### Requirement: Scorers by QID

Every season read from Wikipedia SHALL resolve the articles its boxes' scorer lines link, in the English boxes and the Dutch template boxes alike, to Wikidata QIDs through the frozen title map, as it resolves its clubs; a title the map lacks SHALL fail the read, and the resolved titles SHALL be part of the season's fingerprint. A goal that no squad entry links SHALL keep its scorer's QID and article.

#### Scenario: Scorer title not in the map

- **GIVEN** a season whose boxes link a scorer article the title map lacks
- **WHEN** the sync reads it
- **THEN** the read fails, naming the revision and the title

### Requirement: People of goals

After the identity pass, each QID such goals keep SHALL be one person: the person whose squad or coaching entries hold that QID, and otherwise a person of those goals alone, who holds the QID's Wikidata reference. A person of goals alone SHALL be named after the article their goals link most often, without a trailing disambiguation in parentheses, the alphabetically first on a tie, and SHALL keep their UUID across syncs.

When a squad or coaching entry later holds their QID, that UUID SHALL become an alias of the entry's person. Every goal with a QID SHALL reference that QID's person, and an unchanged sync SHALL change no goal. A person of goals alone whose QID no goal keeps SHALL be removed, and a goal still referencing them SHALL keep their name as `scorer_name`, without a player reference. A person who becomes an alias of another SHALL pass every goal still referencing them, in any season, to that person.

#### Scenario: Goals in two competitions are one player

- **GIVEN** European Cup boxes linking `Gerd Müller` and Cup Winners' Cup boxes linking `Gerd Müller` with the label `Müller`, both Q76820, and no squad entry with that QID
- **WHEN** the sync and identity pass run
- **THEN** all those goals reference one person, `Gerd Müller`

#### Scenario: Namesakes stay apart

- **GIVEN** Champions League goals for Bayern Munich by `Müller` linked to Thomas Müller's article, and European Cup goals by `Müller` linked to Gerd Müller's
- **WHEN** the sync and identity pass run
- **THEN** they reference two people

#### Scenario: A club goal joins the squad player

- **GIVEN** Champions League goals linked to Lionel Messi's article, and his World Cup squad entries holding the same QID
- **WHEN** the sync and identity pass run
- **THEN** those goals reference the player of his squad entries

#### Scenario: A squad that comes later

- **GIVEN** a person of goals alone whose QID a newly synced squad entry holds
- **WHEN** the identity pass runs
- **THEN** the goals reference the squad entry's person, and the old UUID is an alias of it

#### Scenario: Disambiguation dropped from the name

- **GIVEN** goals whose boxes link `Raúl (footballer)`, with no squad entry holding its QID
- **WHEN** the identity pass runs
- **THEN** the person's `display_name` is `Raúl`

#### Scenario: Goals that lost their QID

- **GIVEN** a person of goals alone whose goals no longer keep their QID but still reference them
- **WHEN** the identity pass runs
- **THEN** the person is removed, and the goals have a null player reference and the person's name as `scorer_name`

#### Scenario: A merged person's goals in other seasons

- **GIVEN** a person with a goal linked by name in one season, who becomes an alias of another person through a squad entry of another season
- **WHEN** the identity pass runs
- **THEN** the goal references the person they merged into

### Requirement: Goals from an openliga file

A season seed MAY name a `goals` file: an openfootball text file converted from OpenLigaDB (`deutschland/openliga/…`), whose goal lines each give the running score. The season's matches SHALL still come from its `file`, or for a season read from Wikipedia from its pinned pages, and its goals from the `goals` file. Each match of the `goals` file SHALL link to the one match of the season with the same day and teams, resolved through the team aliases (a Wikipedia season's sides as its pages resolve them), or else to the season's one match with the same home and away team. A played match that links to none SHALL fail the season; an unplayed fixture SHALL be skipped.

#### Scenario: Match not in the season

- **GIVEN** a `goals` file match whose home team has no alias
- **WHEN** the season syncs
- **THEN** the sync fails naming the file and line

#### Scenario: Fixture the two files date differently

- **GIVEN** a fixture not played yet that the `goals` file dates a day before the season's `file` does
- **WHEN** the season syncs
- **THEN** the fixture is skipped and the season syncs

#### Scenario: Rescheduled match

- **GIVEN** a played `goals` file match SC Freiburg v VfL Wolfsburg dated a week before the season's only Freiburg v Wolfsburg match
- **WHEN** the season syncs
- **THEN** that match takes the file's goals

#### Scenario: Wikipedia season with a goals file

- **GIVEN** Bundesliga 2009-10, read from its pinned Italian Wikipedia page, naming `deutschland/openliga/2009-10_de.1.txt`
- **WHEN** the season syncs
- **THEN** VfL Wolfsburg v VfB Stuttgart, 2-0, has the goals of Misimovic (71') and Grafite (82')

### Requirement: Openliga goal lists

A goal line SHALL count for the side whose score it raises by one, an own goal under the side it counts for. A line that leaves the running score unchanged (a disallowed goal) SHALL be skipped; one that raises it by anything else SHALL leave the match without goals. A scorer written `N.N.` SHALL be stored as unknown, and a goal without a minute with a null `minute`. A match SHALL keep the goals only when the running score ends at its score from the season's `file`.

#### Scenario: Running scores give the side

- **GIVEN** the goal lines `(0-1  Attila Szalai 39' (og)` and `0-2  R. Sallai 45+3'` for TSG Hoffenheim v SC Freiburg, 1-2
- **WHEN** the season syncs
- **THEN** both goals are Freiburg's, the first an own goal

#### Scenario: Disallowed goal left in the list

- **GIVEN** the lines `(0-0  Kamada 34'`, `0-1  Sargent 51'` and `1-1  Silva 65'` for a 1-1 match
- **WHEN** the season syncs
- **THEN** the match has two goals, and none by Kamada

### Requirement: Scorer coverage of an openliga season

A season with a `goals` file SHALL have scorer coverage `full` when every match played that isn't awarded has its goals or ended 0-0, `partial` when only some have, and `none` when none has.

#### Scenario: A list that doesn't add up

- **GIVEN** Bundesliga 2023-24, whose openliga file lists a 1-3 match's goals up to 1-4
- **WHEN** the season syncs
- **THEN** that match has no goals, the season's other matches keep theirs, and its scorer coverage is `partial`

### Requirement: Scorers by name

After the identity pass, the system SHALL resolve each goal without a QID whose scoring side (the other side for an own goal) has no squad entries in the match's season, from the scorer name its source wrote. A person is known at a club in a year by a squad entry for that club (its listed name and the person's name) or by a goal for that club linked by squad or QID (the person's name), in its season's start year, or its kickoff's when the season has none; a goal this resolution linked SHALL NOT make its person known. A goal no step of Scorer name steps decides SHALL keep its source name as `scorer_name`. An unchanged sync SHALL change no goal.

#### Scenario: An abbreviated name joins the club's person

- **GIVEN** Bundesliga 2023-24 goals by `H. Kane` for Bayern Munich, and Champions League goals for Bayern Munich linked by QID to Harry Kane
- **WHEN** the sync and identity pass run
- **THEN** those Bundesliga goals reference Harry Kane

#### Scenario: A link by name makes no candidate

- **GIVEN** goals for a club by `Guirassy` and by `S. Guirassy`, the latter linked to Serhou Guirassy only through another club
- **WHEN** the sync and identity pass run twice
- **THEN** the `Guirassy` goals keep their name both times

### Requirement: Scorer name steps

A scorer name SHALL match a spelling when both are equal after folding, or when each of its words, aligned from the last, is equal to the spelling's or abbreviates it (`H.` for `Harry`). The steps run in order, each deciding only when it finds exactly one and stopping the goal at its source name when it finds several:

1. a person known at the scoring club within 10 years of the goal with a matching spelling: the goal references that person;
1. for a name of two or more words, a person known at any club within 10 years with a matching spelling: the goal references that person;
1. for a name with an abbreviated word (ending in `.`), a full spelling (two or more words, none abbreviated) that goals of the same club within 10 years were written with and that matches: the goal keeps that spelling as `scorer_name`, without a player reference.

#### Scenario: A player known at another club

- **GIVEN** Bundesliga 2023-24 goals by `S. Guirassy` for VfB Stuttgart, and Champions League goals for Borussia Dortmund linked by QID to Serhou Guirassy, with no other known `Guirassy`
- **WHEN** the sync and identity pass run
- **THEN** those goals reference Serhou Guirassy

#### Scenario: Two spellings of a club's scorer become one

- **GIVEN** goals for a club by `J. Burkardt` in 2023-24 and by `Jonathan Burkardt` in 2025-26, and no known person matching either
- **WHEN** the sync and identity pass run
- **THEN** the `J. Burkardt` goals have `scorer_name` `Jonathan Burkardt` and no player reference

#### Scenario: A tie stays a name

- **GIVEN** goals by `R. Vargas` for a club, and two known people `Ronald Vargas` and `Ruben Vargas` within 10 years elsewhere
- **WHEN** the sync and identity pass run
- **THEN** those goals keep `scorer_name` `R. Vargas` without a player reference

#### Scenario: A surname alone stays at the club

- **GIVEN** a goal by `Müller` for a club with no known `Müller`, and one known `Thomas Müller` at another club
- **WHEN** the sync and identity pass run
- **THEN** the goal keeps `scorer_name` `Müller` without a player reference

### Requirement: Squads from line-ups

A season whose squads have style `lineups` SHALL take each club's squad from its events file: one entry for every distinct player that the club's line-ups, substitutions and cards name, under the events file's spelling. It SHALL have no squad files, and its `players` coverage SHALL be `appeared`.

#### Scenario: Players who appeared

- **GIVEN** Premier League 2025-26 with squads style `lineups`, and Liverpool's line-ups naming `Ibrahima KONATE` in 36 matches
- **WHEN** the sync runs
- **THEN** Liverpool's 2025-26 squad has one entry `Ibrahima Konate`
- **AND** the season's `players` coverage is `appeared`

### Requirement: Club season articles annotate entries

Each club of a season with squads style `lineups` MAY have its English Wikipedia season article pinned. The links to articles in its sections whose heading names squad, players, statistics, appearances or goalscorers, and not transfers, loans, staff, kit, awards or discipline, SHALL be the candidates. An entry SHALL be annotated by the one candidate whose title, without a parenthesised qualifier, or text spells its name (by folding, with umlauts written out, or by a short-name match): its Wikipedia name SHALL be that title without the qualifier and its QID the title's. An entry matching several candidates SHALL be left unannotated; leftover entries SHALL be logged.

#### Scenario: Accents and QID from the club article

- **GIVEN** Liverpool's entry `Ibrahima Konate` and the pinned `2025–26 Liverpool F.C. season`, whose statistics section links `Ibrahima Konaté`
- **WHEN** the sync runs
- **THEN** the entry has Wikipedia name `Ibrahima Konaté` and that article's QID

#### Scenario: Opponents in match boxes are not candidates

- **GIVEN** a Bournemouth article whose match boxes link Brighton's `Kaoru Mitoma`
- **WHEN** the sync runs
- **THEN** `Kaoru Mitoma` is not a candidate for Bournemouth's entries

### Requirement: Known people annotate entries left over

An entry of a squad from line-ups that no club article annotates SHALL take the QID of the one person with a QID that the scorer-name steps find for its name, club and year (Scorers by name); otherwise it SHALL stay without a QID.

#### Scenario: Club without an article

- **GIVEN** a club with no pinned article, whose line-ups name `Hugo Ekitike`, and a person with a QID known as `Hugo Ekitiké` from a 2026 World Cup squad
- **WHEN** the sync runs
- **THEN** the club's entry takes that person's QID, and the identity pass makes them one person

### Requirement: Mid-season moves in squads from line-ups

In a season whose squads come from line-ups, a person MAY have an entry at more than one club, one per team-season; elsewhere a person SHALL have at most one squad entry per season. Events SHALL follow their entry's person by season and team.

#### Scenario: January transfer

- **GIVEN** Premier League 2025-26 entries `Antoine Semenyo` at Bournemouth and at Manchester City, both annotated with the same QID
- **WHEN** the identity pass runs
- **THEN** they are one person, and his goals for both clubs reference that person

### Requirement: Club season pins command

`just club-season-pins <competition QID> <label>` SHALL print the pins of the season's clubs: for each team, its English Wikipedia article from Wikidata, then `<label> <article> season` with an en dash in the label, at its latest revision. Teams without such an article SHALL be listed apart.

#### Scenario: Pins of a season

- **WHEN** the command runs for the Premier League and `2025-26`
- **THEN** it prints a pin `2025–26 AFC Bournemouth season` with a revision for AFC Bournemouth

### Requirement: Goals from match boxes

A season read from openfootball MAY pin, in `goals_wikipedia`, the Wikipedia pages whose match boxes give its scorers. Each played match that isn't awarded, whose own goals don't add up to its score, SHALL take the scorers of the box it pairs with when that box lists every goal and its full-time score is the match's. A match whose own goals add up SHALL keep them. A filled match SHALL record Wikipedia as its goals' source and keep the box's spelling.

#### Scenario: Match without goals

- **GIVEN** a Champions League 2015-16 match stored 2-1 without goals, and its pinned box listing three scorers
- **WHEN** the season syncs
- **THEN** the match has those three goals, with their minutes and linked scorers
- **AND** its goals' source is Wikipedia

#### Scenario: Goals that add up

- **GIVEN** a World Cup match whose openfootball goals add up to its score, and a box crediting one goal to another player
- **WHEN** the season syncs
- **THEN** the match keeps openfootball's goals

#### Scenario: Different score

- **GIVEN** a match stored 2-1 without goals whose box reads 2-2
- **WHEN** the season syncs
- **THEN** the match stays without goals

#### Scenario: Teams the other way round

- **GIVEN** a final at a neutral venue that openfootball lists as A v B and the box as B v A, on the same day
- **WHEN** the season syncs
- **THEN** the match takes the box's goals, each on the side it counts for

#### Scenario: Coverage

- **GIVEN** a season where every played match without goals is filled
- **WHEN** the season syncs
- **THEN** its scorer coverage is `full`

### Requirement: Box goal pairing

A match SHALL pair with a box as the result check pairs them: by the teams' Wikidata items and the day, within a day; a match left over SHALL pair with the one unused box of the reversed pairing on its day, its goals swapped. A box whose club has no item, or none a seeded team has, SHALL pair with nothing, without failing the season.

#### Scenario: Unknown club

- **GIVEN** a pinned box whose home club article has no Wikidata item
- **WHEN** the season syncs
- **THEN** the box pairs with no match and the season syncs

### Requirement: Goal pages

`just goal-pages` SHALL print, for each season read from openfootball with a `wikipedia` article and no `goals_wikipedia`, the pages the result check reads for it pinned to their current revisions. With `--write` it SHALL add them to the season's seed. A season whose pages list no scorers SHALL be skipped. `just wikipedia-qids` SHALL add the titles those revisions link.

#### Scenario: Pinning a season

- **GIVEN** Copa Libertadores 2015 with a `wikipedia` article and no `goals_wikipedia`
- **WHEN** `just goal-pages --write` runs
- **THEN** the season's seed gains `goals_wikipedia` with the article and its sub-articles at their current revisions

### Requirement: Line-up pages

A season MAY pin, as `lineups_wikipedia`, the German Wikipedia pages holding its matches' `{{Fußball Gruppenspiel}}` templates, each page at a revision, and MAY mark its cards `partial` there. Sync SHALL read them through the revision store, never live.

#### Scenario: Pinned pages

- **GIVEN** Euro 2016 with `lineups_wikipedia` pinning its German group and knockout pages
- **WHEN** it is synced twice, with German Wikipedia edited in between
- **THEN** both syncs store the same line-ups

### Requirement: Line-up pages tool

`just lineup-pages` SHALL find a season's German article through Wikidata's sitelink of its English article. It SHALL pin that article and its sub-pages that hold a template, leaving out sub-pages under a `/Qualifikation` segment, and print the block, or with `--write` insert it into the season's seed. A season whose pages hold no template SHALL be skipped.

#### Scenario: Pinning a season

- **GIVEN** Euro 2016, whose English article `UEFA Euro 2016` links to `Fußball-Europameisterschaft 2016`
- **WHEN** `just lineup-pages Q260858 2016 --write` runs
- **THEN** the season's seed gains `lineups_wikipedia` with that article's group and knockout sub-pages, each at its current revision and with `wiki: de`

#### Scenario: Pages without templates

- **GIVEN** Copa América 1949, whose German article holds no match template
- **WHEN** `just lineup-pages` runs for the Copa América
- **THEN** the season is skipped and the seed is unchanged

#### Scenario: Qualification sub-pages

- **GIVEN** AFCON 2021, whose German article `Afrika-Cup 2022` has the sub-page `Afrika-Cup 2022/Qualifikation/Erste Runde` with templates
- **WHEN** `just lineup-pages Q83145 2021` runs
- **THEN** the block pins `Afrika-Cup 2022` and not the qualification sub-page

### Requirement: Line-up template pairing

A template whose two clubs' articles (`HEIM NAME`, `GAST NAME`) name, by their Wikidata items, the two teams of exactly one played match of the season within a day of its date SHALL pair with that match, in either orientation; a seeded team's `reference_wikidata` count as its own. Otherwise each template SHALL pair with the one played match of the season within a day of its date for which at least 6 starters of each side are players of that team's squad, by their articles' Wikidata items or else by their names under the event player resolution rules. Sides SHALL be tried as written and swapped; the candidate with the most such starters wins, and a tie pairs none.

#### Scenario: Neutral venue, sides swapped

- **GIVEN** a stored match Portugal v France and a template on the same day listing France first
- **WHEN** the season is synced
- **THEN** the template pairs with the match, France's line-up as the away side's

#### Scenario: Players without a German article

- **GIVEN** a Copa América 2004 template whose Venezuela starters link only 3 articles with an item, and whose names match 9 players of Venezuela's squad
- **WHEN** the season is synced
- **THEN** the template pairs with that day's Venezuela match

#### Scenario: Tie

- **GIVEN** a template whose starters fit two of the day's matches equally
- **WHEN** the season is synced
- **THEN** the template pairs with neither

#### Scenario: A final paired by its clubs

- **GIVEN** Champions League 2018-19, without squads, and a template of 1 June 2019 naming `Tottenham Hotspur` and `FC Liverpool`, whose items are the seeded teams of that day's final
- **WHEN** the season is synced
- **THEN** the template pairs with the final

### Requirement: Unpaired and repeated templates

A match SHALL take only the first template that pairs with it, in pin order. A template that pairs with no match SHALL be skipped and the sync goes on; it SHALL be logged as a warning when its date falls within a day of the season's matches, and at debug level otherwise, as on a list page holding every edition's final.

#### Scenario: A match repeated on two pages

- **GIVEN** a final whose template is on the main article and on the knockout sub-page
- **WHEN** the season is synced
- **THEN** the final takes the template of the page pinned first, once

#### Scenario: Template for a match not stored

- **GIVEN** a template whose players fit no stored match, dated within the season's days
- **WHEN** the season is synced
- **THEN** the sync logs a warning and goes on

#### Scenario: Another season's template on a list page

- **GIVEN** UEFA Super Cup 2019, pinning `Liste der UEFA-Super-Cup-Spiele`, which holds every edition's template
- **WHEN** the season is synced
- **THEN** the 2019 template pairs with the 2019 match, and the others are logged at debug level only

### Requirement: Squads from line-up templates

A season with line-up pages and no squads source SHALL take its squads from its paired templates: those pairing by their teams, then those whose starters are players of the first ones, by item or by name. Each paired side's starters and substitutes who came on SHALL be entries of that match's team, under the written name, with the article's title (without a trailing disambiguation) and Wikidata item. Two players of one side with one written name SHALL be listed under their article titles.

#### Scenario: A final's players

- **GIVEN** Champions League 2018-19's final template, with `[[Son Heung-min|Heung-Min Son]]` among Tottenham's starters
- **WHEN** the season is synced
- **THEN** Tottenham's 2018-19 Champions League squad has an entry `Heung-Min Son` with the item of `Son Heung-min`
- **AND** the identity pass joins it to the person other seasons hold with that item

#### Scenario: A player without an article

- **GIVEN** a final template whose starter has no link
- **WHEN** the season is synced
- **THEN** the team's squad has an entry under the written name, without an item

### Requirement: Item names from the seed

The labels and aliases of the Wikidata items that squad rows link SHALL come from `seeds/wikidata_names.yaml`, so the sync never asks Wikidata for them. An item the seed lacks SHALL have no names: its row matches as it would without them, and the sync goes on. A tool SHALL add to the seed, with their current labels and aliases, the items of rows that only these names could match to an entry of a synced season, and SHALL leave the items already there unchanged.

#### Scenario: Item not in the seed

- **GIVEN** a squads row matching an entry only by shirt number, whose item the names seed lacks
- **WHEN** the sync runs
- **THEN** the entry isn't annotated, and the season's squads read succeeds

#### Scenario: Filling the seed

- **GIVEN** a local sync with the 2018 Club World Cup squads, and a names seed without Q1530829
- **WHEN** the names tool runs
- **THEN** the seed gives Q1530829 its labels and aliases, among them `Hugo Leonardo Silva Serejo`, and the next sync annotates Kashima's `Hugo Leonardo`

### Requirement: Line-ups from English tables

A season's `lineups_wikipedia` MAY set `tables: true`. Its sync SHALL then also read the line-up tables after the match boxes of its pinned English pages (`wikipedia_source`), each as a template that pairs with the season's matches as a German template does, after the German templates, so a match a German template gives keeps it. The season's `also` entry for `lineups` SHALL list its English pages when a match took a table.

#### Scenario: Gaps filled

- **GIVEN** AFCON 2025 with `tables: true`, whose German page has a template for the final only
- **WHEN** the season syncs
- **THEN** all 52 matches have line-ups, the final's from the template and the others from their English tables, and its lineups coverage is `full`

### Requirement: What a line-up table gives

A table SHALL give the side's starters in table order, marked captain where the row says `(c)` and with no formation line, the substitutes who came on in order of coming on, and the cards of the players who played. A side whose every change pairs one player going off with one coming on at the same minute SHALL store those substitutions; any other side SHALL store none, and the season's substitutions SHALL then be `partial`.

#### Scenario: Two changes in one minute

- **GIVEN** a table side where two players go off and two come on at 60'
- **WHEN** the season syncs
- **THEN** the side's starters and the two substitutes are stored, it has no substitutions, and the season's substitutions are `partial`

#### Scenario: Changes that pair

- **GIVEN** a table side where Ismaïla Sarr goes off at 70' and Iliman Ndiaye comes on at 70', and no other change shares that minute
- **WHEN** the season syncs
- **THEN** the side has the substitution Sarr off, Ndiaye on, at 70'

### Requirement: People of scorer names alone

The goals the Scorer name steps leave without a person, of a name of two or more written words (an initial's dot followed by a letter is a word break), SHALL reference people of names alone. One person SHALL hold one club's goals of one folded name, at most 10 years apart, and those of the club's abbreviation of it when it abbreviates only that name there. Its `display_name` SHALL be the most written full spelling.

#### Scenario: A club's spellings are one player

- **GIVEN** Bundesliga goals for SC Freiburg by `V. Grifo` and no squad or article that knows him
- **WHEN** the sync runs
- **THEN** those goals reference one player `V. Grifo` with no squads

### Requirement: People of scorer names across clubs

People of names alone of one full name at several clubs SHALL be one person when each club's goals start after the previous club's end, by at most 10 years, the whole spans at most 20 years, and the source writes that name abbreviated for some goal.

#### Scenario: One player across clubs

- **GIVEN** goals by `Florian Niederlechner` for SC Freiburg in 2016-17 to 2018-19, and by `Florian Niederlechner` and `F. Niederlechner` for FC Augsburg from 2019-20
- **WHEN** the sync runs
- **THEN** all of them reference one player `Florian Niederlechner`

#### Scenario: Surnames alone don't join clubs

- **GIVEN** goals by `De La Cruz` for three clubs in 2012, 2018 and 2019, never abbreviated
- **WHEN** the sync runs
- **THEN** they reference three players

### Requirement: Stable people of scorer names

A person of names alone SHALL be marked in `external_ref` with source `scorer_name`. A sync SHALL keep the UUID of the marked person most of a group's goals referenced, the larger group first, and an unchanged sync SHALL change no goal or person. A marked person no group takes SHALL be removed, its UUID answering as an alias of the person most of its goals now reference.

#### Scenario: A squad takes the goals over

- **GIVEN** goals referencing a person of names alone, whose club then gets a squad entry for the player
- **WHEN** the sync runs
- **THEN** the goals reference the squad's person, and the old UUID answers with that person

### Requirement: A QID of two titles in one squad

A QID that rows of one section of a squads article link under two or more titles SHALL be no player's, as one of rows of two sections is.

#### Scenario: Two articles of one item

- **GIVEN** the 2019 Club World Cup squads article linking Hienghène's `Geordy Gony` and `Brice Dahité` to two titles of the item Q16156133
- **WHEN** the sync runs
- **THEN** neither squad entry has that QID

### Requirement: One Wikipedia name and date of birth

People of one team whose squad entries' Wikipedia rows give the same name, ignoring case, accents and punctuation, and the same date of birth SHALL be one person, unless that gives the person two QIDs or two entries of one season.

#### Scenario: Two spellings of a given name

- **GIVEN** Auckland City's squad entries `Alfred Rogers` (2015, 2016, England) and `Alfie Rogers` (2017 on, New Zealand), both rows written `Alfie Rogers` and born 1995-02-06
- **WHEN** the identity pass runs
- **THEN** they are one player

### Requirement: Italian cup boxes

A cup season with `wikipedia_layout: boxes` SHALL read its Italian Wikipedia pages' `{{Incontro di club}}`, one per match, with its date, its clubs, each the article the top row's cell for it links, its score, extra time, shoot-out and award. A box's year SHALL be `Anno`'s leading four digits, or the year closing `Giornomese` (`17 agosto 2000`); a box without either SHALL be in the season's first year from July, else the next, and one whose two years differ SHALL fail the season. A date that doesn't read, or a box without both clubs, SHALL fail the season. Design D1 of `coppa-italia-from-italian-wikipedia` names the parameters.

#### Scenario: A club under its name of the time

- **GIVEN** a box whose `Squadra 1` is `Genoa` and whose home cell links `Genoa Cricket and Football Club` as `Genova 1893`
- **WHEN** it is read
- **THEN** its home club is the club of that article

#### Scenario: The year after the day, or before a link

- **GIVEN** a box whose `Giornomese` is `17 agosto 2000`, and another whose `Anno` is `1970 [[Central European Summer Time|CEST]]`
- **WHEN** they are read
- **THEN** the first is on 17 August 2000 and the second in 1970

### Requirement: Italian box scorers

An Italian cup box SHALL give its goals from `Marcatori 1` and `2`, one per minute of each scorer's `{{Goal}}`, `rig` marking a penalty and `aut` an own goal, listed under the side it counts for; as many for each side as the score, or none.

#### Scenario: Penalties and own goals

- **GIVEN** a 2–1 box whose `Marcatori 1` lists `Manfredini {{goal|10|rig.}}` and `Bianchi {{Goal|95}}` and whose `Marcatori 2` lists `{{Goal|30|aut}} Manfredini`
- **WHEN** it is read
- **THEN** it has three goals: Manfredini's penalty at 10, Bianchi's at 95, and an away own goal by Manfredini at 30

### Requirement: Italian cup rounds

An Italian cup box's round SHALL come from its section headings read as English rounds, dropping legs, replays and the headings that only wrap boxes (design D2 of `coppa-italia-from-italian-wikipedia`). Under headings that name no round, it SHALL come from the box's own `Turno`, without its leg; a heading the season's `rounds` names SHALL take the label given. A box whose round neither gives SHALL fail the season, naming its headings.

#### Scenario: Two legs

- **GIVEN** boxes under `Ottavi di finale / Andata` and `Ottavi di finale / Ritorno`
- **WHEN** they are read
- **THEN** both are in the `Round of 16`

#### Scenario: A bare heading

- **GIVEN** a box under `Fase finale / Tabellini` whose `Turno` is `Quarti di finale - Andata`
- **WHEN** it is read
- **THEN** it is a quarter-final

### Requirement: Italian boxes without a club's link

A club an Italian cup box shows without a link, or with a link to an article that doesn't exist, SHALL be the name it shows, and the season SHALL fail, naming it, unless `wikipedia_qids` gives that name's QID.

#### Scenario: A club without an article

- **GIVEN** a box showing `Audace Livorno` without a link, in a season whose `wikipedia_qids` gives `Audace Livorno` a QID
- **WHEN** it is read
- **THEN** its home club is the team of that QID

### Requirement: Misdated boxes

A season's `wikipedia_redated` SHALL list Italian cup boxes whose page gives the wrong date, each by the date given and the clubs it shows, with the date to read and the reason. A listed box SHALL be read on that date. An entry no box matches SHALL fail the season.

#### Scenario: A year after the final

- **GIVEN** the Coppa Italia 1964-65, whose box for SPAL v Fiorentina in the first round gives 6 September 1965, and `wikipedia_redated` listing it on 6 September 1964
- **WHEN** the season is read
- **THEN** that match is on 6 September 1964

### Requirement: Ties checked by date

A cup season read from Italian or Spanish match boxes SHALL check that, after each knockout tie's last match, exactly one of its clubs plays again, and SHALL fail, naming the round, the clubs and the date, when none or both do. Groups, qualifying rounds, play-offs, the final and the third-place match SHALL NOT be checked as ties; a group's or a qualifying round's matches SHALL count as playing again, a third-place match's or a play-off's SHALL NOT. A tie with an undated match SHALL NOT be checked, and an undated match of a later round SHALL count as playing again. A club the season's `wikipedia_readmitted` lists, by QID with the page's reason, SHALL NOT count as playing again after a tie it lost whose other club also plays again; a listed club that no such tie needs SHALL fail the season.

#### Scenario: A qualifier between rounds

- **GIVEN** a first round whose winners C and E then meet in a qualifier, whose winner plays the second round
- **WHEN** the season is read
- **THEN** it passes the check

#### Scenario: One club under two items

- **GIVEN** a first-round tie A v B whose winner's later matches link another article for A
- **WHEN** the season is read
- **THEN** the season fails, naming the first round, A and B, and that none of them plays again

#### Scenario: A club readmitted after losing

- **GIVEN** the Coppa Italia 1958-59, where Alessandria lost 0–3 to FEDIT in round 3 and was readmitted to round 4, and its seed lists Alessandria in `wikipedia_readmitted`
- **WHEN** the season is read
- **THEN** it passes the check, and without the entry it fails naming round 3, Alessandria and FEDIT

#### Scenario: A later round without dates

- **GIVEN** the Copa del Generalísimo 1972-73, whose Spanish boxes end with round 5 and whose English results table gives the round of 16 without dates
- **WHEN** it is read
- **THEN** Málaga, round 5's winner, plays again in the round of 16 and the season passes the check

### Requirement: Team entries named by Wikipedia titles

A team entry MAY list title-map keys under `wikipedia`; an entry SHALL have an openfootball spelling, a QID or a key. No two entries SHALL list the same key, or the seed SHALL fail to load. Each key SHALL be in the title seed without an item, or the sync SHALL fail before it reads any season. The sync SHALL store each key as the team's external reference from `wikipedia` and SHALL match an entry to its existing team through its keys as through its QID and spellings.

#### Scenario: A key whose article has an item

- **GIVEN** an entry listing `[es] Real Madrid Club de Fútbol`, which the title seed gives Q8682
- **WHEN** the sync starts
- **THEN** it fails, naming the entry, the key and the item

#### Scenario: A club that gets a QID

- **GIVEN** a team synced from an entry listing only `[es] Club Deportivo Larramendi`, whose entry then adds a QID next to the key
- **WHEN** the next sync runs
- **THEN** the same team keeps its matches and gains the QID

### Requirement: Spanish cup boxes

A cup season with `wikipedia_layout: boxes` SHALL read its Spanish Wikipedia pages' `{{Partidos}}`, one per match, with its date, its clubs, each the article `local` or `visita` first links, else the name it shows, its score from `resultado`, with extra time (`prórroga`) and shoot-out (`resultado penalti`). Its date SHALL read as below.

#### Scenario: A box with its clubs, date and score

- **GIVEN** a box whose `local` links `Real Madrid Club de Fútbol`, whose `visita` links `Valencia Club de Fútbol`, `fecha` is `{{fecha|07|10|1969}}`, `resultado` `2:1` and `prórroga` `sí`
- **WHEN** it is read
- **THEN** it is Real Madrid 2–1 Valencia on 7 October 1969, after extra time

### Requirement: Spanish box dates

A Spanish cup box's date SHALL read from `{{fecha}}` or as Spanish text (`5 de septiembre de 1990`), with or without a weekday, time or leg around it; one without its year SHALL be in the season's first year from July, else its last. A `fecha` that doesn't read SHALL fail the season, and a box without one SHALL be undated.

#### Scenario: A date without its year

- **GIVEN** a box in the 1990-91 season whose `fecha` is `5 de septiembre`
- **WHEN** it is read
- **THEN** it is on 5 September 1990

### Requirement: Spanish box scorers

A Spanish cup box SHALL give its goals from `goleslocal` and `golesvisita`, one per minute of each scorer's `{{gol}}`, `pen.` marking a penalty and `a.g.` an own goal, listed under the side it counts for; as many for each side as the score, or none.

#### Scenario: Penalties and own goals

- **GIVEN** a 3–2 box whose `goleslocal` lists `Fornaroli {{gol|14}} {{gol|45+2|pen.}}` and whose `golesvisita` lists `Gastón {{gol|55|a.g.}}`
- **WHEN** it is read
- **THEN** Fornaroli scores at 14 and a penalty at 45+2, and Gastón's goal at 55 is an own goal counted for the away side

### Requirement: Spanish cup rounds

A Spanish cup box's round SHALL come from its section headings read as English rounds (`Dieciseisavos de final` → `Round of 32`, `2.ª ronda` → `Round 2`), skipping legs, wrappers and a tie's own heading (`Valencia - Sevilla`). Under headings that name no round, it SHALL come from the box's own `competición`; a heading the season's `rounds` names SHALL take the label given. A box whose round neither gives SHALL fail the season, naming its headings.

#### Scenario: A tie's heading under the round

- **GIVEN** a box under `Semifinales / Valencia - Sevilla / Ida`
- **WHEN** it is read
- **THEN** it is a semi-final

### Requirement: English pages in a box season

In a season with `wikipedia_layout: boxes`, an English Wikipedia pin's match boxes, and its results tables when the season reads them (`wikipedia_tables`), SHALL give only the rounds that none of the season's local pages gives, so a local box and an English box or table row of the same round never both count. An English match with the same clubs on the same day as a local box SHALL be dropped whatever its round is called.

#### Scenario: A final the Spanish article leaves out

- **GIVEN** a season whose Spanish article boxes every round but the final, and whose English final article boxes it
- **WHEN** it is read
- **THEN** the rounds come from the Spanish boxes and the final from the English box

#### Scenario: One round under two names

- **GIVEN** the Copa del Generalísimo 1962-63, whose Spanish page boxes a `Ronda previa` that the English page tables as its `First round`,
- **WHEN** it is read
- **THEN** the round's matches come from the Spanish boxes once, and none from the English table

### Requirement: English cutoff in a box season

In a season with `wikipedia_layout: boxes`, `wikipedia_from` SHALL drop only the English pages' rounds before it; the local pages' rounds SHALL all be kept. Such a season's knockout ties SHALL be checked by date (Ties checked by date), not as a complete bracket from `wikipedia_from`.

#### Scenario: An incomplete English round

- **GIVEN** a season whose Spanish page boxes its preliminary round, whose English page tables an incomplete preliminary round of other matches, and whose `wikipedia_from` is `First round`
- **WHEN** it is read
- **THEN** the preliminary round comes from the Spanish boxes alone

### Requirement: French cup boxes

A cup season with `wikipedia_layout: boxes` SHALL read its French Wikipedia pages' `{{Feuille de match}}`, one per match, with its date, its clubs, each the article `équipe 1` or `équipe 2` first links, else the name it shows without the division after it, and its score from `score`, with extra time (`{{ap}}`, `a.p.`) and shoot-out (`score tab`, `t.a.b.`).

#### Scenario: A box with its clubs, date and score

- **GIVEN** a box whose `équipe 1` links `Football Club de Nantes` and then its division, whose `équipe 2` links `Le Mans Football Club`, `date` is `3 janvier 2020` and `score` `1 - 1 {{ap}}` with `score tab` `4 - 3`
- **WHEN** it is read
- **THEN** it is FC Nantes 1–1 Le Mans FC on 3 January 2020, after extra time, 4–3 on penalties

### Requirement: French forfeits and called-off matches

A French cup box whose `score` is a `Forfait` without a score, `Annulé`, struck through, or whose `titre` says it was annulled SHALL be no match. `Tapis vert` with a score SHALL be an awarded match with that score.

#### Scenario: An awarded match

- **GIVEN** a box whose `score` is `Tapis vert<br />(2 - 1)`
- **WHEN** it is read
- **THEN** it is an awarded match, 2–1

### Requirement: French box dates

A French cup box's date SHALL read as French text (`Dimanche 18 septembre 1921`, `{{1er}} octobre`) or from `{{date}}` in its forms (`{{date|3|janvier|2020}}`, `{{date|7|2|2020}}`, `{{Date|03/01/2020}}`, `{{date|3 mars}}`); one without its year SHALL be in the season's first year from July, else its last. A date that doesn't read SHALL fail the season, and a box without one SHALL be undated.

#### Scenario: A date without its year

- **GIVEN** a box in the 2019-20 season whose `date` is `Jeudi {{date|3 mars}}`
- **WHEN** it is read
- **THEN** it is on 3 March 2020

### Requirement: French box scorers

A French cup box SHALL give its goals from `buts 1` and `buts 2`, one per minute of each scorer's `{{but}}` (`{{but|12||40}}` is two), `pen` or `sp` marking a penalty and `csc` an own goal, listed under the side it counts for; as many for each side as the score, or none.

#### Scenario: Several minutes, a penalty and an own goal

- **GIVEN** a 3–1 box whose `buts 1` lists `Briand {{but|12||40}}` and `Bašić {{but|90+4|pen}}` and whose `buts 2` lists `Bamba {{but|55|csc}}`
- **WHEN** it is read
- **THEN** Briand scores at 12 and 40, Bašić a penalty at 90+4, and Bamba's goal at 55 is an own goal counted for the away side

### Requirement: French cup rounds

A French cup box's round SHALL come from its section headings read as English rounds, a heading naming both a number and a name by its name, skipping legs, replays and wrappers such as `Rencontres` or `Outre-Mer`. Under headings that name no round, it SHALL come from the box's `titre`; a heading the season's `rounds` names SHALL take the label given.

#### Scenario: Rounds by number and by name

- **GIVEN** boxes under `Septième tour / Outre-Mer`, `6e tour (seizièmes de finale)` and `Huitièmes de finale`
- **WHEN** they are read
- **THEN** they are in Round 7, the round of 32 and the round of 16

#### Scenario: A round of 64 named by the season

- **GIVEN** the Coupe de France 2019-20, whose `rounds` gives `Trente-deuxièmes de finale` as `Round 9`
- **WHEN** a box under that heading is read
- **THEN** it is in Round 9, after Round 8 and before the round of 32

### Requirement: French rounds with a club without a link

In a box season, a French, Portuguese or Dutch page's box showing a club without a link that the season's `wikipedia_qids` doesn't give SHALL leave out its round and every earlier round of the season's local pages; English pages MAY give those rounds as any round the local pages lack. A French, Portuguese or Dutch box the page gives no result for SHALL be left out. Italian and Spanish pages SHALL keep failing the season on a club they can't name.

#### Scenario: An amateur club in the seventh round

- **GIVEN** a French page boxing rounds 6 to 8 and the final, whose seventh round shows `Jura Dole` without a link
- **WHEN** the season is read
- **THEN** it holds round 8 and the final, and rounds 6 and 7 are left out

#### Scenario: An amateur club in the Taça's first round

- **GIVEN** the Taça de Portugal 2021-22, whose Portuguese page shows `Machico` without a link in round 1
- **WHEN** the season is read
- **THEN** it holds round 2 and every later round, and round 1 is left out

#### Scenario: Amateur clubs in the 1940s KNVB Cup

- **GIVEN** the KNVB Cup 1947-48, whose Dutch page shows the amateur clubs of rounds 1 to 4 without a link
- **WHEN** the season is read
- **THEN** it holds the quarter-finals, semi-finals and final, and the earlier rounds are left out

### Requirement: Clubs thrown out after winning

A box season MAY list, under `wikipedia_eliminated`, clubs that won a tie and were then thrown out of the cup, with the page's reason. A tie neither of whose clubs plays again SHALL pass the tie check when one of them is listed; a listed club that won no such tie SHALL fail the season.

#### Scenario: Paris FC in 2021-22

- **GIVEN** the Coupe de France 2021-22, listing Paris FC, who won their round 8 tie and were thrown out after their round of 64 match against Lyon was abandoned
- **WHEN** the season is read
- **THEN** it reads, without Paris FC playing again

### Requirement: Portuguese cup boxes

A cup season with `wikipedia_layout: boxes` SHALL read its Portuguese Wikipedia pages' `{{Footballbox collapsible}}` and `{{Footballbox}}`, with English or Portuguese parameters: the date, each club the first link of its team cell, else the name it shows without a division in brackets, the score with extra time and shoot-out, and the scorers when they add up to the score. A walkover SHALL be no match.

#### Scenario: A box with Portuguese parameters

- **GIVEN** a `{{Footballbox}}` whose `time1` links `Académico de Viseu FC`, `time2` links `FC Porto`, `data` is `{{Start date|2020|2|4}}` and `placar` `1–1`
- **WHEN** it is read
- **THEN** it is Académico de Viseu 1–1 FC Porto on 4 February 2020

#### Scenario: An interlanguage link

- **GIVEN** a box whose `team1` is `{{ill|en|Lusitano Futebol Clube de Vildemoinhos|Lusitano FCV|Lusitano Vildemoinhos}}`
- **WHEN** it is read
- **THEN** its home club is `Lusitano Vildemoinhos`, shown without a link

### Requirement: Portuguese cup rounds

A Portuguese cup box's round SHALL come from its section headings read as English rounds: `N.ª Eliminatória` and its Roman form as `Round N`, `Oitavos-de-Final` as the round of 16, `Quartos`, `Meias-Finais` and `Final` by name, legs and wrappers skipped. A box's `round` SHALL name its round only when it is one.

#### Scenario: Rounds by number and by name

- **GIVEN** boxes under `3.ª Eliminatória`, `III Eliminatória` and `Oitavos-de-Final`
- **WHEN** they are read
- **THEN** they are in Round 3, Round 3 and the round of 16

### Requirement: Dutch cup tables and boxes

A cup season with `wikipedia_layout: boxes` SHALL read its Dutch Wikipedia pages' results tables headed `Datum | Wedstrijd | Uitslag | Scoreverloop`, a match per row with its clubs as `Home – Away`, and their footballboxes. A bye, a withdrawal, a cancelled or an abandoned match SHALL be no match, and a row its goals cell calls `Reglementair` an awarded match.

#### Scenario: An abandoned match

- **GIVEN** a box whose score says `definitief gestaakt` and a later box with the result of the match resumed
- **WHEN** they are read
- **THEN** only the later box is a match

### Requirement: Dutch goals from the running score

A Dutch table row's goals SHALL each count for the side whose running score they raise, so an own goal counts for the side it benefits, and SHALL count only when the running score reaches the full-time score one goal at a time.

#### Scenario: A row with its goals

- **GIVEN** a row `9 oktober 1985 | Ajax – Sparta Rotterdam | 2 – 1 (0 – 0) | 54' Vanenburg 1-0, 60' Blind (e.d.) 1-1, 74' Van Basten (pen) 2-1`
- **WHEN** it is read
- **THEN** it is Ajax 2–1 Sparta on 9 October 1985, with two Ajax goals, one a penalty, and a Sparta goal that is Blind's own goal

### Requirement: Dutch cup rounds

A Dutch cup table's or box's round SHALL come from its section headings read as English rounds: numbered rounds (`Eerste ronde`, `1e ronde`) as `Round N`, qualifying and preliminary rounds by number, `Groep N` as a group, `Achtste finales`, `Kwartfinales`, `Halve finales` and `Finale` by name, wrappers and replays skipped.

#### Scenario: Rounds by number and by name

- **GIVEN** tables under `3e ronde / Replay`, `Groepsfase / Groep 13` and `Knock-outfase / 1/8 finales`
- **WHEN** they are read
- **THEN** they are in Round 3, Group 13 and the round of 16

### Requirement: Russian dated grids

A `wikipedia_dates` page with layout `dated_grids` SHALL be read from its results grid whose column headers are the numbers 1 to N: row N links the club of column N, and each cell's tooltip gives its match's matchday and date, `15-й тур, 17 декабря 1950`. A match SHALL take the cell's date and matchday only when the cell's score is the grid's; otherwise it SHALL stay undated, and the difference SHALL be logged.

#### Scenario: A cell whose score agrees

- **GIVEN** a grid giving Alpha v Beta as 2–1, and a Russian cell `2:1` titled `1-й тур, 2 сентября 1979`
- **WHEN** the season is read
- **THEN** Alpha v Beta is on matchday 1, on 2 September 1979

#### Scenario: A cell whose score differs

- **GIVEN** a grid giving Beta v Gamma as 3–2, and a Russian cell `2:3` with a date
- **WHEN** the season is read
- **THEN** Beta v Gamma is 3–2 without a date, and the difference is logged

### Requirement: Cross-check against a second Wikipedia

`just cross-check` SHALL read each league season listed in `seeds/cross_checks.yaml` as the sync reads it and from the pinned page of a second Wikipedia, and SHALL print every fixture both give once whose scores differ. It SHALL take that page's one results grid with as many clubs as the season, pair matches by home and away club, and count the fixtures only one side gives. It SHALL store and change nothing, and the sync SHALL NOT read that seed.

#### Scenario: A differing score

- **GIVEN** a season whose grid gives Beta v Gamma as 3–2, and a Russian page whose numbered grid gives it as `2:3`
- **WHEN** `just cross-check` runs
- **THEN** it prints `Beta CF v Gamma CF: 3–2 stored, 2–3 on ru`

#### Scenario: No grid of the season's size

- **GIVEN** a pinned page without a results grid of the season's number of clubs
- **WHEN** `just cross-check` runs
- **THEN** that season is reported as not compared, and the command exits non-zero

### Requirement: Clubs a second Wikipedia gives otherwise

When exactly one club of the other grid isn't the season's and exactly one of the season's isn't the grid's, `just cross-check` SHALL take them as the same club and note it. When a season shows more than five differences and swapping two clubs, as columns or as names on row and column, halves them, it SHALL compare with that swap and note it.

#### Scenario: Today's club for an older one

- **GIVEN** a season with Sampierdarenese, and an English grid linking Sampdoria in its place
- **WHEN** `just cross-check` runs
- **THEN** their matches pair, and the report notes that Sampdoria's item there is Sampierdarenese

#### Scenario: Two names swapped

- **GIVEN** a Russian grid giving Nancy's row and column Sochaux's name, and Sochaux's Nancy's
- **WHEN** `just cross-check` runs
- **THEN** the report notes the swap and lists only the differences left after it

### Requirement: Score corrections from a second Wikipedia

A league season read from Wikipedia MAY list `wikipedia_corrections`: a second Wikipedia page, pinned, the third source that sides with it, and matches by home and away QID with the score the season's pages give (`was`) and the page's (`score`). The sync SHALL store the page's score for each, before the season is dated, and credit the page among the season's pages.

#### Scenario: A corrected score

- **GIVEN** a grid giving Alpha v Beta as 2–1, and a correction with `was: 2–1` and `score: 1–2`
- **WHEN** the season is read
- **THEN** Alpha v Beta is 1–2, and the correction's page is among the season's pins

### Requirement: A correction that no longer fits

A correction whose clubs give no match, or more than one, or whose match isn't scored `was` on the season's pages, SHALL fail the season.

#### Scenario: The page has changed

- **GIVEN** a correction with `was: 3–1` for a match the grid gives as 2–1
- **WHEN** the season is read
- **THEN** it fails, naming the match and both scores

### Requirement: Check against the season's own table

`just table-check` SHALL read each Wikipedia league season as the sync reads it and compare each club's played, won, drawn, lost, goals for and goals against with its row in the final table of the same clubs on the season's pinned pages, counting a level score that `seeds/standings.yaml` awards to one club as that club's win, as the standings do. For each season that differs it SHALL list the differing clubs and every single score change, between two of them, that makes them all agree. It SHALL store and change nothing.

#### Scenario: A cell one goal out

- **GIVEN** a grid giving Alpha v Beta as 6–0, and the page's table giving Alpha one goal more and Beta one more conceded
- **WHEN** `just table-check` runs
- **THEN** it lists Alpha and Beta, and `Alpha v Beta: 6–0 → 7–0` among the changes that explain them

#### Scenario: No table of the season's clubs

- **GIVEN** a season whose pages have no table with exactly its clubs
- **WHEN** `just table-check` runs
- **THEN** that season is reported as not compared

### Requirement: A second page that adds up

For a season that differs and has a second page pinned, as a cross-check page or a dating page with scores, `just table-check` SHALL say whether the lines computed with that page's scores agree with the table, and list the scores of the differing clubs it gives otherwise.

#### Scenario: The other Wikipedia has the table's score

- **GIVEN** a season whose table wants Alpha v Beta 2–2, and a cross-check page giving 2–2 where the grid gives 8–2
- **WHEN** `just table-check` runs
- **THEN** it reports that the cross-check page adds up to the table, with `Alpha v Beta 8–2 there 2–2`

## ADDED Requirements

### Requirement: Goals from an openliga file

A season seed MAY name a `goals` file: an openfootball text file converted from OpenLigaDB (`deutschland/openliga/…`), whose goal lines each give the running score. The season's matches SHALL still come from its `file`, and its goals from the `goals` file. Each match of the `goals` file SHALL link to the one match of the season with the same day and teams, resolved through the team aliases. A played match that links to none SHALL fail the season; an unplayed fixture SHALL be skipped.

#### Scenario: Match not in the season

- **GIVEN** a `goals` file match whose home team has no alias
- **WHEN** the season syncs
- **THEN** the sync fails naming the file and line

#### Scenario: Fixture the two files date differently

- **GIVEN** a fixture not played yet that the `goals` file dates a day before the season's `file` does
- **WHEN** the season syncs
- **THEN** the fixture is skipped and the season syncs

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

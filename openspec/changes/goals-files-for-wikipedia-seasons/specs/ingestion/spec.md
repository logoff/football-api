## MODIFIED Requirements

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

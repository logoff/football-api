## MODIFIED Requirements

### Requirement: Referee and attendance

The system SHALL store the referee's name and the attendance on the match, both nullable. The referee is the first name on the match's `Refs:` line, title-cased and without a bracketed country. The attendance is `Att: <n>` on the match's date or venue line. A match without an events file SHALL take them from its source line when it gives them: a Dutch Wikipedia match box's `referee`, the one person it names, and its `attendance`.

#### Scenario: Match header and referee line

- **GIVEN** a header containing `Att: 81118` and a line `Refs: Alireza FAGHANI (AUS)`
- **WHEN** the match is ingested
- **THEN** the match has `attendance` 81118 and `referee` `Alireza Faghani`

#### Scenario: Referee with assistants

- **GIVEN** the line `Refs: Michael Oliver, Stuart Burt, James Mainwaring`
- **WHEN** the match is ingested
- **THEN** the match has `referee` `Michael Oliver`

#### Scenario: Source without attendance

- **WHEN** a client GETs a World Cup 1990 match
- **THEN** `attendance` is null

#### Scenario: Referee and attendance from a match box

- **GIVEN** the Eredivisie 2017-18 from Dutch Wikipedia, whose box for Ajax v PSV gives the attendance `52.379` and the referee `[[Kevin Blom|Blom]]`
- **WHEN** the season is synced
- **THEN** that match has `attendance` 52379 and `referee` `Kevin Blom`

#### Scenario: Box naming two referees

- **GIVEN** a box whose referee cell reads `[[Jan Keizer]] (verving [[Charles Corver]])`
- **WHEN** the season is synced
- **THEN** the match's `referee` is null

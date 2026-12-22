## MODIFIED Requirements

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

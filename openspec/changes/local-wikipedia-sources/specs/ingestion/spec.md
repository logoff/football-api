## ADDED Requirements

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

A league season seeded with `wikipedia_layout: lists` SHALL read its matches from every table whose header row names a home and an away column, with merged cells expanded. A row SHALL be a match when its home and away cells differ and a cell between them is a score. The caption row above a table's header SHALL give the round: `Fecha N` or `Rodada N` is matchday N of the league stage, and another caption SHALL fail the season unless the seed's `rounds` names it.

#### Scenario: One table per matchday

- **GIVEN** the Spanish 1931 article, with 34 tables captioned `Fecha 1` to `Fecha 34`, each with `Local`, `Resultado` and `Visitante` columns
- **WHEN** the season is synced
- **THEN** it has 306 matches, each with its matchday, and no dates

#### Scenario: Unknown caption

- **GIVEN** a list table captioned `Desempate`, and no `rounds` entry for it
- **WHEN** the season is synced
- **THEN** the season fails, naming the caption

### Requirement: Dates in match lists

In a match list, a date column SHALL give each match's day and a time column its kickoff, in the season's time zone. A date without a year SHALL take the season's start year, or the next year when the season spans two and the month comes before the first match's. A date or time that doesn't read SHALL fail the season.

#### Scenario: Date merged over a day's matches

- **GIVEN** a table whose `Fecha` cell `31 de mayo` spans three rows of a 2014 season
- **WHEN** it is read
- **THEN** the three matches are on 31 May 2014, each at the kickoff its `Hora` cell gives

#### Scenario: Season across two years

- **GIVEN** the 2016-17 list, whose first match is on `26 de agosto` and a later one on `4 de marzo`
- **WHEN** it is read
- **THEN** those matches are on 26 August 2016 and 4 March 2017

### Requirement: Club names without links

A club cell without a link, in a list or a grid row, SHALL resolve through the season seed's `wikipedia_names` first, then through a link on the same revision whose text is exactly the cell's text. A name that resolves neither way SHALL fail the season, naming it.

#### Scenario: Name linked elsewhere on the page

- **GIVEN** a list whose rows say `Huracán` as plain text, and the final table linking `Huracán` to `Club Atlético Huracán`
- **WHEN** the season is synced
- **THEN** Huracán's matches belong to that article's club

#### Scenario: Name the page never links

- **GIVEN** a list with `Gimnasia (LP)`, which no link on the page shows, and no seed entry
- **WHEN** the season is synced
- **THEN** the season fails, naming `Gimnasia (LP)`

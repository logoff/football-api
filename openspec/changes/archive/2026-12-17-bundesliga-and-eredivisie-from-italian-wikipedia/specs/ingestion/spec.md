## MODIFIED Requirements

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

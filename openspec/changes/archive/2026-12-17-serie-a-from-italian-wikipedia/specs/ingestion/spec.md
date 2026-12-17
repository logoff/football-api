## ADDED Requirements

### Requirement: Paired lists

A league season seeded with `wikipedia_layout: paired_lists` SHALL read every table whose first row names `andata (Nª)` and `ritorno (Mª)`. Each row SHALL give two matches: the fixture `Home-Away` with the first score on matchday N, and its return leg, Away v Home, with the second score turned round, on matchday M. Bye rows (`Riposa: X`) SHALL be skipped.

#### Scenario: Both legs from one row

- **GIVEN** the row `6 ott. | 3-1 | Alessandria-Roma | 1-1 | 23 feb.` under `andata (1ª)` and `ritorno (18ª)` in 1929-30
- **WHEN** the season is synced
- **THEN** Alessandria v Roma is 3–1 on matchday 1, 6 October 1929
- **AND** Roma v Alessandria is 1–1 on matchday 18, 23 February 1930

#### Scenario: Merged date over an empty row

- **GIVEN** a date cell spanning two rows, the second of which Parsoid left empty
- **WHEN** the season is read
- **THEN** the match after the empty row takes the merged date

### Requirement: Fixture split

A paired list's fixture cell SHALL be split at the one hyphen whose two sides are both names the page links or the season seeds. A cell with no such hyphen, or more than one, SHALL fail the season, naming it.

#### Scenario: Name with a hyphen

- **GIVEN** the fixture `Ambrosiana-Inter-Juventus`, with `Ambrosiana-Inter` and `Juventus` linked on the page
- **WHEN** the season is read
- **THEN** the match is Ambrosiana-Inter v Juventus

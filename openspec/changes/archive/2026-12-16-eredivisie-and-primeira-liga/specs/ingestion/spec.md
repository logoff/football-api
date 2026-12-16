## ADDED Requirements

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

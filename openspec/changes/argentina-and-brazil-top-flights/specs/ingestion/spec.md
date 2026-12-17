## ADDED Requirements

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

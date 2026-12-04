## ADDED Requirements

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

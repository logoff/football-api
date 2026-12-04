## ADDED Requirements

### Requirement: Grid seasons with match boxes

A league season read from Wikipedia results grids SHALL also read the match boxes of its pinned pages, when it has any. Each box is one match, at the stage its heading names, in addition to the matches of the grids. A season whose pages have no match boxes reads as before.

#### Scenario: Groups in grids and a final in a box

- **GIVEN** the 1932–33 French Division 1 article, with a grid for each of its two groups and a match box headed `Final`
- **WHEN** the season is synced
- **THEN** it has the groups' matches as `GROUP` matches, and one `FINAL` match, Olympique Lillois v AS Cannes, 4–3

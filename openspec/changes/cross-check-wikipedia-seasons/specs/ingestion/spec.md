## ADDED Requirements

### Requirement: Cross-check against a second Wikipedia

`just cross-check` SHALL read each league season listed in `seeds/cross_checks.yaml` as the sync reads it and from the pinned page of a second Wikipedia, and SHALL print every fixture both give once whose scores differ. It SHALL take that page's one results grid with as many clubs as the season, pair matches by home and away club, and count the fixtures only one side gives. It SHALL store and change nothing, and the sync SHALL NOT read that seed.

#### Scenario: A differing score

- **GIVEN** a season whose grid gives Beta v Gamma as 3–2, and a Russian page whose numbered grid gives it as `2:3`
- **WHEN** `just cross-check` runs
- **THEN** it prints `Beta CF v Gamma CF: 3–2 stored, 2–3 on ru`

#### Scenario: No grid of the season's size

- **GIVEN** a pinned page without a results grid of the season's number of clubs
- **WHEN** `just cross-check` runs
- **THEN** that season is reported as not compared, and the command exits non-zero

### Requirement: Clubs a second Wikipedia gives otherwise

When exactly one club of the other grid isn't the season's and exactly one of the season's isn't the grid's, `just cross-check` SHALL take them as the same club and note it. When a season shows more than five differences and swapping two clubs, as columns or as names on row and column, halves them, it SHALL compare with that swap and note it.

#### Scenario: Today's club for an older one

- **GIVEN** a season with Sampierdarenese, and an English grid linking Sampdoria in its place
- **WHEN** `just cross-check` runs
- **THEN** their matches pair, and the report notes that Sampdoria's item there is Sampierdarenese

#### Scenario: Two names swapped

- **GIVEN** a Russian grid giving Nancy's row and column Sochaux's name, and Sochaux's Nancy's
- **WHEN** `just cross-check` runs
- **THEN** the report notes the swap and lists only the differences left after it

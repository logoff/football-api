## MODIFIED Requirements

### Requirement: Wikipedia season source

A season seeded with `wikipedia_source` SHALL be read from the match boxes, or for a league season the results grids, of the English Wikipedia pages it lists, each pinned to a revision ID, and SHALL NOT be read from the live pages. The pages are the season article and the sub-articles it needs. Each box is used once, and a match boxed on two of the season's pages with the same date, the same two clubs after their titles resolve to teams, and the same goals for each club, is one match: the first page's box is kept, whichever titles or home side the other gives. A box's date is read from its {{Start date}}, or from its text as `14 November 2023`, `November 14, 2023` or `2023-11-14`. A season seeded with both a Wikipedia source and an openfootball file SHALL fail the seed load.

#### Scenario: Season read from pinned revisions

- **GIVEN** European Cup 1955-56 pinned to revision 1384458360 of `1955–56 European Cup`
- **WHEN** the sync runs
- **THEN** the season has the 29 matches of that revision's boxes, each `COMPLETED` with its date and score

#### Scenario: Article edited after pinning

- **GIVEN** a pinned season whose article has since been edited on Wikipedia
- **WHEN** the sync runs
- **THEN** the stored matches still come from the pinned revision

#### Scenario: Unrelated sub-articles

- **GIVEN** the article `1960–61 European Cup`, which links `1960–61 European Cup Winners' Cup`
- **WHEN** its pins are written
- **THEN** the Winners' Cup article is not pinned, and none of its matches are stored in the European Cup season

#### Scenario: League season read from its results grid

- **GIVEN** La Liga 1929 pinned to a revision of `1929 La Liga`, whose results grid has 10 clubs
- **WHEN** the sync runs
- **THEN** the season has 90 `COMPLETED` matches with stage `LEAGUE`, one per filled cell, each with its score and no date
- **AND** the two relegation play-off boxes on the same page are not stored

#### Scenario: Final boxed in the edition and its finals article

- **GIVEN** the 1966 Copa Libertadores pinned with its article, which boxes the final's three matches linking `C.A. Peñarol`, and its `Finals` sub-article, which links `Peñarol` and gives the play-off with the sides swapped
- **WHEN** it is synced
- **THEN** the season has three `FINAL` matches, not six

#### Scenario: Misdated replay

- **GIVEN** the FA Cup 2013-14, whose article dates the Oldham Athletic v Wolverhampton Wanderers first-round match (1–1) and its replay (Wolverhampton Wanderers v Oldham Athletic, 1–2) the same day
- **WHEN** it is synced
- **THEN** both matches are stored

#### Scenario: Box dated with a bare ISO date

- **GIVEN** a 2007 Copa Libertadores first-stage box whose date cell reads `2007-01-30`
- **WHEN** it is read
- **THEN** the match is dated 30 January 2007

### Requirement: Stage from section headings

Each match box SHALL take its stage, and its group or round number where there is one, from the section heading above it: preliminary round, numbered round, group, quarter-finals, semi-finals, third place (`Third place play-off`, `Third-place match`), final (`Final`, `Finals`), and their variants. A replay or play-off of a tie SHALL keep the stage of that tie. A heading that only wraps rounds (`Knockout phase`, `Final phase`, `Final stages`, `Tournament phase`, `Qualifying phase`) SHALL name no stage, so the round under it decides. A heading that names a single tie of its round (`Match A`, `Match G1`, `Match S4`) SHALL name no stage either, so the round above it decides. In a `SUPER_CUP` competition, a box whose headings name no stage once those are set aside (none left, or only `Match`, `Match details` or `Details`) SHALL be the final, at stage `FINAL`. Elsewhere, a box under a heading that maps to no stage SHALL fail the season.

#### Scenario: Numbered rounds and groups

- **GIVEN** boxes under `First round`, `Group B` and `Quarter-finals`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 1, `GROUP` with group `B`, and `QF`

#### Scenario: Unknown heading

- **GIVEN** a box under the heading `Trivia`
- **WHEN** the season is synced
- **THEN** the season fails with an error naming the page, revision and heading

#### Scenario: Round under a phase wrapper

- **GIVEN** the 1999–2000 UEFA Cup box under `Final phase / Third round`
- **WHEN** it is read
- **THEN** its stage is `ROUND` with matchday 3, not `FINAL`

#### Scenario: Two-legged final

- **GIVEN** the 1975 Copa América boxes under `Knockout stage / Finals`: two legs and a play-off
- **WHEN** they are read
- **THEN** all three have stage `FINAL`

#### Scenario: Third-place match

- **GIVEN** the 1993 Copa América box under `Knockout stage / Third-place match`
- **WHEN** it is read
- **THEN** its stage is `THIRD_PLACE`

#### Scenario: Round under the final stages

- **GIVEN** the 2025 Copa Sudamericana boxes under `Final stages / Knockout round play-offs`
- **WHEN** they are read
- **THEN** their stage is `PLAYOFF`, not `FINAL`

#### Scenario: Super cup final under a details heading

- **GIVEN** the 2023 UEFA Super Cup box under `Match / Details`, and the 1987 European Super Cup boxes under `Match details / First leg` and `Match details / Second leg`
- **WHEN** they are read
- **THEN** all three have stage `FINAL`

#### Scenario: Four-team super cup

- **GIVEN** the 2026 Supercopa de España boxes under `Matches / Semi-finals` and `Matches / Final`
- **WHEN** they are read
- **THEN** two have stage `SF` and one `FINAL`

#### Scenario: Details heading outside a super cup

- **GIVEN** a cup season's article with a box under `Match details`
- **WHEN** the season is read
- **THEN** the season fails with an error naming the heading

#### Scenario: Tie headings

- **GIVEN** the 2010 Copa Libertadores boxes under `Round of 16 / Match A` and `Quarterfinals / Match S1`, and its `First Stage` sub-article's boxes under `Matches / Match G1`, seeded with `rounds: {First Stage: Round 1}`
- **WHEN** they are read
- **THEN** their stages are `R16`, `QF` and `ROUND` with matchday 1

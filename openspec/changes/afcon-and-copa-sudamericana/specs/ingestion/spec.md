## MODIFIED Requirements

### Requirement: Stage from section headings

Each match box SHALL take its stage, and its group or round number where there is one, from the section heading above it: preliminary round, numbered round, group, quarter-finals, semi-finals, third place (`Third place play-off`, `Third-place match`), final (`Final`, `Finals`), and their variants. A replay or play-off of a tie SHALL keep the stage of that tie. A heading that only wraps rounds (`Knockout phase`, `Final phase`, `Final stages`, `Tournament phase`, `Qualifying phase`) SHALL name no stage, so the round under it decides. A box under a heading that maps to no stage SHALL fail the season.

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

### Requirement: Headings renamed by the seed

A season seeded with `rounds` SHALL read the matches under each listed heading as the round label given for it, and take their stage from that label. Matching is case-insensitive and on a whole heading. For a Wikipedia season a heading is a section heading above a match box, or the suffix of a sub-article named after its round, such as `first stage` in `2025 Copa Sudamericana first stage`. For an openfootball season it is a part of the round label, which joins the file's headings with `/`. A listed heading that no match has SHALL fail the season, so a moved pin or an edited file can't silently stop renaming a round. A season read from results grids SHALL reject the field.

#### Scenario: Tournament played as one round robin

- **GIVEN** the 1916 South American Championship, whose boxes sit under `Results`, seeded with `rounds: {Results: Group stage}`
- **WHEN** it is synced
- **THEN** its matches have stage `GROUP` with no group name, and form one table of four teams

#### Scenario: Final round that is a group

- **GIVEN** the 1989 Copa América, whose four-team final round sits under `Final round`, seeded with `rounds: {Final round: Second group stage}`
- **WHEN** it is synced
- **THEN** those matches have stage `GROUP` in phase 2, not `FINAL`

#### Scenario: openfootball final round that is a group

- **GIVEN** the 1950 World Cup, whose file lists its four-team final round under `Final Round`, seeded with `rounds: {Final Round: Second group stage}`
- **WHEN** it is synced
- **THEN** its six final-round matches have stage `GROUP` in phase 2, and form one table of four teams
- **AND** its first-round groups are unchanged

#### Scenario: Sub-article named after its round

- **GIVEN** the 2025 Copa Sudamericana, whose first-stage boxes sit in the sub-article `2025 Copa Sudamericana first stage` under `Matches`, seeded with `rounds: {First stage: Preliminary round}`
- **WHEN** it is synced
- **THEN** those 16 matches have stage `PRELIMINARY`

#### Scenario: Heading that isn't there

- **GIVEN** a season seeded with `rounds: {Results: Group stage}` that has no `Results` heading
- **WHEN** it is synced
- **THEN** the season fails with an error naming the heading

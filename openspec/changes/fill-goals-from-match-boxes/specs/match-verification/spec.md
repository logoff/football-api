## MODIFIED Requirements

### Requirement: Goals status per match

Each stored match paired with a match box, in a season whose scorer coverage is not `none`, SHALL get a goals status: `VERIFIED` (stored goals and box scorers agree), `MISMATCH` (they differ), `UNCONFIRMED` (only the stored match lists goals) or `SOURCE_BEHIND` (only the box lists scorers). A stored match lists goals when it has a goal or ended 0-0. A match whose stored and boxed scores differ, where neither lists goals, or whose goals came from Wikipedia match boxes, SHALL get no goals status.

#### Scenario: Everything agrees

- **GIVEN** a stored match whose goals agree with its box's scorers in scorer, minute, own goal and penalty
- **WHEN** verification runs
- **THEN** the match's goals status is `VERIFIED`

#### Scenario: Different scorer

- **GIVEN** stored goals for Raja Club Athletic v Al-Nassr (Club World Cup 2000) crediting Mahdi Al-Dosari at 24', and a box crediting Al-Bishi at 24'
- **WHEN** verification runs
- **THEN** the match's goals status is `MISMATCH`
- **AND** the stored goals are unchanged

#### Scenario: Box without scorers

- **GIVEN** a stored match with goals whose box lists no scorers
- **WHEN** verification runs
- **THEN** the match's goals status is `UNCONFIRMED`

#### Scenario: Only the box lists scorers

- **GIVEN** a stored 1-0 match without goals in a season whose scorer coverage is `partial`, and a box listing its scorer
- **WHEN** verification runs
- **THEN** the match's goals status is `SOURCE_BEHIND`

#### Scenario: Scores differ

- **GIVEN** a stored 2-1 match whose box reads 2-2
- **WHEN** verification runs
- **THEN** the match gets no goals status

#### Scenario: Season without goals

- **GIVEN** UEFA Champions League 2015-16, whose scorer coverage is `none`, and boxes listing scorers
- **WHEN** verification runs
- **THEN** no match gets a goals status

#### Scenario: Goals from the box

- **GIVEN** a stored match whose goals were filled from its pinned match box
- **WHEN** verification runs
- **THEN** the match gets no goals status

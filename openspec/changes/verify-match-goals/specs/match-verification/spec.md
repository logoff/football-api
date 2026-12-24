## ADDED Requirements

### Requirement: Goals status per match

Each stored match paired with a match box, in a season whose scorer coverage is not `none`, SHALL get a goals status: `VERIFIED` (stored goals and box scorers agree), `MISMATCH` (they differ), `UNCONFIRMED` (only the stored match lists goals) or `SOURCE_BEHIND` (only the box lists scorers). A stored match lists goals when it has a goal or ended 0-0. A match whose stored and boxed scores differ, or where neither lists goals, SHALL get no goals status.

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

### Requirement: Scorer pairing

Within one side of one match (the side a goal counts for), a stored scorer and a box scorer SHALL be the same player when both have a Wikidata item and it is the same, or, when either has none, when their names match as the events check pairs players. Two scorers whose items differ SHALL be different players. Goals SHALL be paired first by same player and close minute, then by same player, then by close minute.

#### Scenario: Same item, different spelling

- **GIVEN** a stored goal by Valeriy Porkujan at 28', and a box goal by `Porkuyan` at 28' linking an article with the same Wikidata item
- **WHEN** verification runs
- **THEN** the goals pair with no difference

#### Scenario: Nickname by item

- **GIVEN** a stored goal by Pedro Miguel at 114', and a box goal by `Ró-Ró` at 114' linking an article with Pedro Miguel's Wikidata item
- **WHEN** verification runs
- **THEN** the goals pair with no difference

#### Scenario: Shortened name without a link

- **GIVEN** a stored goal by Salem Al-Dawsari at 4', and an unlinked box goal by `S. Al-Dawsari` at 4'
- **WHEN** verification runs
- **THEN** the goals pair with no difference

#### Scenario: Different items, same surname

- **GIVEN** a stored goal by one player at 30', and a box goal at 30' by a player of the same surname whose linked article has a different Wikidata item
- **WHEN** verification runs
- **THEN** the pair is a scorer difference

### Requirement: Goals comparison

For each pair, the scorer (when paired by minute alone), the minute, own goal and penalty SHALL be compared; a goal left unpaired on either side SHALL be a difference. Minutes SHALL agree as event minutes do. Penalty SHALL be compared only in seasons whose stored goals include at least one penalty.

#### Scenario: Minute apart

- **GIVEN** a stored goal by Preguinho at 67', and a box goal by Preguinho at 57'
- **WHEN** verification runs
- **THEN** the pair is a minute difference

#### Scenario: Shoot-out kicks listed as goals

- **GIVEN** a stored 2018 Club World Cup match whose goals include its shoot-out kicks at 120+', and a box listing only the goals in play
- **WHEN** verification runs
- **THEN** each kick is a difference, as a goal only in the stored match

#### Scenario: Season that marks no penalties

- **GIVEN** FIFA World Cup 2018, whose stored goals mark no penalty, and a box marking Cristiano Ronaldo's 4' goal against Spain as a penalty
- **WHEN** verification runs
- **THEN** the penalty flag isn't compared, and the goal pairs with no difference

### Requirement: Goals disagreement report

Each goals `MISMATCH` SHALL be logged as one warning line, `<competition> <season>: MISMATCH goals <home> v <away>: stored vs wikipedia: <team>: <difference>; …`. `SOURCE_BEHIND` SHALL be counted, not logged per match. Each verified season with goals statuses SHALL log `<competition> <season>: goals verified against wikipedia:` followed by the count per status.

#### Scenario: Summary line

- **WHEN** verification of a season with goals statuses completes
- **THEN** the log has one `goals verified against wikipedia` line with `VERIFIED`, `MISMATCH`, `UNCONFIRMED` and `SOURCE_BEHIND` counts

### Requirement: Goals verification in the API

Match responses SHALL include `goals_verification`: `null` when the match has no goals status, otherwise an object with `status`, `reference` (`wikipedia`) and `checked_at` (UTC). `/v1/matches` SHALL accept a `goals_verification` filter taking one status, and GraphQL SHALL offer the same field and argument.

#### Scenario: Listing goals mismatches

- **WHEN** a client GETs `/v1/matches?goals_verification=MISMATCH`
- **THEN** only matches whose goals status is `MISMATCH` are returned

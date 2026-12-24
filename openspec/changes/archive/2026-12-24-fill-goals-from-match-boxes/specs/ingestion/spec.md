## ADDED Requirements

### Requirement: Goals from match boxes

A season read from openfootball MAY pin, in `goals_wikipedia`, the Wikipedia pages whose match boxes give its scorers. Each played match that isn't awarded, whose own goals don't add up to its score, SHALL take the scorers of the box it pairs with when that box lists every goal and its full-time score is the match's. A match whose own goals add up SHALL keep them. A filled match SHALL record Wikipedia as its goals' source and keep the box's spelling.

#### Scenario: Match without goals

- **GIVEN** a Champions League 2015-16 match stored 2-1 without goals, and its pinned box listing three scorers
- **WHEN** the season syncs
- **THEN** the match has those three goals, with their minutes and linked scorers
- **AND** its goals' source is Wikipedia

#### Scenario: Goals that add up

- **GIVEN** a World Cup match whose openfootball goals add up to its score, and a box crediting one goal to another player
- **WHEN** the season syncs
- **THEN** the match keeps openfootball's goals

#### Scenario: Different score

- **GIVEN** a match stored 2-1 without goals whose box reads 2-2
- **WHEN** the season syncs
- **THEN** the match stays without goals

#### Scenario: Teams the other way round

- **GIVEN** a final at a neutral venue that openfootball lists as A v B and the box as B v A, on the same day
- **WHEN** the season syncs
- **THEN** the match takes the box's goals, each on the side it counts for

#### Scenario: Coverage

- **GIVEN** a season where every played match without goals is filled
- **WHEN** the season syncs
- **THEN** its scorer coverage is `full`

### Requirement: Box goal pairing

A match SHALL pair with a box as the result check pairs them: by the teams' Wikidata items and the day, within a day; a match left over SHALL pair with the one unused box of the reversed pairing on its day, its goals swapped. A box whose club has no item, or none a seeded team has, SHALL pair with nothing, without failing the season.

#### Scenario: Unknown club

- **GIVEN** a pinned box whose home club article has no Wikidata item
- **WHEN** the season syncs
- **THEN** the box pairs with no match and the season syncs

### Requirement: Goal pages

`just goal-pages` SHALL print, for each season read from openfootball with a `wikipedia` article and no `goals_wikipedia`, the pages the result check reads for it pinned to their current revisions. With `--write` it SHALL add them to the season's seed. A season whose pages list no scorers SHALL be skipped. `just wikipedia-qids` SHALL add the titles those revisions link.

#### Scenario: Pinning a season

- **GIVEN** Copa Libertadores 2015 with a `wikipedia` article and no `goals_wikipedia`
- **WHEN** `just goal-pages --write` runs
- **THEN** the season's seed gains `goals_wikipedia` with the article and its sub-articles at their current revisions

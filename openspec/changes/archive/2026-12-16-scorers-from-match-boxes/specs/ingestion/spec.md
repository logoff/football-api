## ADDED Requirements

### Requirement: Scorers from match boxes

A Wikipedia match box's scorer cells SHALL give the match's goals: each line's scorer, and for each item after its goal icon one goal with its minute and added minute when given, and whether it was a penalty or an own goal. A golden or silver goal SHALL count like any other. A box SHALL give goals only when each side lists as many as its score. An awarded box SHALL give none, and a goalless draw an empty list.

#### Scenario: Minutes, penalties and own goals

- **GIVEN** a 2–1 box whose home cell lists `Alpha 25', 45+2' (pen.)` and whose away cell lists `Beta 17' (o.g.)`
- **WHEN** the box is read
- **THEN** it has three goals: Alpha at 25, Alpha at 45+2 (a penalty), and an away own goal by Beta at 17

#### Scenario: Fewer scorers than goals

- **GIVEN** a 2–0 box whose home cell lists one scorer
- **WHEN** the box is read
- **THEN** it gives no goals

### Requirement: Scorer coverage of a Wikipedia season

A season read from Wikipedia SHALL keep the scorers of its boxes only when every match played that isn't awarded lists them; otherwise no match SHALL keep any, and its `scorers` coverage SHALL be `none`. When copies of a match are merged, the scorers SHALL come from the first copy that lists them.

#### Scenario: One box without scorers

- **GIVEN** a cup season whose boxes all list their scorers except one 1–0 match
- **WHEN** the season is synced
- **THEN** none of its matches has goals and its `scorers` coverage is `none`

#### Scenario: Forfeit flagged in the seed

- **GIVEN** the 1989-90 UEFA Cup, whose box for Ajax v Austria Wien gives 0–3 but lists the 1–1 of the abandoned match, and `seeds/awarded.yaml` lists that match
- **WHEN** the season is synced
- **THEN** that match is awarded without goals, and the season's other matches keep their scorers

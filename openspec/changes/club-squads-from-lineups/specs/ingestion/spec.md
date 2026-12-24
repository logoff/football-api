## ADDED Requirements

### Requirement: Squads from line-ups

A season whose squads have style `lineups` SHALL take each club's squad from its events file: one entry for every distinct player that the club's line-ups, substitutions and cards name, under the events file's spelling. It SHALL have no squad files, and its `players` coverage SHALL be `appeared`.

#### Scenario: Players who appeared

- **GIVEN** Premier League 2025-26 with squads style `lineups`, and Liverpool's line-ups naming `Ibrahima KONATE` in 36 matches
- **WHEN** the sync runs
- **THEN** Liverpool's 2025-26 squad has one entry `Ibrahima Konate`
- **AND** the season's `players` coverage is `appeared`

### Requirement: Club season articles annotate entries

Each club of a season with squads style `lineups` MAY have its English Wikipedia season article pinned. The links to articles in its sections whose heading names squad, players, statistics, appearances or goalscorers, and not transfers, loans, staff, kit, awards or discipline, SHALL be the candidates. An entry SHALL be annotated by the one candidate whose title, without a parenthesised qualifier, or text spells its name (by folding, with umlauts written out, or by a short-name match): its Wikipedia name SHALL be that title without the qualifier and its QID the title's. An entry matching several candidates SHALL be left unannotated; leftover entries SHALL be logged.

#### Scenario: Accents and QID from the club article

- **GIVEN** Liverpool's entry `Ibrahima Konate` and the pinned `2025–26 Liverpool F.C. season`, whose statistics section links `Ibrahima Konaté`
- **WHEN** the sync runs
- **THEN** the entry has Wikipedia name `Ibrahima Konaté` and that article's QID

#### Scenario: Opponents in match boxes are not candidates

- **GIVEN** a Bournemouth article whose match boxes link Brighton's `Kaoru Mitoma`
- **WHEN** the sync runs
- **THEN** `Kaoru Mitoma` is not a candidate for Bournemouth's entries

### Requirement: Known people annotate entries left over

An entry of a squad from line-ups that no club article annotates SHALL take the QID of the one person with a QID that the scorer-name steps find for its name, club and year (Scorers by name); otherwise it SHALL stay without a QID.

#### Scenario: Club without an article

- **GIVEN** a club with no pinned article, whose line-ups name `Hugo Ekitike`, and a person with a QID known as `Hugo Ekitiké` from a 2026 World Cup squad
- **WHEN** the sync runs
- **THEN** the club's entry takes that person's QID, and the identity pass makes them one person

### Requirement: Mid-season moves in squads from line-ups

In a season whose squads come from line-ups, a person MAY have an entry at more than one club, one per team-season; elsewhere a person SHALL have at most one squad entry per season. Events SHALL follow their entry's person by season and team.

#### Scenario: January transfer

- **GIVEN** Premier League 2025-26 entries `Antoine Semenyo` at Bournemouth and at Manchester City, both annotated with the same QID
- **WHEN** the identity pass runs
- **THEN** they are one person, and his goals for both clubs reference that person

### Requirement: Club season pins command

`just club-season-pins <competition QID> <label>` SHALL print the pins of the season's clubs: for each team, its English Wikipedia article from Wikidata, then `<label> <article> season` with an en dash in the label, at its latest revision. Teams without such an article SHALL be listed apart.

#### Scenario: Pins of a season

- **WHEN** the command runs for the Premier League and `2025-26`
- **THEN** it prints a pin `2025–26 AFC Bournemouth season` with a revision for AFC Bournemouth

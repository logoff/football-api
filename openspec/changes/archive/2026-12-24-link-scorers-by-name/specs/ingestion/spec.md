## ADDED Requirements

### Requirement: Scorers by name

After the identity pass, the system SHALL resolve each goal without a QID whose scoring side (the other side for an own goal) has no squad entries in the match's season, from the scorer name its source wrote. A person is known at a club in a year by a squad entry for that club (its listed name and the person's name) or by a goal for that club linked by squad or QID (the person's name), in its season's start year, or its kickoff's when the season has none; a goal this resolution linked SHALL NOT make its person known. A goal no step of Scorer name steps decides SHALL keep its source name as `scorer_name`. An unchanged sync SHALL change no goal.

#### Scenario: An abbreviated name joins the club's person

- **GIVEN** Bundesliga 2023-24 goals by `H. Kane` for Bayern Munich, and Champions League goals for Bayern Munich linked by QID to Harry Kane
- **WHEN** the sync and identity pass run
- **THEN** those Bundesliga goals reference Harry Kane

#### Scenario: A link by name makes no candidate

- **GIVEN** goals for a club by `Guirassy` and by `S. Guirassy`, the latter linked to Serhou Guirassy only through another club
- **WHEN** the sync and identity pass run twice
- **THEN** the `Guirassy` goals keep their name both times

### Requirement: Scorer name steps

A scorer name SHALL match a spelling when both are equal after folding, or when each of its words, aligned from the last, is equal to the spelling's or abbreviates it (`H.` for `Harry`). The steps run in order, each deciding only when it finds exactly one and stopping the goal at its source name when it finds several:

1. a person known at the scoring club within 10 years of the goal with a matching spelling: the goal references that person;
1. for a name of two or more words, a person known at any club within 10 years with a matching spelling: the goal references that person;
1. for a name with an abbreviated word (ending in `.`), a full spelling (two or more words, none abbreviated) that goals of the same club within 10 years were written with and that matches: the goal keeps that spelling as `scorer_name`, without a player reference.

#### Scenario: A player known at another club

- **GIVEN** Bundesliga 2023-24 goals by `S. Guirassy` for VfB Stuttgart, and Champions League goals for Borussia Dortmund linked by QID to Serhou Guirassy, with no other known `Guirassy`
- **WHEN** the sync and identity pass run
- **THEN** those goals reference Serhou Guirassy

#### Scenario: Two spellings of a club's scorer become one

- **GIVEN** goals for a club by `J. Burkardt` in 2023-24 and by `Jonathan Burkardt` in 2025-26, and no known person matching either
- **WHEN** the sync and identity pass run
- **THEN** the `J. Burkardt` goals have `scorer_name` `Jonathan Burkardt` and no player reference

#### Scenario: A tie stays a name

- **GIVEN** goals by `R. Vargas` for a club, and two known people `Ronald Vargas` and `Ruben Vargas` within 10 years elsewhere
- **WHEN** the sync and identity pass run
- **THEN** those goals keep `scorer_name` `R. Vargas` without a player reference

#### Scenario: A surname alone stays at the club

- **GIVEN** a goal by `Müller` for a club with no known `Müller`, and one known `Thomas Müller` at another club
- **WHEN** the sync and identity pass run
- **THEN** the goal keeps `scorer_name` `Müller` without a player reference

## MODIFIED Requirements

### Requirement: People of goals

After the identity pass, each QID such goals keep SHALL be one person: the person whose squad or coaching entries hold that QID, and otherwise a person of those goals alone, who holds the QID's Wikidata reference. A person of goals alone SHALL be named after the article their goals link most often, without a trailing disambiguation in parentheses, the alphabetically first on a tie, and SHALL keep their UUID across syncs.

When a squad or coaching entry later holds their QID, that UUID SHALL become an alias of the entry's person. Every goal with a QID SHALL reference that QID's person, and an unchanged sync SHALL change no goal. A person of goals alone whose QID no goal keeps SHALL be removed, and a goal still referencing them SHALL keep their name as `scorer_name`, without a player reference. A person who becomes an alias of another SHALL pass every goal still referencing them, in any season, to that person.

#### Scenario: Goals in two competitions are one player

- **GIVEN** European Cup boxes linking `Gerd Müller` and Cup Winners' Cup boxes linking `Gerd Müller` with the label `Müller`, both Q76820, and no squad entry with that QID
- **WHEN** the sync and identity pass run
- **THEN** all those goals reference one person, `Gerd Müller`

#### Scenario: Namesakes stay apart

- **GIVEN** Champions League goals for Bayern Munich by `Müller` linked to Thomas Müller's article, and European Cup goals by `Müller` linked to Gerd Müller's
- **WHEN** the sync and identity pass run
- **THEN** they reference two people

#### Scenario: A club goal joins the squad player

- **GIVEN** Champions League goals linked to Lionel Messi's article, and his World Cup squad entries holding the same QID
- **WHEN** the sync and identity pass run
- **THEN** those goals reference the player of his squad entries

#### Scenario: A squad that comes later

- **GIVEN** a person of goals alone whose QID a newly synced squad entry holds
- **WHEN** the identity pass runs
- **THEN** the goals reference the squad entry's person, and the old UUID is an alias of it

#### Scenario: Disambiguation dropped from the name

- **GIVEN** goals whose boxes link `Raúl (footballer)`, with no squad entry holding its QID
- **WHEN** the identity pass runs
- **THEN** the person's `display_name` is `Raúl`

#### Scenario: Goals that lost their QID

- **GIVEN** a person of goals alone whose goals no longer keep their QID but still reference them
- **WHEN** the identity pass runs
- **THEN** the person is removed, and the goals have a null player reference and the person's name as `scorer_name`

#### Scenario: A merged person's goals in other seasons

- **GIVEN** a person with a goal linked by name in one season, who becomes an alias of another person through a squad entry of another season
- **WHEN** the identity pass runs
- **THEN** the goal references the person they merged into

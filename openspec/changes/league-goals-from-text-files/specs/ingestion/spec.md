## MODIFIED Requirements

### Requirement: Open Football JSON path

The system SHALL prefer reading from Open Football JSON mirrors (when available and current for the target season) over text parsing. A mirror SHALL NOT be current when it lists fewer goals than the season's text file.

#### Scenario: JSON present and current

- **WHEN** a JSON file is found for the target competition-season under `openfootball/football.json` (or equivalent)
- **AND** the JSON file's coverage is current for the requested edition
- **THEN** ingestion reads from JSON in preference to the text DSL

#### Scenario: Text file with scorers

- **GIVEN** Premier League 2025-26, whose text file lists 1,045 goals and whose JSON mirror has every result but no goals
- **WHEN** the season syncs
- **THEN** it is read from the text file, with its goals, and its scorer coverage is `full`
- **AND** a goal the file credits to `MOHAMED SALAH` has `scorer_name` `Mohamed Salah`

### Requirement: People of goals

After the identity pass, each QID such goals keep SHALL be one person: the person whose squad or coaching entries hold that QID, and otherwise a person of those goals alone, who holds the QID's Wikidata reference. A person of goals alone SHALL be named after the article their goals link most often, without a trailing disambiguation in parentheses, the alphabetically first on a tie, and SHALL keep their UUID across syncs.

When a squad or coaching entry later holds their QID, that UUID SHALL become an alias of the entry's person. Every goal with a QID SHALL reference that QID's person, and an unchanged sync SHALL change no goal. A person of goals alone whose QID no goal keeps SHALL be removed, and a goal still referencing them SHALL keep their name as `scorer_name`, without a player reference.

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

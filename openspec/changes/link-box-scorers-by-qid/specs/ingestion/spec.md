## ADDED Requirements

### Requirement: Scorers by QID

Every season read from Wikipedia SHALL resolve the articles its boxes' scorer lines link, in the English boxes and the Dutch template boxes alike, to Wikidata QIDs through the frozen title map, as it resolves its clubs; a title the map lacks SHALL fail the read, and the resolved titles SHALL be part of the season's fingerprint. A goal that no squad entry links SHALL keep its scorer's QID and article.

#### Scenario: Scorer title not in the map

- **GIVEN** a season whose boxes link a scorer article the title map lacks
- **WHEN** the sync reads it
- **THEN** the read fails, naming the revision and the title

### Requirement: People of goals

After the identity pass, each QID such goals keep SHALL be one person: the person whose squad or coaching entries hold that QID, and otherwise a person of those goals alone, who holds the QID's Wikidata reference. A person of goals alone SHALL be named after the article their goals link most often, without a trailing disambiguation in parentheses, the alphabetically first on a tie, and SHALL keep their UUID across syncs.

When a squad or coaching entry later holds their QID, that UUID SHALL become an alias of the entry's person. Every goal with a QID SHALL reference that QID's person, and an unchanged sync SHALL change no goal.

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

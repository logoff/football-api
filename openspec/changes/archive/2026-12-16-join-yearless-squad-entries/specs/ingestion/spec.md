## MODIFIED Requirements

### Requirement: Player identity

After every sync, the system SHALL group all squad entries and coaching entries into people with one rule, independent of sync order and scope:

- Entries with the same Wikidata QID SHALL be the same person, and entries with different QIDs SHALL NOT be.
- Two squad entries, at least one without a QID, SHALL be the same person when their names match ignoring case, accents and punctuation, their birth years are equal, and either both dates of birth are known and equal, or at least one is unknown and their nationalities are equal. An entry's date of birth is the one its Wikipedia row gives, or else the one its squad file gives.
- A coaching entry without a QID SHALL be a person of its own.
- A squad entry with neither a QID nor a birth year SHALL be the same person as its team's other squad entries with its name, ignoring case, accents and punctuation, in squads at most 10 years apart, when those entries are one person, or when none of them has a QID or a birth year either.

An entry that would join more than one person SHALL stay its own.

#### Scenario: Same name, year and date of birth

- **GIVEN** squad entries `Cristiano Ronaldo` at the 2022 World Cup and at Euro 2024 for Portugal, one with date of birth 1985-02-05 and the other with only the year 1985
- **WHEN** the identity pass runs
- **THEN** they are one player

#### Scenario: Different dates of birth are different people

- **GIVEN** squad entries `Danilo` born 1991-07-15 and `Danilo` born 1991-09-09
- **WHEN** the identity pass runs
- **THEN** they are two players

#### Scenario: Same date of birth and surname, different names

- **GIVEN** squad entries `Rene Van De Kerkhof` and `Willy Van De Kerkhof`, both born 1951-09-16
- **WHEN** the identity pass runs
- **THEN** they are two players

#### Scenario: Ambiguous entry without a date of birth

- **GIVEN** two Brazilian players `Danilo` born 1991-07-15 and 1991-09-09, and a Brazil squad entry `Danilo` with only the year 1991 and no QID
- **WHEN** the identity pass runs
- **THEN** that entry is a third player

#### Scenario: Order of syncs doesn't matter

- **GIVEN** two empty databases
- **WHEN** one syncs the World Cup and then the Euro, and the other the Euro and then the World Cup
- **THEN** both group the same squad entries into the same players

#### Scenario: Spellings joined by their QID

- **GIVEN** squad entries `Thomas Mueller` (World Cup 2014) and `Thomas Müller` (Euro 2024), whose Wikipedia rows both link Q43666
- **WHEN** the identity pass runs
- **THEN** they are one player

#### Scenario: Different QIDs stay apart

- **GIVEN** Sweden squad entries `Jan Olsson` at the 1970 and 1974 World Cups, with the same date of birth in the squad files, whose Wikipedia rows link two different articles
- **WHEN** the identity pass runs
- **THEN** they are two players

#### Scenario: A coach who was a player

- **GIVEN** a squad entry `Didier Deschamps` for France in 1998 and a coaching entry for France in 2018, both linked to Q508711
- **WHEN** the identity pass runs
- **THEN** they are one person, who is both a player and a coach, with one UUID

#### Scenario: Name alone in two editions

- **GIVEN** Chile's Copa América squads of 1922 and 1926, each listing `Manuel Ramírez` with no linked article and no date of birth, and no other Chile entry of that name
- **WHEN** the identity pass runs
- **THEN** both entries are one person

#### Scenario: Name alone next to two people

- **GIVEN** an entry `Jair` with no QID or birth year in a 1947 squad of Brazil, and Brazil entries `Jair` of two different QIDs in 1945 and 1949
- **WHEN** the identity pass runs
- **THEN** the 1947 entry is a person of its own

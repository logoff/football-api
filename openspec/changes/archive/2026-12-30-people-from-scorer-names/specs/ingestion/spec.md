## ADDED Requirements

### Requirement: People of scorer names alone

The goals the Scorer name steps leave without a person, of a name of two or more written words (an initial's dot followed by a letter is a word break), SHALL reference people of names alone. One person SHALL hold one club's goals of one folded name, at most 10 years apart, and those of the club's abbreviation of it when it abbreviates only that name there. Its `display_name` SHALL be the most written full spelling.

#### Scenario: A club's spellings are one player

- **GIVEN** Bundesliga goals for SC Freiburg by `V. Grifo` and no squad or article that knows him
- **WHEN** the sync runs
- **THEN** those goals reference one player `V. Grifo` with no squads

### Requirement: People of scorer names across clubs

People of names alone of one full name at several clubs SHALL be one person when each club's goals start after the previous club's end, by at most 10 years, the whole spans at most 20 years, and the source writes that name abbreviated for some goal.

#### Scenario: One player across clubs

- **GIVEN** goals by `Florian Niederlechner` for SC Freiburg in 2016-17 to 2018-19, and by `Florian Niederlechner` and `F. Niederlechner` for FC Augsburg from 2019-20
- **WHEN** the sync runs
- **THEN** all of them reference one player `Florian Niederlechner`

#### Scenario: Surnames alone don't join clubs

- **GIVEN** goals by `De La Cruz` for three clubs in 2012, 2018 and 2019, never abbreviated
- **WHEN** the sync runs
- **THEN** they reference three players

### Requirement: Stable people of scorer names

A person of names alone SHALL be marked in `external_ref` with source `scorer_name`. A sync SHALL keep the UUID of the marked person most of a group's goals referenced, the larger group first, and an unchanged sync SHALL change no goal or person. A marked person no group takes SHALL be removed, its UUID answering as an alias of the person most of its goals now reference.

#### Scenario: A squad takes the goals over

- **GIVEN** goals referencing a person of names alone, whose club then gets a squad entry for the player
- **WHEN** the sync runs
- **THEN** the goals reference the squad's person, and the old UUID answers with that person

### Requirement: A QID of two titles in one squad

A QID that rows of one section of a squads article link under two or more titles SHALL be no player's, as one of rows of two sections is.

#### Scenario: Two articles of one item

- **GIVEN** the 2019 Club World Cup squads article linking Hienghène's `Geordy Gony` and `Brice Dahité` to two titles of the item Q16156133
- **WHEN** the sync runs
- **THEN** neither squad entry has that QID

### Requirement: One Wikipedia name and date of birth

People of one team whose squad entries' Wikipedia rows give the same name, ignoring case, accents and punctuation, and the same date of birth SHALL be one person, unless that gives the person two QIDs or two entries of one season.

#### Scenario: Two spellings of a given name

- **GIVEN** Auckland City's squad entries `Alfred Rogers` (2015, 2016, England) and `Alfie Rogers` (2017 on, New Zealand), both rows written `Alfie Rogers` and born 1995-02-06
- **WHEN** the identity pass runs
- **THEN** they are one player

## ADDED Requirements

### Requirement: Squads from the squads article alone

A season seeded with squads of style `wikipedia` SHALL have no squad files, and SHALL take its squads from its pinned squads article. Each row SHALL be a squad entry of its section's team, with the row's name as listed and Wikipedia name, its shirt number, position and date of birth, the team's country, and the linked article's QID. Two rows of one section with one name SHALL be told apart by shirt number. A season read from Wikipedia MAY have squads of this style and no other.

#### Scenario: Euro squads from the article

- **GIVEN** Euro 1984 seeded with squads of style `wikipedia` pinned to `UEFA Euro 1984 squads`
- **WHEN** the sync runs
- **THEN** each of the 8 teams has the squad its section lists, 160 entries, each with its date of birth and QID
- **AND** France's coaching entry is Michel Hidalgo

#### Scenario: Scorer linked through the article's squad

- **GIVEN** Euro 1988, whose openfootball file lists Marco van Basten's goals, with its squads from the article
- **WHEN** the sync runs
- **THEN** his goals link to the person of his Euro 1988 squad entry, who is the same person as his 1990 World Cup entry

### Requirement: Squad sections name their teams

In a season with squads of style `wikipedia`, a section SHALL go to the season's team whose source spelling or name its heading is, unless the seed's `sections` maps the heading to a team QID, or to null for a squad the season leaves out. A heading that names no team of the season, a team an earlier section named, or a `sections` key that no section has, SHALL fail the season's squads read.

#### Scenario: Heading that is a spelling

- **GIVEN** the `UEFA Euro 1980 squads` section `West Germany`, and Germany seeded with the spelling `West Germany`
- **WHEN** the sync runs
- **THEN** the section's rows are Germany's 1980 squad

#### Scenario: Squad of a team that didn't play

- **GIVEN** the `UEFA Euro 1992 squads` article, whose `FR Yugoslavia` section lists the expelled team's squad, seeded with `sections: {FR Yugoslavia: null}`
- **WHEN** the sync runs
- **THEN** the season has the squads of its 8 teams and no other
- **AND** without that seed entry the season's squads read fails, naming the section

## MODIFIED Requirements

### Requirement: Squad rows annotate entries

Within a team, each article row SHALL annotate the squad entry it matches most strongly by name, date of birth and shirt number, if that entry is unique and not taken by an earlier row. An annotated entry SHALL store the row's name as Wikipedia writes it, its date of birth, and the linked article's Wikidata QID. Leftover rows and entries SHALL be logged. For a season with squad files, the squad file stays the only source of squad membership.

#### Scenario: Shirt number and a shared name word

- **GIVEN** the 2016 Club World Cup squad entry `Kim Teaho`, shirt 31, for Jeonbuk Hyundai Motors, and the pinned article's row `31 GK Kim Tae-ho`
- **WHEN** the sync runs
- **THEN** the entry has Wikipedia name `Kim Tae-ho`

#### Scenario: Accents and QID from the article

- **GIVEN** the 1998 World Cup squad entry `Lothar Matthaeus`, shirt 8, for Germany, and the pinned `1998 FIFA World Cup squads` row `8 MF Lothar Matthäus`, linked to `Lothar Matthäus`
- **WHEN** the sync runs
- **THEN** the entry keeps `listed_name` `Lothar Matthaeus`, and has Wikipedia name `Lothar Matthäus` and QID Q36386

#### Scenario: Date of birth for a squad file that gives only the year

- **GIVEN** the Euro 2024 squad entry `Manuel Neuer` for Germany, with birth year 1986, and the pinned `UEFA Euro 2024 squads` row giving 1986-03-27
- **WHEN** the sync runs
- **THEN** the entry has Wikipedia date of birth 1986-03-27, and its birth year stays 1986

#### Scenario: Row with no squad entry

- **GIVEN** an article row for a player the squad file doesn't list
- **WHEN** the sync runs
- **THEN** no squad entry is created, and the row is logged

### Requirement: Coaching entries from squad articles

For each team section matched to a team, the sync SHALL store one coaching entry per coach the section's coach line names (`Head coach`, `Head coaches`, `Coach`, `Manager` or a caretaker label): the name as written, a role (`HEAD_COACH`, or `CARETAKER` for a caretaker label or a coach noted `(interim)` or `(caretaker)`) and the QID of the coach's linked article. A coach replaced during the tournament, whose note names the replacement (`replaced by …`), SHALL be followed by a coaching entry for the replacement, as `CARETAKER`. Flag links in the line SHALL NOT be taken for coaches. A line whose names, notes aside, are a placeholder for nobody (`n/i`, `n/a`, `unknown`, `none`, a dash or `?`) SHALL give no coaching entry, and neither SHALL a name with the word `committee`.

#### Scenario: Two head coaches

- **GIVEN** the 1930 World Cup article's Argentina section, whose line reads `Head coaches: Francisco Olazar and Juan José Tramutola`, each linked
- **WHEN** the sync runs
- **THEN** Argentina 1930 has two coaching entries with role `HEAD_COACH`, in that order, each with its coach's QID

#### Scenario: Foreign coach with a flag

- **GIVEN** the 1930 Chile section, whose line is a Hungarian flag linking `Hungary` and then `György Orth`
- **WHEN** the sync runs
- **THEN** Chile 1930 has one coaching entry, `György Orth`, with György Orth's QID

#### Scenario: Coach replaced during the tournament

- **GIVEN** the pinned `1998 FIFA World Cup squads` coach line for South Korea, `Head coach: Cha Bum-kun (fired after two matches, replaced by Kim Pyung-seok for the final match)`
- **WHEN** the sync runs
- **THEN** South Korea's 1998 coaching entries are Cha Bum-kun as `HEAD_COACH` and Kim Pyung-seok as `CARETAKER`

#### Scenario: Interim coach

- **GIVEN** the pinned `2025 FIFA Club World Cup squads` coach line for Auckland City, `Manager: Paul Posa / Ivan Vicelich (interim)`
- **WHEN** the sync runs
- **THEN** Paul Posa is `HEAD_COACH` and Ivan Vicelich `CARETAKER`

#### Scenario: Coach line naming nobody

- **GIVEN** the pinned `1921 South American Championship squads` article, whose Argentina section reads `Head Coach: n/i`, and whose 1919 Argentina section names a `Federal Technical Committee`
- **WHEN** the sync runs
- **THEN** Argentina has no coaching entry in either season

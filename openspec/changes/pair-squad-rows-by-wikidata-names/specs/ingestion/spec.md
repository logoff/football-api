## MODIFIED Requirements

### Requirement: Squad rows annotate entries

Within a team, each article row SHALL annotate the squad entry it matches most strongly by name, date of birth and shirt number, if that entry is unique and not taken by an earlier row. A row whose shirt number equals the entry's SHALL also match it, as strongly as a shirt number with a shared name word, when a name the seed gives the row's Wikidata item (Item names from the seed) shares a name word with the entry's name. An annotated entry SHALL store the row's name as Wikipedia writes it, its date of birth, and the linked article's Wikidata QID. A QID that rows of more than one section of the article link SHALL be no player's: those rows count as unlinked, whether they annotate entries or are entries (Squads from the squads article alone). Leftover rows and entries SHALL be logged. For a season with squad files, the squad file stays the only source of squad membership.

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

#### Scenario: Redirects back to the squads article

- **GIVEN** the pinned `2000 African Cup of Nations squads` article, whose rows for Eric Ondo and Yves Nza-Boutamba (Gabon) and Abderrafie Gassi (Morocco), among others, link redirects to the article itself, Q286309
- **WHEN** the sync runs
- **THEN** none of those entries has a QID, and each is its own person

#### Scenario: Shirt number and a name of the row's item

- **GIVEN** the 2018 Club World Cup squad entry `Hugo Leonardo`, shirt 4, for Kashima Antlers, the pinned `2018 FIFA Club World Cup squads` row `4 MF Léo Silva` with no date of birth, linked to `Léo Silva` (Q1530829), and the names seed giving Q1530829 `Hugo Leonardo Silva Serejo`
- **WHEN** the sync runs
- **THEN** the entry has Wikipedia name `Léo Silva` and QID Q1530829

#### Scenario: Shirt numbers swapped between the sources

- **GIVEN** the 2000 Club World Championship squad entries `Hadi Sharify`, shirt 21, and `Mohammad Sharifi`, shirt 9, for Al-Nassr, and the pinned rows `9 Hadi Sharify` and `21 Mohammad Sharifi` with no dates of birth, each item named only as its row
- **WHEN** the sync runs
- **THEN** neither entry is annotated

## ADDED Requirements

### Requirement: Item names from the seed

The labels and aliases of the Wikidata items that squad rows link SHALL come from `seeds/wikidata_names.yaml`, so the sync never asks Wikidata for them. An item the seed lacks SHALL have no names: its row matches as it would without them, and the sync goes on. A tool SHALL add to the seed, with their current labels and aliases, the items of rows that only these names could match to an entry of a synced season, and SHALL leave the items already there unchanged.

#### Scenario: Item not in the seed

- **GIVEN** a squads row matching an entry only by shirt number, whose item the names seed lacks
- **WHEN** the sync runs
- **THEN** the entry isn't annotated, and the season's squads read succeeds

#### Scenario: Filling the seed

- **GIVEN** a local sync with the 2018 Club World Cup squads, and a names seed without Q1530829
- **WHEN** the names tool runs
- **THEN** the seed gives Q1530829 its labels and aliases, among them `Hugo Leonardo Silva Serejo`, and the next sync annotates Kashima's `Hugo Leonardo`

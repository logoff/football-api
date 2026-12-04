## MODIFIED Requirements

### Requirement: Event player resolution

Each lineup entry, substitution player and card SHALL reference a squad player of its side's team-season when the source name resolves to exactly one. Names SHALL be compared by a key that ignores case, accents and punctuation, and maps the letters that have no decomposed form (`æ` → `ae`, `ø` → `o`, `ł` → `l`, `ß` → `ss`). These steps are tried in order, and the first that finds exactly one squad member decides:

1. an override from `seeds/players.yaml` for that team-season and spelling
1. the same name, also ignoring spaces (`Park Jisung` and `PARK Ji Sung`)
1. the same surname, aligned from the end, where an abbreviated word matches its start (`La. Martínez`)
1. the same words in any order
1. a single word that is the first word of the squad name
1. a close spelling that is as alike as match verification requires, and clearly closer than any other squad member

A step that finds two or more members SHALL leave the name unresolved, without trying later steps. An unresolved name SHALL keep the source name, title-cased like goal scorers, with a null player reference. The name SHALL be stored in both cases.

#### Scenario: Resolved against the squad

- **GIVEN** World Cup 2022, whose squads are ingested, and a lineup name that matches one squad member
- **WHEN** the match is ingested
- **THEN** the lineup entry references that player and has that `player_name`

#### Scenario: Season without squads

- **GIVEN** a 2025-26 Premier League match
- **WHEN** it is ingested
- **THEN** every lineup entry, substitution and card has a null player reference and a `player_name`

#### Scenario: Names split differently

- **GIVEN** World Cup 2010, whose squad lists `PARK Ji Sung` for South Korea, and a lineup that writes `Park Jisung`
- **WHEN** the match is ingested
- **THEN** the lineup entry references that player

#### Scenario: Words in reverse order

- **GIVEN** World Cup 2014, whose squad lists `Thomas MUELLER` for Germany, and a goal by `Mueller Thomas`
- **WHEN** the match is ingested
- **THEN** the goal references Thomas Mueller

#### Scenario: Given name only

- **GIVEN** Copa América 2024, whose squad lists `Vinícius Júnior` for Brazil, and a Brazil goal by `Vinícius`
- **WHEN** the match is ingested
- **THEN** the goal references Vinícius Júnior

#### Scenario: Close spelling

- **GIVEN** Club World Cup 2007, whose squad lists `Hadi Aghili` and `Hadi Jafari` for Sepahan, and an own goal by `Hadi Aghily`
- **WHEN** the match is ingested
- **THEN** the goal references Hadi Aghili

#### Scenario: Letters without a decomposed form

- **GIVEN** Euro 2021, whose squad lists `Joakim Mæhle` for Denmark, and a goal by `Mæhle`
- **WHEN** the match is ingested
- **THEN** the goal references Joakim Mæhle

#### Scenario: Two candidates stay unresolved

- **GIVEN** Euro 2024, whose squad lists `António Silva` and `Bernardo Silva` for Portugal, and a Portugal goal by `Silva`
- **WHEN** the match is ingested
- **THEN** the goal has a null player reference and `scorer_name` `Silva`

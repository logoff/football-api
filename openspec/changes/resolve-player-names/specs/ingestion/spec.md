## MODIFIED Requirements

### Requirement: Player overrides from the seed

`seeds/players.yaml` SHALL list corrections to the identity rule and to name resolution, each with a source: `same` joins squad entries the rule keeps apart (different spellings of one person), `distinct` keeps apart entries the rule would join, and `names` maps a spelling that goals and events use in one team-season to the squad entry it names. A squad entry SHALL be named by its competition's Wikidata QID, season label, team and listed name. An override naming an entry missing from a season that has squad entries SHALL fail the sync. An entry from a season not in the database is skipped.

#### Scenario: Two spellings of one person

- **GIVEN** squad entries `Willi Schmaus` (Austria, 1934) and `Willibald Schmaus` (Germany, 1938), with the same date of birth, and a `same` override listing both
- **WHEN** the identity pass runs
- **THEN** they are one player

#### Scenario: Override names a missing entry

- **GIVEN** a `same` override naming a squad entry of a synced season that its squad file doesn't list
- **WHEN** sync runs

#### Scenario: A spelling the names don't decide

- **GIVEN** World Cup 2006, whose Ecuador squad lists `Tenorio` and `Edwin Tenorio`, and a `names` override mapping `Carlos Tenorio` to `Tenorio`
- **WHEN** the match Poland v Ecuador is ingested
- **THEN** the goal by `Carlos Tenorio` references the squad entry `Tenorio`

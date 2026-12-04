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

- **GIVEN** World Cup 1990, whose Belgium squad lists `Marc De Grijse` and `Marc Emmers`, and a `names` override mapping `Marc Degryse` to `Marc De Grijse`
- **WHEN** the match Belgium v South Korea is ingested
- **THEN** the goal by `Marc Degryse` references the squad entry `Marc De Grijse`

## MODIFIED Requirements

### Requirement: Event coverage

Each season SHALL record `lineups`, `substitutions` and `cards` coverage, each `full` when the season's events file provides that part, and `none` otherwise or without an events file. A season without an events file whose match boxes list sendings-off (ingestion: Box sendings-off) SHALL have `cards` coverage `dismissals`: only players sent off are listed, each with the booking that led to a second yellow. `cards` coverage is its own enum; the others take only `full` and `none`. Season and match responses SHALL include them under `coverage`, next to `scorers`. A match with no cards in a season with `cards: full` had no cards, and one in a season with `cards: dismissals` had no player sent off. The OpenAPI descriptions and the README SHALL state which competitions and seasons have each part.

#### Scenario: Season with starters only

- **WHEN** a client GETs a Club World Cup 2019 match
- **THEN** `coverage.lineups` is `full`, and `coverage.substitutions` and `coverage.cards` are `none`

#### Scenario: Season with every part

- **WHEN** a client GETs a 2025-26 Bundesliga match
- **THEN** `coverage.lineups`, `coverage.substitutions` and `coverage.cards` are `full`

#### Scenario: Season with sendings-off only

- **WHEN** a client GETs a 2015-16 Eredivisie match
- **THEN** `coverage.cards` is `dismissals`, and `coverage.lineups` and `coverage.substitutions` are `none`

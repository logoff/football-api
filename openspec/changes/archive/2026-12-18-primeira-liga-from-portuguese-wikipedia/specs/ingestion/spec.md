## ADDED Requirements

### Requirement: Portuguese league grid headings

A league season's grid under the heading `Resultados`, `Calendário` or `Tabela de resultados` SHALL read as the league, as under `Results` or `Confrontos`: those headings only wrap the grid and name no group.

#### Scenario: Grid under Calendário

- **GIVEN** Portuguese Wikipedia's Primeira Divisão 1960-61 article, whose only grid sits under `Calendário`
- **WHEN** the season is read
- **THEN** its 182 matches are `LEAGUE` matches with no group

#### Scenario: Other headings still name a group or fail

- **GIVEN** a grid under a heading that neither wraps a league's grid nor names a group, such as `Trivia`
- **WHEN** the season is read
- **THEN** the season fails, naming the heading

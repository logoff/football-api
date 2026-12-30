## ADDED Requirements

### Requirement: Line-ups from English tables

A season's `lineups_wikipedia` MAY set `tables: true`. Its sync SHALL then also read the line-up tables after the match boxes of its pinned English pages (`wikipedia_source`), each as a template that pairs with the season's matches as a German template does, after the German templates, so a match a German template gives keeps it. The season's `also` entry for `lineups` SHALL list its English pages when a match took a table.

#### Scenario: Gaps filled

- **GIVEN** AFCON 2025 with `tables: true`, whose German page has a template for the final only
- **WHEN** the season syncs
- **THEN** all 52 matches have line-ups, the final's from the template and the others from their English tables, and its lineups coverage is `full`

### Requirement: What a line-up table gives

A table SHALL give the side's starters in table order, marked captain where the row says `(c)` and with no formation line, the substitutes who came on in order of coming on, and the cards of the players who played. A side whose every change pairs one player going off with one coming on at the same minute SHALL store those substitutions; any other side SHALL store none, and the season's substitutions SHALL then be `partial`.

#### Scenario: Two changes in one minute

- **GIVEN** a table side where two players go off and two come on at 60'
- **WHEN** the season syncs
- **THEN** the side's starters and the two substitutes are stored, it has no substitutions, and the season's substitutions are `partial`

#### Scenario: Changes that pair

- **GIVEN** a table side where Ismaïla Sarr goes off at 70' and Iliman Ndiaye comes on at 70', and no other change shares that minute
- **WHEN** the season syncs
- **THEN** the side has the substitution Sarr off, Ndiaye on, at 70'

# Design

## Context

German templates become `LineupTemplate`s (sides with starters, `came_on`, substitutions, `paired`, cards, captain marks and the team article); `pair_templates` pairs each with a match, and `template_rows` / `template_coverage` store them and set coverage. "A match takes the first template that pairs with it." English line-up tables are already parsed into `LineupRow`s for the events check (`parse_match_boxes`), with each row's article.

## Goals / Non-Goals

**Goals:** line-ups, cards and pairable substitutions for AFCON matches no German template gives.

**Non-Goals:** guessing who replaced whom when two changes share a minute (by position or order): a wrong pair is worse than none. Other competitions; the flag is per season, so they can opt in later.

## Decisions

### D1. A table is a template

`table_lineups.table_side` turns a side's rows into a `TemplateSide`: starters in table order with `line` None and the `(c)` mark (now kept on `LineupRow.captain`); substitutes who came on, by minute; cards of players who played (a booked unused substitute can't be stored, as for templates); `team` the box's team article. The rest of the pipeline is unchanged: pairing by team items, player resolution by article QID then name, storage and coverage.

### D2. Substitutions only when every change pairs

A side's changes pair when the set of minutes players went off equals the set they came on, with one player each. Otherwise `paired` is false and the side has no substitutions, as for a German template that gives minutes only. Its line-up still lists who came on.

### D3. After the templates, behind a flag

`LineupPages.tables` (default false). The sync reads the season's pinned English pages, adds a template per played box with a table, after the German ones, with the QIDs of the tables' player and team articles from the title seed. Duplicate boxes across the main article and its sub-pages pair once.

### D4. Credit

The season's `lineups` `also` lists the English pages besides the German ones when a match took a table (`ctx.table_matches`). Matches keep `events_source` Wikipedia, so their license is CC BY-SA as before.

## Risks / Trade-offs

- [The events check compares the tables with themselves] → stated in the README; the German-template matches are still checked against the tables.
- \[Substitutions `partial` for 2021 and 2025 even though the tables show every change's minute\] → the API says which matches have none; when a German template appears later, a re-pin gives the pairs.
- [Players without an article] → paired by name against the season's squad, as template players are; 11 of the 8,874 line-up entries of these seasons stay unlinked locally.

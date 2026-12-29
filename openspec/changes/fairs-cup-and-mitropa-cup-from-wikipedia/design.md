# Design

## Context

Wikipedia seasons are read from the match boxes of their pinned revisions, and with `wikipedia_tables: true` also from their results tables (`domestic-cup-history-from-wikipedia`). A table row is dropped when a box of the same round has the same clubs. Clubs resolve by the Wikidata item of the article each box or row links, through the title seed, and a season's `wikipedia_qids` overrides a title's item.

The spike (2026-12-29) read both competitions' articles with that reader. Every Fairs Cup box has a date; the tables add matches without a box (1970–71: 108 boxes, 128 matches). Most Mitropa articles box only the final. The early Fairs Cup articles link city articles for city XIs, so their items were cities; some later ones link the place or the multi-sports club for a football club.

## Goals / Non-Goals

**Goals:**

- Every Fairs Cup edition, and every Mitropa Cup edition English Wikipedia has an article for, with date where the source gives one, stage, teams, score, shoot-out and scorers where the boxes give them.

**Non-Goals:**

- **The Mitropa Cup editions without an article** (1958, 1962, 1963, 1965, 1966, 1971–72 to 1991) and **1960**, decided on points by country.
- **The 1971 Fairs Cup Trophy play-off** (Barcelona v Leeds), a one-off for the trophy, not an edition.
- **Verifying these seasons**, as for the other Wikipedia-sourced seasons.

## Decisions

### D1. Two competitions

- **Fairs Cup:** `Inter-Cities Fairs Cup`, `CLUB`, `CONTINENTAL`, `TOURNAMENT`, Q245375, seasons labelled by their years (`1955-58`, `1958-60`, then `1960-61` to `1970-71`).
- **Mitropa Cup:** `Mitropa Cup`, the same kind, Q330558, seasons labelled by the article's year (`1927`, `1966-67`).
- Both read boxes and tables (`wikipedia_tables: true`), every round kept. Points are two for a win, for the few group stages (1955–58, 1961).

*Alternative considered:* the Fairs Cup as the UEFA Cup's first seasons. Rejected, as in `cup-winners-cup-and-uefa-cup-from-wikipedia`: UEFA doesn't count it.

### D2. City XIs and loose links by `wikipedia_qids`

A city XI with a Wikidata item of its own (Leipzig XI Q18023160, Basel XI Q17744607, Cologne XI, Frankfurt XI, Zagreb XI, Belgrade XI, Novi Sad XI, West Berlin XI, Odense XI, Utrecht XI, London XI, Copenhagen XI) is a team, and the seasons whose articles link the city give that title the XI's item. A link to a place, a disambiguation page or a multi-sports club gives the football club's item. Each override is listed under the season, with the reason.

*Alternative considered:* the city's item as the XI's `reference_wikidata`. Rejected: any other box linking the city would then resolve to the XI, silently.

### D3. A table row's box ignores a leg sub-heading

When a table row looks for a box of its round, a trailing `/ 1st leg`, `/ 2nd leg`, `/ First leg` or `/ Second leg` in the box's label doesn't count. The box keeps its label. Only the Mitropa finals change (1928, 1930, 1931, which were stored twice): the reader gives every other season with tables the same matches as before (657 seasons compared).

*Alternative considered:* match by stage. Rejected: an undated `Replay` row would then be dropped in favour of the tie's first box.

## Results

| Competition            | Seasons | Matches | Dated | Scorers   |
| ---------------------- | ------- | ------- | ----- | --------- |
| Inter-Cities Fairs Cup | 13      | 1,030   | 798   | 3 seasons |
| Mitropa Cup            | 26      | 516     | 91    | 2 seasons |

Most seasons match the article's own count of matches. The rest differ by a few, mostly play-offs the article gives only in a footnote (1964–65's Ferencváros v Athletic Bilbao) or counts apart, and byes. Mitropa 1967–68 has only its final.

## Risks / Trade-offs

- Most Mitropa matches have no date, so they sort by round only, and date filters leave them out, as for La Liga's early seasons.

# Design

## Context

`local-wikipedia-sources` added pins on any wiki, Spanish match lists (one row per match) and name resolution through the page's links. Italian season articles use another layout: one table per pair of matchdays, the first leg and the return leg side by side, with dates merged over the rows of one day.

## Goals / Non-Goals

**Goals:**

- Dates and matchdays for Serie A 1929-30 to 2012-13, with the right club identities.

**Non-Goals:**

- Kickoff times: the articles don't give them.
- Seasons the catalog doesn't have (1943-46).
- Other Italian competitions.

## Decisions

### D1. Paired lists

A league season with `wikipedia_layout: paired_lists` reads every table whose first row is `andata (Nª) | … | ritorno (Mª)`. Each later row of five cells, after merged cells are expanded, is `date | score | Home-Away | score | date`. It gives:

- **First leg:** Home v Away, the first score, on matchday N.
- **Return leg:** Away v Home on matchday M, the second score turned round, since the articles write it from Home's side (checked against the English grids, where every agreeing return leg reads that way).

A row with a sixth cell that is empty is read from its first five. A full-width row and a `Riposa: X` (bye) row are skipped. Expansion skips a `<tr>` without cells: Parsoid leaves empty rows (`mw-empty-elt`) that a merged date would otherwise cover, putting the next match on no date. A score that doesn't read fails the season, as in lists.

- *Alternative:* read the matchday captions (`Prima giornata`). Rejected: the `andata`/`ritorno` numbers give both matchdays.

### D2. Fixture split

The fixture cell holds both clubs, unlinked. It is split at the hyphen whose two sides are each a name the page links or the season's `wikipedia_row_qids` names. No such hyphen, or two, fails the season, naming the cell. Each side then resolves as names do in lists (local-wikipedia-sources D4).

### D3. Italian dates

`6 ott.`, `1º giu.` and full month names read like Spanish dates. The year comes from the season, the next one once the month comes before the first match's.

### D4. Moving the seasons

Each season moves to Italian Wikipedia after its matches are compared with the English grid's:

- **Identity differences:** the Italian identity is kept where it is the historical club: Sampierdarenese, and Vicenza Calcio rather than the club refounded in 2018. The Italian pages sometimes link a season article or a city instead of the club; the seed names the club for those.
- **Score differences:** settled by the final tables of both Wikipedias. A season moves when its Italian list reproduces them at least as well as the English grid does, and every difference is listed in the PR and the README.
- **Venue differences:** a fixture whose two legs swap home and away leaves the tables unchanged, so RSSSF settles which source is right, as a check only. The season still moves, since its dates outweigh one reversed fixture, and the reversal is listed.

## Risks / Trade-offs

- [The Italian pages are another set of hand-written tables, with their own errors] → the match-by-match comparison and the table checks.
- [Identity changes move matches between clubs] → only to the club that played them, with the seed naming each one.

## Migration Plan

The data PR re-pins the seasons; the next sync is a full one. Rollback is reverting the PRs.

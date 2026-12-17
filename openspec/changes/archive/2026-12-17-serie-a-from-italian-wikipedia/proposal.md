# Proposal

## Why

Serie A 1929-30 to 2012-13 (81 seasons, 23,956 matches) come from English Wikipedia's results grids, which give no dates. Italian Wikipedia's season articles list every match by matchday with its date, so the same seasons could have dates and matchdays. Its links also get two clubs right that the English grids get wrong:

- **Sampierdarenese:** the English grids give its 1935-36 to 1942-43 matches to Sampdoria, founded in 1946.
- **Vicenza:** they give Vicenza's 1955-56 to 1978-79 matches to the club refounded in 2018.

A spike on 2026-12-17 read all 81 Italian articles. Each matchday is one table pairing the two legs: the first leg's date and score, the fixture as `Home-Away`, then the return leg's score and date. With a handful of names seeded:

- 74 seasons agree with the English grids in every score, the two clubs aside.
- Seven differ in one to five scores, each settled by the final tables or, where legs swap venues, by RSSSF as a check.

## What Changes

- **Paired lists:** a new league layout, `wikipedia_layout: paired_lists`. A table whose header names `andata (Nª)` and `ritorno (Mª)` gives matchday N's matches from its first leg columns and matchday M's from its return columns. The return score is written from the first-named club's side, so it is turned round. A `Riposa: X` (bye) row is skipped, and an empty row Parsoid leaves takes no merged date.
- **Fixture split:** `Home-Away` is one cell, and names such as `Ambrosiana-Inter` hold a hyphen. It is split at the one hyphen whose two sides are both names the page links or the season seeds.
- **Italian dates:** `6 ott.`, `1º giu.`, with the year inferred as for Spanish lists.
- **Serie A from Italian Wikipedia:** the 81 seasons move to the Italian articles once they are compared match by match with the English grids. A score difference is settled by the tables of both Wikipedias, and every difference is listed. A season whose Italian list is worse than its English grid stays on the grid.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: paired lists.
- `catalog`: Serie A's dated seasons.

## Impact

- **Code:** the paired-list reader, the fixture split, Italian months, empty rows in table expansion.
- **Seeds:** Serie A pins on `it`, `wikipedia_row_qids` for names the pages don't link (`Ambrosiana`, `Lanerossi Vicenza`), `[it]` title QIDs.
- **Data:** dates and matchdays for 23,956 matches. Sampierdarenese and Vicenza Calcio take back their matches.
- **Docs:** README coverage and sources.
- **PRs:** this proposal, the reader, the data, the archive.

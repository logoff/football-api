# Design

## Context

`local-wikipedia-sources` taught the reader Portuguese and Spanish pages: pins with `wiki`, grids whose rows show plain names and whose columns show abbreviations (`wikipedia_layout: unlinked_grids`), and row names pinned to clubs (`wikipedia_row_qids`). Série A 2005 and 2008 already come from Portuguese Wikipedia's grids that way.

Portuguese Wikipedia's Primeira Liga articles are titled `Primeira Liga de 1934–35` to `1937–38`, `Primeira Divisão de 1938–39` to `1998–99`, and `Primeira Liga de 1999–00` on. Only 16 of them are linked from the English articles, so the titles were found by name.

## Goals / Non-Goals

**Goals:**

- Read the Primeira Liga's older seasons from Portuguese Wikipedia wherever that doesn't make a score wrong.
- Correct the scores the English grids have wrong and the Portuguese ones have right.

**Non-Goals:**

- Dates: the Portuguese articles don't give them.
- Editing either Wikipedia: wrong scores that remain are listed in the README.
- Other leagues' local Wikipedias.

## Decisions

### D1. Each season from the grid that is right

The rule is local first, and a season leaves it only when the local grid is wrong where the English one isn't. Each match the two grids disagree on was settled first with both Wikipedias' final tables, since one grid usually reproduces both tables and the other doesn't. Where the tables couldn't tell, because the two scores give the same totals (both legs swapped, a reversed fixture) or both tables are off, a match report settled it.

| Grids                                       | Seasons | Source                |
| ------------------------------------------- | ------- | --------------------- |
| Agree in every score                        | 57      | Portuguese            |
| Only the English grid is wrong              | 6       | Portuguese            |
| Each has one wrong score (1995-96)          | 1       | Portuguese, the local |
| Only the Portuguese grid is wrong           | 8       | English               |
| Portuguese two wrong, English one (1990-91) | 1       | English, fewer wrong  |
| No Portuguese grid                          | 11      | English               |

- *Alternative:* every season from Portuguese Wikipedia. Rejected: 14 right scores would turn wrong to fix 9.
- *Alternative:* a seeded score override for each wrong cell. Rejected: seasons are stored as their source gives them, and wrong scores are listed rather than patched (`la-liga-history-from-wikipedia`).

### D2. Names pinned per season

As in `bundesliga-and-eredivisie-from-italian-wikipedia` D1, every moved season lists all its row names in `wikipedia_row_qids`. Linked rows were first matched through their articles' Wikidata items; the rest, and rows whose article is a different item from the seeded club (Carcavelinhos, SL Elvas, Estrela da Amadora), were matched to the English grid's club whose results they reproduce. A season moved only when the comparison then gave exactly the differences of D1, so a wrong pairing can't pass. Grids with abbreviated columns or plain-name rows (1942-43, 1980-81 to 2004-05 except 2000-01, 2014-15 to 2016-17) use `unlinked_grids`.

### D3. Portuguese headings over a league's grid

The Portuguese grids sit under `Resultados`, `Calendário` or `Tabela de resultados`, each the only grid on its page. These join `Results` and `Confrontos` as headings that only wrap a league's grid, so the grid reads as the league.

## Risks / Trade-offs

- **Two wrong scores remain** (1990-91 Salgueiros v Benfica, 1995-96 Benfica v Leça) → listed in the README with the right score and its source.
- **Pinned revisions** freeze today's Portuguese articles; a later correction there isn't picked up until the pin moves, as for every Wikipedia season.

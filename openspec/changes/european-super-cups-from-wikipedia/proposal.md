# Proposal

## Why

The catalog has a `SUPER_CUP` format but no super cup: openfootball publishes none. This is backlog item 4, after the historic top flights. English Wikipedia has an article per edition for the UEFA Super Cup and the super cups of the five big leagues, each with the match box of its final (or of its two legs, or of a four-team final round). The match box reader that gives the European Cup and the Africa Cup of Nations their history reads these boxes too.

A spike on 2026-12-05 read every candidate edition article at its current revision, after following redirects (`1974 European Super Cup` redirects to 1973's edition, which was played in January 1974):

| Competition           | Editions with a match box | Matches | Format                                                               | New clubs |
| --------------------- | ------------------------: | ------: | -------------------------------------------------------------------- | --------: |
| UEFA Super Cup        |            51 (1972–2025) |      71 | two legs until 1997 (one match in 1984, 1986 and 1991), then one     |         0 |
| FA Community Shield   |            96 (1908–2025) |      97 | one match, 1908 replayed; shared when drawn, except 1974, until 1993 |         1 |
| Supercopa de España   |            40 (1982–2026) |      86 | two legs, one match in 2018, four teams from 2020                    |         0 |
| DFL-Supercup          |     26 (1987–96, 2010–25) |      28 | one match, four teams in 1991                                        |         0 |
| Supercoppa Italiana   |         37 (1988–2024-25) |      41 | one match, four teams from 2023                                      |         0 |
| Trophée des Champions |      30 (1995, 1997–2025) |      30 | one match                                                            |         0 |

Every box has a date and a score, and every side links a club article with a Wikidata QID.

## What Changes

- **Six new competitions**, `SUPER_CUP`, each with its editions from Wikipedia match boxes, pinned by revision as other Wikipedia seasons are:
  - **UEFA Super Cup** (Q484028), `CONTINENTAL`: 1973 to 2025, 50 editions. 1972 is left out, as UEFA doesn't recognise it (the Ajax v Rangers match was unofficial). It wasn't played in 1974, 1981 and 1985.
  - **FA Community Shield** (Q189188), `DOMESTIC`, `GB-ENG`: 1908 to 2025, 94 editions. 1950 (England's World Cup squad v an FA touring XI) and 1961 (Tottenham v an FA XI) are left out, since an FA XI isn't a club. The 1913, 1923–1926, 1929 and 1930 editions, mostly amateurs v professionals, have no match box and are left out too. 1927, Cardiff City v the Corinthians, is a club match and stays.
  - **Supercopa de España** (Q485997), `ES`: 1982 to 2026, 40 editions. Its predecessor, the Copa Eva Duarte (1947–1953), has no edition articles.
  - **DFL-Supercup** (Q156973), `DE`: the DFB's 1987 to 1996 editions and the DFL's 2010 to 2025, 26 editions. The unofficial 2008 and 2009 matches aren't included.
  - **Supercoppa Italiana** (Q19618), `IT`: 1988 to 2025-26, 38 editions, adding 2025-26, which the spike missed under its season title.
  - **Trophée des Champions** (Q653544), `FR`: 1995 to 2025, 30 editions (not played in 1996). The earlier Challenge des champions has no edition articles.
- **Labels** follow the edition articles: `1973`, or `2024-25` where the article is named by season. A label's year is its season's `start_year`, even when the match was played the following January.
- **Stages:** finals, their legs and replays are `FINAL`. The semi-finals of four-team editions are `SF`. A super cup article's box usually sits under `Match`, `Match details` or `Details`, which name no stage, so the reader learns that, in a `SUPER_CUP` competition, a box whose headings name no stage is the final.
- **Shared shields:** drawn Community Shields were shared until 1993, apart from 1974, which went to penalties. They are stored as the draws they were. Nothing in the API names a super cup's winner, so no field changes.
- **Teams:** Corinthian F.C. is new. The 1986 UEFA Super Cup links Steaua București's army club article, a different QID from the seeded FCSB, so it gets a `reference_wikidata` entry.
- **Not verified:** Wikipedia is these editions' source, as for the other Wikipedia seasons, and openfootball has nothing to check them against.
- **Not included:** the Intercontinental Cup (1960–2004) and the FIFA Intercontinental Cup, which aren't European, are left to a later change, as are the super cups of other countries.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `catalog`: six new competitions and their editions.
- `ingestion`: in a `SUPER_CUP` competition, a box under headings that name no stage is the final.

## Impact

- **Seeds:** `competitions.yaml` gains 6 competitions and about 278 pinned editions, and `teams.yaml` 1 club and 1 reference.
- **Code:** one rule in the match box reader's heading-to-stage mapping, with tests.
- **README:** coverage rows, and the known-gaps note about super cups.
- **PRs:** this proposal, then the code with the UEFA Super Cup, then the five national super cups, then the archive.

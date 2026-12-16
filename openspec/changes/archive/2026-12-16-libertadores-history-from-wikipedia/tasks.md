# Tasks

## 1. Reader

- [x] 1.1 Bare ISO dates in match boxes (D2), with a test of a box dated `2007-01-30`.
- [x] 1.2 Tie headings name no stage (D3), with a test that `Round of 16 / Match A` and `Matches / Match G1` under a renamed `First Stage` give `R16` and `ROUND` 1.
- [x] 1.3 One match per date, pair of clubs and goals (D4), with a test of a final boxed on two pages with different titles and swapped sides, and one of a misdated replay that stays.
- [x] 1.4 Every season seeded with `wikipedia_source` reads the same rows with the new reader as with the old, except matches gaining a date (D6). `just test` passes.

## 2. Data

- [x] 2.1 18 new clubs in `seeds/teams.yaml`, and Q3438435 under Universidad San Martín's `reference_wikidata`.
- [x] 2.2 The 15 editions in `seeds/competitions.yaml`, pinned at their current revisions, with `rounds` where D5 says, the 1960 and 1995 points eras (D7), and `just wikipedia-qids` run for the titles they link.
- [x] 2.3 Sync the Copa Libertadores locally: 30 seasons, each 1960–2011 edition with the infobox's match count, every match dated, 1963's, 1964's and 1965's unplayed matches `CANCELLED`.
- [x] 2.4 README: the competition row, the coverage paragraph, the known gap, sources and licences. `openspec/config.yaml` context. `just test` passes.

## Workflow follow-up

- Archived once the code and data PRs were stacked on the proposal.

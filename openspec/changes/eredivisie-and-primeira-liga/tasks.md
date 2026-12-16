# Tasks

## 1. Code

- [x] 1.1 `SeasonGrid.row_names`: the text each row header shows. Verify with a parser test on a grid whose rows show `Fortuna '54` and `Sittardia` and link one article.
- [x] 1.2 `read_grid_season` fails when two rows resolve to the same club (D2), naming page, revision and both rows. Verify with tests: a redirect to a club of the same season, and two QIDs of one seeded team.
- [x] 1.3 `SeasonSource.wikipedia_row_qids` (D3), applied to the row and its column, ahead of `wikipedia_qids`. A name no row shows fails. Verify with tests: two rows linking one article become two clubs, and a stale name fails. `just test` and `just typecheck` pass, and the ingestion spec's scenarios are covered.
- [x] 1.4 Re-read every seeded grid season with the new check and verify none fails (`just sync` or a script over `read_grid_season`).

## 2. Eredivisie

- [x] 2.1 The competition in `competitions.yaml`: 1956-57 to 2017-18 pinned (`wikipedia_grids: [Match table]` for 2007-08; `wikipedia_qids` for 1958-59; `wikipedia_row_qids` for 1959-60 to 1967-68), then 2018-19 to 2026-27 from `europe/netherlands`. Verify that `just sync-competition Q167541` stores 71 seasons.
- [x] 2.2 New clubs in `teams.yaml` by QID, with the openfootball spellings, and `just wikipedia-qids` for the new titles. Verify that the sync fails on no unknown spelling or QID.
- [x] 2.3 Eras (two points for a win until 1994-95) and the table check against Wikipedia's tables. Put play-offs and deductions into `standings.yaml` with sources, and list the tables that still differ in the PR.
- [x] 2.4 README coverage and known gaps. Verify with `just test`, mdformat, then open the PR.

## 3. Primeira Liga

- [x] 3.1 The competition: 1934-35 to 2017-18 pinned (`wikipedia_grids: [Season summary]` for 2015-16 to 2017-18), then 2018-19 to 2026-27 from `europe/portugal`. Verify that `just sync-competition Q182994` stores 93 seasons.
- [x] 3.2 New clubs and spellings, as in 2.2.
- [x] 3.3 Eras and the table check, as in 2.3.
- [x] 3.4 README coverage and known gaps. Verify with `just test`, mdformat, then open the PR.

## 4. Close

- [ ] 4.1 `openspec/config.yaml` context: the two new leagues and their ranges. Verify with `openspec validate eredivisie-and-primeira-liga`.

## Workflow follow-up

- Archive the change in its own PR at the top of the stack.
- Verify that the stack's commits are on origin/main after the merge.

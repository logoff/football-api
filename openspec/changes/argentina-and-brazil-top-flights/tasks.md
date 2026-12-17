# Tasks

## 1. Code

- [ ] 1.1 `SeasonSource.wikipedia_partial_grid` (D2): a blank or dash cell is no match. Verify with tests: a partial grid stores only its scored cells, other text still fails, and a grid without the flag still stores blanks `CANCELLED`. `just test` and `just typecheck` pass, and the ingestion spec's scenarios are covered.

## 2. Série A

- [ ] 2.1 The competition in `competitions.yaml`: 2003, 2006, 2007 and 2009 to 2017 pinned, then 2018 to 2026 from `south-america/brazil`. Verify that `just sync-competition Q206813` stores 21 seasons.
- [ ] 2.2 New clubs in `teams.yaml` by QID, with the openfootball spellings (D3), and `just wikipedia-qids` for the new titles. Verify that the sync fails on no unknown spelling or QID.
- [ ] 2.3 Standings and the table check against Wikipedia's tables. Put play-offs and deductions into `standings.yaml` with sources, and list the tables that still differ in the PR.
- [ ] 2.4 README coverage and known gaps. Verify with `just test`, mdformat, then open the PR.

## 3. Primera División

- [ ] 3.1 The competition: 2014, 2015, 2016-17 and 2017-18 pinned with `wikipedia_partial_grid`, then 2018-19, 2019-20 and 2021 to 2024 from `south-america/argentina`. Verify that `just sync-competition Q223170` stores 10 seasons.
- [ ] 3.2 New clubs and spellings, as in 2.2.
- [ ] 3.3 Standings and the table check, as in 2.3.
- [ ] 3.4 README coverage and known gaps. Verify with `just test`, mdformat, then open the PR.

## 4. Close

- [ ] 4.1 `openspec/config.yaml` context: the two new leagues and their ranges. Verify with `openspec validate argentina-and-brazil-top-flights`.

## Workflow follow-up

- Archive the change in its own PR at the top of the stack.
- Verify that the stack's commits are on origin/main after the merge.

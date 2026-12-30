# Tasks

## 1. Upstream

- [x] 1.1 Generate `openliga/2009-10_de.1.txt` … `2019-20_de.1.txt` with the `openliga` gem and propose them in openfootball/deutschland#19.

## 2. Code

- [x] 2.1 Allow `goals` on a Wikipedia season (D1). Verify with a test.
- [x] 2.2 Pair a file match by the season's own sides, then by home and away team alone; mark a Wikipedia season's filled matches (D2). Verify with tests: a rescheduled match, a pairing the season lacks.
- [x] 2.3 Credit the file in `also` and store `goals_source` openfootball (D3). Verify with a test.

## 3. Data

- [x] 3.1 Name the openliga files on Bundesliga 2009-10 to 2019-20, and sync them locally against the upstream files. Verify that `just typecheck`, `just test` and `openspec validate goals-files-for-wikipedia-seasons --strict` pass.

## Workflow follow-up

- Proposal PR, code PR, seed PR (merges after openfootball/deutschland#19), archive PR, in one gh stack.

# Tasks

## 1. Code

- [x] 1.1 Keep the `(c)` mark on `LineupRow`, and let a template starter have no formation line (D1).
- [x] 1.2 Turn line-up tables into templates, with substitutions only when every change pairs (D1, D2). Verify with tests: changes that pair, two in one minute, a half change, boxes without tables.
- [x] 1.3 `lineups_wikipedia.tables`: read the season's English tables after its templates and credit the pages (D3, D4).

## 2. Data and docs

- [x] 2.1 Set `tables: true` on AFCON 2013 to 2025; document it in the README and the coverage descriptions.
- [x] 2.2 Sync AFCON locally with verification: `SOURCE_BEHIND` 0, lineups `full` for the seven seasons. Verify that `just typecheck`, `just test` and `openspec validate lineups-from-english-tables --strict` pass.

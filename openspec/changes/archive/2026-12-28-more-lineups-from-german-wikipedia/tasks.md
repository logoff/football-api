# Tasks

## 1. Code

- [x] 1.1 Skip `/Qualifikation` sub-pages in `just lineup-pages` (D4). Verify with a test.
- [x] 1.2 Keep each template side's club article, and pair a template by its clubs before its starters (D2). Verify with tests: clubs as written, swapped, two fits, no item.
- [x] 1.3 Take a season's squads from its paired templates when it has no squads source, with `players` coverage `appeared` (D3). Verify with a db test of a club final.

## 2. Data and integration

- [x] 2.1 Pin AFCON 2008–2025 with `just lineup-pages Q83145 --write`, run `just wikipedia-qids`, sync and verify locally.
- [x] 2.2 Pin the club competitions' seasons, run `just wikipedia-qids`, sync and verify locally.
- [x] 2.3 Record matches filled, coverage and the events check's agreement in the design, check a sample by hand, and verify that `just typecheck`, `just test` and `openspec validate more-lineups-from-german-wikipedia --strict` pass.

# Tasks

## 1. Seeds and tools

- [ ] 1.1 Add `goals_wikipedia` to the season seed (D1). Verify with a seed test.
- [ ] 1.2 Add `just goal-pages` (D7) and teach `just wikipedia-qids` the new pins. Verify with tests on a fake client.

## 2. Sync

- [ ] 2.1 Share the result check's pairing (D3) and fill matches from pinned boxes (D2, D4), with `match.goals_source` and its migration. Verify with tests: a match without goals filled, one whose goals add up kept, a score mismatch, the reversed pairing, a 0-0, an unknown club.
- [ ] 2.2 Season `also` sources and the filled match's license (D5), in REST, GraphQL and the README. Verify with API tests and a regenerated `schema.graphql`.
- [ ] 2.3 Filled matches get no goals status (D6). Verify with a test.

## 3. Data and integration

- [ ] 3.1 Pin the seasons with `just goal-pages --write` and run `just wikipedia-qids`.
- [ ] 3.2 Sync them locally. Record matches filled per competition and the coverage changes, and check a sample by hand.
- [ ] 3.3 Verify that `just typecheck`, `just test` and `openspec validate fill-goals-from-match-boxes --strict` pass.

# Tasks

## 1. Code

- [x] 1.1 Record a line-up row's player article (D1). Verify with tests: a linked player, a red link, a flag icon before the name.
- [x] 1.2 Pair players by Wikidata item before name (D2). Verify with tests: the Gonzalvo brothers, a side without items.
- [x] 1.3 Seed the player articles of pinned line-up tables (D3).
- [x] 1.4 Read `{{Einwechslung|m}}` inside a starter's bracket as the minute (D4). Verify with a test: a single change and a chain.
- [x] 1.5 Skip the Wikidata check on an unreadable answer (D5). Verify with a test against a local server.

## 2. Integration

- [x] 2.1 Sync the competitions with line-ups locally with verification and compare the events mismatches with the nightly. Verify that `just typecheck`, `just test` and `openspec validate events-check-by-item --strict` pass.

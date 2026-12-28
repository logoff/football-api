# Tasks

## 1. Seeds, parser and tools

- [ ] 1.1 Add `lineups_wikipedia` (`pages`, `cards`) to the season seed, refused with `events` (D1). Verify with seed tests.
- [ ] 1.2 Parse `{{Fußball Gruppenspiel}}` (D2): lines, captain, bracketed chains, minute-only marks, cards. Verify with parser tests on fixtures from Euro 2016, Copa América 1989 and 2011.
- [ ] 1.3 Add `just lineup-pages` (D7) and teach `just wikipedia-qids` and the season fingerprint the new pins. Verify with tests on a fake client.

## 2. Sync

- [ ] 2.1 Pair templates with matches by squad items (D3). Verify with tests: a plain pairing, swapped sides, a tie, a repeated match, a template pairing nothing.
- [ ] 2.2 Store line-ups, substitutions and cards from paired templates, with `match.events_source`, `partial` coverage and their migration (D4, D6). Verify with tests: a chain, minutes only with and without a clash, a second yellow, a card without a minute, each coverage value.
- [ ] 2.3 License and `also` part `lineups` (D5), in REST, GraphQL and the README. Verify with API tests and a regenerated `schema.graphql`.
- [ ] 2.4 The events check for `partial` seasons and for Wikipedia seasons with German line-ups (D8). Verify with tests.

## 3. Data and integration

- [ ] 3.1 Pin the Euro and Copa América seasons with `just lineup-pages --write`, set `cards: partial` for Copa América 1975–1991, and run `just wikipedia-qids`.
- [ ] 3.2 Sync and verify them locally. Record matches filled and coverage per season, the events check's agreement, and check a sample by hand.
- [ ] 3.3 Verify that `just typecheck`, `just test` and `openspec validate lineups-from-german-wikipedia --strict` pass.

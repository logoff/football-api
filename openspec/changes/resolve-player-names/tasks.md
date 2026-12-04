# Tasks

## 1. Shared name helpers

- [ ] 1.1 Move `_LETTERS`, `_UMLAUTS`, `words`, `_PARTICLES`, `similarity` and `SIMILAR` from `events_check.py` to `ingestion/openfootball/names.py`. `fold` maps `_LETTERS` first. `events_check.py` imports them, and its tests still pass.
- [ ] 1.2 Tests: `fold("Mæhle") == fold("Maehle")`. Every other fold is unchanged on the squad names of the fixtures.

## 2. Resolver

- [ ] 2.1 `resolve_player` with the six steps and `CLEAR_LEAD`, replacing `resolve_scorer`. Unit tests cover every spec scenario: reverse order, given name, close spelling, `æ`, two Silvas, and an override.
- [ ] 2.2 Goals resolve against the scoring side's squad (the other side's for an own goal). Events use the resolver for their side.
- [ ] 2.3 `names` in `seeds/players.yaml`: the seed model, the check, `SeasonContext.names`, and failure for an unknown `entry`.

## 3. Data and docs

- [ ] 3.1 Full local sync. Count unresolved goals and events before and after, and review every step-5 and step-6 resolution. Add `names` overrides with sources for the undecidable ones (`Carlos Tenorio`, `Hamdou Elhouni`, and others found).
- [ ] 3.2 README: player links, and the known gap "Unresolved scorers" updated with the new numbers. Run mdformat.
- [ ] 3.3 `just test` and `just typecheck` pass. Open the implementation PR.

# Tasks

## 1. Venues

- [x] 1.1 Box parser reads `stadium` (its link) and `location` (D1).
- [x] 1.2 `seeds/venues.yaml` and its loader; box reader resolves the stadium's QID and fails on an unseeded ground (D2).
- [x] 1.3 Sync upserts venues by QID, adopting an existing `(name, city)` row (D2).
- [x] 1.4 Add the stadium titles with `just wikipedia-qids`; verify with `just test` and `just typecheck`.

## 2. Sendings-off

- [ ] 2.1 `card_coverage` enum and migration (D5).
- [ ] 2.2 Box parser reads `{{rode kaart}}` into cards (D3); box seasons keep them with their scorers (D4).
- [ ] 2.3 Sync stores a match's own cards when no events file gives them, and sets `dismissals`; API and GraphQL descriptions.
- [ ] 2.4 Verify with `just test`, `just typecheck` and the migration checks.

## 3. Data and docs

- [ ] 3.1 Verify with `just sync-competition Q167541` against main: only venues, cards and coverage change.
- [ ] 3.2 README: Eredivisie venues and cards, coverage.

## 4. Close

- [ ] 4.1 Verify with `openspec validate eredivisie-venues-and-red-cards`.

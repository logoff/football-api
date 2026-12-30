# Tasks

## 1. Code

- [x] 1.1 Group the name pass's unlinked goals into people of names alone (D1, D2). Verify with tests for a club's spellings, abbreviations, cross-club joins, surnames alone and initials without a space.
- [x] 1.2 Mark them, keep their UUIDs, retire unused ones as aliases, and keep marked people in the identity pass (D3).
- [x] 1.3 Serve players of goals alone over REST and GraphQL (D4).
- [x] 1.4 A QID that rows of one squad link under two titles is no player's (D5).
- [x] 1.5 Join one team's people of one Wikipedia name and date of birth (D6).

## 2. Data and docs

- [x] 2.1 Run the identity and name passes on the full local database twice: the second run changes nothing; review the cross-club joins. Re-sync the Club World Cup: the Hienghène QID cleared, Auckland City's three pairs merged and nothing else.
- [x] 2.2 Update the README. Verify that `just typecheck`, `just test` and `openspec validate people-from-scorer-names --strict` pass.

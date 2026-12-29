# Tasks

## 1. Code

- [x] 1.1 Treat a kickoff change of a `COMPLETED` match as a correction (D1). Verify with tests: a played match's date corrected, a match not yet played moved, a `[postponed]` pairing across two syncs.
- [x] 1.2 Add a migration clearing `original_kickoff_utc` before 2026-10-10 (D2).

## 2. Integration

- [ ] 2.1 Sync locally and check that only `[postponed]` listings and live moves keep an original kickoff. Verify that `just typecheck`, `just test` and `openspec validate kickoff-corrections-are-not-postponements --strict` pass.

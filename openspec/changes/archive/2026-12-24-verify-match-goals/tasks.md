# Tasks

## 1. Comparison

- [x] 1.1 Pair goals within a side by Wikidata item, then name, then minute (D2), and list the differences (D3). Verify with tests per rule: same item different spelling, different items same surname, nickname by item, unpaired goal, minute tolerance, own goal, penalty only when the season marks penalties.
- [x] 1.2 Compute each paired match's goals status (D1). Verify with a test per row of D1, a score mismatch, and a season with scorer coverage `none`.

## 2. Storage, reports and API

- [x] 2.1 Add `GOALS` to `verification_aspect` with its migration (D4). Verify upgrade and downgrade.
- [x] 2.2 Resolve box scorer articles to Wikidata items, store goals statuses, log disagreements and the summary line (D5); `tools/verify_report.py` reads the summary. Verify with tests.
- [x] 2.3 Add `goals_verification` to match responses, the REST filter and GraphQL (D6). Verify with API tests and a regenerated `schema.graphql`.

## 3. Integration

- [x] 3.1 Run verification over the 148 seasons on the local database. Record the status counts and check a sample of mismatches by hand.
- [x] 3.2 Verify that `just typecheck`, `just test` and `openspec validate verify-match-goals --strict` pass.

## Workflow follow-up

- Infra PR: count goals mismatches without alerting until `ALERT_GOALS=1` (D7), merged before this deploys.
- First triage of the goals mismatches.
- Next change: fill goals from the boxes where openfootball stores none.

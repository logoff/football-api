## 1. Seed

- [x] 1.1 Write a builder: titles linked by today's pins → QIDs from the local `*.qids.json` cache, live lookup for any missing. Verify: no title has two QIDs, `Limerick F.C.` and `Limerick United F.C.` → Q1552212
- [x] 1.2 Commit `seeds/wikipedia_qids.yaml` and its loader, which rejects a malformed QID or a duplicate title. Verify: loader tests

## 2. Resolution

- [x] 2.1 `RevisionStore.qids` reads from the map, fails naming title and revision when one is missing, and no longer reads or writes `.qids.json`. Verify: unit tests, including a moved article (the Limerick case) and a missing title
- [x] 2.2 Squads reads use the same map. Verify: squads tests pass with an empty sources directory and no Wikipedia client calls for QIDs
- [x] 2.3 Season `wikipedia_qids` still takes priority over the map. Verify: the Khazri Buzovna test

## 3. Skip check

- [x] 3.1 Migration adding `season_check.linked_titles`; record the titles on each successful sync. Verify: migration up/down test
- [x] 3.2 Fingerprint adds the map's QIDs for the stored titles. Verify: tests for "Title map entry corrected" (only seasons linking it re-sync) and "Title map grows" (none re-sync but the new pin's)

## 4. Tooling and docs

- [x] 4.1 `just wikipedia-qids` fills missing titles without touching existing ones; `just wikipedia-pins` warns about titles a new pin adds. Verify: tool test with a fake client
- [x] 4.2 README mentions the map and the recipe (the repo has no CLAUDE.md). Verify: mdformat clean

## 5. End to end

- [x] 5.1 Local full sync from an empty database and empty `SOURCES_DIR` HTML-cached only: all seasons sync, including the six Limerick ones, with the same match counts as the last successful CI run. Verify: compare `sync.log` counts and the verification summary. Done in CI instead of locally: the full sync on main after #126 (run 49779453560) synced 1,688 seasons (the 1,682 of the run before plus the six Limerick ones) with no errors, and verified 258 seasons
- [x] 5.2 Manual run of the full sync workflow on the branch succeeds. Verify: run conclusion `success`. The branch run was cancelled when #126 merged; the run on main it triggered ended `success` in 68 minutes

## Workflow follow-up

- Archive the change after the code PR is merged

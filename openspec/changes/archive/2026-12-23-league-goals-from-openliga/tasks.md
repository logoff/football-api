## 1. Reader and sync

- [x] 1.1 Seed field `goals` on a season source
- [x] 1.2 openliga goal reader: running scores, skipped lines, `N.N.`, missing minutes, lists that don't add up
- [x] 1.3 Season sync links the goals file's matches by day and teams and keeps each match's goals only when they add up; coverage `full`, `partial` or `none`

## 2. Coverage enum

- [x] 2.1 `ScorerCoverage` enum and migration to a `scorer_coverage` type
- [x] 2.2 REST and GraphQL coverage fields; `/v1/scorers` `seasons_with_partial_scorers`
- [x] 2.3 MCP instructions and the site's scorers demo mention `partial`

## 3. Seasons

- [x] 3.1 Bundesliga 2020-21 to 2024-25 and 2026-27, DFB-Pokal 2020-21 to 2024-25 name their openliga files; aliases for their team names
- [x] 3.2 README coverage table and notes
- [x] 3.3 Full sync of both competitions; compare with main

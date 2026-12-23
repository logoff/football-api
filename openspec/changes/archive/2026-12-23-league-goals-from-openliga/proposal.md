## Why

League seasons before 2025-26 have no goals: openfootball's league files give results only. For the Bundesliga and the DFB-Pokal, openfootball also has files converted from OpenLigaDB (`deutschland/openliga/`) that list every goal from 2020-21 on, with the running score on each line. They are crowd-entered, so a few matches per season don't add up (a goal missing, one left in after VAR took it away, or no list at all), and scorer coverage today can only say every match or none.

## What Changes

- A season seed can name a `goals` file. The season's matches still come from its own file. Its goals come from the openliga file, matched by day and teams, with the running score giving each goal's side.
- A match keeps its goals only when its list adds up to its score. Lines that don't change the score are skipped as disallowed goals, and `N.N.` or a missing minute become an unknown scorer or minute.
- Scorer coverage gets its own enum with a new value `partial`: some matches' scorers are listed, others aren't. Season and match responses, GraphQL, top scorers (`coverage.seasons_with_partial_scorers`), the MCP instructions and the site say so.
- Bundesliga 2020-21 to 2024-25 and 2026-27, and DFB-Pokal 2020-21 to 2024-25, read their goals from openliga.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Goals from an openliga file, Openliga goal lists, Scorer coverage of an openliga season.
- `matches`: scorer coverage `partial` (Match record, Goal scorers).
- `records`: Scorer coverage counts the partial seasons.

## Impact

- Seed field `goals`; an openliga goal reader; the season sync merges its goals into the season's matches.
- Migration: `season.scorers_coverage` moves to a `scorer_coverage` enum (`full`, `partial`, `none`).
- REST and GraphQL schemas, `/v1/scorers` coverage, MCP instructions, site scorers demo, README.
- About 5,800 goals for 11 seasons. Openliga writes most scorers as an initial and surname (`H. Kane`), and none of these seasons has squads, so their scorers are names only, grouped by name and team.

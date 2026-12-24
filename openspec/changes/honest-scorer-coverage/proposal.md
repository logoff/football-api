## Why

A season's `scorers` coverage says whether its matches' scorers can be trusted to be complete, but for openfootball and Wikipedia seasons it is `full` as soon as the source lists any scorer. The deployed data has nine such seasons whose goals don't add up to their scores: Euro 1972, 1976, 1980 and 1996–2008, where the openfootball files list a handful of goals (Euro 1996: 3 goals in 31 matches), and Club World Cup 2018 and 2020, whose files list shoot-out kicks among the goals (13 goals in a 3–3 match). A client tallying scorers from those seasons gets wrong totals and no warning.

## What Changes

- A season's scorer coverage comes from its goals, whatever the source: `none` when no match lists any, `full` when every match played that isn't awarded lists as many goals as its score (a goalless one may list none), `partial` otherwise.
- The sync logs the matches of each `partial` season whose goals don't add up, with their source line, so they can be fixed upstream.
- Goals already stored stay as they are; only the label changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `matches`: scorer coverage derives from the goals adding up to the score.
- `records`: `seasons_with_partial_scorers` counts every partial season, not only openliga ones.

## Impact

- `sync.py`: `scorers_coverage` and the log line; no schema change.
- Deployed data: the nine seasons above become `partial` at the next full sync; `/v1/scorers` counts them under `seasons_with_partial_scorers`.

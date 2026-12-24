## Context

`scorers_coverage(src, matches)` returns `full` for any season whose source lists a goal, except openliga seasons, which are `full` only when every match lists goals adding up to its score (league-goals-from-openliga D3). Wikipedia seasons keep box scorers only when every match lists them (scorers-from-match-boxes D2), but a box listing fewer goals than its score still counts as listed.

On the deployed database every `full` season adds up except nine (Euro 1972, 1976, 1980, 1996, 2000, 2004, 2008; Club World Cup 2018, 2020), and no `none` season stores goals.

## Goals / Non-Goals

**Goals:** a `full` label that a client can rely on: every match's goals are there.

**Non-Goals:** filling the missing goals (Euro boxes from Wikipedia are a later change); removing shoot-out kicks listed as goals (an upstream fix); per-match completeness in the API; alerting on the new log lines.

## Decisions

### D1. Coverage from the goals adding up

A match played and not awarded adds up when it lists as many goals as its score, after extra time and without the shoot-out; a goalless match adds up with no list, since openfootball writes none for a 0–0. A season is `none` when no match lists goals, `full` when every match adds up, else `partial`. The rule is the same for every source, so the openliga rule becomes a case of it.

Counting rather than checking each goal's side keeps the rule simple and catches both failures seen: goals missing, and shoot-out kicks added. A list with the right count but a goal on the wrong side would pass; none has been seen.

### D2. Partial goals kept

A `partial` season keeps the goals it lists, as openliga seasons do: a client reading `coverage.scorers` knows a match may lack some. Dropping them would lose correct goals for the matches that add up.

### D3. Logged, not alerted

Each `partial` season logs a warning with the count and the first five matches (source path, line, teams). The nightly report alerts only on verification mismatches, so these don't page; they are there to fix the sources.

## Risks / Trade-offs

- A season fixed upstream becomes `full` again by itself at its next sync. Fine.
- Bundesliga and DFB-Pokal openliga seasons log a warning every night, as they stay partial. Acceptable: seven lines.

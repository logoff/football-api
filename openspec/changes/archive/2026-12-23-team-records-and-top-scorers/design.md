# Design

## Context

`queries.matches` filters matches by competition, season, team, stage and kickoff date. A match stores its final score (after extra time), `decided_by` and the shoot-out score, `awarded`, and `status`. A goal has a `side` (the side it counted for), an optional `scorer_player_id`, a `scorer_name`, `is_penalty` and `is_own_goal`. A season's `scorers` coverage is `full` when every match played lists its scorers.

## Goals / Non-Goals

**Goals:**

- Totals computed by the database, the same through REST and GraphQL.
- Each total says what it counts and what it can't (seasons without scorers, undated matches).

**Non-Goals:**

- Player appearances, minutes or cards totals: line-ups exist only for a few competitions.
- All-time league tables across seasons; standings stay per season.
- Grouping unlinked scorer names across teams or spellings.

## Decisions

### D1. One set of match filters

The filters of `GET /v1/matches` move into one function used by the match list, records and scorers, so a filter means the same in all three, with one exception: for scorers, `team_id` selects the goals scored for the team, not every goal of its matches. `opponent_id` joins them: with `team_id`, matches between the two teams, either at home; without `team_id`, it is refused (`opponent_without_team`). `from` and `to` keep leaving undated matches out.

### D2. A record counts completed matches with a score

| Counted                                 | Rule                                                                      |
| --------------------------------------- | ------------------------------------------------------------------------- |
| `played`                                | completed matches with both scores                                        |
| `won`, `drawn`, `lost`                  | by the final score, after extra time; a tie decided on penalties is drawn |
| `won_on_penalties`, `lost_on_penalties` | shoot-outs, among the drawn                                               |
| `goals_for`, `goals_against`            | final scores; shoot-out goals don't count                                 |
| `awarded`                               | matches decided off the pitch, counted above with their recorded score    |

The record is given as `total`, `home` and `away`, home being the match's home team, as stored (finals at a neutral ground included). It also gives the first and last match's kickoff, when they have one, and the number of seasons the matches span.

Alternatives: counting a shoot-out win as a win (common in cup histories, but it makes won + drawn + lost disagree with goals), or leaving awarded matches out (they changed tables and progress, so they count, and the number says how many).

### D3. A scorer is a linked person, or a name for a team

Goals are grouped by `scorer_player_id` when set; otherwise by the scorer's name and the side's team. Goals without a name (a source's `?`) and own goals are left out. A scorer gives `player` (a reference, or null), `name` (the person's display name, or the name as written), `teams` (every team it scored for in scope), `goals`, `penalties`, `matches` (matches scored in). Ordered by goals, then fewer penalties, then name, and limited (default 20, at most 200), with no cursor, like search.

### D4. Coverage: how many seasons in scope list their scorers

The response carries `coverage: {seasons, seasons_with_scorers}`: the seasons of the completed matches that `competition_id`, `season_id` and `team_id` select (`player_id` doesn't narrow them), and how many of them have `full` scorer coverage. A client, or a model, can then say "in 12 of 20 seasons" instead of presenting a partial count as complete.

### D5. GraphQL

`Team.record(opponentId, competitionId, seasonId, stage, from, to): TeamRecord`, `scorers(competitionId, seasonId, teamId, playerId, first): ScorerTally` (`scorers` and `coverage`), and `matches(opponentId)`. `first` on `scorers` defaults to 20 and is at most 200, and counts toward the query cost like a connection's.

## Risks / Trade-offs

- **Unlinked names split and merge:** "Gerd Müller" written two ways for Bayern is two scorers, and two players with one name in one team are one. The `coverage` and `player: null` show where this can happen.
- **Neutral grounds:** `home` and `away` follow the stored home team, which for a final is a draw of lots or a convention.

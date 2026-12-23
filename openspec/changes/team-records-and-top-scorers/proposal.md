# Proposal

## Why

The API serves matches and goals one at a time. The questions people ask, and that the planned MCP server has to answer for an LLM, are totals: "Ajax's record against Feyenoord", "the World Cup's top scorers", "how many goals did Messi score in the Copa América?". Today a client pages through every match and adds up itself. A model doing that over thousands of rows gets it wrong, and the showcase site would have to do it in the browser.

The data needs care to be added up honestly:

- **Scorers are mostly names:** 8,652 of 62,989 goals link to a person; the rest are a name as the source wrote it, for a side.
- **Scorer coverage is per season:** 749 seasons list every goal's scorer, 1,275 none. A tally over seasons without scorers is not zero goals.
- **Own goals** are listed under the side they counted for.
- **Penalty shoot-outs** decide some drawn ties, and some matches were awarded.

## What Changes

- **`GET /v1/teams/{id}/record`:** a team's played, won, drawn and lost, goals for and against, in total, at home and away, over its completed matches. Filters: `opponent_id` (head-to-head), `competition_id`, `season_id`, `stage`, `from`, `to`. A tie decided on penalties is a draw, with shoot-outs won and lost counted apart; awarded matches count with their recorded score and are counted too.
- **`GET /v1/scorers`:** goal scorers ranked by goals, with penalties, matches scored in and teams. Filters: `competition_id`, `season_id`, `team_id`, `player_id`. Own goals don't count. A linked player is one scorer across teams; an unlinked name is a scorer for its team. The response says how many of the seasons in scope list their scorers.
- **`opponent_id` on `GET /v1/matches`:** with `team_id`, only the matches between the two teams.
- **GraphQL:** `Team.record(…)`, a top-level `scorers(…)`, and `matches(opponentId)`, with the same values.

## Capabilities

### New Capabilities

- `records`: team records, head-to-head, and scorer tallies.

### Modified Capabilities

None: GraphQL serves the new endpoints under graphql-api's parity requirement.

## Impact

- **Code:** match filters shared by matches, records and scorers; the record and scorer queries; REST endpoints and schemas; GraphQL fields and types.
- **Migration:** none.
- **API:** two new endpoints, one new filter; nothing existing changes.
- **Docs:** README section; `schema.graphql`.
- **PRs:** this proposal, REST, GraphQL, the archive.

# Design

## Context

The app is FastAPI, serving `/v1` and `/graphql` read-only from PostgreSQL, anonymously; rate limiting belongs to the reverse proxy in front of it (README, Security posture). The official MCP Python SDK is at 2.x: `MCPServer` registers tools from typed functions, serves Streamable HTTP as a Starlette app, and has an in-process `Client` for tests.

## Goals / Non-Goals

**Goals:**

- Any MCP client can connect to `<host>/mcp` and answer football questions from the data.
- Tools return what REST returns, with the same validation and errors.
- The model is told what the data can't say (coverage, undated matches) and where it comes from.

**Non-Goals:**

- Authentication, API keys or per-client limits (a later gateway change, as for REST).
- Resources and prompts: clients use tools far more widely.
- A local stdio server: a remote endpoint serves every client that matters, and the site can show one URL.

## Decisions

### D1. Mounted in the app, Streamable HTTP, stateless, JSON

The MCP server is mounted at `/mcp` in the existing app: one deployment, one URL. It runs stateless (no session between requests) and answers each request with one JSON response, so any replica can serve any request and nothing is held open. The SDK's session manager must run for the app's lifetime, so the app's lifespan starts it.

The SDK protects local servers from DNS rebinding by checking the `Host` header. That protects a server on a user's machine with access to local data; this one is public, read-only and anonymous, so the check is off and any host name the deployment uses works.

Alternative: a separate process wrapping the REST API over HTTP. It would duplicate deployment and serialisation for no gain here.

### D2. Tools wrap the REST handlers

Each tool calls the `/v1` handler function with a database session, so a tool returns exactly the REST response model: same values, same filters, same validation. An `ApiError` becomes a tool error with its code and message, which the model can read and act on (`not_found`, `query_too_short`). Arguments are typed and bounded in the tool's signature, so the SDK validates them and publishes them in the input schema.

### D3. Eleven tools, shaped for questions

| Tool                | Wraps                                | For                                                   |
| ------------------- | ------------------------------------ | ----------------------------------------------------- |
| `search`            | `GET /v1/search`                     | a name to an id: always the first step                |
| `list_competitions` | `GET /v1/competitions`               | what the data covers                                  |
| `list_seasons`      | `GET /v1/seasons`                    | a competition's seasons, with coverage and source     |
| `get_standings`     | `GET /v1/seasons/{id}/standings`     | a season's table, optionally as of a date             |
| `list_matches`      | `GET /v1/matches?expand=teams`       | fixtures and results, head-to-head with `opponent_id` |
| `get_match`         | `GET /v1/matches/{id}?expand=…`      | one match with everything it has                      |
| `get_team`          | `GET /v1/teams/{id}?expand=seasons`  | a team and every season it played                     |
| `get_team_record`   | `GET /v1/teams/{id}/record`          | won/drawn/lost totals and head-to-head                |
| `top_scorers`       | `GET /v1/scorers`                    | scorer rankings, with coverage                        |
| `get_player`        | `GET /v1/players/{id}?expand=squads` | a player and their squads                             |
| `get_coach`         | `GET /v1/coaches/{id}`               | a coach and the teams coached                         |

Lists default to smaller pages than REST (20 matches, 10 hits), because each item costs the model context; a tool's `cursor` continues a list. `list_matches` always embeds team names, because ids alone mean nothing to a reader.

All tools are marked read-only and closed-world in their annotations, so clients can run them without asking for confirmation.

### D4. Instructions: how to use the data honestly

The server's `instructions` tell the model:

- Find ids with `search`; every other tool takes ids.
- A season's `coverage` says whether scorers, squads, line-ups and cards are listed; `none` means unknown, not zero. `top_scorers` says how many seasons in scope list scorers.
- Some older seasons have no match dates; date filters leave those matches out.
- Credit the sources: openfootball (CC0), Wikipedia (CC BY-SA 4.0), Wikidata; a season's `source` names its pages.

### D5. Search ranks a whole name first

Trying the tools against the full data, `search` for `france` put Racing Club de France (42 seasons) before France (28): both names contain the query, so both score 1, and seasons broke the tie. A model takes the first hit, so among equal scores a name equal to `q` (folded, as matching is) now comes before longer names. `real` still lists Real Madrid first: no team is called just "Real".

## Risks / Trade-offs

- **Anonymous public tool calls:** the same exposure as `/v1`, with the same answer: per-client limits at the proxy. Each tool does what one REST request does.
- **SDK churn:** `mcp` 2.x is recent; the wrapping is thin, so an upgrade touches one module.

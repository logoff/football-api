# Proposal

## Why

The API is meant to be the selling point of a showcase site, and the most direct way to show it off is to let people ask an LLM about football and get answers from this data. The Model Context Protocol (MCP) is how LLM clients (Claude, IDEs, agents) connect to tools. An MCP server over the API lets any of them look up a team, a season's table, a head-to-head or the top scorers, and answer with the API's values, coverage and sources, not from memory.

name-search and team-records-and-top-scorers added what a model needs: names to ids, and totals the database computes. What's missing is the MCP endpoint.

## What Changes

- **`/mcp`:** a public MCP server in the same app, over Streamable HTTP, stateless, answering in JSON. No sign-in: the data is public and read-only.
- **Eleven read-only tools**, each wrapping a REST endpoint so it returns the same values: `search`, `list_competitions`, `list_seasons`, `get_standings`, `list_matches`, `get_match`, `get_team`, `get_team_record`, `top_scorers`, `get_player`, `get_coach`.
- **Search ranks a whole name first:** among hits of equal score, a name equal to the query comes before longer ones, so `france` finds France, not Racing Club de France.
- **Server instructions** for the model: start from `search`, read `coverage` before claiming something didn't happen, undated matches, and credit the sources (CC BY-SA for Wikipedia-derived data).

## Capabilities

### New Capabilities

- `mcp`: the MCP server, its tools and what they tell the model.

### Modified Capabilities

- `search`: a name equal to the query ranks first among equal scores.

## Impact

- **Dependency:** the official MCP Python SDK, `mcp` 2.x.
- **Code:** an MCP server module whose tools call the REST handlers; the app mounts it at `/mcp` and runs its session manager in the app's lifespan.
- **API:** a new `/mcp` endpoint; nothing existing changes.
- **Docs:** README section on connecting a client; security posture mentions `/mcp` with `/v1` and `/graphql`.
- **PRs:** this proposal, the server, the archive.

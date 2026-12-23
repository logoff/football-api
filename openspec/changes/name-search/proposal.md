# Proposal

## Why

Every lookup in the API is by UUID, and the lists filter only by other UUIDs. Nothing turns "Ajax", "Atletico Madrid" or "Cruyff" into an id, so a client has to page through 3,200 teams or 22,000 people to find one. The planned MCP server, for LLMs to query the data, and the showcase site both start from a name: a model asked "how did Ajax do in 1971-72?" needs Ajax's id first.

A spike on 2026-12-23 against a full local database showed that the names the API already stores are enough:

- **Teams:** each has one `name`, but the openfootball refs keep every spelling the sources used, with or without a country code: `Inter`, `Internazionale (ITA)` and `FC Internazionale Milano` for Inter Milan, `Club Atlético de Madrid` for Atlético Madrid.
- **People:** a person's display and full names, and every squad entry's listed and Wikipedia names (`Johan Cruijff`, `Johan Cruyff`).
- **Matching:** PostgreSQL's `unaccent` and `pg_trgm` word similarity over these 32,000 names finds `atletico madrid`, `feyenord` (a typo) and `inter` in about 4 ms. Ranking ties by seasons in the data puts Real Madrid first for `real` and AFC Ajax first for `ajax`.

## What Changes

- **`GET /v1/search?q=…`:** competitions, teams, players and coaches whose names match `q`, ignoring case and accents and tolerating small typos. Optional `kind` filter and `limit` (default 10, at most 50). Each hit gives its kind, id and name, the name that matched, a score, and what tells namesakes apart: country, number of seasons, first and last year.
- **GraphQL `search(q, kinds, first)`:** the same hits, in the same order, each with its competition, team, player or coach as `node`.
- **A search index:** a materialized view of every name, rebuilt at the end of each sync.

## Capabilities

### New Capabilities

- `search`: find competitions, teams, players and coaches by name.

### Modified Capabilities

- `graphql-api`: a `search` query.

## Impact

- **Migration:** the `unaccent` and `pg_trgm` extensions (both trusted, so the database owner can create them) and the `search_name` materialized view with its indexes.
- **Code:** the search query, the REST endpoint and its schemas, the GraphQL field and its types, and a refresh at the end of `run_sync`.
- **API:** a new endpoint and query; nothing existing changes.
- **Docs:** README section on search; `schema.graphql`.
- **PRs:** this proposal, REST search with the index, GraphQL search, the archive.

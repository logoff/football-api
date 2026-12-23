# Tasks

## 1. REST search

- [x] 1.1 Migration: `unaccent` and `pg_trgm`, the `search_name` view and its indexes (D1–D3).
- [x] 1.2 `queries.search` with matching and ranking (D3, D4).
- [x] 1.3 `GET /v1/search` and its schemas (D5, D6).
- [x] 1.4 `run_sync` refreshes the view at the end (D1).
- [x] 1.5 Tests; verify with `just test`, `just typecheck` and the migration checks.
- [x] 1.6 README: search.

## 2. GraphQL search

- [ ] 2.1 `search` query, `SearchHit` and the `SearchNode` union (D7); `just graphql-schema`.
- [ ] 2.2 Tests: parity with REST and the query cost; verify with `just test` and `just typecheck`.

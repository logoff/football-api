# Tasks

## 1. Schema and squad entries

- [ ] 1.1 Alembic migration: add `listed_name`, `position` and `nationality` to `player_team_season`, backfilled from `player`. Re-key it on `(team_id, season_id, listed_name)` with `player_id` as a plain foreign key, rename `player` to `person` (keeping the `player_id`-style foreign key names), and create `person_alias(alias_id PK, person_id FK)`. Update `infra/models.py`.
- [ ] 1.2 Move the FIFA-to-ISO table from `tools/propose_teams.py` to `football_api/ingestion/countries.py`, with the home nations as `GB-*`. `propose_teams.py` imports it.
- [ ] 1.3 `sync_squads` upserts entries by `(team, season, listed_name)`. Each entry gets its position, its nationality (the team's country for national teams, the mapped `(XXX)` code for clubs, and an unknown code fails) and its shirt number. A new entry gets a provisional player. The re-scoped listing still follows its `external_ref` key. Entries the source dropped are deleted.
- [ ] 1.4 Tests: entry upsert, club nationality from the code, unknown code fails, re-scoped spelling keeps the entry.

## 2. Identity pass

- [ ] 2.1 `seeds/players.yaml` (empty `same`/`distinct` plus the Schmaus `same`) and its pydantic loader. An override naming a missing entry fails the sync.
- [ ] 2.2 `football_api/people.py`: `fold`, the grouping rule (dob, nationality fallback, ambiguity, no two entries of one team-season) and the overrides, as a pure function over role-agnostic person entries, so a coaching role can feed it later. Unit tests cover every spec scenario: Ronaldo, Danilo, Van de Kerkhof, Modric/Modrić, Puskas, Schmaus, and order independence.
- [ ] 2.3 UUID assignment (majority, oldest on a tie, conflict resolution), repointing entries, goals, line-up entries, substitutions, cards and `external_ref` rows, writing aliases (flattening chains), deleting orphan players, and recomputing derived fields and `display_name`. Write only changed rows.
- [ ] 2.4 Run the pass at the end of `sync` (whole and competition-scoped), before verification, logging cross-competition joins without dob agreement.
- [ ] 2.5 DB tests: two syncs give an identical database; World Cup→Euro and Euro→World Cup orders give the same grouping; a merged-away UUID becomes an alias.

## 3. API

- [ ] 3.1 REST: `PlayerSquadOut`, `expand=squads` on `GET /v1/players/{id}` (and the list), alias fallback on `GET /v1/players/{id}`, and `players(competition_id)` returning each person once.
- [ ] 3.2 GraphQL: `Player.squads` with a DataLoader, and the alias fallback in `player(id:)`. Regenerate `schema.graphql` (`just graphql-schema`).
- [ ] 3.3 API tests: squads expand, alias lookup in REST and GraphQL, parity.

## 4. Data and docs

- [ ] 4.1 Run `just sync` locally. Check about 12,800 players, the spec examples, and review the logged joins. Add `same`/`distinct` overrides for any wrong or missed case found.
- [ ] 4.2 README: players are people (the rule, overrides, `squads`, aliases), and drop "Players are per team-season" from the known gaps. Note the breaking changes. Run mdformat.
- [ ] 4.3 `just test` and `just typecheck` pass. Open the implementation PR.

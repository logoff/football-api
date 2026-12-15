# Tasks

## 1. Reading squad articles

- [x] 1.1 `parse_squad_sections(html)` in `ingestion/wikipedia.py`: sections by heading (two tables under one heading are one section), header footnotes dropped, rows (shirt, position, link text, linked title, `bday`, `Nation`), coach lines (`Head coach(es)`, `Coach`, `Manager`, caretaker labels) with flag links skipped. Fixture tests from pinned revisions: 1930 (no shirt numbers, two head coaches, flags), 2002 (footnoted header), 2019 Club World Cup (split tables, `Nation`), Euro 2024.
- [x] 1.2 Title → QID resolution in `WikipediaClient` (redirects, `pageprops`, 50 a request), cached per revision under `SOURCES_DIR` as `{revision}.qids.json`. Tests: second read sends no request; unreachable → the season's squads read fails.
- [x] 1.3 Seed: optional `squads.wikipedia: {title, revision}` in the pydantic model. The sync skip fingerprint includes it. `just wikipedia-pins --squads` prints the block and, given a season, diffs the annotations against the stored ones.

## 2. Matching and storage

- [x] 2.1 Alembic migration: `wikipedia_name`, `wikipedia_dob`, `wikidata_id` on `player_team_season`; `coach_team_season(person_id, team_id, season_id, ordinal, listed_name, role, wikidata_id)` keyed `(team_id, season_id, ordinal)`; the `coach_role` enum. Update `infra/models.py`.
- [x] 2.2 Section → team (unique best overlap, at least half the rows, one section per team; otherwise fail naming the section) and row → entry (the three strengths, unique best, each entry once), logging leftover rows and entries. Unit tests: Matthäus, Neuer (Euro, year only), the 1930 dob-only match, a section that matches no team, an ambiguous row.
- [x] 2.3 Write the annotations and coaching entries in the squads sync; clear an entry's annotations when its row goes away, and delete coaching ordinals a section no longer names.

## 3. Identity

- [x] 3.1 `people.py`: entries gain `qid` and a role; group by QID first, then the rule over effective dates with each QID group as one candidate, never joining two QID groups; coaching entries without a QID stay alone; overrides last, with `role: coach` in `seeds/players.yaml`. Unit tests for every spec scenario: Müller, Jan Olsson, Deschamps, `distinct` against a QID, order independence.
- [x] 3.2 Derived fields: Wikipedia `display_name` and `dob`, names nulled when they don't match the shown spelling, `external_ref(wikidata)` per person. Log QID-made merges the name rule wouldn't make, and dob conflicts.
- [x] 3.3 DB tests: two syncs give an identical database; a QID merge leaves an alias; the split keeps the majority UUID.

## 4. API

- [ ] 4.1 REST: `wikidata_id` on players, `wikipedia_name` on squads; `CoachOut` with `coaching`; `GET /v1/coaches` (team + season, or competition) and `GET /v1/coaches/{id}` with alias fallback; `coverage.coaches`.
- [ ] 4.2 GraphQL: `Coach`, `CoachingEntry`, `coach(id:)`, `coaches(…)`, `Season.coaches`, `Player.coach`, `Coach.player`, batched loaders. Regenerate `schema.graphql`.
- [ ] 4.3 API tests: coaches list and lookup, alias lookup, player ↔ coach links, REST/GraphQL parity.

## 5. Data and docs

- [ ] 5.1 Pin the 48 squads articles, one data PR per competition (World Cup, Club World Cup, Euro and Copa América). For each, run the sync, review the logged leftovers, QID merges and dob conflicts, and add overrides where needed.
- [ ] 5.2 README: Wikipedia squads in sources and licences (CC BY-SA), players (names, dates, QIDs), coaches, the dob choice, known gaps. Run mdformat.
- [ ] 5.3 `just test` and `just typecheck` pass.

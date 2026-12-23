# Design

## Context

The API reads through `queries.py`, shared by REST and GraphQL, and every filter is a UUID. Names live in `competition.name`, `team.name`, the openfootball team refs (`external_ref.source_id`), `person.display_name` and `full_name`, `player_team_season.listed_name` and `wikipedia_name`, and `coach_team_season.listed_name`. The database is PostgreSQL 18; the sync writes all data, and the API only reads.

## Goals / Non-Goals

**Goals:**

- Find a competition, team, player or coach from a name as a person would type it: any case, with or without accents, with a small typo, or only part of it (`ajax`, `van gaal`).
- Rank the likely one first, and give enough to tell namesakes apart.
- The same results through REST and GraphQL.

**Non-Goals:**

- Searching venues, matches or seasons. A season is found from its competition.
- New aliases beyond the names already stored (nicknames such as "the Old Lady").
- Full-text search or search across fields ("Ajax 1972").

## Decisions

### D1. A materialized view of names, rebuilt by the sync

`search_name` holds one row per entity and name, with the name folded for matching and the entity's display name, country, seasons and years. It is a materialized view, so its definition is the only code that builds it. The migration creates it populated, and `run_sync` refreshes it `CONCURRENTLY` once at the end, so API reads never wait for it. A refresh of 32,000 rows takes about 0.3 s. A unique index on `(kind, entity_id, matched)` allows the concurrent refresh.

Alternatives: a table that the sync writes as it goes (spreads search code through the sync), or querying the source tables on each request (an index on an expression needs an immutable `unaccent` wrapper, and the joins for seasons and years run on every query).

### D2. The names indexed

- **Competition:** its name.
- **Team:** its name, and every openfootball ref's `source_id` with a trailing ISO country code (` (ITA)`) removed. Other parentheses stay (`Darwen FC (1870-2009)`).
- **Player** (a person with a squad entry): display name, full name, and each entry's listed and Wikipedia names.
- **Coach** (a person with a coaching entry): display name, and each entry's listed name.

A person who played and coached is two entities: a player hit and a coach hit, as `/v1/players/{id}` and `/v1/coaches/{id}` are two resources with one UUID.

### D3. Matching: folded names and trigram word similarity

A name is folded as `lower(unaccent(name))`, and so is `q`. A name matches when `q <% name` holds: `pg_trgm`'s word similarity of `q` to the closest stretch of the name is at least 0.6, the extension's default. That matches `ajax` in `AFC Ajax`, `feyenord` in `Feyenoord`, and `atletico madrid` in `Atlético Madrid`. A GIN trigram index on the folded name serves `<%`. An entity's score is its best name's word similarity.

During a refresh PostgreSQL resolves names with only `pg_catalog` on the search path, so the view calls `public.unaccent('public.unaccent', …)`, naming its schema and dictionary.

### D4. Ranking: score, then seasons

Hits are ordered by score, highest first, then by the entity's number of seasons in the data, then by name and id. Many hits score 1.0 (`real` in every Real), and the club with more seasons is usually the one meant. Seasons are a competition's seasons, a team's team-seasons, a player's squad entries, or a coach's coaching entries.

### D5. A hit, with what tells namesakes apart

| Field                     | Meaning                                                               |
| ------------------------- | --------------------------------------------------------------------- |
| `kind`                    | `competition`, `team`, `player` or `coach`                            |
| `id`                      | the entity's UUID, for its own endpoint                               |
| `name`                    | its name: competition and team name, person's display name            |
| `matched_name`            | the name that matched, as stored (`Inter (ITA)` is stored as `Inter`) |
| `score`                   | the word similarity, 0.6 to 1, two decimals                           |
| `country`                 | the competition's or team's country, or the person's nationality      |
| `seasons`                 | as in D4                                                              |
| `first_year`, `last_year` | the first season's start year and the last one's end year             |

### D6. A short ranked list, not a page

Search returns at most `limit` hits (default 10, at most 50) with no cursor: a ranked list is read from the top, and a name that doesn't show in 50 hits needs a longer query. `q` is trimmed and must have 2 to 100 characters, refused as `query_too_short` or `query_too_long` through both APIs; fewer than 2 gives trigrams too weak to match. `kind` takes a comma-separated list, as `expand` does, and an unknown kind is refused as `invalid_expand` is.

### D7. GraphQL: the same hits, with the entity as `node`

`search(q: String!, kinds: [SearchKind!], first: Int): [SearchHit!]!` returns the same hits in the same order. `SearchHit` has D5's fields in camelCase, and `node`, a union of `Competition`, `Team`, `Player` and `Coach`, so one query can go from a name to the entity's seasons or squads. `SearchKind`'s values are written as in REST, in lower case, as `Coverage`'s are. `first` defaults to 10 and is at most 50, as REST's `limit`; the query cost counts it as a connection's `first`, with the lists' default of 50 when it isn't given.

## Risks / Trade-offs

- **Stale until the next sync:** the view shows the data as of the last sync, as the API does for every other read.
- **Extensions need the right privileges:** `unaccent` and `pg_trgm` are trusted, so a role with `CREATE` on the database can add them; a deployment whose migration role lacks that has to add them first.
- **Short and common names:** `ronaldo` matches several players; the country, seasons and years are what tell them apart, not the ranking.

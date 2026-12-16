# Design

## Context

See proposal.md. `RevisionStore.qids(pin, titles)` resolves titles live through the Wikipedia API, following redirects. It caches the result per revision as `SOURCES_DIR/wikipedia/<revision>.qids.json`. Season reads (boxes, grids, tables) and squads reads (`sync.py`) both go through it. A season's `wikipedia_qids` already takes priority: those titles are never looked up.

The local cache holds 1,679 revisions and 70,998 lookups, which come to 17,033 distinct titles. No title resolves to two QIDs across revisions.

## Decisions

### D1. One title → QID map for all pins

`seeds/wikipedia_qids.yaml` holds one sorted line per title, `"Title": Qn`, built from the cached lookups of the revisions pinned today. A title without a Wikidata item is stored as `null`, so it reads as checked rather than missing.

*Alternative:* one map per revision, committed. That would be 7.3 MB of mostly repeated lines. When a title means different things in different pins, the season seed's `wikipedia_qids` already says so for that season, and it keeps priority (spec: Teams resolved by Wikidata QID). Squads pins have no such override, and none needs one today. One can be added if a conflict appears.

### D2. Missing titles fail; a command fills them

The sync never looks a pinned title up. A missing title fails the season, and the error names the command to run. `just wikipedia-qids` reads every pinned revision (season and squads, from the HTML cache or Wikipedia) and collects the titles they link that the map lacks. It looks those up live and writes them in sorted order. It never changes an entry that already exists: correcting an entry is an edit by hand, reviewed in a PR. `just wikipedia-pins` prints a reminder when a new pin links titles that aren't in the map.

*Alternative:* look the title up live and warn. That reproduces the bug this change fixes, because a season's meaning would again depend on when it was synced.

### D3. The skip check covers only the season's own titles

Each successful sync stores the titles the season's pinned revisions linked, in a new `season_check.linked_titles` column (JSONB, sorted list). The season's fingerprint adds the map's QIDs for those titles. On the next run, the fingerprint is computed from the stored list, so no HTML has to be parsed to decide whether the season is unchanged. A season with no stored list (never synced, or synced before this change) is synced.

*Alternative:* hash the whole file, like `seeds/teams.yaml`. Every new pin adds titles, so every new pin would re-sync all 1,700 seasons, about 90 minutes in CI. *Alternative:* parse every pinned revision on every run to find its titles. That reads 645 MB of HTML on a run that otherwise does nothing.

### D4. The per-revision `.qids.json` cache goes away

`RevisionStore` keeps caching HTML only. Old `*.qids.json` files are left on disk and ignored; `SOURCES_DIR` is a cache and can be emptied.

### D5. Verification stays live

`verification.py` resolves the titles of today's articles to compare against today's Wikipedia. That lookup is correct, and it doesn't use the map.

## Risks / Trade-offs

- [The local cache could hold a lookup made after an article moved] → No title in it has two QIDs. Building the file also runs every Wikipedia season and squads read against it from an empty database, and the result must match the last successful CI run: 1,682 seasons and the same verification report, apart from the six Limerick seasons, which now sync.
- \[540 KB seed, larger than `seeds/competitions.yaml`\] → One line per title, sorted, so diffs stay one line per new title.
- [Migration adds a column] → It is nullable. The first sync after it re-syncs every Wikipedia season once, because none has a stored title list. The code change re-syncs everything anyway.

## Migration Plan

Alembic migration adds `season_check.linked_titles`. Rollback is the downgrade plus the previous code. The seed file is inert without the code.

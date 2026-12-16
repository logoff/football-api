# Proposal

## Why

A pinned Wikipedia revision fixes the text of a season but not what its links mean. The title → QID lookup of the club and player articles a pinned revision links is done live, and cached only under `SOURCES_DIR`, which the CI full sync starts empty.

On 2026-12-15 the English Wikipedia article `Limerick F.C.` was moved to `Limerick F.C. (1937–2020)`, and `Limerick F.C.` became a disambiguation page with its own item (Q142603751). The six pinned European seasons that link `Limerick F.C.` or `Limerick United F.C.` then failed in CI with `unknown team 'Limerick F.C. (Q142603751)'`. The current articles had already been fixed, but the pinned revisions still link the old title, so they can never resolve again. Any club or player article that is moved, split or turned into a disambiguation page can break a pinned season in the same way.

## What Changes

- **Frozen lookups:** a committed seed, `seeds/wikipedia_qids.yaml`, maps every article title that a pinned revision links to its QID. This covers season pins and squads pins. The sync reads QIDs only from this file, so a pinned season no longer depends on what Wikipedia says today.
- **Missing title:** a pinned revision linking a title that isn't in the file fails the season, naming the title. `just wikipedia-qids` fills the file with the live QIDs of the missing titles.
- **Season overrides:** a season's `wikipedia_qids` keeps priority over the file, for a title that means something different in that season.
- **Initial content:** the file is built from the lookups cached before 2026-12-15, for the revisions pinned today: about 17,000 titles, 540 KB, with no title resolving to two QIDs. `Limerick F.C.` resolves to Q1552212 again.
- **Cache:** the per-revision `*.qids.json` files under `SOURCES_DIR` are no longer written or read. The revision HTML stays cached.
- **Unchanged:** verification keeps looking titles up live, because it compares against today's Wikipedia.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: linked titles resolve from the seed instead of a live lookup, for match boxes, grids, tables and squads articles. The QIDs the seed gives for a season's titles are among the inputs that decide whether the season is unchanged, so a new title re-syncs only the season that needs it.

## Impact

- **Code:** `ingestion/wikipedia_season.py` (`RevisionStore.qids`), `sync.py` (squads), `season_check.py` (fingerprint), the sync record (the titles each season linked), the seed loader, a `just wikipedia-qids` recipe and the pin tool's hints.
- **Seeds:** new `seeds/wikipedia_qids.yaml`, about 540 KB.
- **Data:** none. A full sync stores the same data as the last successful one. The six Limerick seasons sync again.
- **CI:** the full sync no longer looks up QIDs for pinned seasons, so it sends about 1,700 fewer Wikipedia requests.

# Proposal

## Why

The Football League First Division, Serie A, Ligue 1 and the Bundesliga come from one Wikipedia alone: 292 seasons whose scores no second source has checked. Pairing La Liga with Russian Wikipedia found 28 differing scores and a club linked to the wrong item, and the same kind of errors can sit in these leagues unseen.

## What Changes

- **`just cross-check`:** reads each league season listed in a new seed, `seeds/cross_checks.yaml`, as the sync does and from a second Wikipedia's results grid, and lists every score they give differently. Report only; the sync never reads that seed.
- **Second Wikipedias pinned:** English for Serie A and the Bundesliga, Russian (French for 8 seasons) for Ligue 1, Ukrainian for the First Division.
- **The report** in `docs/cross-check.md`: 92,590 matches paired, 120 scores differ.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: the cross-check against a second Wikipedia, and how it pairs clubs the other page gives otherwise.

## Impact

- **Code:** `football_api.cross_check`, its seed model, the `cross-check` recipe; `just wikipedia-qids` also records the cross-check grids' clubs; `parse_dated_grids` can leave tooltips unread.
- **Seeds:** `seeds/cross_checks.yaml` (312 pages); their clubs in the title seed.
- **Data:** none.
- **Docs:** `docs/cross-check.md` and a README paragraph.

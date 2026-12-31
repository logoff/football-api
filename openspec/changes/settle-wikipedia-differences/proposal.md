# Proposal

## Why

The cross-check (cross-check-wikipedia-seasons) found 120 scores a second Wikipedia gives otherwise in Serie A, Ligue 1 and the First Division, and pairing La Liga with Russian Wikipedia found 28 more. Without a third source the stored score stays, right or wrong.

## What Changes

- **Corrections:** a league season's `wikipedia_corrections` names a second Wikipedia page and, for each match, the score its own pages give and the score that page gives; the sync takes the page's score and credits the page.
- **121 scores corrected** where RSSSF gives the other Wikipedia's score: 95 in Ligue 1, 5 in Serie A, 21 in La Liga, which are then dated from Russian Wikipedia too.
- **RSSSF as evidence only:** no data is taken from it; each correction names the RSSSF page.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: score corrections from a second Wikipedia page.

## Impact

- **Code:** `Corrections` in the seeds, applied in `read_grid_season` before dating; the page among the season's pins.
- **Seeds:** `wikipedia_corrections` on 37 seasons.
- **Data:** 121 scores change; Ligue 1 1938-39's table now matches RSSSF's; La Liga's undated matches go from 4,984 to 4,963.
- **Docs:** README coverage and sources; `docs/cross-check.md` rerun, 20 differences left.

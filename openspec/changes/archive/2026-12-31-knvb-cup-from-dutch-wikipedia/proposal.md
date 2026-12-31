# Proposal

## Why

The KNVB Cup comes from English Wikipedia, whose articles give most seasons from 1970-71 to 2006-07 only as their final, and none from 1903-04 to 1968-69: 59 seasons with 873 matches. Dutch Wikipedia gives most seasons from 1935-36 as results tables, a row per match with its date and each goal with the running score, and from 2012-13 as match boxes: about 6,900 matches.

## What Changes

- **Dutch tables and boxes:** results tables headed `Datum | Wedstrijd | Uitslag | Scoreverloop` read as one match per row, with goals from the running score, and Dutch footballboxes, under Dutch round names.
- **Rounds with a club without a link** are left out in Dutch pages as in French and Portuguese ones.
- **47 KNVB Cup seasons from Dutch Wikipedia**, 16 of which English Wikipedia has no article for; seasons whose Dutch rounds don't check stay on English Wikipedia.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Dutch cup tables and boxes; rounds with a club without a link also in Dutch pages.
- `catalog`: the KNVB Cup seasons that come from Dutch Wikipedia.

## Impact

- **Code:** the Dutch cup reader and its dispatch in the box season.
- **Seeds:** 47 KNVB Cup seasons pinned on `nl`, 16 of them new; 270 new clubs in `teams.yaml`, 2 named by a title only, and no title keys on existing clubs; about 5,900 Dutch titles in the title seed.
- **Data:** the KNVB Cup goes from 60 seasons with 982 matches to 76 with 3,454; the Dutch seasons hold 3,096 matches with 9,745 goals.
- **Docs:** README coverage and sources.

# Proposal

## Why

Early Copa América and Africa Cup of Nations squads come from Wikipedia squads articles alone, and many of their rows give only a name: no linked article (QID) and no date of birth. The identity rule needs a QID or a birth year to join entries, so each such row is a person of its own. A player listed in three editions shows up as three players. There are 674 such entries in the Copa América and 863 in the AFCON.

A prototype on 2026-12-16 joined each such entry to the other entries of its team with the same folded name within a few years. It joined 451 entries, about the same whether the window was 6 years (447) or 40 (456). No entry had two candidate people with a year or QID, and the samples read as the same player: Chile's Manuel Ramírez in 1922 and 1926, Ecuador's Ernesto Cevallos in 1939, 1941 and 1942, and Paraguay's Roque Centurión in 1923 between his linked 1922 and 1924 entries.

## What Changes

The identity rule gains one step after grouping by QID and by name, birth year and date of birth. An entry with neither a QID nor a birth year joins the person of its team's other entries with its folded name within 10 years, when they are one person, or when all of them lack a year and a QID too. Two people with a year or QID there leave it its own, and a person still never plays twice in one season.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: the Player identity requirement gains the step for year-less entries.

## Impact

- **Code:** `people.py` (`join_yearless`, called at the end of `group_people`), with unit tests.
- **Data:** 256 fewer people locally. Goals and events of the joined entries follow their person, as for any merge, and merged UUIDs stay as aliases.
- **Docs:** README (the identity rule and the known gap).

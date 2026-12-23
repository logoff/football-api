# Proposal

## Why

Dutch Wikipedia's Eredivisie match boxes give more than the reader takes. Every `{{Footballbox2}}` names its stadium, linked to its article, and its city. In 2010-11 to 2017-18 the scorer lines also carry each sending-off as `{{rode kaart|…}}`. eredivisie-from-dutch-wikipedia left both out, because venues would have to be matched by name. A spike on 2026-12-23 over the twelve pinned seasons found:

- **Stadiums:** all but two of 3,697 boxes name one, and every link resolves to a Wikidata item: 42 grounds. One ground goes by several names, from sponsors (Kyocera Stadion and Cars Jeans Stadion in Den Haag), from spelling (`IJsseldelta Stadion`, `IJsseldeltastadion`), or from a nickname (`De Kuip` for Stadion Feijenoord). One cell has stray text after its link.
- **Sendings-off:** 516 in 2010-11 to 2017-18, written like English Wikipedia's `{{sent off}}`: `{{rode kaart|0|79}}` a red card, `{{rode kaart|2|48|68}}` a second yellow at 68 after a booking at 48, `{{rode kaart|1|30|80}}` a booking and a red. Other bookings aren't listed. The 1950s and 1999-00 pages list none.

## What Changes

- **Venues from the boxes:** a box season's match takes the venue its `stadium` links, identified by the article's Wikidata QID, stored in `external_ref`. One ground is one venue across seasons and names. Its name and city come from a new seed, `seeds/venues.yaml`, keyed by QID: the name the most recent pinned season gives it. A linked stadium missing from the seed fails the season.
- **Sendings-off from the boxes:** each `{{rode kaart}}` is a card of the scorer line's player, side and minute, read as `{{sent off}}` is. A season keeps them only when its boxes list every match's scorers, as for scorers, so 2010-11 to 2017-18.
- **A third `cards` coverage, `dismissals`:** only sendings-off are listed, each with the booking that led to a second yellow. A match without cards in such a season had no player sent off. Its own enum, so the other coverages keep `full` and `none`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: venues and sendings-off from box leagues.
- `catalog`: venues identified by Wikidata QID, named from a seed.
- `match-events`: `dismissals` coverage.
- `matches`: `cards` coverage takes three values.

## Impact

- **Code:** the box parser reads `stadium`, `location` and `{{rode kaart}}`; the box reader resolves the stadium's QID and passes venue and cards on; sync upserts venues by QID and stores cards from the match's own source when there is no events file; the `cards` coverage enum.
- **Migration:** a `card_coverage` enum for `season.cards_coverage`, adding `dismissals`.
- **Seeds:** `seeds/venues.yaml` with 42 grounds; their titles added to `seeds/wikipedia_qids.yaml`.
- **Data:** 3,674 Eredivisie matches gain a venue; 2010-11 to 2017-18 gain 516 sendings-off and the 227 bookings before them, with `cards: dismissals`. No score, date, club or match count changes.
- **API:** `coverage.cards` may read `dismissals`; OpenAPI and GraphQL descriptions say so.
- **Docs:** README Eredivisie paragraph and coverage.
- **PRs:** this proposal, the venues, the sendings-off, the archive.

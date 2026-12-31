# Proposal

## Why

The Copa del Rey comes from English Wikipedia back to 1903, and most of its seasons give only the late rounds or the final: of 113 editions, 3,275 of the 5,599 stored matches have no date. Spanish Wikipedia boxes every match of 43 editions in `{{Partidos}}`, 7,217 boxes in all, nearly all dated, and some with scorers (1943, and late rounds from 2004-05).

Two things stop those editions from moving:

- **The reader:** the box reader takes Italian Wikipedia's `{{Incontro di club}}` only.
- **Clubs without an item:** 87 club titles the Spanish boxes link have no Wikidata item. Most are red links to small clubs that played one or two early rounds (Club Deportivo Larramendi, Iliturgi CF). A few are red links to a club that has an item under another title (Melilla Club de Fútbol is Melilla CF, Q109727833). Every Wikipedia team today needs a QID, and a round is kept only when every club in it has one, so 26 of the 43 editions fail.

## What Changes

- **Spanish match boxes:** `{{Partidos}}` read like the Italian boxes, with Spanish round names, date forms, extra time, shoot-outs and scorers.
- **English pages fill gaps:** in a box season, an English page only gives the rounds the local pages don't have (a final the Spanish article leaves out).
- **Teams named by a Wikipedia title:** a team in `teams.yaml` may list title-map keys (`[es] Club Deportivo Larramendi`) that the title seed records without an item. A box linking one of them is that team. A team with a QID uses this for a red link that names it; a team with neither a QID nor an openfootball spelling is identified by its keys alone.
- **35 Copa del Rey editions from Spanish Wikipedia**, with their clubs. The other 8 the Spanish boxes cover have a tie that can't be checked (a winner missing from the next round, a box without its result or linking the wrong club) and stay on English Wikipedia.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Spanish cup boxes; English pages filling a box season's missing rounds; teams resolved by a Wikipedia title.
- `catalog`: the Copa del Rey seasons that come from Spanish Wikipedia; teams that have no Wikidata item.

## Impact

- **Code:** the Spanish box reader; the box season's English fill; `wikipedia` keys in the team seed, sync identity and lookups (box reader, verification).
- **Seeds:** 35 editions pinned on `es`; 229 new clubs in `teams.yaml`, 32 of them identified by a title only, and 33 red-link titles on clubs that have an item; about 1,300 Spanish titles in the title seed.
- **Data:** a few thousand more Copa del Rey matches, most of them dated; teams without a Wikidata item appear in the API with `wikidata` null.
- **Docs:** README coverage and sources; the catalog's rule that a round needs every club's item.

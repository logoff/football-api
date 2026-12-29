# Proposal

## Why

The two classic European club cups outside UEFA's records are missing. The Inter-Cities Fairs Cup (1955–1971) preceded the UEFA Cup, and the Mitropa Cup (1927–1992) was the first international club cup, between the clubs of Central Europe. The Cup Winners' Cup change left the Fairs Cup out of the UEFA Cup's history because UEFA doesn't count it as one of its competitions; it can still be a competition of its own.

A spike on 2026-12-29 read every season article English Wikipedia has with the reader sync uses:

- **Fairs Cup:** all 13 editions, 1955–58 to 1970–71. The match boxes, all dated, give 798 matches; the results tables add the 232 they don't box, for 1,030.
- **Mitropa Cup:** 26 editions have an article (1927–1940, 1955–1970–71 with gaps, 1992). Most box only the final and give the other rounds as results tables without dates: 516 matches, 91 dated. The 1971–72 to 1991 editions have no article. German Wikipedia's are shorter and mostly prose, so they don't fill the gap.

## What Changes

- **Inter-Cities Fairs Cup, 1955-58 to 1970-71**, as a new competition: `CLUB`, `CONTINENTAL`, `TOURNAMENT`, Wikidata Q245375, from the match boxes and results tables of the pinned season articles.
- **Mitropa Cup, the 26 editions with an article**, as a new competition: `CLUB`, `CONTINENTAL`, `TOURNAMENT`, Q330558, the same way. 1960, played for points by country with no knockout, has no round headings and is left out. 1967-68's article gives only the final.
- **City selections.** The early Fairs Cup was played by city XIs, and the articles link their city (`Leipzig`, `Basel`, `Zagreb`). Each season's `wikipedia_qids` gives those links the item of the city XI (Leipzig XI, Basel XI, and so on), and gives the plain mislinks (`Valencia`, `Arsenal`, `Anderlecht` to the place, `Panathinaikos` to the multi-sports club) the football club's item. The 1955–58 `Barcelona XI` is FC Barcelona, as the article notes.
- **A box under a leg sub-heading is its table row.** The Mitropa finals are a two-leg row under `Finals` and boxes under `Finals / 1st leg` and `Finals / 2nd leg`. The reader matched table rows to boxes by the round's whole label, so those finals were stored twice. A trailing leg sub-heading now doesn't count.
- **Data:** 37 clubs and city XIs are added to `seeds/teams.yaml`, and their titles to `seeds/wikipedia_qids.yaml`.
- **Not verified:** Wikipedia is these seasons' source, so it can't also be their check.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `catalog`: the Fairs Cup and the Mitropa Cup join the in-scope competitions.
- `ingestion`: a table row matches a box of its round under a leg sub-heading.

## Impact

- **Code:** `wikipedia_season.py` (the table row's box), tests.
- **Seeds:** 2 competitions and 39 seasons with pins in `competitions.yaml`, 37 teams, the title seed.
- **Database:** no schema change; about 1,550 more matches.
- **Docs:** the README's coverage and sources, and the `openspec/config.yaml` context.
- **Load on Wikipedia:** 39 page revisions, fetched once and then cached.

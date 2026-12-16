# Proposal

## Why

The Eredivisie and the Primeira Liga went in with eredivisie-and-primeira-liga, but neither country has its cup yet. The user asked for the domestic cups of the two new leagues next: the KNVB Cup and the Taça de Portugal. openfootball/europe has one season of each (2024-25). The earlier seasons come from English Wikipedia, read like the big-league cups in domestic-cup-history-from-wikipedia: match boxes and results tables, each season from the earliest round where its bracket is complete.

A spike on 2026-12-16 read every season article English Wikipedia has for the two cups, at its current revision, with the existing reader:

| Cup              | Articles                | Read as is | Read after this change | Matches |
| ---------------- | ----------------------- | ---------: | ---------------------: | ------: |
| KNVB Cup         | 59 (1898-99 to 2023-24) |         53 |                     59 |     873 |
| Taça de Portugal | 51 (1938-39 to 2023-24) |         45 |                     51 |     957 |

English Wikipedia is thin for both cups:

- **KNVB Cup:** no articles for 1903-04 to 1968-69, and all but one of those for 1970-71 to 2006-07 give only the final.
- **Taça de Portugal:** no articles for 1946-47, 1948-49 to 1961-62, 1969-70 to 1981-82 and 1983-84 to 1989-90.

What there is goes in, and the README lists the gaps.

## What Changes

- **Cup round headings.** The reader didn't know three heading forms these articles use:

  - the KNVB Cup's `Main tournament`, which wraps the rounds after the qualifying rounds (2018-19 to 2020-21)
  - the early KNVB Cup's `District 3`, `District North` and `Southern District`
  - the Taça de Portugal's `Central Zone`, `Azores Zone` and `Série D`, which split a round by region

  Each is now read as part of its round, as `Northern section` already is. The 509 cup seasons already seeded read exactly as before.

- **KNVB Cup** (Q216858), a new competition:

  - The 59 seasons English Wikipedia has, 1898-99 to 2023-24, each from the earliest round where its bracket is complete and every club has a Wikidata item. 35 hold only the final.
  - 2024-25 from `europe/netherlands/2024-25_nlcup.txt`, whose two German-named qualifying rounds (`1. Vorrunde`, `2. Vorrunde`) are mapped to preliminary rounds.

- **Taça de Portugal** (Q29224), a new competition: the 51 seasons English Wikipedia has, 1938-39 to 2023-24, read the same way, then 2024-25 from `europe/portugal/2024-25_ptcup.txt`.

- **Teams:** about 240 new clubs, nearly all amateur. Most have a Wikidata item. 16 small clubs from the 2024-25 openfootball files have no Wikipedia article and are seeded by their openfootball name only. The 1960s Taça de Portugal seasons include clubs from Angola, Mozambique, Cape Verde and Guinea-Bissau, which are seeded with those countries.

- **Not verified:** Wikipedia is the source of these seasons. The bracket check is internal consistency, not verification. The 2024-25 seasons carry their Wikipedia article, so the nightly match verification compares them.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: cup round labels drop district, zone and series headings, and `Main tournament`.
- `catalog`: two new competitions and their seasons.

## Impact

- **Code:** `_CUP_WRAPPERS` and `_CUP_NOT_A_ROUND` in `wikipedia_season.py`, with tests.
- **Seeds:** two competitions in `competitions.yaml`, about 240 clubs in `teams.yaml`, and the linked titles in `wikipedia_qids.yaml`.
- **PRs:** this proposal, then the code, the KNVB Cup, the Taça de Portugal, then the archive.

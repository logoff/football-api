# Proposal

## Why

The Taça de Portugal comes from English Wikipedia, whose articles give only the last rounds: 51 seasons with 957 matches, and 17 to 33 matches a season from 2019-20 to 2022-23. Portuguese Wikipedia boxes every match of those seasons in `{{Footballbox collapsible}}` and `{{Footballbox}}`, dated and with scorers, from the first round: about 160 matches a season.

## What Changes

- **Portuguese match boxes:** both footballboxes read from the page, with their English or Portuguese parameters, Portuguese round names (`3.ª Eliminatória`, `III Eliminatória`, `Oitavos-de-Final`), date forms, extra time, shoot-outs and scorers. A walkover isn't a match; an empty box is a placeholder.
- **Rounds with a club without a link** are left out in a Portuguese page as in a French one, with every round before them; a club an interlanguage link (`{{ill}}`) names is one without a link here.
- **Five Taça seasons from Portuguese Wikipedia**, 2019-20 to 2023-24, with their clubs, lucky losers (`wikipedia_readmitted`) and two rounds left out for source errors.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Portuguese cup boxes; rounds with a club without a link also in Portuguese pages.
- `catalog`: the Taça de Portugal seasons that come from Portuguese Wikipedia.

## Impact

- **Code:** the Portuguese box reader and its dispatch in the box season.
- **Seeds:** 5 Taça seasons pinned on `pt`; 141 new clubs in `teams.yaml`, 94 of them named by a title only, and title keys on 5 existing clubs; about 1,000 Portuguese titles in the title seed.
- **Data:** the Taça de Portugal goes from 1,068 matches to 1,437; the Portuguese seasons hold 485 matches with 1,191 goals.
- **Docs:** README coverage and sources.

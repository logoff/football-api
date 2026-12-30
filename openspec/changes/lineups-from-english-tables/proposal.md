# Proposal

## Why

The nightly events check reports 236 Africa Cup of Nations matches from 2013 to 2025 as `SOURCE_BEHIND`: English Wikipedia's pinned pages have their line-up tables, and the API stores no line-ups for them. Their line-ups come from German Wikipedia's `{{Fußball Gruppenspiel}}` templates (more-lineups-from-german-wikipedia), and German Wikipedia has templates only for the final from 2015 on, apart from 2023 and 13 matches of 2013.

English tables were left aside because they give a change only as two minutes, one on each player, so they can't always say who replaced whom. They do give every starter, every substitute who came on, the captain and the cards, and most changes before 2021 pair one to one by minute.

## What Changes

- **English tables fill the gaps.** A season whose `lineups_wikipedia` sets `tables: true` also reads the line-up tables of its own pinned English pages, for the matches no German template gives. A template still decides any match it gives.
- **What a table stores.** Starters (with the captain, no formation line), the substitutes who came on, and the cards. A side whose every change pairs one player off with one on at the same minute stores its substitutions; a side with two changes in one minute, or a change without its other half, stores none, as a German template that doesn't pair stores none.
- **Coverage and credit.** Lineups `full` when every played match has them; `substitutions` is `partial` when a side kept none. The season's `also` for `lineups` lists the English pages too.
- **Seed.** AFCON 2013, 2015, 2017, 2019, 2021, 2023 and 2025 set `tables: true`.

Locally the seven seasons go from 68 matches with line-ups to all 304; the events check's `SOURCE_BEHIND` goes from 236 to 0. Substitutions pair in most tables up to 2019 (24 to 43 a season), in 5 of 52 in 2021 and none in 2025.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: line-up pages may add the season's English line-up tables.

## Impact

- `src/football_api/ingestion/table_lineups.py` (new), `src/football_api/ingestion/wikipedia.py` (`LineupRow.captain`), `src/football_api/ingestion/lineup_templates.py` (`TemplateStarter.line` optional), `src/football_api/ingestion/seeds.py` (`LineupPages.tables`), `src/football_api/sync.py`, `src/football_api/api/schemas.py` (coverage descriptions), `README.md`, `seeds/competitions.yaml`, tests.
- For these matches the events check compares the tables with themselves, so their `VERIFIED` says little.

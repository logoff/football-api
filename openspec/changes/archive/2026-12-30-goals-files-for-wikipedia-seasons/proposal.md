# Proposal

## Why

The Bundesliga before 2020-21 stores no scorers: openfootball's season files give results only, and its OpenLigaDB conversions (`deutschland/openliga/…`, read since league-goals-from-openliga) start at 2020-21. OpenLigaDB has scorers from 2009-10 on. Converted with the same `openliga` tool, the eleven seasons 2009-10 to 2019-20 are proposed upstream in openfootball/deutschland#19, so the API keeps reading openfootball files.

Two things stop the sync from reading them. 2009-10 is read from Italian Wikipedia (for its dates), and a Wikipedia season can't name a `goals` file. And a match the two sources date differently, a rescheduled one, fails the season.

## What Changes

- **A Wikipedia season may name a `goals` file.** Its matches still come from its pinned pages; its scorers come from the file, matched by teams.
- **A rescheduled match pairs by its teams.** A `goals` file match whose day matches no match of the season pairs with the season's one match of the same home and away team, if there is exactly one. A played match with neither still fails the season.
- **The file is credited.** A Wikipedia season whose matches took goals from the file lists it in its source's `also`, part `scorers`, publisher `openfootball`, license `CC0-1.0`.
- **Seed.** Bundesliga 2009-10 to 2019-20 name their openliga files, once openfootball/deutschland#19 merges.

Locally the eleven seasons gain about 9,600 goals: 2011-12, 2012-13, 2017-18 and 2018-19 become `full`, and the rest `partial`, with between 1 and 57 matches whose goal lists don't add up (most of those in 2009-10 and 2010-11, the first seasons OpenLigaDB users recorded).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: an openliga `goals` file also serves a Wikipedia season, and a match dated differently pairs by its teams.
- `season-sources`: a Wikipedia season credits its `goals` file in `also`.

## Impact

- `src/football_api/ingestion/seeds.py`, `src/football_api/sync.py` (`add_openliga_goals`), `src/football_api/ingestion/wikipedia_season.py` (`also_sources`), `src/football_api/ingestion/openfootball/text_parser.py`, `seeds/competitions.yaml`, tests.
- Depends on openfootball/deutschland#19: until it merges, the eleven seasons' `goals` files don't exist and those seasons fail to sync, so the seed PR merges after it.

## Why

The 2025-26 seasons of the Premier League, La Liga, Serie A, Bundesliga and Ligue 1 have line-ups, substitutions, cards and goals for every match (about 54,000 line-up entries and 7,100 cards), but none of them is linked to a player: those seasons have no squads, and events link to people through the squad. Their names are also written without accents (`Ibrahima KONATE`, `Fabian SCHAER`). A client can't follow a player through the season, count their cards, or join their league goals to their World Cup ones.

## What Changes

- A season with an events file can take its squads from the line-ups: each club's squad is every player its line-ups, substitutions and cards name.
- Each club-season can pin its English Wikipedia season article (`2025–26 AFC Bournemouth season`). Player links in its squad and statistics sections annotate the entries they match by name, with the name as Wikipedia writes it and the article's Wikidata QID.
- An entry the article doesn't annotate takes the QID of the one person known by that name at the club, or anywhere within 10 years, as goals do (ingestion: Scorers by name).
- The identity pass then groups these entries with the same players' other entries; line-ups, substitutions, cards and goals link through the squad, as for tournaments.
- In those seasons a player who moves club mid-season has an entry at each club and is one person.
- `players` coverage gains `appeared`: the squad lists the players who appeared, not the registered squad.
- A `just club-season-pins` command writes the pins of a season's club articles.
- Seeds: the five leagues' 2025-26 seasons use squads from line-ups, with their club articles pinned.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: squads from line-ups, annotated by club season articles and known people.
- `catalog`: `players` coverage `appeared`.

## Impact

- `ingestion/seeds.py` (`SquadSource` style `lineups`, `clubs` pins), `sync.py` (`sync_squads`), a module for club articles, `people.py` (one entry per team-season where players move club).
- Migration: `players_coverage` gets its own enum with `appeared`; squad entries are unique by person, team and season.
- `seeds/competitions.yaml`: about 90 pinned club articles; `seeds/wikipedia_qids.yaml` grows by their linked titles.
- A spike on the local database: of 2,839 distinct line-up names, 1,852 match exactly one player link of their club's article (91% of entries), 8 match several, 282 none, and 697 are of clubs without a usable article (about 23 clubs); known people link about half of those left.

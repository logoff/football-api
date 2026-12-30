# Proposal

## Why

Of the 93,179 goals deployed, 4,922 link to no player. About 1,300 are goals of league and cup seasons without squads by players nobody else knows (`V. Grifo`, 49 Bundesliga goals; `Marvin Ducksch`, 28; `J. Bellingham`, 12): the name pass links a goal only to a person a squad or an article already knows. So their tallies split by spelling and their goals have no player to look up.

The same audit found the API answering 404 for a player of goals alone: `GET /v1/players/{id}` and GraphQL `player(id:)` serve only people with a squad entry, though the catalog spec says "a player no squad lists is a person of their goals alone", and search and the scorers tables hand out those ids. That's 11,063 people deployed.

And two small identity errors:

- One Wikidata item on two players: the 2019 Club World Cup squads article links Hienghène's Geordy Gony and Brice Dahité to articles of one item (Q16156133), and both entries keep it.
- One player in two: Auckland City's `Alfred Rogers` (2015, 2016) and `Alfie Rogers` (2017 on), `Matthew`/`Matt Ellis` and `Joseph`/`Joe Lee` are two people each. The squad files spell the given name differently; Wikipedia writes one name and one date of birth.

## What Changes

- **People of scorer names alone.** After the name steps, an unlinked name of two or more words is a person: one per club and folded name, within 10 years, with the club's abbreviation of it when it abbreviates only that name. Several clubs' people of one full name join when their years follow one another and the source abbreviates the name somewhere, which shows its first word is a given name. Surnames alone stay names. These people are marked (`external_ref` source `scorer_name`), keep their UUIDs across syncs, and are retired (as aliases of whoever takes their goals) when a squad or article later names them.
- **Players of goals alone are served.** `GET /v1/players/{id}` and GraphQL `player(id:)` answer for a person with goals and no squads, with empty `squads`.
- **A QID of two titles in one squad is no player's.** Like a QID of two teams' rows; one title twice in a squad keeps the existing behaviour.
- **One Wikipedia name and date of birth at one team is one person,** unless the QIDs differ or the entries share a season.

Locally: 1,827 goals gain a player (777 people, 5 of them across clubs); Auckland City's three pairs merge, and nothing else in the database does; Gony and Dahité lose the shared QID.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: people of scorer names alone; a QID of two titles in a squad; one Wikipedia name and date of birth.
- `catalog`: players of goals alone are served.

## Impact

- `src/football_api/scorer_names.py`, `src/football_api/people.py`, `src/football_api/ingestion/wikipedia_squads.py`, `src/football_api/api/v1.py`, `src/football_api/api/queries.py`, `src/football_api/api/graphql/schema.py`, `src/football_api/sync.py` (log line), `README.md`, tests.
- No migration: the marks are `external_ref` rows, the people ordinary `person` rows.
- Search lists the new people (it already lists every scorer), and tallies by player count their spellings together.

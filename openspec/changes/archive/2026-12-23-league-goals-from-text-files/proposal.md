## Why

The 2025-26 seasons of the Premier League, La Liga, Bundesliga, Serie A and Ligue 1 list their scorers in openfootball's text files, but the football.json mirrors give results only. The sync prefers a mirror that is current, so it reads those seasons from the JSON and drops their 3,981 goals: four of the five seasons have no scorers in the API. Ligue 1's 863 goals are there only because its mirror happened to be behind.

## What Changes

- A JSON mirror counts as current only when it has the goals the text file lists. A season whose text file lists goals and whose mirror has none is read from the text file, with its scorers. Their names have the capitals title-cased (`Virgil VAN DIJK` → `Virgil Van Dijk`), as the World Cup files' have.
- Fix: the identity pass failed on a person of goals alone that goals still pointed at after their QID was cleared. Those goals now keep the person's name and lose the link.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Open Football JSON path: a mirror without the text file's goals isn't current.

## Impact

- `json_reader.is_current`; one test.
- Premier League, La Liga, Bundesliga and Serie A 2025-26 gain about 3,980 goals and scorer coverage `full`; their scorers are names only (no squads), grouped by name and team.

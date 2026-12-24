## Why

Goals of seasons without squads are names only, as their source writes them. OpenLigaDB writes most scorers as an initial and surname (`H. Kane`), openfootball's 2025-26 league files in full (`Harry Kane`), so one player splits in two in a tally: Kane has 60 Bundesliga goals as `H. Kane` and 36 as `Harry Kane`, and neither line is the person with his World Cup and Champions League goals. Locally, 13,773 goals are unlinked; 152 of the top 200 Bundesliga scorers are abbreviated names.

## What Changes

- After the identity pass, a name pass links each goal of a team-season without a squad to a person by the scorer's name, in steps where each must find exactly one: a person known at the scoring club within ten years, then a person known anywhere within ten years (for names of two or more words), and otherwise an abbreviated name takes the club's one full spelling within ten years (`H. Kane` → `Harry Kane`), so the tally counts them together.
- A person is "known" by a squad entry or a goal linked by squad or QID, never by a goal this pass linked, so the result doesn't depend on earlier runs.
- Each goal keeps the name its source wrote in a new column; the pass derives the link from it, and an unchanged run changes no goal.
- A person merged into another takes their goals in every season, so a goal linked by name follows the merge.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Scorers by name (new requirement), People of goals (merged person's goals).
- `matches`: Goal scorers (the scoring player of a goal of a team-season without a squad; the source spelling).

## Impact

- `people.py`: a name pass run by the sync after `assign_people`; `sync_goals` writes the source spelling.
- Migration: `goal.scorer_listed_name`, filled from `scorer_name` for unlinked goals.
- README player-links and openliga notes; no API shape change. Locally about 6,800 of the 13,773 unlinked goals link to a person or join a full spelling.

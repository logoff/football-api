## 1. Source spelling

- [x] 1.1 Migration: `goal.scorer_listed_name`, filled from `scorer_name` for goals without a player
- [x] 1.2 `sync_goals` writes the source spelling for every goal that names a scorer

## 2. Name pass

- [x] 2.1 Load the goals it decides (no QID, scoring team-season without squad entries) and the known people by club and year (squad entries, goals linked by squad or QID)
- [x] 2.2 Steps: club person, any person for two or more words, club full spelling for an abbreviated name; ties keep the source name
- [x] 2.3 Write only the goals whose link or name changes; run after `assign_people` in the sync and log the counts
- [x] 2.4 A person merged into another passes their goals in every season

## 3. Tests and docs

- [x] 3.1 Unit tests of the steps; database test of the pass: links, full spelling, ties, no feedback, unchanged run, merge
- [x] 3.2 README player links and openliga note
- [x] 3.3 Run the pass on the local database synced from main; compare tallies

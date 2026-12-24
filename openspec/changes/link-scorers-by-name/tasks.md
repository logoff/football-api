## 1. Source spelling

- [ ] 1.1 Migration: `goal.scorer_listed_name`, filled from `scorer_name` for goals without a player
- [ ] 1.2 `sync_goals` writes the source spelling for every goal that names a scorer

## 2. Name pass

- [ ] 2.1 Load the goals it decides (no QID, scoring team-season without squad entries) and the known people by club and year (squad entries, goals linked by squad or QID)
- [ ] 2.2 Steps: club person, any person for two or more words, club full spelling for an abbreviated name; ties keep the source name
- [ ] 2.3 Write only the goals whose link or name changes; run after `assign_people` in the sync and log the counts
- [ ] 2.4 A person merged into another passes their goals in every season

## 3. Tests and docs

- [ ] 3.1 Unit tests of the steps; database test of the pass: links, full spelling, ties, no feedback, unchanged run, merge
- [ ] 3.2 README player links and openliga note
- [ ] 3.3 Full local sync; compare tallies with main

# Tasks

## 1. Code

- [x] 1.1 Load and write `seeds/wikidata_names.yaml` line by line (D2). Verify with tests: round trip, a malformed QID, names without a Latin letter dropped.
- [x] 1.2 Score an equal shirt number with a name word of the row's item as 1 (D1), and pass the item names from `annotate_squads`. Verify with tests: Hugo Leonardo ↔ Léo Silva, the swapped Sharifis, an item the seed lacks.
- [x] 1.3 Fold the item names into `with_titles` (D3). Verify with a test: a new names entry changes only the fingerprint of the season that links its item.
- [x] 1.4 Add the `wikidata_names` tool and `just wikidata-names` (D4). Verify with a test against a stub Wikidata: only unmatched-shirt rows' items are asked for, existing entries stay.

## 2. Integration

- [x] 2.1 Sync the competitions with squads articles locally, run `just wikidata-names`, sync again, and compare the annotated entries with the 27 expected (26 locally: two were already annotated, plus Kaku ↔ Alejandro Romero Gamarra; 2018 Club World Cup goals 6/6 verified). Verify that `just typecheck`, `just test` and `openspec validate pair-squad-rows-by-wikidata-names --strict` pass.

## Workflow follow-up

- Proposal PR, then code + seed PR, then archive PR, as one gh stack.
- After the deploy's nightly, check that the 2018 Kashima goals line is `GONE` and remove it from the infra repo's `known-mismatches.txt`.

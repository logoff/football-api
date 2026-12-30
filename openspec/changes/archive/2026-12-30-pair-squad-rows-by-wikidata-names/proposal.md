# Proposal

## Why

A pinned squads article's row annotates a squad entry when two facts agree: the name, the date of birth or the shirt number, with a second one. The Club World Cup squads articles give no dates of birth, so a player the two sources spell differently matches on the shirt number alone and stays without a Wikidata item. Kashima Antlers' no. 4 at the 2018 Club World Cup is `Hugo Leonardo` in the squad file and `Léo Silva` on Wikipedia. Without an item, the goals check can't pair his own goal against Guadalajara with Wikipedia's box, and the nightly of 2026-12-30 reported it as a new mismatch.

The row's article knows the other name: Léo Silva's item (Q1530829) has the alias `Hugo Leonardo Silva Serejo`. A shirt number alone isn't enough. In the 2000 Al-Nassr squad, Hadi Sharify and Mohammad Sharifi have each other's numbers in the two sources.

## What Changes

- **A shirt number and the item's names.** A row whose shirt number equals an entry's, and whose article's Wikidata item has a label or alias sharing a name word with the entry's name, matches that entry with the strength of a shirt number and a shared name word.
- **The names are seeded.** Item labels and aliases come from a new seed, `seeds/wikidata_names.yaml`, so the sync never asks Wikidata. A new `just wikidata-names` recipe adds the items of rows that only this rule could match, using the squad entries of a local sync. An item missing from the seed only leaves the rule unused.

Over the 144 pinned squads articles and the deployed entries, the rule annotates 27 more entries (20 at the Club World Cup, 6 at the World Cup, 1 at the Copa América), all the same players under another spelling or a nickname (`Sávio` ↔ `Savinho`, `Roland Aman` ↔ `Ronald Åhman`, `Ahmed Nabil` ↔ `Manga`). It changes no existing match, and it leaves both Sharifis unmatched.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: squad rows also match an entry by shirt number and the names of the row's Wikidata item, read from a new seed.

## Impact

- `src/football_api/ingestion/wikipedia_squads.py` (`match_strength`, `match_rows`), `src/football_api/sync.py` (`annotate_squads`), a new seed module and tool (`wikidata_names`), `seeds/wikidata_names.yaml`, `justfile`, tests.
- 27 squad entries gain a Wikipedia name and QID, so their people join the same person's other entries by item. The 2018 Club World Cup goals mismatch Kashima Antlers v CD Guadalajara goes, and its line in the infra repo's `known-mismatches.txt` turns `GONE` (to be removed there).

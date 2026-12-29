# Proposal

## Why

The nightly events check compares stored line-ups, substitutions and cards with Wikipedia's line-up tables. It pairs a stored player with a table row by name only, so a player the two sources name differently is reported twice: as a stored player not in Wikipedia's line-up, and as a Wikipedia player not in ours. The 1950 World Cup lists the Gonzalvo brothers as `GONZALVO II` and `GONZALVO III`; Wikipedia names them Josep and Marià Gonzalvo. Such pairs make up part of the 277 events mismatches the nightly reported on 2026-12-29, and they hide the real differences, so the events alert can't be turned on.

Both sides already know who each player is. A stored player's squad entry carries their Wikidata item, and a table row links the player's article, whose item the pinned title seed records.

## What Changes

- **Line-up rows keep the player's article.** Reading a line-up table records the article a row links for its player, apart from the card and substitution marks and the flag icons. A red link records none.
- **Pairing starts with the Wikidata item.** Within one side of one match, a stored player and a table row whose article has the same item as their squad entry are the same player, before any pairing by name, shirt number or spelling.
- **The pinned pages' player articles are seeded.** The title seed tool also collects the player articles of pinned line-up tables, so the check finds their items without asking Wikidata at sync time. Where an item is unknown the check pairs by name, as now, and says so.

Two fixes the local verified syncs turned up:

- **Substitution minutes written as a template.** German Wikipedia's 2021 and 2023 UEFA Super Cup templates write a change as `[[Édouard Mendy]] ({{Einwechslung|119}} [[Kepa]])`. The reader expected `(119. Kepa)`, so those two finals stored no substitutions. The template inside a starter's bracket now reads as its minute.
- **A garbled Wikidata answer skips the check.** The optional check that seeded items still exist crashed the sync when Wikidata's answer wasn't valid JSON; it handled only HTTP errors. Such an answer now skips the check, as an unreachable endpoint does.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `match-verification`: players are paired by Wikidata item before name.
- `match-events`: a German template's substitution minute may be written `{{Einwechslung|m}}` inside the bracket.
- `ingestion`: an unreadable Wikidata answer skips the Wikidata check.

## Impact

- `src/football_api/ingestion/wikipedia.py` (`LineupRow.article`), `src/football_api/events_check.py` (`pair_players`), `src/football_api/verification.py`, `src/football_api/wikipedia_qids.py`, `seeds/wikipedia_qids.yaml`, `src/football_api/ingestion/lineup_templates.py`, `src/football_api/ingestion/wikidata.py`, tests.
- The nightly report lists fewer events mismatches. The 2021 and 2023 Super Cup finals gain their substitutions; nothing else stored changes.

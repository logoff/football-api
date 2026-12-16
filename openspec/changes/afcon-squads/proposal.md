# Proposal

## Why

The Africa Cup of Nations has every edition from 1957 to 2025, but no squads or coaches. English Wikipedia has a squads article for each one, and euro-and-copa-america-squads made squads readable from those articles alone.

A spike on 2026-12-16 read the 35 articles at their current revisions:

- **Every article parses.** There are 9,530 rows and 433 coaches.
- **Early rows are often incomplete.** From 1996 nearly every row has a date of birth and a link. Up to the 1990s many rows have no shirt number, no date of birth (1,054) or no linked article (1,272).
- **Some headings use a country's name of the time.** These are United Arab Republic (Egypt, 1962–1970), Congo-Léopoldville and Congo-Kinshasa (DR Congo), Congo-Brazzaville (Congo), Upper Volta (Burkina Faso) and Cote d'Ivoire. They aren't the teams' names or spellings, so the seed's `sections` maps them.
- **One article links several teams' players to one item.** In 2000, four players of three teams link redirects back to the squads article itself, so they share its QID (Q286309). The identity pass keeps them apart, but one of them gets the list article's QID.

## What Changes

- **Reader:** a QID that rows of more than one section of a squads article link is no player's own, so those rows count as unlinked. This holds for squads read from the article alone and for squads it annotates. Two rows of one section sharing a QID stay as they are (Hienghène 2019).
- **Data:** the 35 editions pinned to their squads articles, with style `wikipedia` and `sections` for the old country names. The titles they link go into `seeds/wikipedia_qids.yaml`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: a QID linked from rows of two teams is no player's.
- `catalog`: player coverage for every Africa Cup of Nations.

## Impact

- **Code:** `ingestion/wikipedia_squads.py` and `sync.py`, with a test. No stored entry of another competition has a QID shared across teams, so nothing else changes.
- **Seeds:** `competitions.yaml`, `wikipedia_qids.yaml` (4,152 titles).
- **Data:** 9,530 squad entries and 433 coaching entries. People go from about 17,600 to about 22,700. The AFCON seasons have no goals or line-ups, so nothing else links to these players yet.
- **Docs:** README and the `openspec/config.yaml` context.

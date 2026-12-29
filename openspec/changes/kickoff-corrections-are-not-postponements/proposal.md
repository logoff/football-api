# Proposal

## Why

A match's `original_kickoff_utc` is meant to record a postponement: the kickoff it had before the source moved it. The sync sets it whenever a match's kickoff changes between two syncs. A source also changes the date of a match long played, when it corrects an error or when our parser reads a date it misread before. Those corrections are stored as postponements:

- **Premier League 1999-00**: all 380 matches carry an original kickoff one day before their date (Everton v Liverpool, played 21 April 2000, "originally" on the 20th).
- **Euro 2008**: the seven knockout matches carry 18 June, the date our parser gave them before it read two-letter weekdays.
- **Others**: Premier League 2019-20 (originals a year early), Bundesliga 1987-88 (originals after the season ended), and 534 matches in all in a local database synced from the current sources.

## What Changes

- **A played match isn't postponed.** When the kickoff of a match stored as `COMPLETED` changes, the sync takes the new kickoff as a correction and leaves `original_kickoff_utc` as it is. A match not yet played still records its first kickoff when it moves. A pairing the source lists as `[postponed]` and again at a new date still records the first date.
- **Existing corrections are cleared.** A migration clears every `original_kickoff_utc` before 2026-10-10, the day of the first sync: no sync could have watched those matches move. The next sync, a full one after the code change, records again the postponements the sources list as `[postponed]`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `matches`: `original_kickoff_utc` is set when a match not yet played is first observed to move, not when a played match's date is corrected.

## Impact

- `src/football_api/sync.py` (`sync_match`), a data migration, tests.
- Clients see `original_kickoff_utc` null for the corrected matches, which were never postponed.

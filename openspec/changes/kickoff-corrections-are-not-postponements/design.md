# Design

## Context

`sync_match` compares a match's stored kickoff with the source's. If they differ, and the stored one isn't the date-only placeholder of the same day, it records the stored kickoff as `original_kickoff_utc` (if none is set) and stores the new one. Nothing tells a postponement from a correction, so every date the sources or our parsers correct becomes a postponement.

## Decisions

### D1. Only a match not yet played can move

The kickoff of a match stored as `COMPLETED` changing is a correction: the new kickoff is stored and `original_kickoff_utc` keeps its value. A postponement happens before a match is played, so a sync that watches it happen sees the match `SCHEDULED` or `POSTPONED`.

A pairing listed as `[postponed]` and again at a new date (one game rescheduled) still records the first date. Within one sync, the first listing stores the match `POSTPONED`, so the second listing is a move. On later syncs the first listing finds the match `COMPLETED` and resets its kickoff as a correction, keeping the original kickoff; the second listing then moves it again.

*Alternative considered:* compare against the match's date in the season's earlier runs. The sync keeps no history of earlier kickoffs, and the status is enough.

### D2. Clear originals no sync could have observed

A migration sets `original_kickoff_utc` to null where it is before 2026-10-10, the day of the first sync. A postponement the sync observed has an original kickoff after its first run. Postponements the sources record as `[postponed]` listings come back at the next sync, which is full after a code change.

*Alternative considered:* clear originals of every `COMPLETED` match. That would also clear real postponements the nightly sync watched this season.

## Risks / Trade-offs

- A match whose result the source gives before the postponement shows up (a late fixture change listed with its score at once) records no original kickoff. The sources list a postponed game as `[postponed]` before giving its new date, so this is rare.

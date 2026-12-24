# Proposal

## Why

The user wants scorers at the highest accuracy we can reach. Results and events are checked against Wikipedia, but goals aren't checked against anything: each match's scorers come from a single source, typed by hand. The pages to check against are already read. The match boxes the result check pairs with each cup and tournament match list the scorers, their minutes, penalties and own goals, and usually link the scorer's article.

A spike on 2026-12-24 compared the stored goals of the 148 cup and tournament seasons that have both an openfootball file and a Wikipedia article. Of 2,037 matches where both sources list scorers and agree on the score, 1,961 (96%) agree on every goal. The rest are of three kinds:

- **Real errors.** The 2018 and 2020 Club World Cup files list shoot-out kicks as goals; the 2000 Club World Cup has one goal credited to Al-Dosari in openfootball and to Al-Bishi in Wikipedia.
- **Spellings of one player.** `Porkujan` / `Porkuyan`, `Pity Martínez` / `G. Martínez`, `Pedro Miguel` / `Ró-Ró`. Most "different scorer" results were these.
- **Minutes.** Early World Cups, where sources genuinely disagree (`Preguinho 67'` / `57'`).

## What Changes

- **A third status per match, for its goals**, alongside the result and events statuses: `VERIFIED`, `MISMATCH`, `UNCONFIRMED` (the box lists no scorers) or `SOURCE_BEHIND` (only the box lists them). Only matches whose stored and boxed scores agree are compared, and only in seasons that store goals.
- **Goals are paired within the side they count for**, by the scorer's Wikidata item where both sources know it (the stored person's, and the box's linked article's), otherwise by name, as the events check pairs players, then by minute.
- **Compared per goal:** scorer, minute (one minute's tolerance, the events check's rule), own goal, and penalty. Penalties are compared only in seasons that mark at least one: openfootball's 2018 World Cup file marks none.
- **Disagreements are logged** one line per match, in the format the reports already read. Each season logs a goals summary line.
- **API:** match responses gain `goals_verification`, shaped like `verification`; `/v1/matches` accepts a `goals_verification` filter. GraphQL matches.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `match-verification`: new requirements Goals status per match, Goals comparison, Scorer pairing, Goals disagreement report, and Goals verification in the API.

## Impact

- **Code:** `goals_check.py` (new: pairing and comparison), `verification.py` (store and report the status), API schemas, the matches filter, GraphQL.
- **Database:** `verification_aspect` gains `GOALS`. Migration required (enum value only).
- **API:** additive.
- **Cost:** one Wikidata lookup per 50 scorer articles not already in the pinned title map; about 2,000 matches compared, seconds per run.
- **Reports:** expect about 70 goals mismatches on the first run. The infra report must count them without alerting until they're triaged, as it does for events: that infra change has to be deployed before this one.
- **Not in scope:** the 9,468 matches of these seasons where openfootball stores no goals but the box lists them (Champions League, Libertadores, Sudamericana, domestic cups). Filling those from the boxes is the next change.

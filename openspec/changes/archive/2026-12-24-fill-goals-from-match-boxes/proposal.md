# Proposal

## Why

The user wants scorers at the highest accuracy we can reach. The goals check (verify-match-goals) showed that openfootball's goals agree with Wikipedia's match boxes in 97% of the matches both list. It also showed where most scorers are missing: in the 148 cup and tournament seasons that have both an openfootball file and a Wikipedia article, only 2,468 of 12,206 played matches have goals that add up to their score. Most of the rest are in the Champions League, Europa League and Conference League, the Libertadores and Sudamericana, and the Euro's early editions, whose match boxes list every scorer. (The spike's figure of 9,468 counted every paired match stored without goals, whether its box listed scorers or not; domestic cup boxes mostly don't.)

## What Changes

- **Goals from pinned match boxes.** A season read from openfootball MAY pin the Wikipedia pages whose match boxes give its scorers (`goals_wikipedia`), as a Wikipedia season pins its pages. A played match whose own goals don't add up to its score takes the scorers of the one box it pairs with, when the box's score is the match's and the box lists every goal. A match whose own goals add up keeps them; the goals check compares those.
- **Pairing**, as the result check pairs: by the teams' Wikidata items and the day (a day's tolerance), and a match left over with the one unused box of the reversed pairing on its day.
- **A tool pins the pages**: `just goal-pages` reads the pages the result check reads for each such season and writes their current revisions into the season seed.
- **Attribution.** A filled match carries license `CC-BY-SA-4.0`, whatever its season's. A season's source gains `also`: the other sources parts of it come from, each with its part (`scorers` or `players`), publisher, license and pages. That covers these goal pages, and also the Wikipedia squads and club articles players' names already come from, which the source didn't name until now.
- **The goals check skips filled matches**: their goals are the box's own, so they get no goals status.
- Scorer coverage follows from the goals, as it already does: seasons that fill every match become `full`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: new requirements Goals from match boxes, Box goal pairing and Goal pages.
- `season-sources`: Season source gains `also`; License on matches follows a filled match's goals.
- `match-verification`: Goals status per match leaves filled matches out.

## Impact

- **Seeds:** `goals_wikipedia` pins on about 148 seasons; the scorer and club articles they link added to `seeds/wikipedia_qids.yaml` (several thousand titles).
- **Code:** a box-goals step in the season sync, the pinning tool, the QID tool reads the new pins, sources and license in the API, verification.
- **Database:** `match.goals_source` (nullable). Migration required.
- **API:** additive (`also` on a season's source); the license of a filled match changes from `CC0-1.0` to `CC-BY-SA-4.0`.
- **Cost:** about 400 more pinned revisions, fetched once into the revision cache.
- **Not in scope:** line-ups and cards from boxes; seasons without a Wikipedia article.

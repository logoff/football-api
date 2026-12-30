# Design

## Context

`add_openliga_goals` (league-goals-from-openliga) reads a season's `goals` file and gives each of its matches' goals to the season's match of the same day and teams, resolved through the file spelling's team aliases. Only seasons read from openfootball files can name one: `SeasonSource` rejects `goals` beside `wikipedia_source`. A Wikipedia season's matches name their sides by QID and resolve them through `resolve_side`.

Bundesliga 2009-10 is read from Italian Wikipedia; 2010-11 to 2019-20 from openfootball files. OpenLigaDB has scorers for all eleven seasons. The conversions are proposed upstream in openfootball/deutschland#19, generated with the `openliga` gem as the 2020-21+ files are.

## Goals / Non-Goals

**Goals:**

- Scorers for Bundesliga 2009-10 to 2019-20 from openfootball's openliga files.
- The same file serves a Wikipedia season.

**Non-Goals:**

- Reading OpenLigaDB itself. Its data is ODbL 1.0; the project reads it only through openfootball's files.
- Seasons before 2009-10 (OpenLigaDB has no scorers for them), the DFB-Pokal (it has almost none before 2020-21), the 2. Bundesliga (not seeded).

## Decisions

### D1. `goals` is allowed on a Wikipedia season

`SeasonSource` drops `goals` from the fields a `wikipedia_source` excludes. It is part of the season's inputs as before, so the skip check sees the file.

### D2. The season's own sides, then the teams alone

`add_openliga_goals` takes a resolver for the season's sides: a Wikipedia season passes `resolve_side` with its clubs, a file season keeps its file spellings. The file's own sides still resolve through the aliases. A file match pairs with the season's match of the same day and teams; failing that, with the one match of those home and away teams, since a league plays each pairing once each way. Italian Wikipedia's dates and OpenLigaDB's agree except for rescheduled matches, which this pairs; a played match with neither still fails the season, as now.

A Wikipedia season's match that takes goals from the file is marked `goals_from_file`, and stored with `goals_source` openfootball.

### D3. Credit in `also`

`also_sources` adds part `scorers`, publisher `openfootball`, license `CC0-1.0` and the file's GitHub link when a Wikipedia season's match took goals from the file. A file season already lists its `goals` file among its own pages. A match's license stays its season's: the goals are CC0, the rest of the match CC BY-SA.

## Risks / Trade-offs

- [Upstream not merged] → the seed lines name files that don't exist yet, and the sync fails those eleven seasons. The seed change merges only after openfootball/deutschland#19; the code merges independently.
- [OpenLigaDB's early seasons are user-entered and incomplete] → only matches whose goal lists add up keep them, and the season says `partial` (honest-scorer-coverage). 2009-10 keeps 221 of 306 matches, 2010-11 264.
- [An empty goal entry in OpenLigaDB 2010-11 broke the gem] → the file for that season was generated skipping goals without a score; said so upstream.
- [Abbreviated scorer names] → the name pass (link-scorers-by-name) links them where the scorer is known from other seasons; locally 55% of the new goals link to a person.

## Migration Plan

None. The code change makes the next nightly a full run.

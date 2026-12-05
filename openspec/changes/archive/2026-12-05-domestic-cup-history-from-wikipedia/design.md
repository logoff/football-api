# Design

## Context

See proposal.md for the spike. What's in place:

- `read_season` reads a cup or tournament season from the match boxes of its pinned pages. Each box takes its stage from its headings (`round_label`, `normalize_stage`), and a box without a date fails the season.
- League seasons read results grids, and their matches have no dates (`kickoff_utc: null`).
- `rounds` renames headings, and `wikipedia_skip` leaves sections out.
- Replays with the same home team are stored as a second `occurrence`.

## Goals / Non-Goals

**Goals:**

- Each cup season from the earliest round where its article's bracket is complete, to the final.
- Matches with the date the table gives, or none.

**Non-Goals:**

- Qualifying rounds, which sit in separate sub-articles, as for current seasons.
- Brackets drawn with bracket templates. They give aggregate scores, not matches, and the seasons that have only those keep their boxes (usually the final).
- Women's cups, which some DFB-Pokal articles append. Their sections are skipped.

## Decisions

### 1. A table reader beside the box reader

`parse_result_tables(html)` returns `MatchBox` values, so `read_season` handles them like boxes: headings, QIDs, stages, replays. A table is a results table when its header row names a home and an away column (`Home team`/`Team 1`, `Away team`/`Team 2`) and either a score column (`Score`, `Result`) or both leg columns (`1st leg`, `2nd leg`). A `Date` column gives the day. Rows that don't have a linked club on both sides, or a score, are skipped and counted, and so are bye rows.

*Alternative:* parse wikitext. The rest of the reader works on Parsoid HTML, and the pinned revisions are cached as HTML.

### 2. Opt-in per season

`wikipedia_tables: true` turns the reader on. Tournament articles also carry tables that aren't results (standings, top scorers), and turning it on everywhere would make every Wikipedia season depend on its tables parsing. With the option, existing seasons can't change.

### 3. Boxes and tables together

A match can appear twice, once in a table and once in a box (a final in both). A table row is dropped when a box in the same round has the same home and away clubs and either the row has no date or the dates agree. The box is kept, since it carries extra time and the shoot-out more reliably. In a table season, a box whose date doesn't parse (some 1870s and a few later finals) is allowed and takes the date of the table row that repeats it, if any.

### 4. Kept rounds and the bracket check

`wikipedia_from: <round>` keeps that round and every later one, by stage order, and drops earlier ones, such as a first round the article lists only in part. The reader then walks from the kept round to the final. For each round, the number of its ties (distinct pairs) must equal the number of its clubs that appear in the next round. A third-place match is skipped. A failure names the round and the counts.

Rounds before the kept one are dropped before their clubs are resolved, so an early round of amateur clubs without an English article doesn't block a season. This detects a missing tie in any round after the first kept one, and teams in the wrong round. It can't detect a missing first-round tie whose winner also lacks a match in the next round. That would take two adjacent gaps.

### 5. Cup round labels

For table seasons, labels go through `cup_label`:

- the wrappers `Results`, `Ties`, `Matches`, `Final rounds`, `Match details`, `Details` and `Match` are dropped
- numbered replays (`2nd Replays`) and regional halves (`Northern section`, used by the EFL Cup's first round) are dropped, so they keep their round
- the Coupe de France's overseas sub-sections (`Round 7 / Overseas region`) are dropped, so their ties stay in the round
- Italian articles' `Bracket`, `First stage`, `Final stage`, `Elimination rounds`, `Section 1`, `Zone A` and compass zones (`North-East`) are dropped too
- `Last 32` reads as `Round of 32`
- a trailing `proper` is dropped (`First round proper` → `First round`)
- `Sixth round` to `Tenth round` join the ordinal rounds
- anything else still has to map to a stage, or be renamed with `rounds`

Box seasons keep today's labels, so their stored round labels don't change.

### 6. One competition across names

The Copa del Generalísimo (1939–1976) is the Copa del Rey, and the Football League Cup is the EFL Cup, as Wikidata and the season articles' succession boxes have it. Clubs keep their seeded names, as in the leagues.

### 7. Seeds

Pins name every page `season_titles` returns (main article and non-qualifying sub-articles). `wikipedia_from` is the earliest round the spike found complete, and the sync's bracket check confirms it. Seasons that the check fails at every round are left out and listed in the README.

## Risks / Trade-offs

- [Many new clubs] → Drafted by QID from the pinned pages, reviewed by name, country from Wikidata.
- [A table row with a club linked to its season article or a disambiguation page] → The QID won't be a club, so sync fails naming it, and the season gets `wikipedia_qids`.
- [Wikipedia errors] → Stored as given, as elsewhere. The bracket check catches the structural ones.
- [Final-only seasons look thin] → The README lists them, and they can be extended when their articles gain rounds.

## Migration Plan

None. Seeds and code only.

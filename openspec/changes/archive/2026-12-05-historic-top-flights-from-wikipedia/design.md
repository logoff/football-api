# Design

## Context

See proposal.md for why and the spike's numbers. What's in place since `la-liga-history-from-wikipedia`:

- `read_grid_season` (`wikipedia_season.py`) reads a league season from the results grids of its pinned pages. `wikipedia_grids` picks grids by top-level section. `grid_label` turns a grid's heading into its stage: `Results` reads as the league, `Championship group / Results` as a named group, and anything else fails.
- Matches without a date have `kickoff_utc: null`. Standings for such seasons are final tables only.
- `Points(win, draw, loss)` per standings era, used by the table computation (`standings.py`, including head-to-head points).
- `verify_standings` can compare a computed table with a Wikipedia table for a one-off check, as the La Liga and Copa América changes did.

## Goals / Non-Goals

**Goals:**

- Every season the spike found, read with the reader as it is, apart from the two small extensions below.
- Final tables that match Wikipedia's. Where they don't, the cause is a missing deduction or order in `standings.yaml`, or a documented grid error.

**Non-Goals:**

- Dates for grid seasons. None are invented.
- Verifying grid seasons against another source. Wikipedia is their source. RSSSF stays a manual check at most, never a stored source.
- Serie A 1945-46 (a northern and a southern group, then a final round) and earlier Italian, German or French championships in other formats.
- Second divisions.

## Decisions

### 1. The First Division is its own competition

It gets its own QID, Q754839, as Wikidata has it, and its seasons are labelled `1888-89` … `1991-92`, as the Premier League's are. *Alternative:* extending the Premier League back to 1888. Clients would then read the First Division as the Premier League, and the competition's QID would point at the wrong item. A client that wants the whole English top flight lists both competitions.

### 2. English seasons from whole-league articles

The `… Football League First Division` titles redirect to `… Football League` articles, which have a grid per division. The pins name the article the redirect points to, which is what `wikipedia-pins` prints. These seasons set `wikipedia_grids: [First Division]`. `grid_label` changes so that a selected section that names no group counts as a wrapper: `First Division / Results` reads as the league. Today it fails, because `First Division` isn't a league heading. A selected section that names a group, such as La Liga's `Championship group`, stays that group.

### 3. Group grids and boxes in one season (Division 1 1932-33)

- `grid_label` accepts `Group A`-style headings (`Group` plus a letter or number) as group names, so `Results / Group A` reads as group A.
- `read_grid_season` also reads the match boxes under the sections a season lists in a new option, `wikipedia_boxes`, such as `[Final]`. Each box becomes a match at its heading's stage, through the same heading-to-stage rules match-box seasons use. The option is opt-in because many league pages carry boxes that aren't part of the league: 13 pinned La Liga seasons have relegation play-offs against second-division clubs, early English seasons have test matches, and Italian ones have tie-breakers. A listed section without a box fails the season.

*Alternative:* leave out the 1932-33 final. That would drop the match that decided the first professional title.

### 4. Bonus point

`Points` gains `bonus: Bonus | None`, where `Bonus(margin: int, points: int)` means a win by `margin` goals or more earns `points` more. Both the table and the head-to-head points use it. Division 1 1974-75 and 1975-76 have one: `{win: 2, draw: 1, bonus: {margin: 3, points: 1}}`.

*Added with France:* the table check showed that 1973-74 gave the point for scoring three goals or more in any match, won, drawn or lost, which is what that season's article says and what its table adds up to. So `Bonus` takes exactly one of `margin` or `goals`: `{win: 2, draw: 1, bonus: {goals: 3, points: 1}}`.

### 5. Standings eras and the table check

Each league's eras come from the rules its Wikipedia season articles quote. Every computed final table is then compared with the Wikipedia league table of its season, as was done for La Liga and the Copa América. That comparison uses `verify_standings` with the season's `wikipedia` set to the article, and the rows are deleted afterwards. A mismatch is fixed by an era, a deduction or an order in `standings.yaml` (with its source), or listed as a grid error. Known cases include English goal average until 1975-76, three points for a win from 1981-82, the 1990-91 deductions of Arsenal and Manchester United, Serie A 1979-80 and 2005-06, and the end-of-season play-offs. The counts go in each league's PR.

### 6. Teams placed last (added with Serie A)

The table check found five Serie A teams that a sporting judge relegated to the bottom whatever their points: Genoa 1959-60, Verona 1973-74, Milan and Lazio 1979-80, and Juventus 2005-06. A deduction can't express that, since their rows keep their points, and `orders` only orders teams level on every criterion. So `standings.yaml` gains `last`: teams placed at the bottom of a season's final table in a given order, with a reason and a source. `rank` takes them out of the point buckets and appends them. Before 2005-06, Serie A eras have no tie-breakers: teams level on points share their position (`tied`), as Italian tables did.

### 7. One PR per league

The order is the code (decisions 2 to 4), then England, Germany, Italy and France. Each league PR carries its seasons, clubs, eras and standings entries, its README lines, and its table check results.

## Risks / Trade-offs

- [The database grows by about 100,000 matches, and the first full sync is long] → Seasons are skipped once synced, as now. The pinned revisions are fetched once and cached.
- [Grid errors in Wikipedia go in as they are] → As with La Liga, they are stored as the source says and listed when the table check exposes them. Wikipedia isn't edited (WP:BOTP).
- [A grid row and column that link different articles for one club] → The reader already fails, naming the pair, so such a season can't go in silently.
- [Clubs whose article moved, or that merged or renamed] → One QID per club article, as now. `teams.yaml` decides which articles are one team.

## Migration Plan

None. Seeds and code only.

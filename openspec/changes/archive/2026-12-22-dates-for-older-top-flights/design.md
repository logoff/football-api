# Design

## Context

Seasons read from Wikipedia take their dates from whichever source gives them: match boxes, Spanish and Portuguese match lists (`local-wikipedia-sources`), Italian paired matchday tables (`serie-a-from-italian-wikipedia`) or Dutch match boxes (`eredivisie-from-dutch-wikipedia`). Results grids give none. La Liga 1929 to 2011-12, Ligue 1 1932-33 to 2013-14, the Primeira Liga up to 2017-18 and Série A 2003 to 2017 are still grids, all but a few seasons without dates.

## Goals / Non-Goals

**Goals:**

- Date the undated top-flight seasons wherever a Wikipedia gives every match's date and its scores are no worse than the stored ones.

**Non-Goals:**

- Sources other than Wikipedia, which the project uses for its licence.
- Dates for only some of a season's matches, or a date taken from one source onto another's scores: `eredivisie-dates-from-dutch-boxes` will take that on.
- Editing Wikipedia.

## Decisions

### D1. Where the dates come from

The spike followed each undated season's interlanguage links to its home-wiki and Italian articles (470 pages), and ran the match-list, paired-table and match-box readers over them. A season moves when its new source gives every match, a date for each, and no more scores the final tables contradict than the stored one; between two such sources, the home wiki wins (`primeira-liga-from-portuguese-wikipedia` D1).

| Season                   | Source                 | Scores vs stored                 | Dates                        | Outcome |
| ------------------------ | ---------------------- | -------------------------------- | ---------------------------- | ------- |
| La Liga 1929             | Spanish lists          | agree                            | each match                   | Spanish |
| La Liga 1929-30          | Spanish lists          | 1 differs, the lists right       | each match                   | Spanish |
| La Liga 2011-12          | Spanish lists          | agree                            | matchday 1 before the strike | stays   |
| La Liga 2010-11          | Spanish lists, Italian | lists miss 78 matches, tables 20 | —                            | stays   |
| La Liga 1929, 1931-32, … | Italian tables         | 2 to 12 wrong by both tables     | each match                   | stays   |
| Ligue 1 2012-13, 2013-14 | Italian tables         | agree                            | one per matchday             | stays   |
| Ligue 1 1977-78          | Italian tables         | 3 wrong by both tables           | each match                   | stays   |
| Primeira Liga 2017-18    | Italian tables         | agree                            | each match                   | Italian |

Spot checks against known dates agreed: La Liga's first matchday on 10 February 1929, and Porto v Benfica on 1 December 2017 and Benfica v Porto on 15 April 2018.

- *Alternative:* take the Italian Ligue 1 dates as they are. Rejected: every Friday and Sunday match would carry its Saturday's date.

### D2. Colon scores and missing kickoffs in lists

The 1929 and 1929-30 lists write scores `2:3` and put `—` in the time column of matches without a kickoff. A list reads `N:N` as a score only when it has a time column, so a kickoff written in the result cell of a match not yet played is never taken for one; and a time cell that is empty or a dash gives no kickoff.

- *Alternative:* read `N:N` everywhere. Rejected: future lists write the kickoff there.

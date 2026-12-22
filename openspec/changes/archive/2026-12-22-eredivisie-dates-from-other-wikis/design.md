# Design

## Context

A league season read from Wikipedia comes from one layout: results grids, match lists, Italian paired tables or Dutch boxes. Grids give no dates. `eredivisie-from-dutch-wikipedia` and `bundesliga-and-eredivisie-from-italian-wikipedia` moved a season to a dated page only where that page's scores were no worse than the grid's, which left 16 Eredivisie seasons on undated grids.

## Goals / Non-Goals

**Goals:**

- Date those seasons from the Dutch and Italian pages, keeping the grid's scores.
- Only dates a check outside Wikipedia supports.

**Non-Goals:**

- Partial dating: a season whose page dates only some matches stays undated, since its tables `as_of` a date would leave out the undated matches.
- Using voetbalstats.nl as a source.
- Other leagues: La Liga and Ligue 1 have Italian tables with wrong scores too, and could follow if a check like this one supports their dates.

## Decisions

### D1. Dates matched by fixture

A season names its dating page in `wikipedia_dates`: its layout (`boxes` or `paired_lists`), its pins, the QIDs for the titles or names it shows, and the zone of its kickoff times. The page is read with that layout's reader, then each grid match takes the date, kickoff and matchday of the one match on the page with the same home and away club. A league plays each fixture once each way, so the clubs identify the match, and a wrong score on the page doesn't move its date. The page's abandoned matches are left out: the replay dates the fixture.

The season fails if a grid match has no match on the page or two, or the page has a fixture the grid lacks. The page's pins join the season's, so its fingerprint changes with them.

- *Alternative:* match by score as well. Rejected: the page is used precisely where its scores disagree with the grid.
- *Alternative:* a seeded date per match. Rejected: 1,530 dates in the seed, and nothing to check them against when Wikipedia is corrected.

### D2. Which page dates a season

A season is dated when one page dates every match, and by the page whose dates voetbalstats.nl contradicts least, at most two. Between two equally good pages, the Dutch one would win as the league's own; no season needed it.

| Season  | Page           | Contradicted |
| ------- | -------------- | ------------ |
| 1957-58 | Italian tables | 2            |
| 1959-60 | Dutch boxes    | 0            |
| 1961-62 | Dutch boxes    | 1            |
| 2005-06 | Italian tables | 0            |
| 2006-07 | Italian tables | 0            |

1969-70 stays undated: the Dutch boxes put a whole round on Friday 8 May 1970 that was played on Sunday 3 May, and have 12 dates wrong; the Italian tables have 18. voetbalstats.nl was checked first against our scores and those of both pages, with which it agrees in all but at most nine matches a season.

- *Alternative:* the Dutch page wherever it dates every match, as the league's own. Rejected: in 1957-58 it puts a whole round on a Monday, a day after it was played, and a match in 1959.

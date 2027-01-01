# Design

## Context

The sync reads a Wikipedia league season from its results grids and computes its table from the results; `verify-standings` compares computed tables with Wikipedia's only for openfootball seasons, which name a separate article. The season pages of the grid seasons carry a final table of their own, usually from RSSSF or the league's records, that the grid was never compared with. The cross-check (cross-check-wikipedia-seasons) compares grids with grids, so a cell both Wikipedias copied wrong goes unseen.

## Goals / Non-Goals

**Goals:** find the grid seasons whose results don't add up to their own table, point at the score to look at, and settle what a Wikipedia page and RSSSF confirm.

**Non-Goals:** storing or serving a status for these tables; a nightly alert; changing tables or awards without a source.

## Decisions

### D1. Compare the lines, not points

Each club's played, won, drawn, lost, goals for and against from the stored results are compared with its row in the page's table of the same clubs (a table on any of the season's pinned pages whose linked clubs resolve to exactly the season's). Points and positions are left out: deductions, awards and ranking rules are the standings spec's, and a difference there with equal lines isn't a grid error.

### D2. Point at the score

For a season that differs, the check tries every single score of a match between two differing clubs (0–12 each side) and lists those that make every differing club's line agree. One score change explains most differences; none means a missing match, a result the table counts otherwise, or more than one error.

### D3. A second page adds up

Where the seeds pin a second page for the season (`seeds/cross_checks.yaml`, or `wikipedia_dates` with scores of its own), the check recomputes the lines with that page's score wherever it gives one, and says whether they add up to the table and which scores of the differing clubs it gives otherwise.

### D4. Which ones to correct

A difference is corrected, with `wikipedia_corrections` naming the second page, when that page's scores add up to the table and RSSSF gives the same score, or its grid and table disagree and its table agrees. Where no pinned page does, an English article on one of the two clubs' season can be that page: when RSSSF's home and away goals point at one of the matches the check lists, and the club's match list gives the score that adds up. Otherwise the stored score stays and the report keeps it.

## Risks / Trade-offs

- **The table may be the wrong one:** a page's table is compiled apart from its grid but not always better. That's why a correction needs a second page and RSSSF, never the table alone.

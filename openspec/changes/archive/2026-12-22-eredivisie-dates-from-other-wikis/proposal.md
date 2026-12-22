# Proposal

## Why

Sixteen Eredivisie seasons come from English Wikipedia's results grids without dates: their Dutch match pages have more wrong scores than the grid, or there are none, and their Italian matchday tables disagree with the grid. A match's date doesn't depend on its score, though. A spike on 2026-12-22 looked at whether those pages could date the seasons whose scores they can't give.

- **Dutch match pages** exist for 6 of the 16: 1957-58, 1959-60, 1961-62, 1969-70, 1970-71 and 1996-97. 1970-71 leaves two matches undated, and 1996-97 has a box whose date doesn't exist.
- **Italian matchday tables** exist for all 16, but in 11 one table repeats another's fixtures, so they date 218 to 290 of 306 matches. Only 1957-58, 1959-60, 1969-70, 2005-06 and 2006-07 are complete.
- **Where both date a season, they disagree** on 11 to 27 matches of 1957-58, 1959-60, 1969-70 and 1970-71.

Every disagreement was checked against voetbalstats.nl, which lists every Eredivisie match with its date and agrees with our scores in all but at most nine matches a season. It wasn't used as a source.

| Season  | Dutch boxes: dates it contradicts | Italian tables: dates it contradicts |
| ------- | --------------------------------- | ------------------------------------ |
| 1957-58 | 10                                | 2                                    |
| 1959-60 | 0                                 | 27                                   |
| 1961-62 | 1                                 | incomplete                           |
| 1969-70 | 12                                | 18                                   |
| 1970-71 | incomplete                        | incomplete                           |
| 2005-06 | none                              | 0                                    |
| 2006-07 | none                              | 0                                    |

## What Changes

- **Dates from another page:** a league season read from results grids can name a second page, its `wikipedia_dates`, read as Dutch boxes or Italian paired tables. Each grid match takes the date, kickoff and matchday that page gives its fixture, and keeps the grid's score. A season is dated whole or not at all: a fixture the page lacks, gives twice, or gives without the grid fails the season.
- **Five Eredivisie seasons dated:** 1959-60 and 1961-62 from the Dutch boxes, and 1957-58, 2005-06 and 2006-07 from the Italian tables, 1,530 matches. Three dates remain wrong by voetbalstats.nl, and the README lists them.
- **Still undated:** 1969-70, whose best page has 12 dates wrong, and the ten seasons no page dates in full.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: dates from another page.
- `catalog`: five more Eredivisie seasons with dates.

## Impact

- **Code:** `wikipedia_dates` in the season seed; the grid reader matches the other page's matches by fixture; a season's fingerprint pins include that page.
- **Seeds:** five Eredivisie seasons gain `wikipedia_dates`.
- **Data:** 1,530 matches gain their date and matchday. No score, club or match count changes.
- **Docs:** README Eredivisie paragraph and known errors.
- **PRs:** this proposal, the reader, the seasons, the archive.

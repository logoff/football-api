# Proposal

## Why

The Eredivisie's 1956-57 to 2017-18 seasons come from Italian Wikipedia's paired matchday tables (41 seasons, with dates) and English Wikipedia's results grids (21 seasons, without dates). Dutch Wikipedia, the league's own, has a match page for 32 of those seasons (`Eredivisie 1956/57/Wedstrijden`, `Eredivisie 2013/14/Wedstrijden`): one `{{Footballbox2}}` per match under its matchday, with its date, and from 2010-11 its kickoff time, attendance, referee and scorers. Local Wikipedia should come first.

A spike on 2026-12-22 read all 32 pages and compared them with the stored seasons, match by match:

- **Complete:** every page has every match of its season, and the boxes link every club. Some old pages link clubs to other articles than our identities: GVAV for FC Groningen, VV DOS for DHSC, Rapid JC for Roda JC. Each such title was matched to the club whose results it reproduces.
- **Scores:** 12 seasons agree in every score. In the seasons now read from English grids, each disagreement was settled with both Wikipedias' final tables, which agree with each other every time. The Dutch boxes are right where the grid is wrong in 1956-57 (6 matches) and 1999-00 (2 results the grid leaves empty), and wrong where it is right in 1956-57 (4), 1957-58 (2), 1959-60 (5), 1961-62 (1), 1969-70 (4), 1970-71 (14, one of them a match the page lists twice) and 1996-97 (1, likewise). Twelve of the fourteen seasons on Italian Wikipedia also differ in one to three scores; those stay where they are for their dates (below), so their differences weren't settled.
- **Dates:** where Italian Wikipedia also dates the seasons, they agree in 1958-59 and 2010-11 to 2015-16 but for two matches. From 1962-63 to 1993-94 they differ in 2 to 105 matches a season, the Dutch boxes often putting a whole round on its Sunday; in the matches checked before, Italian Wikipedia's dates were right. Of the two recent differences, the NOS match reports show one each way wrong.
- **Details:** 2010-11 to 2017-18 list every match's kickoff time and scorers, and nearly every attendance and referee. Older seasons list a few attendances, and their goals mostly as icons without a scorer's name.

## What Changes

- **Box leagues:** a new league layout, `wikipedia_layout: boxes`, reads one `{{Footballbox2}}` per match from the template's parameters: its matchday from the heading, its date and local kickoff time, score, scorers, attendance and referee. A match called off (`Afgelast`, `Uitgesteld`) is the box under its later `Inhaalronde`; an abandoned one (`Gestaakt`) is a `CANCELLED` match before the one that counts.
- **Referee and attendance from boxes:** a match's referee and attendance can come from its box when no events file gives them.
- **Goals no longer listed are removed:** a match whose source stops listing its scorers, or whose season keeps none, loses the goals an earlier sync stored.
- **Twelve seasons from Dutch Wikipedia:** 1956-57, 1960-61, 1999-00, 2016-17 and 2017-18, now from English grids, gain dates; 1958-59 and 2010-11 to 2015-16 move from Italian Wikipedia; 2010-11 to 2017-18 gain kickoff times, attendances, referees and scorers. In 1956-57 six wrong scores are corrected and four others become wrong, which the README lists; in 1999-00 two missing results are filled in.
- **The rest stay:** 1957-58, 1959-60, 1961-62, 1969-70, 1970-71 and 1996-97 on English Wikipedia, whose grid has fewer wrong scores; 1962-63 to 1993-94 on Italian Wikipedia, for its dates.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: box leagues, and the goals of a match that lists none.
- `match-events`: referee and attendance from a match box.
- `catalog`: where the Eredivisie's older seasons come from.

## Impact

- **Code:** the `{{Footballbox2}}` parser and the box league reader; referee and attendance on parsed matches; removing goals a match no longer lists.
- **Seeds:** 12 seasons re-pinned on `nl`, with `tz`, the titles pinned to clubs in `wikipedia_qids`, one abandoned match and one `rounds` entry; 37 Dutch titles in the title seed.
- **Data:** 12 scores change (ten in 1956-57, two filled in 1999-00); four abandoned matches added as `CANCELLED`; dates for 1,530 matches; kickoff times, attendances, referees and 7,624 goals for 2010-11 to 2017-18. Final tables match Wikipedia's in 46 of 71 seasons, up from 45.
- **Docs:** README coverage, sources and known errors.
- **PRs:** this proposal, the reader, the seasons, the archive.

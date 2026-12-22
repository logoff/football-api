# Design

## Context

League seasons from Wikipedia are read from results grids, match lists (`lists`) or paired matchday tables (`paired_lists`). Dutch Wikipedia's Eredivisie match pages use none of these: each match is a `{{Footballbox2}}` under a `Speelronde N` heading. The template renders as a plain table with no class, so `parse_match_boxes`, which finds English Wikipedia's football boxes by their classes, sees nothing. Parsoid keeps every template's parameters in the table's `data-mw`, as the line-up reader already uses.

## Goals / Non-Goals

**Goals:**

- Dates for the Eredivisie seasons now read from undated grids, wherever the Dutch boxes have no more wrong scores than the grid.
- Kickoff times, attendances, referees and scorers for 2010-11 to 2017-18.
- Local Wikipedia first, where it is at least as good as what it replaces.

**Non-Goals:**

- Mixing sources within a season, such as Dutch dates with English scores: a season comes from one source, its errors listed.
- Venues and red cards, which the boxes give too: venues would need their names matched to openfootball's.
- 2018-19 onwards, which stay on openfootball.
- Correcting a source's scores in the seed.

## Decisions

### D1. Boxes read from their parameters

`wikipedia_layout: boxes` reads every `{{Footballbox2}}` on the pinned pages, from the parameters in `data-mw`, not the rendered cells: `date`, `time`, `team1`, `score`, `team2`, `goals1`, `goals2`, `attendance`, `referee`. Footnotes are dropped and links read as their text. The clubs are the articles `team1` and `team2` link; their QIDs come from the title seed, or from the season's `wikipedia_qids`.

- *Alternative:* the rendered cells. Rejected: the template draws scorers as icons with minutes in loose spans, while the parameters give each goal as `{{goal|22|pen.}}`.

### D2. What a box gives

- **Date and kickoff:** `8 augustus 2015` in Dutch; a date without a year takes it as Italian and Spanish dates do, from the month the season opens in. The time (`20:45`, `20:45 uur`) is local: the season seeds `tz: Europe/Amsterdam`, as list seasons may.
- **Scorers:** each line of `goals1`/`goals2` is a scorer, named by the article it links, without a disambiguation (`Sébastien Haller (voetballer)` → `Sébastien Haller`), or by its plain text. `{{goal|74||90+6|pen.}}` alternates minutes and notes: `pen.` or `p` marks a penalty, `e.d.` or `o.g.` an own goal, and `–` or nothing an unknown minute. A line with goal icons but no scorer named lists nobody. A box lists its goals when each side has as many as the score, and a season keeps them only when every match does (scorers-from-match-boxes D2). So 2010-11 to 2017-18 keep their scorers; older seasons, whose goals are mostly bare icons, keep none.
- **Attendance and referee:** `47.500` reads as 47,500; anything else as none. The referee is the one person the cell names, by their article without a disambiguation or by plain text; a cell naming two (`[[A]] (verving [[B]])`) gives none. The match keeps both when no events file gives them.
- **Goals no longer listed:** until now, a match whose source stopped listing its scorers kept those an earlier sync stored. Such a match now loses them. Moving 1999-00, whose boxes count bare icons, showed it.

### D3. Rounds, called-off and abandoned matches

- `Speelronde N` is `Matchday N`. A box called off or postponed (`Afgelast`, `Uitgesteld`) isn't a match: it is played under `Inhaalronde N`, which is also `Matchday N`, the match's own round. A called-off box with no box after it fails the season.
- An abandoned match (`Gestaakt 19' (0 – 0)`, `Gest. 57' (0 – 0)`) is a `CANCELLED` match without a score, before the box that finished or replayed it, as euro-and-copa-america-from-wikipedia D4 keeps them. A box that gives an abandoned match's score in italics (`''0 – 0''`) has to be named in `wikipedia_abandoned`; otherwise it doesn't read as a score and fails the season.
- A heading that names no matchday takes the label the season's `rounds` gives. 1999-00 puts replays from several rounds under one bare `Inhaalronde`, whose matches fit none of the gaps in the numbered rounds, so it maps to `League`: those twelve matches have no matchday.

### D4. Which seasons move

Local Wikipedia comes first, but a season moves only if its boxes have no more wrong scores than the source they would replace, with the local one winning a tie, as the Primeira Liga decided (primeira-liga-from-portuguese-wikipedia D1). Wrong means against both Wikipedias' final tables. Where two sources disagree on a score, every combination of the two was tried, and the one that reproduces the tables was taken; in each season, both tables chose the same.

| Season             | Now    | Dutch boxes wrong | Now wrong | Takes |
| ------------------ | ------ | ----------------- | --------- | ----- |
| 1956-57            | en     | 4                 | 6         | nl    |
| 1957-58            | en     | 2                 | 1         | en    |
| 1958-59            | it     | 0                 | 0         | nl    |
| 1959-60            | en     | 5                 | 1         | en    |
| 1960-61            | en     | 0                 | 0         | nl    |
| 1961-62            | en     | 1                 | 0         | en    |
| 1969-70            | en     | 4                 | 0         | en    |
| 1970-71            | en     | 14                | 0         | en    |
| 1996-97            | en     | 1                 | 0         | en    |
| 1999-00            | en     | 0                 | 2 empty   | nl    |
| 2010-11 to 2017-18 | it, en | 0                 | 0         | nl    |

Twelve of the Italian seasons from 1962-63 to 1993-94 also differ in one to three scores, not settled, since their dates decide: the Dutch boxes differ in 2 to 105 dates a season, often putting a round's Saturday matches on its Sunday, and the Italian dates were right where checked (Roda JC v Twente, 24 August 1990; Ajax v De Graafschap, 22 August 1976). 1958-59 and 2010-11 to 2015-16 agree on every date but two, checked against NOS match reports: FC Groningen v Heracles Almelo, 2 December 2012 (the Dutch box gives the 1st), and AZ v Excelsior, 6 March 2016 (Italian Wikipedia gives the 5th). Both seasons move, for their kickoff times, attendances, referees and scorers, and the README lists the wrong date.

- *Alternative:* move every season with a Dutch page. Rejected: it would bring 27 wrong scores into six seasons whose grids have 2.
- *Alternative:* correct the four 1956-57 scores in the seed. Rejected: seasons store their source as it is, listing its errors (la-liga-history-from-wikipedia).

### D5. Club identities

Some old pages link clubs to articles whose items aren't our clubs: `GVAV-Rapiditas` (FC Groningen), `VV DOS` (DHSC), `Rapid JC` (Roda JC), `BVC Amsterdam` (DWS), `BVV ('s-Hertogenbosch)` (FC Den Bosch), `Alkmaar '54` (AZ). Each was matched to the club of the stored season whose results it reproduces, in 23 to 32 of its 34 matches, against at most 4 for any other club, and pinned in the season's `wikipedia_qids`. No identity changes.

## Risks / Trade-offs

- [1956-57 trades six wrong scores for four] → the README lists the four with the scores both tables give.
- [Dates from one more set of hand-written cells] → each is checked to fall in its season at sync; the seasons whose Dutch dates differ from Italian Wikipedia's stay on it.
- [A wiki page edited later] → each season is pinned to a revision.

## Migration Plan

The reader PR changes code, so the next sync is a full one; the seasons PR re-pins the twelve seasons. Rollback is reverting the PRs.

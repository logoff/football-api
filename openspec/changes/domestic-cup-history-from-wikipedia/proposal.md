# Proposal

## Why

The domestic cups start where openfootball does: the FA Cup, EFL Cup and DFB-Pokal in 2018-19, the Copa del Rey and Coppa Italia in 2020-21, and the Coupe de France in 2024-25. The user asked for the classic history that's still missing, starting with each big league's cups, one PR per country. English Wikipedia has a season article for almost every edition back to the first, but cup articles differ from league and European ones. Most give the final, and sometimes the semi-finals, as match boxes, and the earlier rounds as **results tables**. The match box reader doesn't see those.

A spike on 2026-12-05 read every candidate article and its sub-articles (no qualifying) at its current revision. A prototype table reader handled the two table shapes the articles use:

- `Tie no | Home team | Score | Away team | Date`, with `Replay` rows (English cups)
- `Team 1 | Agg. | Team 2 | 1st leg | 2nd leg`, or `Team 1 | Score | Team 2` (Spain, Italy, France), with no date per match

Then it checked, from the final back, how far each season's **bracket is complete**: each tie of a round must leave exactly one of its teams in the next round, with clubs compared by Wikidata QID.

| Cup             | Articles              | Complete from round 1 to 4 | From the QF or SF | Final only | None | Matches kept |
| --------------- | --------------------- | -------------------------: | ----------------: | ---------: | ---: | -----------: |
| FA Cup          | 137 (1871-72–2017-18) |                        121 |                 9 |          1 |    6 |       14,955 |
| EFL Cup         | 58 (1960-61–2017-18)  |                         54 |                 1 |          1 |    2 |        5,562 |
| Copa del Rey    | 116 (1903–2019-20)    |                         78 |                19 |         18 |    1 |        4,802 |
| DFB-Pokal       | 66 (1952-53–2017-18)  |                         33 |                 6 |         27 |    0 |        1,709 |
| Coppa Italia    | 72 (1922–2019-20)     |                         35 |                 8 |         25 |    4 |        1,434 |
| Coupe de France | 69 (1917-18–2023-24)  |                         65 |                 2 |          1 |    1 |        1,941 |

That's about 30,000 matches. Tables without a date column (Spain, Italy, France and some English replays) give matches without dates, as the league grids do.

## What Changes

- **A results-table reader.** It reads the two table shapes above as matches, alongside the boxes:
  - `Replay` rows are replays of their round's tie.
  - two-leg rows are two matches: the first at `Team 1`'s ground, the second at `Team 2`'s
  - single-score rows are one match with `Team 1` at home
  - `a.e.t.` and `(4–3 p)` are read as in boxes
  - A season opts in with `wikipedia_tables: true`, so existing Wikipedia seasons don't change.
- **Rounds kept from a named round.** `wikipedia_from: <round>` drops the rounds before it. The reader then checks the bracket from that round to the final, and fails the season, naming the round, when a tie leaves no team, or two teams, in the next round. So a season can't go in with missing matches.
- **Round labels of cup articles**, for table seasons only:
  - `First round proper` reads as the first round
  - ordinals up to `Tenth round` are numbered rounds
  - `Results`, `Ties`, `Matches`, `Final rounds` and `Match details` only wrap rounds
  - other variants go in a season's `rounds`
- **Seasons**, each from its earliest complete round, joining each cup's openfootball seasons, one PR per country:
  - **England:** FA Cup 1871-72 to 2017-18 and EFL Cup 1960-61 to 2017-18, without the seasons that have no complete bracket (FA Cup 1880-81, 1881-82, 1885-86, 1888-89, 1923-24 and the abandoned 1939-40; EFL Cup 1977-78 and 1978-79, until fixed by rounds or left out).
  - **Spain:** Copa del Rey 1903 to 2019-20, including the Copa del Generalísimo years, under one competition.
  - **Germany:** DFB-Pokal 1952-53 to 2017-18.
  - **Italy:** Coppa Italia 1922 to 2019-20, from after the group stages where a season had them.
  - **France:** Coupe de France 1917-18 to 2023-24.
- **Final-only seasons** go in too (27 DFB-Pokal, 25 Coppa Italia and 18 Copa del Rey seasons whose articles list only the final). They are what Wikipedia has, the final is the edition's defining match, and the README lists them. *The user can veto this in review:* without them those cups would have gaps of decades.
- **Not verified:** Wikipedia is these seasons' source. The bracket check is internal consistency, not verification.
- **Teams:** new clubs by QID. Lower-league and amateur clubs in early rounds will add several hundred, most with an article and a QID. A club linked without an article fails the season, as in box seasons, and gets `wikipedia_qids`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: results tables, kept rounds and the bracket check, and cup round labels.
- `catalog`: the cups' historic seasons.

## Impact

- **Code:** `parse_result_tables` in `wikipedia.py`, and the table, kept-round and bracket options in `read_season`, with tests.
- **Seeds:** about 520 seasons with pins in `competitions.yaml`, and several hundred clubs in `teams.yaml`.
- **PRs:** this proposal, then the code, then England, Spain, Germany, Italy and France, then the archive.

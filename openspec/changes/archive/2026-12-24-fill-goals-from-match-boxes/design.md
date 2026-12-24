# Design

## Context

The goals check (verify-match-goals) pairs each stored match of a cup or tournament season with a Wikipedia match box, read live from the article the seed names in `wikipedia`. Only 2,468 of the 12,206 played matches of these seasons have goals that add up to their score. `MatchBox.goals` is only set when the box lists as many goals as its score, with each goal's side, minute, penalty, own goal and linked article. Wikipedia seasons already read the same boxes from pinned revisions (`wikipedia_source`), whose linked titles resolve to Wikidata items through `seeds/wikipedia_qids.yaml`.

## Goals / Non-Goals

**Goals:**

- Store the box scorers of every match whose own source doesn't list its goals, reproducibly.
- Credit the source of each filled match and of each season's other parts.

**Non-Goals:**

- Replacing goals a source lists completely: those are compared, not overwritten.
- Line-ups and cards from boxes.

## Decisions

### D1. Pinned pages, not the live reference

A season gains `goals_wikipedia`: the pages (season article and sub-articles) pinned to revisions, as `wikipedia_source` pins them. Sync reads them through the revision store, so a sync never depends on Wikipedia being up and an edit can't change data until the pin moves. The verification keeps reading live pages; a moved page shows up as a goals or result difference there.

Alternative: read the live reference in sync. Rejected: unreproducible, and a Wikipedia outage would drop goals.

### D2. Which matches take box goals

A played, not awarded match takes the box's goals when its own goals don't add up to its score (`adds_up`, honest-scorer-coverage D1), the box lists goals (`MatchBox.goals` is set, so they add up to the box score), and the box's full-time score is the match's. A 0-0 match already adds up. Matches whose own goals add up keep them, whoever is right: the goals check reports a difference.

### D3. Pairing

The result check's rule: by the two teams' Wikidata items and the day. Box clubs resolve through the pinned title map, the match's teams through their aliases and seeded items. One match and one box of a pairing pair; otherwise by day with one day's tolerance, then in day order. A match left over pairs with the one unused box of the reversed pairing within a day, its goals swapped. `_pair` becomes a function both use, given how to read a day.

A box club with no item, or an item no seeded team has, leaves its boxes unpaired: no error, since the season's matches don't come from these pages.

### D4. Marking a filled match

The match records where its goals came from: `match.goals_source` is `Wikipedia` for a filled match, null otherwise (its season's source). Box goals keep their names as written: the capitalised-surname rule of some openfootball files doesn't apply to them. Their scorers link by the box article's item, as box goals of Wikipedia seasons do (link-box-scorers-by-qid).

### D5. Attribution

A filled match's `license` is `CC-BY-SA-4.0`. A season's `source` gains `also`, a list of `{part, publisher, license, pages}`:

- `scorers`: the `goals_wikipedia` pages, when at least one match was filled.
- `players`: the Wikipedia squads article (`squads.wikipedia`) and the club season articles (`squads.clubs`), which give players' names and items.

Pages link the pinned revisions, as a Wikipedia season's do.

### D6. The goals check

A filled match gets no goals status, and an old one is deleted: comparing a box with itself measures nothing. The summary's counts then cover only goals from the season's own source.

### D7. Pinning tool

`just goal-pages [--write] [QID label]` reads, for each openfootball season with a `wikipedia` article and no `goals_wikipedia`, the pages the result check reads (`_season_pages`, qualifying pages only when the season stores qualifying), records their revisions, and prints the block; `--write` inserts it after the season's `wikipedia:` line. A season whose pages list no box scorers is skipped. `just wikipedia-qids` then adds the titles those revisions link.

## Risks / Trade-offs

- [A box lists a wrong scorer] → the same as any Wikipedia season; minutes and scorers in the boxes agreed with openfootball in 97% of compared matches.
- [~10k scorer titles to resolve] → `just wikipedia-qids` batches 50 per request, with the client's back-off on 429.
- [License change on matches] → said in the API docs and the README.

## Integration run (2026-12-24)

`just goal-pages --write` pinned 146 seasons (640 revisions); FA Cup 2021-22 and EFL Cup 2018-19 have no scorers in their boxes. `just wikipedia-qids` added 4,051 titles (457 without an item). The 17 competitions synced and verified locally in 26 minutes, without failures:

| Competition       |     Played | Add up before | Add up after |    Filled |
| ----------------- | ---------: | ------------: | -----------: | --------: |
| Copa Libertadores |      2,209 |           182 |        2,207 |     2,025 |
| Champions League  |      1,997 |           112 |        1,997 |     1,885 |
| Copa Sudamericana |      1,507 |           173 |        1,490 |     1,317 |
| Europa League     |        814 |            40 |          814 |       774 |
| Conference League |        575 |            33 |          575 |       542 |
| Euro              |        358 |           157 |          358 |       201 |
| Copa América      |         86 |            65 |           86 |        21 |
| Club World Cup    |        224 |           220 |          223 |         3 |
| World Cup         |      1,068 |         1,068 |        1,068 |         0 |
| Domestic cups (8) |      3,368 |           418 |          495 |        77 |
| **Total**         | **12,206** |     **2,468** |    **9,313** | **6,845** |

- 19,882 goals in 91 seasons; 97.6% link to a person (94.4% by the box article's item), every one with a minute.
- Seasons with scorer coverage `full`: 62 → 110. Domestic cup seasons go from `none` to `partial`.
- Spot checks, all right: Liverpool 4–0 Barcelona (2018-19), the 2020 Champions League final, the 2019 Libertadores final, the Euro 2016 final.
- No filled match has a goals status. The goals check: 2,012 verified, 44 mismatches (47 before: Club World Cup shoot-out kicks listed as goals are now replaced by the box's goals), 377 unconfirmed.

# Design

## Context

`apply_boxes` pairs each stored cup and tournament match with one Wikipedia match box, and records a result status and, where the season stores line-ups, an events status. The box parser already reads the scorer cells (`MatchBox.goals`, change `scorers-from-match-boxes`): per goal, the side it counts for, the name as shown, minute, added minute, penalty, own goal, and the scorer's linked article.

### Spike (2026-12-24)

All 148 seasons with an openfootball file and a Wikipedia article, the boxes read live, matches paired as `apply_boxes` does, goals paired by name and minute only:

| Competition           | Compared | Agree | Differ | Stored none, box has scorers |
| --------------------- | -------: | ----: | -----: | ---------------------------: |
| FIFA World Cup        |    1,049 |   999 |     50 |                            0 |
| FIFA Club World Cup   |      223 |   205 |     18 |                            1 |
| UEFA Euro             |      152 |   148 |      4 |                          185 |
| Copa América          |       65 |    63 |      2 |                           21 |
| Libertadores          |      182 |   182 |      0 |                        2,031 |
| Sudamericana          |      169 |   169 |      0 |                        1,317 |
| Champions League      |      112 |   112 |      0 |                        1,885 |
| Europa/Conference Lg. |       73 |    73 |      0 |                        1,318 |
| Domestic cups         |       12 |    10 |      2 |                        2,710 |

The differences: 41 scorers, 41 minutes, 23 goals only in openfootball (Club World Cup shoot-out kicks), 4 own goals, 1 penalty. Most scorer differences were spellings of one player; the box links the scorer's article, which identifies them. 98 seasons mark no penalty at all, among them openfootball's 2018 World Cup (`CRISTIANO RONALDO 4'` with no `(pen.)`), so a penalty flag can't be compared there.

## Goals / Non-Goals

**Goals:**

- Flag the matches whose scorers disagree with Wikipedia, precisely enough to fix the source.
- A measured agreement figure for goals, per season and competition, in the nightly log.

**Non-Goals:**

- Filling goals from the boxes where openfootball has none: the next change.
- Leagues: their articles have no match boxes.
- Correcting data: disagreements are reported and fixed upstream.

## Decisions

### D1. When goals are compared

For each stored match `apply_boxes` pairs with a box, in a season whose scorer coverage isn't `none`:

| Stored goals         | Box scorers       | Status          |
| -------------------- | ----------------- | --------------- |
| yes, scores agree    | listed, all agree | `VERIFIED`      |
| yes, scores agree    | listed, any diff  | `MISMATCH`      |
| yes                  | not listed        | `UNCONFIRMED`   |
| none (score not 0-0) | listed            | `SOURCE_BEHIND` |
| none                 | not listed        | none            |

"Stored goals" means at least one goal stored for the match, or a 0-0 score. A match whose stored and boxed scores differ gets no goals status: its result status already reports it, and every goal would differ. A box lists scorers when `MatchBox.goals` is not `None` (the parser leaves it `None` when it doesn't count as many goals as the score).

A season whose scorer coverage is `none` gets no goals statuses, and loses any it had, as events do with line-ups. Otherwise every Champions League season would carry thousands of `SOURCE_BEHIND`.

### D2. Scorer pairing

Within one side of one match, the side a goal counts for (both sources list an own goal under the side that benefits). A stored scorer and a box scorer are the same player when:

1. both have a Wikidata item and it is the same: the stored goal's person's item, and the item of the box's linked article (through the pinned title map, then a Wikidata lookup);
1. otherwise, their names match as the events check pairs players: equal spellings (accents, case, punctuation, umlauts), a shortened name (`S. Al-Dawsari`), a unique shared word, or a close spelling.

When both have items and they differ, they are different players, whatever the names.

Goals are then paired in three passes: same player and close minute; same player; close minute. A pair from the last pass is a scorer difference.

**Alternative:** pairing by name only. The spike showed it flags transliterations (`Khmelnitsky` / `Khmelnytskyi`) and nicknames (`Ró-Ró`) as different scorers; the box's link settles those.

### D3. Differences

Per paired goal: scorer (third pass only), minute (`close`: one minute apart, the added minute only when both have one, extra time written as added time), own goal, and penalty. Penalty is compared only when the season stores at least one penalty. An unpaired goal on either side is a difference.

### D4. Storage

`verification_aspect` gains `GOALS`; rows go in `match_verification` like the others. No new pages are read (the scorer articles' items are Wikidata lookups, not pages), so the season fingerprints and revisions already cover it.

### D5. Report lines

One line per goals `MISMATCH`, listing every difference by team:

```
WARNING FIFA Club World Cup 2000: MISMATCH goals Raja Club Athletic v Al-Nassr: stored vs wikipedia: Al-Nassr: Mahdi Al-Dosari 24' vs Al-Bishi 24'
```

`SOURCE_BEHIND` is counted, not logged per match. Each season with goals statuses logs `…: goals verified against wikipedia: VERIFIED=… MISMATCH=… UNCONFIRMED=… SOURCE_BEHIND=…`. `tools/verify_report.py` reads it alongside the events summary.

### D6. API

`goals_verification` sits next to `verification` and `events_verification` on match responses, same shape, `null` without a status. `/v1/matches?goals_verification=MISMATCH` filters on it; GraphQL gains the field and argument.

### D7. Nightly alerting

The infra report alerts on any `MISMATCH` not in its known list. Goals mismatches are counted in its message without alerting until a flag (`ALERT_GOALS`) is turned on after a first triage, exactly as events. That infra change is deployed before this one.

## Integration run

Verification of the 148 seasons on a local database synced from `main`, live Wikipedia, 10 minutes:

| Competition         | Verified | Mismatch | No box scorers (`UNCONFIRMED`) | Only box scorers (`SOURCE_BEHIND`) |
| ------------------- | -------: | -------: | -----------------------------: | ---------------------------------: |
| FIFA World Cup      |    1,036 |       32 |                              0 |                                  0 |
| FIFA Club World Cup |      215 |        8 |                              0 |                                  0 |
| UEFA Euro           |      147 |        4 |                              0 |                                125 |
| Copa América        |       59 |        1 |                              0 |                                  0 |
| DFB-Pokal           |        5 |        2 |                            263 |                                  0 |

1,462 of 1,509 compared matches agree (96.9%). The spike's higher counts for the Champions League, Libertadores and Sudamericana were 0-0 matches in seasons that store no goals; those seasons get no goals status (D1).

The 47 mismatches, checked by hand: 35 minutes only (mostly early World Cups, and Euro 1988, where every minute differs by two); 5 Club World Cup matches whose files list shoot-out kicks as goals (2018, 2020) or credit an own goal to the wrong side (2018); 4 own goals credited differently (Pogba / Behich and Ruiz / Sommer in 2018, Palmer / Hincapié at Copa América 2024, Vagnoman in the DFB-Pokal); one scorer (Al-Dosari / Al-Bishi, 2000); one penalty flag; one nickname no item settles (`Goiko` / `Goikoetxea`). A scorer difference first also logged its own-goal flag; it is now one line showing both goals' marks.

## Risks / Trade-offs

- **Spelling variants without links.** Old boxes often don't link scorers; names then decide, and some variants will show up as mismatches. The first triage will tell.
- **Wikidata lookups.** A failed lookup leaves names to decide; it doesn't fail the season.
- **Minutes rounding.** Kept at one minute, as events.

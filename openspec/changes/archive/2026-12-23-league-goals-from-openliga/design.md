## Context

openfootball/deutschland's own league and cup files give results only before 2025-26. Its `openliga/` folder has the same seasons converted from OpenLigaDB, 2020-21 to 2026-27 for the Bundesliga, 2. Bundesliga, 3. Liga and DFB-Pokal, with goal lines like:

```
         FC Augsburg              v Borussia Mönchengladbach   4-4 (3-3)
            (0-1  K. Itakura 13'
             ...
             4-4  T. Cvancara 90+7' (p))
```

Checked against each match's score from the main file, after skipping lines that don't change the running score: the Bundesliga has 1, 0, 1, 6 and 4 matches per season in 2020-21 to 2024-25 that still don't add up or have no list; the DFB-Pokal is clean except 2020-21 (26 first-round matches unlisted) and 2024-25 (5). Only the Bundesliga and DFB-Pokal are seeded here; 2025-26 Bundesliga already has goals from its own text file, and the DFB-Pokal is seeded to 2024-25.

## Goals / Non-Goals

**Goals:** goals for those seasons; an honest coverage value for seasons where some matches' lists are unusable.

**Non-Goals:** correcting the bad lists by hand; 2. Bundesliga and 3. Liga (not seeded competitions); linking openliga scorers to people (no squads for these seasons).

## Decisions

### D1. A separate `goals` file, linked by day and teams

The main file stays the source of matches and results, so nothing else about these seasons changes, and the verification against Wikipedia stays as it is. The openliga file only adds goals. Each of its matches links to the season's match of the same day and teams, resolved through the team aliases, the way an events file links (match-events D2). A match it can't link fails the season, so an alias or a moved date shows up instead of goals silently going missing.

### D2. The running score decides

openliga's lines carry the score after each goal, so a goal's side is the side whose count went up, including own goals (listed under the side they count for, as openfootball does). Lines that leave the score unchanged are goals entered and then disallowed: skipped. Any other jump, or a list that ends anywhere but the match's score from the main file, means the list can't be trusted, and the match gets no goals.

### D3. `partial` coverage in its own enum

A Wikipedia season keeps box scorers only when every match lists them (scorers-from-match-boxes D2), because coverage is the season's. Here that would throw away all but two Bundesliga seasons for a handful of bad matches. A third value says it honestly: `partial`, some matches listed, so a match without goals may have had some and a tally may be short. Like `cards` (eredivisie-venues-and-red-cards D5) it is its own enum, `scorer_coverage`, so it can't appear on lineups or substitutions. The downgrade maps `partial` to `full`, the old meaning of "the source lists scorers".

Coverage rule for a season with a `goals` file: `full` when every played, non-awarded match has its goals or ended 0-0; `partial` when some have; `none` when none has. Seasons without a `goals` file keep today's rule.

### D4. Top scorers count partial seasons separately

`coverage.seasons_with_scorers` keeps its meaning (every match listed), and `coverage.seasons_with_partial_scorers` counts the `partial` ones, so a client or model can say a tally may be short.

## Risks / Trade-offs

- Crowd data: a list can add up and still credit the wrong player. The score check catches only miscounts. → Stated in the README; the source is named on every season.
- Scorer names are as openliga writes them, mostly an initial and surname, sometimes in full: the same player can appear two ways in a tally. → Known limit, as for other name-only seasons.

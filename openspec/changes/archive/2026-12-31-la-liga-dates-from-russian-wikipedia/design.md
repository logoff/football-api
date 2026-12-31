# Design

## Context

La Liga's 1930-31 to 2011-12 seasons come from English Wikipedia's results grids, with no dates. An earlier search (dates-for-older-top-flights) found no Spanish, Italian or other page dating them match by match. Russian Wikipedia's season articles do: their results grid gives each cell a `{{comment}}` tooltip with the matchday and date, `15-й тур, 17 декабря 1950`, for every season from 1930-31 to 1999-00 but 1986-87. No Wikipedia dates the First Division, Ligue 1 or the Primeira Liga match by match before openfootball, so this change is La Liga's alone.

## Goals / Non-Goals

**Goals:** date La Liga 1930-31 to 1999-00 from Russian Wikipedia; keep only dates both pages agree on.

**Non-Goals:** dates for 2000-01 to 2011-12 (Russian Wikipedia's grids give none) and 1986-87 (its articles give the two phases without dates); changing scores.

## Decisions

### D1. Russian dated grids as a dating page

`wikipedia_dates` gains the layout `dated_grids`: a square results table whose column headers are the numbers 1 to N, whose rows link their club in the same order, and whose cells hold the score, `2:1`, in a span titled with the matchday and date. Column N is row N's club, as the diagonal shows. The page's matches pair with the grid's by home and away club, as the other dating pages do, and every grid match must have one there.

### D2. Dates only where the scores agree

Unlike the Dutch boxes and Italian tables, whose scores the grid simply overrides, a Russian cell's date is taken only when its score is the grid's. Where they differ, the match is left without a date and the difference is logged: in some of them the Russian grid has a pair's two legs swapped, so its date may be the other leg's. A cell without a tooltip leaves its match undated too.

Alternative considered: take the date regardless, as the other dating pages do. Rejected: a swapped pair would put both legs on the wrong dates.

### D3. Clubs the pages link otherwise

Russian Wikipedia links today's club for some refounded or renamed ones (Burgos before 1983, Almería's AD Almería, CD Málaga as `Депортиво Малага`); each season's `qids` maps those titles to the club the grid has. Atlético Tetuán in 1951-52 has no Russian item. Pairing the two pages also showed the English 1964-65 grid linking its Las Palmas row to CD Málaga, who were then in Segunda; that season's `wikipedia_qids` maps it back to Las Palmas.

## Risks / Trade-offs

- **Russian Wikipedia could be wrong where it agrees with the grid on the score:** its date is then the only one known. Accepted: an agreeing score is good evidence the cell is the right match.

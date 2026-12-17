# Design

## Context

`serie-a-from-italian-wikipedia` added `wikipedia_layout: paired_lists`: one table per pair of matchdays, the first leg and the return leg side by side, each with its date. Italian Wikipedia's Bundesliga and Eredivisie season articles use the same tables.

## Goals / Non-Goals

**Goals:**

- Dates and matchdays for the Bundesliga and Eredivisie seasons now read from English grids, with the same scores.

**Non-Goals:**

- Changing any score: a season whose Italian tables disagree with the English grid stays on the grid.
- Kickoff times: the articles don't give them.
- La Liga and Ligue 1: their Spanish and French articles have grids without dates.

## Decisions

### D1. Names pinned per season

The fixture cell names the clubs in Italian or in forms the page doesn't link (`AFC Ajax` where the link text is `Ajax`), and some names link a city (`Hannover`) or a club's season article (`Schalke 04 1977-78`). Rather than seed exceptions one by one, every season lists all its names in `wikipedia_row_qids`, so the fixture split and the clubs come from the seed and no title is looked up or frozen.

Each name is matched to the English grid's club whose results it reproduces: the name and club that share the most first-and-return pairs of scores are paired first. A season moves only when every name finds a club and the result agrees with the English grid in every score, so a wrong pairing can't pass.

- *Alternative:* resolve names through the page's links, as Serie A does, and seed only the exceptions. Rejected: most Eredivisie fixtures and many Bundesliga ones fail the split, and resolving links would freeze hundreds of city and season titles for nothing the grids don't already give.

### D2. Which seasons move

A season moves when its Italian tables give every match of the English grid with the same score, and every match a date. The others stay on the English grid and are listed in the README:

- **Missing matches:** Eredivisie 1960-61, 1961-62, 1970-71, 1974-75, 1975-76, 1994-95, 1996-97, 1997-98, 1998-99, 1999-00 and 2001-02 lack a matchday or a club's matches.
- **Different scores:** 1956-57, 1957-58, 1959-60, 1969-70, 1995-96, 2005-06, 2006-07 and 2017-18 differ in one to nine scores. Settling them needs the final tables, as Serie A did; that is left for later.
- **Unmatched name:** 2000-01 (`Sparta Rotterdam`).
- **No tables:** 2016-17.

### D3. Opening month

Dates in the Italian tables give no year: a month before the one the season opens in belongs to the next year (serie-a-from-italian-wikipedia D3). The opening month was the first match's, in matchday order. The Bundesliga's 1987-88 opened with three matches on Friday 31 July and the rest of the round on 1 August, and the table lists an August match first, so the three were read as July 1988.

The opening month is now read from the whole first matchday: the first day's month, or the month before when another day of that matchday falls in it. A first-round match postponed by months doesn't count, since only the month just before is taken.

- *Alternative:* the earliest month of the first matchday. Rejected: a first-round match postponed to January would make every autumn date the next year's.

## Risks / Trade-offs

- [Pinning names from the English grid carries over its club identities] → both leagues' identities were already reviewed when their grids were seeded; this change adds dates, not identities.
- [Dates are another set of hand-written cells] → each date is checked to fall within its season when the data is synced.

## Migration Plan

The data PRs re-pin the seasons; the next sync is a full one. Rollback is reverting the PRs.

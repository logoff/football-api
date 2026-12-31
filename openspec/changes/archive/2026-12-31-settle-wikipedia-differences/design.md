# Design

## Context

`just cross-check` lists scores two Wikipedias give differently but changes nothing. RSSSF keeps match-level archives for the French First Division (results grids 1932-1998 and season pages), Serie A (matchday lists) and La Liga (cross-tables by decade), and lets its pages be copied with acknowledgement. Its Football League pages give tables only.

## Goals / Non-Goals

**Goals:** store the score a second Wikipedia gives where a third source confirms it.

**Non-Goals:** data from RSSSF itself; corrections for cups or for matches the season's pages give no score.

## Decisions

### D1. Corrections name the stored score

A season's `wikipedia_corrections` lists matches by home and away QID, with `was`, the score the season's pages give, and `score`, the other page's. The sync applies one only when exactly one match of those clubs has `was`; otherwise the season fails, so an edited page shows up instead of being overwritten. Corrections apply before dating, so a corrected La Liga match agrees with the Russian grid and takes its date.

### D2. The score stays a Wikipedia page's

The stored score is the other Wikipedia page's, pinned in `source` and credited among the season's pages, so the season's license and sources stay Wikipedia's. `evidence` names the RSSSF page that decided it; it is documentation, not a source.

### D3. Which ones

A difference is corrected when RSSSF gives exactly the other Wikipedia's score. Where RSSSF gives the stored one, it stays; where neither, or RSSSF has no match-level page, it stays and the report keeps it.

## Risks / Trade-offs

- **The other Wikipedia may have copied RSSSF:** the two then aren't independent. Accepted: RSSSF compiles from contemporary sources, and the seasons' tables then match RSSSF's.

# Design

## Context

See proposal.md for the spike's numbers. What's in place:

- `read_season` (`wikipedia_season.py`) reads a cup or tournament season from the match boxes of its pinned pages. Each box takes its stage from the section headings above it (`round_label`, then `normalize_stage`). Headings in `_NOT_A_STAGE` (`First leg`, `Replay`, `Matches`, wrappers such as `Knockout phase`) are dropped, and a box whose remaining label maps to no stage fails the season.
- `rounds` renames headings for a season, and `wikipedia_skip` leaves sections out.
- Two-legged finals and replays are already stored at `FINAL` (European Cup, Copa América, AFCON).
- The `SUPER_CUP` format exists in the enum and the API, with no competition using it.

## Goals / Non-Goals

**Goals:**

- Every official edition of the six super cups that has an English Wikipedia article with a match box.
- Each match at its stage (`FINAL`, or `SF` in four-team editions), with its date, score, extra time and shoot-out.

**Non-Goals:**

- Verification against a second source. Wikipedia is the source, as for other Wikipedia seasons, and UEFA's archive forbids reuse.
- Kick-off times, venues and line-ups. Boxes have them, but other Wikipedia seasons don't store them either.
- A `winner` field for a super cup edition. Shared Community Shields would need a "shared" value, and the final's result already answers the question.
- Non-European super cups and intercontinental cups.

## Decisions

### 1. Six competitions, named as their current Wikipedia articles

Each super cup is one competition across its names, as the Europa League is across the UEFA Cup years: the FA Charity Shield is the FA Community Shield, the DFB-Supercup is the DFL-Supercup, and the European Super Cup is the UEFA Super Cup. The competitions take their QIDs from Wikidata.

The DFL-Supercup is the exception. English Wikipedia's article has been titled `Franz Beckenbauer Supercup` since the 2025 renaming, but the competition keeps the name its other 25 editions had (DFB- or DFL-Supercup). *Alternative:* the article title. That would name 25 of the 26 editions after a name they never had.

### 2. A heading that names no stage is a super cup's final

In a `SUPER_CUP` competition, a box whose headings, after the existing drops, leave no label, or leave only `Match`, `Match details` or `Details`, reads as `Final`. Elsewhere such a box still fails the season, so a stray box in a league or cup article can't slip in as a final.

- `Match details / First leg` → `Final`, first leg; `Matches / Semi-finals` → `SF`; `Matches / Final` → `FINAL`; `Replay / Details` → `FINAL`, a replay.
- The 1951 Community Shield article puts its box under `Background / Details`. That season gets `rounds: {Background: Final}` rather than a broader rule.

*Alternative:* `rounds: {Match: Final, Match details: Final, …}` on every edition. That's about 270 identical lines, and a new edition would fail until someone added it.

### 3. Labels from the edition articles

A season's label is its article's year (`1973`), or its season (`2024-25`) where the article is named that way, as recent Supercoppa articles are. `start_year` is that year, even for editions played the following January (the 1973 UEFA Super Cup was played in January 1974). The matches keep their real dates.

### 4. Pins from the redirect target

Several titles redirect to another edition (`1974 European Super Cup` to 1973's). Pins name the article the redirect ends at, and an edition appears once, which is what `just wikipedia-pins` prints.

### 5. Teams

Corinthian F.C. (Q1132931) is added. The 1986 UEFA Super Cup links `CSA Steaua București (football)` (Q39487082), and FCSB, as the European Cup seasons know it, gets that QID as `reference_wikidata`. The 1950 and 1961 Community Shields, which an FA XI played, are left out (proposal).

## Risks / Trade-offs

- [A new edition article puts its box under a heading the rule doesn't know] → The season fails naming the heading, as today, and gets a `rounds` entry.
- [Shared shields read as draws without a winner] → That's what they were. The README says so.
- [Wikipedia errors] → Stored as Wikipedia gives them, as for other Wikipedia seasons. Two-legged ties make an error easy to spot, because the legs must add up to the aggregate the article states, and the PRs report any that don't.

## Migration Plan

None. Seeds and code only.

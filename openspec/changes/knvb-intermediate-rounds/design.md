# Design

## Context

The Dutch reader maps headings to round labels and the tie check orders rounds by stage and number. `Tussenronde` has no number, and its place differs by season: after the first, second, third or fifth round.

## Goals / Non-Goals

**Goals:** read the seasons whose only obstacle is the intermediate round.

**Non-Goals:** reserve sides, or rounds whose winners the pages don't carry on.

## Decisions

### D1. Number the rounds in order, per season

The season's `rounds` renames the intermediate round and every numbered round after it to its place among the rounds played. A new stage or a fractional number would need a schema change for ten seasons; numbering in order keeps the labels within what the API already returns, and the README says so.

## Risks / Trade-offs

- **Labels differ from the page's:** `Tweede ronde` may be Round 3. Accepted, and documented per season in the README.

# Design

## Context

See proposal.md. Super cups are read from the match boxes of their edition articles. In a `SUPER_CUP` competition, a box under a heading that names no stage (`Match`, `Match details`, `Details`) is the final (european-super-cups-from-wikipedia D2). Clubs resolve through the QID of the article a box links.

## Decisions

### D1. Format `SUPER_CUP`, scope `INTERCONTINENTAL`

The Intercontinental Cup is a play-off between two champions, which is what `SUPER_CUP` means, and it crosses confederations. It stays a competition of its own, not seasons of the FIFA Club World Cup: the two overlapped in 2000, and FIFA's 2017 recognition named both competitions' winners without merging them.

*Alternative:* `TOURNAMENT`. It has no group or league phase, so no.

### D2. One season per edition, labelled by year

Seasons are labelled `1960` to `2004` like their articles, with `start_year` the same year, as the UEFA Super Cup's are. An edition played the following year keeps its label and its real match dates (1974, 1977, 1979).

### D3. Legs and play-offs are all `FINAL`

Matches are told apart by date. This is what the reader already does, and it matches the UEFA Super Cup's two-legged editions. Until 1968 a split tie went to a play-off on points rather than aggregate. The API serves matches, not tie winners, so this needs no model.

## Risks / Trade-offs

- [An edition article is later split or restructured] → It's read only at its pinned revision, and `just wikipedia-pins` shows the diff before a pin moves.

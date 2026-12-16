# Design

## Context

See proposal.md. Squads of style `wikipedia` come from the pinned squads article alone; each heading names a team through its spellings or name, or the seed's `sections` (euro-and-copa-america-squads D1, D2). A row's QID is that of the article it links, from `seeds/wikipedia_qids.yaml`.

## Decisions

### D1. Data only, with `sections` for old names

The 35 editions get `squads: {style: wikipedia, wikipedia: …}`. Seven of them also get `sections`, mapping a heading with an old country name to the team's QID. The alternative was to add the old names as team spellings, but spellings are openfootball's, and these names aren't.

### D2. A QID linked from two teams is no player's

After the titles resolve, a QID that rows of more than one section link is set aside: those rows count as unlinked. A player can't be in two teams' squads at one tournament, so such a QID names something else, such as the list article or a club. Within one section a shared QID stays as today: the identity pass gives it to one entry and keeps the two apart (Hienghène 2019, wikipedia-squads-and-coaches). The rule applies to annotated squads too. No stored season has a QID shared across teams, so none changes.

*Alternative:* list such titles per season in the seed. That would take one entry per redirect, and a new pin could bring more.

## Risks / Trade-offs

- [About 1,000 early entries with neither a QID nor a date of birth] → Each stays a person of its own, as in the early Copa América. The README lists this as a known gap.

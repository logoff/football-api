# Design

## Context

See proposal.md. `group_people` groups entries by QID, then by the name rule. An entry without a birth year stays a group of its own in `group_by_rule`. `group_entries` then applies the seed's `distinct` and `same` overrides.

## Decisions

### D1. Join year-less entries by team, folded name and a 10-year window

A year-less entry is a playing entry with neither a QID nor a birth year (Wikipedia's or the file's). For each one, take the other playing entries of the same team, with the same folded name, from squads at most 10 years before or after (by season start).

- **One person with a QID or a year among them:** the entry joins that person.
- **None:** it joins the year-less ones, so a player listed by name alone in 1922 and 1926 is one person.
- **Two or more:** it stays its own.

A join that would put a person in one season twice is skipped. The step runs inside `group_people`, so the seed's `distinct` still keeps an entry apart, and `same` still joins.

*Alternatives:*

- Seed overrides (`same`) for every case would mean about 450 entries by hand, with nothing to source them beyond the name.
- A wider match, such as initials (`J. Ramírez`) or surnames alone, would guess.
- The team restriction keeps homonyms of other countries apart. The window keeps apart two players with the same nickname a generation apart, such as Brazil's Jair in the 1940s and 1979, though both of those have QIDs anyway.

## Risks / Trade-offs

- [Two different players of one team with the same full name within 10 years, neither with a year] → They would be one person. `seeds/players.yaml` `distinct` separates them once found.

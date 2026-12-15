# Design

## Context

See proposal.md. `parse_more_squads` reads `worldcup/more` and `club-worldcup/more` squad files with one pattern per row. Squad entries are keyed by `(team, season, listed name)`, and the identity pass groups them into people.

## Decisions

### D1. A birth date is optional

The pattern ends after the position, and `b. YYYY[/MM/DD]` is optional. An entry without one has no birth year, so the name rule never joins it (an entry without a birth year is its own person), and only its Wikipedia QID can.

### D2. Position `?` is no position

`?` is read as an unknown position, not dropped.

### D3. `MG` rows are not squad entries

A manager line is skipped whether or not it starts with `-,`. Coaches come from Wikipedia's coach lines (wikipedia-squads-and-coaches). The people left with no entries are removed, as the identity pass does for anyone left without entries.

*Alternative:* turn `MG` rows into coaching entries. Wikipedia already gives every edition's coaches with QIDs, and openfootball has no manager line for most squads before 1954. Checking openfootball's managers against Wikipedia's coaches is a separate, later check.

### D4. Two players under one name: the shirt number tells them apart

When one team's squad lists a name twice, each such entry's listed name becomes `<name> (<shirt>)`. That keeps the entry key unique without a migration. The identity pass and a person's name use the name without the suffix, so `display_name` stays `Pak Nam Chol` until a Wikipedia row names it (`Pak Nam-chol I`). A plain source name matches both entries and stays unlinked unless a `names` override points it at one. In all the data, only North Korea 2010 has this.

### D5. `names` overrides need squads

A `names` override names a squad entry, so a season synced without squads skips them instead of failing.

## Risks / Trade-offs

- [The 63 manager UUIDs stop resolving] → They were managers served as players, and the API is young. The proposal marks it breaking.
- \[A listed name that really ends in `(digits)`\] → None does. The suffix is added only for duplicates.

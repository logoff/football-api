## MODIFIED Requirements

### Requirement: Hits and their order

Each hit SHALL give `kind`, `id`, `name` (the entity's own name), `matched_name` (the name that matched), `score` (0 to 1, the closeness of the match), `country` (a competition's or team's country, a person's nationality), `seasons` (how many seasons the entity has in the data), `first_year` and `last_year`. An entity SHALL appear once per kind, scored by its best-matching name. Hits SHALL be ordered by `score`, then with a name equal to `q` (ignoring case and accents) first, then by `seasons`, highest first, then by `name` and `id`.

#### Scenario: More seasons first

- **WHEN** a client searches `real`
- **THEN** Real Madrid comes before Real Sociedad, both with `score` 1

#### Scenario: A whole name first

- **WHEN** a client searches `france`
- **THEN** the team France comes before Racing Club de France, both with `score` 1, though the club has more seasons

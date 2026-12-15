## MODIFIED Requirements

### Requirement: Coaching entries from squad articles

For each team section matched to a team, the sync SHALL store one coaching entry per coach the section's coach line names (`Head coach`, `Head coaches`, `Coach`, `Manager` or a caretaker label): the name as written, a role (`HEAD_COACH`, or `CARETAKER` for a caretaker label or a coach noted `(interim)` or `(caretaker)`) and the QID of the coach's linked article. A coach replaced during the tournament, whose note names the replacement (`replaced by …`), SHALL be followed by a coaching entry for the replacement, as `CARETAKER`. Flag links in the line SHALL NOT be taken for coaches.

#### Scenario: Two head coaches

- **GIVEN** the 1930 World Cup article's Argentina section, whose line reads `Head coaches: Francisco Olazar and Juan José Tramutola`, each linked
- **WHEN** the sync runs
- **THEN** Argentina 1930 has two coaching entries with role `HEAD_COACH`, in that order, each with its coach's QID

#### Scenario: Foreign coach with a flag

- **GIVEN** the 1930 Chile section, whose line is a Hungarian flag linking `Hungary` and then `György Orth`
- **WHEN** the sync runs
- **THEN** Chile 1930 has one coaching entry, `György Orth`, with György Orth's QID

#### Scenario: Coach replaced during the tournament

- **GIVEN** the pinned `1998 FIFA World Cup squads` coach line for South Korea, `Head coach: Cha Bum-kun (fired after two matches, replaced by Kim Pyung-seok for the final match)`
- **WHEN** the sync runs
- **THEN** South Korea's 1998 coaching entries are Cha Bum-kun as `HEAD_COACH` and Kim Pyung-seok as `CARETAKER`

#### Scenario: Interim coach

- **GIVEN** the pinned `2025 FIFA Club World Cup squads` coach line for Auckland City, `Manager: Paul Posa / Ivan Vicelich (interim)`
- **WHEN** the sync runs
- **THEN** Paul Posa is `HEAD_COACH` and Ivan Vicelich `CARETAKER`

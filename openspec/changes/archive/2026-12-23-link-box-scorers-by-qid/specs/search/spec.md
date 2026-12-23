## MODIFIED Requirements

### Requirement: Names searched

A competition SHALL be found by its name. A team SHALL be found by its name and by every spelling the openfootball sources gave it, without a trailing country code. A player SHALL be found by the person's display and full names and by every squad entry's listed and Wikipedia names, and a player of goals alone (catalog: Player catalog) by their display name. A player's seasons, first and last year SHALL count the seasons of their squads and of their goals' matches together. A coach SHALL be found by the person's display name and every coaching entry's listed name. A person who played and coached SHALL be found as a player and as a coach, with the same id.

#### Scenario: A source's spelling

- **GIVEN** openfootball names Inter Milan `Inter (ITA)` in some seasons
- **WHEN** a client searches `inter`
- **THEN** a hit is Inter Milan, with `matched_name` `Inter`

#### Scenario: A scorer without a squad

- **GIVEN** Gerd Müller, a player of goals alone, with goals in 9 seasons
- **WHEN** a client searches `gerd muller`
- **THEN** a hit is that player, with `seasons` 9

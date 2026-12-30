## ADDED Requirements

### Requirement: Players of goals alone

`GET /v1/players/{id}` and GraphQL `player(id:)` SHALL answer for a person a goal references, also when no squad lists them, with empty `squads`. A person who neither played nor scored SHALL NOT be a player.

#### Scenario: A scorer without squads

- **GIVEN** a person referenced by goals only
- **WHEN** a client GETs `/v1/players/{id}?expand=squads`
- **THEN** the API responds 200 with the player and `squads` `[]`

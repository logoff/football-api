# mcp Specification

## Purpose

Let LLM clients use the data through the Model Context Protocol, with the same values as the REST API and what the model needs to use them honestly.

## Requirements

### Requirement: MCP endpoint

The system SHALL serve a Model Context Protocol server at `/mcp` over Streamable HTTP, stateless, answering each request with a JSON response, without authentication, whatever host name the deployment is reached by.

#### Scenario: A client lists the tools

- **WHEN** an MCP client connects to `/mcp` and lists tools
- **THEN** it gets `search`, `list_competitions`, `list_seasons`, `get_standings`, `list_matches`, `get_match`, `get_team`, `get_team_record`, `top_scorers`, `get_player` and `get_coach`, each marked read-only

### Requirement: Tools return the REST responses

Each tool SHALL return the response of the `/v1` endpoint it wraps, for the same arguments: `search` (`/v1/search`), `list_competitions` (`/v1/competitions`), `list_seasons` (`/v1/seasons`), `get_standings` (`/v1/seasons/{id}/standings`), `list_matches` (`/v1/matches` with teams embedded), `get_match` (`/v1/matches/{id}` with every relation embedded), `get_team` (`/v1/teams/{id}` with its seasons), `get_team_record` (`/v1/teams/{id}/record`), `top_scorers` (`/v1/scorers`), `get_player` (`/v1/players/{id}` with squads) and `get_coach` (`/v1/coaches/{id}`). A request REST refuses SHALL be a tool error carrying the REST error's code and message.

#### Scenario: Search to a record

- **WHEN** a client calls `search` with `q` `argentina` and kind `team`, then `get_team_record` with the hit's id and France's as `opponent_id`
- **THEN** the record is the one `/v1/teams/{id}/record?opponent_id=…` returns

#### Scenario: Unknown id

- **WHEN** a client calls `get_match` with an id that matches nothing
- **THEN** the call is a tool error with code `not_found`

### Requirement: Instructions for the model

The server SHALL give instructions telling the model to find ids with `search`, to read `coverage` before stating that something didn't happen, that date filters leave undated matches out, and to credit openfootball, Wikipedia (CC BY-SA 4.0) and Wikidata.

#### Scenario: Instructions on connecting

- **WHEN** an MCP client initialises a connection
- **THEN** the server's instructions mention `search`, `coverage` and the sources' licences

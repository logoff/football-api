# http-caching Specification

## Purpose

Cheap, correct repeat reads of the REST API: entity tags, a cache lifetime and `HEAD`, for clients and shared caches in front of a public deployment.

## Requirements

### Requirement: Conditional GET

A `200` response to a `GET` under `/v1` SHALL carry a strong `ETag` derived from its body. A `GET` whose `If-None-Match` lists that tag (strong or weak) or `*` SHALL get `304 Not Modified` with the same `ETag` and `Cache-Control` and no body. Other responses SHALL carry no `ETag` from this rule.

#### Scenario: Revalidating an unchanged list

- **GIVEN** a client that fetched `/v1/competitions` and got `ETag: "abc"`
- **WHEN** it GETs `/v1/competitions` with `If-None-Match: "abc"` and the data hasn't changed
- **THEN** the response is `304` with no body and `ETag: "abc"`

#### Scenario: A different tag gets the body

- **WHEN** a client GETs `/v1/competitions` with `If-None-Match: "other"`
- **THEN** the response is `200` with the body and its own `ETag`

#### Scenario: Errors carry no tag

- **WHEN** a client GETs `/v1/teams/{unknown id}`
- **THEN** the response is `404` with no `ETag` and no `Cache-Control`

### Requirement: Cache lifetime

A `200` or `304` response to a `GET` under `/v1` SHALL carry `Cache-Control: public, max-age=300`.

#### Scenario: Shared caches may keep a list

- **WHEN** a client GETs `/v1/seasons`
- **THEN** the response has `Cache-Control: public, max-age=300`

### Requirement: HEAD requests

A `HEAD` request to any path but `/mcp` SHALL get the status and headers a `GET` of the same URL would, with no body. `GET /mcp` opens the MCP event stream, so `HEAD /mcp` stays the MCP server's to answer.

#### Scenario: HEAD of an API path

- **WHEN** a client sends `HEAD /v1/competitions`
- **THEN** the response is `200` with the `GET`'s `Content-Type`, `ETag` and `Cache-Control`, and no body

#### Scenario: HEAD of an unknown path

- **WHEN** a client sends `HEAD /v1/nothing`
- **THEN** the response is `404` with no body

# showcase-site Specification

## Purpose

A static site in `site/` that explains the project, the API and the MCP server, with live demos that call the API, and the cross-origin access that lets it live on another host.

## Requirements

### Requirement: Showcase pages

The repository SHALL hold a static site in `site/`, made of HTML, CSS and JavaScript with no build step: a home page with live demos, and pages for the MCP server, the API, and the data's sources and coverage. Every relative link between its pages SHALL lead to a page that exists.

#### Scenario: Opening the site

- **WHEN** a visitor opens `site/index.html` with the API reachable
- **THEN** the page explains the project and its demos answer from the API

### Requirement: Live demos

The home page SHALL let a visitor search names, compare two teams head-to-head, list a competition's top scorers with how many seasons list scorers, and show a season's table, all from the REST API. When the API can't be reached, each demo SHALL say so.

#### Scenario: Head-to-head

- **WHEN** a visitor picks Argentina and France
- **THEN** the demo shows the record from `/v1/teams/{id}/record?opponent_id=…` and the matches between them

#### Scenario: API unreachable

- **WHEN** the API doesn't answer
- **THEN** each demo shows a message saying the API can't be reached

### Requirement: API address

The site SHALL read the API's address from `site/config.js`, defaulting to the origin it's served from, and a page's `api` query parameter SHALL override it. The MCP page SHALL show connection commands for the MCP address derived from it.

#### Scenario: Preview against another API

- **WHEN** a visitor opens `index.html?api=http://localhost:8000`, or `mcp.html` with the same parameter
- **THEN** the home page's demos call `http://localhost:8000/v1/…`, and the MCP page's commands show `http://localhost:8000/mcp`

### Requirement: MCP page lists the tools

The MCP page SHALL list exactly the tools the MCP server offers.

#### Scenario: A tool added to the server

- **GIVEN** a tool added to the MCP server and not to the page
- **WHEN** the tests run
- **THEN** they fail

### Requirement: Cross-origin reads

The API SHALL allow cross-origin requests from any origin, without credentials, for `GET` and `POST`, answering preflight requests.

#### Scenario: A page on another origin

- **WHEN** a browser on `https://example.org` GETs `/v1/competitions`
- **THEN** the response has `Access-Control-Allow-Origin: *`

### Requirement: Served at the API's root

The API SHALL serve the site's folder, named by `SITE_DIR` (default `site`), at `/`: the home page for `/` and each file by its name. Every API path (`/v1`, `/graphql`, `/mcp`, `/healthz`, `/docs`, `/redoc`, `/openapi.json`) SHALL answer as before, and a path neither the API nor the folder has SHALL get the API's JSON 404. Without the folder the API SHALL run without the site. The container image SHALL include the site.

#### Scenario: Home page at the root

- **WHEN** a client GETs `/`
- **THEN** the API responds 200 with the site's `index.html`

#### Scenario: Docs unchanged

- **WHEN** a client GETs `/docs`
- **THEN** the API responds with its interactive documentation, as before

#### Scenario: Unknown path

- **WHEN** a client GETs `/nothing-here`
- **THEN** the API responds 404 with `{"error": {"code": "not_found", …}}`

### Requirement: Crawler and preview metadata

The site SHALL serve `robots.txt` allowing every path, and an SVG favicon that every page links. Every page SHALL carry `og:title`, `og:description`, `og:type` and `twitter:card` meta tags matching its title and description. No page or file SHALL name the deployment's address.

#### Scenario: robots.txt allows crawling

- **WHEN** a client GETs `/robots.txt`
- **THEN** the response is `200` text allowing all user agents

#### Scenario: A shared link previews

- **WHEN** a chat app reads `/mcp.html`
- **THEN** it finds `og:title` and `og:description` equal to the page's title and meta description

### Requirement: Limits and caching documented

The API page SHALL say how a client stays within a public deployment's limits: a `429` means back off and retry, `ETag` revalidation makes repeat reads cheap, lists page with `limit` and `cursor`, and GraphQL queries have cost limits.

#### Scenario: The API page explains limits

- **WHEN** a reader opens `/api.html`
- **THEN** a "Limits and caching" section covers `429`, `ETag`, paging and GraphQL limits

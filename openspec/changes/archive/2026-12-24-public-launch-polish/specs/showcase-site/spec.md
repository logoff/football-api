## ADDED Requirements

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

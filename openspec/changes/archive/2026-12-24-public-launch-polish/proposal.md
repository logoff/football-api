## Why

The API, GraphQL, MCP and site are public behind a proxy that limits each client. Before announcing them, what a client, a crawler or a chat app sees should be right. The data changes once a night, but `/v1` responses carry no caching headers, so every client and cache refetches everything. `HEAD` on any API path answers 404. The site has no `robots.txt`, no favicon and no link-preview metadata. The docs say a deployment rate-limits, but not what a client sees when it hits the limit or how to stay under it.

## What Changes

- `/v1` GET responses carry a strong `ETag` and `Cache-Control: public, max-age=300`, and a matching `If-None-Match` gets `304 Not Modified` with no body. Errors aren't cached.
- `HEAD` works wherever `GET` does: the same status and headers, no body.
- The site serves `robots.txt` (everything allowed), an SVG favicon, and Open Graph and Twitter card tags on every page. Absolute URLs are left out because the repo doesn't name its deployment.
- The API page and the README get a "Limits and caching" section: `429` from the proxy, back off and retry, use `ETag`s, page with `limit`/`cursor`, and GraphQL's own cost limits.

## Capabilities

### New Capabilities

- `http-caching`: conditional GETs, cache lifetime and `HEAD` for the REST API.

### Modified Capabilities

- `showcase-site`: crawler and link-preview metadata.

## Impact

- An ASGI middleware in `api/`, applied to `/v1` only (GraphQL and MCP are POST).
- `site/`: `robots.txt`, `favicon.svg`, meta tags in the four pages, a section on `api.html`.
- README Security posture. No schema or data change.

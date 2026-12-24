## Context

Every `/v1` response is computed from a database that the nightly sync changes once a day. The proxy in front of a public deployment limits each client IP and caps concurrent requests. It answers `429` past the limit and knows nothing about the API. Static site files already get `ETag` and `Last-Modified` from Starlette's `StaticFiles`. FastAPI routes declared with `@get` don't answer `HEAD`.

## Goals / Non-Goals

**Goals:** cheap repeat reads for clients and shared caches; correct `HEAD`; a site that previews well when its link is shared and that crawlers may index; limits documented where clients look.

**Non-Goals:** API keys or per-key limits (a later gateway change); caching GraphQL or MCP (POST); a sitemap or absolute `og:url` (they need the deployment's address, which the repo doesn't name); changing the proxy's limits.

## Decisions

### D1. An ETag from the body, for `/v1` GETs only

A middleware buffers a `200` JSON response to a `GET` under `/v1`, hashes the body (SHA-256, first 32 hex digits, quoted), and sets `ETag`. A request whose `If-None-Match` lists that tag, or `*`, gets `304` with the `ETag` and `Cache-Control` and no body. Weak tags (`W/"..."`) compare by their opaque part, as RFC 9110 does for `If-None-Match`. Hashing the body costs one pass over a response that is already in memory, and it is exact without tracking per-resource versions. Errors and non-`200` responses pass through untouched.

### D2. Five minutes, public

`Cache-Control: public, max-age=300`. The data is anonymous and the same for every client, so shared caches may keep it. Five minutes bounds staleness after a sync and still absorbs bursts, such as a page of demos or a model calling the same tool repeatedly. Revalidation with the `ETag` is cheap after that.

### D3. `HEAD` as `GET` without the body

The middleware runs a `HEAD` request on any path as a `GET` and drops the body, keeping the status and headers (`Content-Length` included, as RFC 9110 allows). The site's static files already answer `HEAD`, so for them this is a no-op. `/mcp` is left out: its `GET` opens the MCP event stream, which a `HEAD` must not wait on.

### D4. Site metadata without the address

`robots.txt` allows everything and names no sitemap. A sitemap needs absolute URLs. Each page gets `og:title`, `og:description`, `og:type` and `twitter:card` (`summary`) from its existing title and description. There's no `og:image` or `og:url`, both of which would need absolute addresses. A deployment that wants them can add them where it sets `config.js`. The favicon is a small SVG ball, linked from each page.

### D5. Limits documented, not enforced here

Rate limits stay the proxy's (README Security posture). The docs give what a client needs: a `429` means back off and retry, `ETag`s make repeat reads cheap, lists page with `limit` and `cursor`, and GraphQL has its own cost limits.

## Risks / Trade-offs

- A cache may serve data up to five minutes old after a sync. → The sync runs at night, and the window is short.
- Buffering `/v1` responses for hashing holds each in memory. → They are already built in memory and capped by `limit`.

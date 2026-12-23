# Design

## Context

The API is anonymous and read-only, and is public behind a reverse proxy. It sends no CORS headers, so a browser page on another origin can't read it. The repository is Python. The project keeps deployment details out of the repository.

## Goals / Non-Goals

**Goals:**

- In a minute, a visitor understands what the data is, can try it on real data, and can connect an LLM client.
- The site is honest about coverage, as the API is.
- Nothing to build or install: open `site/index.html` with an API address and it works.

**Non-Goals:**

- Hosting and its configuration (a later step).
- A full API explorer: `/docs` and `/graphql` already are one, and the site links to them.
- Translations.

## Decisions

### D1. Plain HTML, CSS and JavaScript

Four pages share one stylesheet and one script. There are no frameworks, no dependencies and no build. The live demos are a few hundred lines of `fetch` and DOM code, and any static host can serve the folder as it is.

Alternative: a static site generator (Astro). It brings components and Markdown, but also a node toolchain in a Python repository for four pages.

### D2. The API address is configuration

`site/config.js` sets `window.FOOTBALL_API`, empty by default, meaning the origin serving the site. A deployment replaces the file, and `?api=<url>` on any page overrides it for previews. The MCP page shows the MCP address built from it, `<api>/mcp`, so the commands to copy are always right.

### D3. Live demos read the REST API

Every demo calls `/v1` and draws what comes back: search as you type, a head-to-head from two searched teams (`/record` and `/matches?opponent_id`), top scorers with a coverage line (`n of m seasons list scorers`), and a season's table. When the API can't be reached, a demo says so instead of showing nothing. No data is stored in the site.

### D4. CORS: any origin, reads only

The app answers cross-origin requests from any origin, without credentials, for `GET`, `POST` (GraphQL and MCP) and preflight `OPTIONS`. The data is public and nothing depends on cookies, so this exposes nothing new. It lets the site live on any host, and lets anyone build a browser page on the API.

### D5. Tests keep the site in step

- The MCP page's tool table lists exactly the MCP server's tools.
- Every relative link between pages resolves to a file in `site/`.
- A cross-origin `GET` gets `Access-Control-Allow-Origin: *`.

## Risks / Trade-offs

- **Hand-written HTML drifts:** the tool list is tested; the prose isn't. It's kept short and points to `/docs` for details.
- **Third-party pages calling the API:** the same anonymous traffic as today, behind the same proxy limits.

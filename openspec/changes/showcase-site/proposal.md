# Proposal

## Why

The API now answers the questions people ask about football history (search, records, top scorers), and LLM clients can use it through the MCP server. Nothing shows that to someone who hasn't read the README. A showcase site should explain the project in a minute, let visitors try it on the real data, and make connecting an LLM client a copy-paste.

## What Changes

- **A static site in `site/`:** plain HTML, CSS and JavaScript, with no build step. Four pages:
  - **Home:** what the data covers, and live demos against the API: search, a head-to-head, top scorers with their coverage, and a season's table.
  - **MCP:** what it is, how to connect Claude Code, Claude Desktop and other clients, the tools, and example questions.
  - **API:** REST, GraphQL, search and records, with copyable requests.
  - **Data:** sources and licences, coverage, verification, and what the data can't say.
- **A configurable API address:** `site/config.js` sets where the API is, by default the origin the site is served from. A deployment points it at the API, so no address lives in the repository.
- **CORS on the API:** any origin may read, without credentials, so the site, and any browser page, can call the API from another origin.

## Capabilities

### New Capabilities

- `showcase-site`: the site's pages, live demos and API address, and cross-origin reads.

### Modified Capabilities

None.

## Impact

- **Code:** `site/` (HTML, CSS, JS); CORS middleware in the app.
- **Tests:** the site's tool list matches the MCP server's; its pages link only to pages that exist; CORS headers.
- **Hosting:** not part of this change. Any static host works, or the API's own origin.
- **Docs:** README mentions the site and how to preview it.
- **PRs:** this proposal, the site with CORS, the archive.

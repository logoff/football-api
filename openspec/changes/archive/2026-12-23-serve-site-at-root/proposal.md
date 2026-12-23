## Why

The showcase site lives in `site/`, but nothing serves it: a deployment of the API answers `/` with a 404, and the site would need a second host. The API already has the routes the site calls, and the site defaults to calling the origin it's served from.

## What Changes

- The API serves `site/` at `/`: `index.html` for `/`, and the other pages, stylesheet and scripts by name. `/v1`, `/graphql`, `/mcp`, `/docs`, `/redoc`, `/openapi.json` and `/healthz` are unchanged, and an unknown path still gets the JSON 404.
- `SITE_DIR` names the folder (default `site`); without it the API runs without the site.
- The container image includes `site/`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `showcase-site`: the API serves the site at its root.

## Impact

- `app.py`, `settings.py`, `Dockerfile`, README; tests.
- A deployment that routes every path to the API serves the site with no other change; its demos and MCP commands use that origin.

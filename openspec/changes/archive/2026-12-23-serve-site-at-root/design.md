## Context

`site/` is static HTML, CSS and JavaScript whose demos call `window.FOOTBALL_API`, empty meaning the serving origin (showcase-site D2). The API is a FastAPI app; its routes are `/v1/…`, `/graphql`, `/mcp`, `/healthz` and FastAPI's `/docs`, `/redoc` and `/openapi.json`.

## Decisions

### D1. A static mount at `/`, after every route

`create_app` mounts Starlette's `StaticFiles(directory=SITE_DIR, html=True)` at `/` after all other routes, so a route always wins and the mount only answers paths nothing else does. `html=True` serves `index.html` for `/`. A path the folder lacks raises the same `HTTPException` a route does, so it gets the API's JSON 404.

*Alternative:* a reverse proxy or a second container serving the files. Rejected for now: one image, one origin, and the site's same-origin default then works with no configuration.

### D2. The folder is a setting

`SITE_DIR` (default `site`, relative to the working directory like `seeds`) names the folder. When it doesn't exist, as in a checkout run from elsewhere, the app starts without the mount and logs it.

### D3. The image carries the site

The Dockerfile copies `site/` to `/app/site`, beside `seeds/`.

## Risks / Trade-offs

- [A site file named like an API path] → routes come first, so the API always wins; the site has no such files.
- [The site's files go through the API's rate limit] → they are seven small files, cached by the browser.

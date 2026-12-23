## ADDED Requirements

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

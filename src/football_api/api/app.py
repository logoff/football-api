import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from mcp.server.transport_security import TransportSecuritySettings

from football_api.api import v1
from football_api.api.errors import install_error_handlers
from football_api.api.http_cache import HttpCacheMiddleware
from football_api.api.graphql.schema import graphql_router
from football_api.api.mcp_server import create_mcp_server
from football_api.infra.settings import get_settings

log = logging.getLogger(__name__)

DESCRIPTION = """
Football (soccer) statistics from public-domain [openfootball](https://github.com/openfootball)
data, with Wikidata identifiers.

**Conventions**

- Every identifier is a UUID, in paths and in filters (`season_id`, `team_id`, …).
  List a resource to find IDs by name.
- Lists are cursor-paginated: pass a page's `next_cursor` as `cursor`.
- Related resources are embedded on request with `expand=…`.
- Timestamps are UTC (`Z`).
- Errors use `{"error": {"code", "message", "details"}}`.
- The same data is also served read-only over GraphQL at `/graphql` (open it in a browser for an explorer).
- LLM clients can use it through the Model Context Protocol at `/mcp` (Streamable HTTP, no sign-in).
- The site at `/` explains the project and shows the API at work.

**Coverage.** Goal scorers, squads, line-ups, substitutions and cards exist only for some
competitions and seasons; every season and match says which in a `coverage` field. Line-ups,
substitutions and cards (`expand=lineups,substitutions,cards`) cover every FIFA World Cup and
FIFA Club World Cup, the 2025-26 Premier League, La Liga, Bundesliga, Serie A and Ligue 1, and,
from German Wikipedia, every UEFA European Championship, most Copa Américas, Africa Cup of Nations
matches and the continental club finals; `partial` says a season has only some matches' line-ups,
substitutions or cards.
The Eredivisie's 2010-11 to 2017-18 seasons list sendings-off only, with `cards` coverage `dismissals`.
"""


def create_app() -> FastAPI:
    mcp = create_mcp_server()
    # Public, read-only and anonymous: the Host check that guards local servers is off (mcp-server D1).
    mcp_app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        async with mcp.session_manager.run():
            yield

    app = FastAPI(
        lifespan=lifespan,
        title="Football API",
        version="0.1.0",
        description=DESCRIPTION,
        openapi_tags=[
            {"name": "catalog", "description": "Competitions, seasons, teams, players, venues"},
            {"name": "matches", "description": "Fixtures, results, goal scorers, line-ups and cards"},
            {"name": "search", "description": "Competitions, teams, players and coaches by name"},
            {"name": "records", "description": "Team records, head-to-head and top scorers"},
        ],
    )
    install_error_handlers(app)
    # Public, anonymous data: any page may read it, without credentials (showcase-site D4).
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST"], allow_headers=["*"])
    # ETags, cache lifetime and HEAD, outside CORS so its headers are tagged too (public-launch-polish D1–D3).
    app.add_middleware(HttpCacheMiddleware)

    @app.get("/healthz", tags=["ops"], summary="Liveness check")
    async def healthz() -> dict[str, str]:  # pyright: ignore[reportUnusedFunction]
        return {"status": "ok"}

    app.include_router(v1.router)
    app.include_router(graphql_router(), prefix="/graphql", include_in_schema=False)
    app.router.routes.extend(mcp_app.routes)  # one route, `/mcp`; a mount would redirect `/mcp` to `/mcp/`
    # The showcase site at `/`, after every route so that a route always wins; a file it lacks gets
    # the API's JSON 404 (serve-site-at-root D1, D2).
    site = get_settings().site_dir
    if site.is_dir():
        app.mount("/", StaticFiles(directory=site, html=True), name="site")
    else:
        log.info("no site at %s; serving the API alone", site)
    return app


app = create_app()

"""The showcase site stays in step with the API (showcase-site spec, design D5)."""

import re
from html.parser import HTMLParser
from pathlib import Path

import httpx
import pytest

from football_api.api.mcp_server import create_mcp_server

SITE = Path(__file__).parent.parent / "site"
PAGES = sorted(SITE.glob("*.html"))


class _Collect(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.cells: list[str] = []
        self._in_tools = False
        self._first_cell: bool | None = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"] or "")
        if tag == "table" and a.get("id") == "tools":
            self._in_tools = True
        if tag == "td" and self._first_cell is None:
            self._first_cell = True
        if tag == "tr":
            self._first_cell = None  # the row's first `td`, not a header
        for attr in ("href", "src"):
            if a.get(attr):
                self.links.append(a[attr] or "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "table":
            self._in_tools = False
        if tag == "td":
            self._first_cell = False

    def handle_data(self, data: str) -> None:
        if self._in_tools and self._first_cell is True and data.strip():
            self.cells.append(data.strip())


def parse(page: Path) -> _Collect:
    c = _Collect()
    c.feed(page.read_text())
    return c


def test_pages_exist() -> None:
    assert {p.name for p in PAGES} == {"index.html", "mcp.html", "api.html", "data.html"}


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_relative_links_resolve(page: Path) -> None:
    for link in parse(page).links:
        if re.match(r"^(https?:|#|mailto:)", link):
            continue
        assert (SITE / link.split("#")[0]).is_file(), f"{page.name} links to {link}"


async def test_mcp_page_lists_the_server_tools() -> None:
    tools = {t.name for t in await create_mcp_server().list_tools()}
    assert set(parse(SITE / "mcp.html").cells) == tools


def test_demos_have_their_elements() -> None:
    """Every element app.js looks up by id on the home page exists there."""
    wanted = set(re.findall(r'getElementById\("([\w-]+)"\)', (SITE / "app.js").read_text()))
    wanted |= {i for ids in re.findall(r"for \(const id of \[([^\]]+)\]", (SITE / "app.js").read_text()) for i in re.findall(r'"([\w-]+)"', ids)}
    assert wanted and wanted <= parse(SITE / "index.html").ids


def test_config_defaults_to_the_serving_origin() -> None:
    assert re.search(r'window\.FOOTBALL_API = "";', (SITE / "config.js").read_text())


@pytest.mark.db
async def test_cross_origin_reads(client: httpx.AsyncClient) -> None:
    resp = await client.get("/v1/competitions?limit=1", headers={"Origin": "https://example.org"})
    assert resp.status_code == 200 and resp.headers["access-control-allow-origin"] == "*"
    assert "access-control-allow-credentials" not in resp.headers
    preflight = await client.options(
        "/graphql",
        headers={"Origin": "https://example.org", "Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"},
    )
    assert preflight.status_code == 200 and "POST" in preflight.headers["access-control-allow-methods"]


# --- served at the API's root (serve-site-at-root) ------------------------------------


@pytest.mark.db
async def test_site_at_the_root(client: httpx.AsyncClient) -> None:
    home = await client.get("/")
    assert home.status_code == 200 and home.headers["content-type"].startswith("text/html")
    assert home.text == (SITE / "index.html").read_text()
    page = await client.get("/mcp.html")
    assert page.status_code == 200 and "<table id=\"tools\">" in page.text
    assert (await client.get("/app.js")).headers["content-type"].startswith(("text/javascript", "application/javascript"))


@pytest.mark.db
async def test_api_paths_unchanged_beside_the_site(client: httpx.AsyncClient) -> None:
    assert (await client.get("/healthz")).json() == {"status": "ok"}
    docs = await client.get("/docs")
    assert docs.status_code == 200 and "swagger" in docs.text.lower()
    assert (await client.get("/openapi.json")).json()["info"]["title"] == "Football API"
    assert (await client.get("/v1/competitions?limit=1")).status_code == 200
    graphql = await client.post("/graphql", json={"query": "{ __typename }"})
    assert graphql.json() == {"data": {"__typename": "Query"}}


@pytest.mark.db
async def test_unknown_path_gets_the_json_404(client: httpx.AsyncClient) -> None:
    for path in ("/nothing-here", "/v1/nothing-here"):
        resp = await client.get(path)
        assert resp.status_code == 404 and resp.json()["error"]["code"] == "not_found", path


def test_api_runs_without_the_site(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from football_api.api.app import create_app
    from football_api.infra.settings import get_settings

    monkeypatch.setenv("SITE_DIR", str(tmp_path / "missing"))
    get_settings.cache_clear()
    try:
        assert not any(getattr(r, "name", None) == "site" for r in create_app().routes)
    finally:
        get_settings.cache_clear()


# --- crawler and preview metadata (public-launch-polish) -----------------------------


class _Meta(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.meta: dict[str, str] = {}
        self.icons: list[str] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        if tag == "meta" and (key := a.get("property") or a.get("name")):
            self.meta[key] = a.get("content", "")
        if tag == "link" and a.get("rel") == "icon":
            self.icons.append(a.get("href", ""))
        self._in_title = tag == "title"

    def handle_endtag(self, tag: str) -> None:
        self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_pages_preview_when_shared(page: Path) -> None:
    m = _Meta()
    m.feed(page.read_text())
    assert m.meta["og:title"] == m.title and m.meta["og:description"] == m.meta["description"]
    assert m.meta["og:type"] == "website" and m.meta["twitter:card"] == "summary"
    assert m.icons == ["favicon.svg"]


def test_site_names_no_deployment_address() -> None:
    """Absolute links go to sources only; the deployment's address stays out (D4)."""
    allowed = {"github.com", "www.w3.org"}  # sources, and the SVG namespace
    for path in SITE.iterdir():
        hosts = set(re.findall(r"https?://([^/\s\"'<>)]+)", path.read_text()))
        assert hosts <= allowed, (path.name, hosts - allowed)
    assert "og:url" not in "".join(p.read_text() for p in PAGES)
    assert "Sitemap" not in (SITE / "robots.txt").read_text()


def test_api_page_documents_limits() -> None:
    text = (SITE / "api.html").read_text()
    section = text[text.index("Limits and caching") :]
    for needle in ("429", "ETag", "If-None-Match", "cursor", "GraphQL"):
        assert needle in section, needle


@pytest.mark.db
async def test_robots_and_favicon_are_served(client: httpx.AsyncClient) -> None:
    robots = await client.get("/robots.txt")
    assert robots.status_code == 200 and robots.headers["content-type"].startswith("text/plain")
    assert robots.text.splitlines() == ["User-agent: *", "Allow: /"]
    icon = await client.get("/favicon.svg")
    assert icon.status_code == 200 and icon.headers["content-type"].startswith("image/svg+xml")


def test_pages_link_the_repository() -> None:
    """Every page links the source repository from its nav and its footer."""
    repo = 'href="https://github.com/logoff/football-api"'
    for path in PAGES:
        html = path.read_text()
        nav = html[html.index("<nav>") : html.index("</nav>")]
        footer = html[html.index("<footer>") : html.index("</footer>")]
        assert repo in nav and repo in footer, path.name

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

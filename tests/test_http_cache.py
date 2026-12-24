"""Conditional GETs, cache lifetime and HEAD (public-launch-polish)."""

import uuid

import httpx
import pytest

from football_api.api.http_cache import CACHE_CONTROL, etag_of, matches


def test_etag_is_a_quoted_hash_of_the_body() -> None:
    tag = etag_of(b"{}")
    assert tag.startswith('"') and tag.endswith('"') and len(tag) == 34
    assert etag_of(b"{}") == tag and etag_of(b"[]") != tag


def test_if_none_match_lists_strong_weak_or_any() -> None:
    assert matches('"a"', '"a"')
    assert matches('"x", W/"a"', '"a"')
    assert matches("*", '"a"')
    assert not matches('"b"', '"a"') and not matches("", '"a"')


@pytest.mark.db
async def test_list_is_tagged_and_revalidates(client: httpx.AsyncClient) -> None:
    first = await client.get("/v1/competitions?limit=2")
    assert first.status_code == 200
    tag = first.headers["etag"]
    assert tag == etag_of(first.content) and first.headers["cache-control"] == CACHE_CONTROL
    again = await client.get("/v1/competitions?limit=2", headers={"If-None-Match": tag})
    assert (again.status_code, again.content) == (304, b"")
    assert again.headers["etag"] == tag and again.headers["cache-control"] == CACHE_CONTROL
    assert (await client.get("/v1/competitions?limit=2", headers={"If-None-Match": f"W/{tag}"})).status_code == 304
    other = await client.get("/v1/competitions?limit=2", headers={"If-None-Match": '"other"'})
    assert other.status_code == 200 and other.content == first.content


@pytest.mark.db
async def test_errors_carry_no_tag(client: httpx.AsyncClient) -> None:
    resp = await client.get(f"/v1/teams/{uuid.uuid4()}")
    assert resp.status_code == 404 and "etag" not in resp.headers and "cache-control" not in resp.headers


@pytest.mark.db
async def test_only_the_rest_api_is_tagged(client: httpx.AsyncClient) -> None:
    assert "cache-control" not in (await client.get("/healthz")).headers
    graphql = await client.post("/graphql", json={"query": "{ __typename }"})
    assert "etag" not in graphql.headers


@pytest.mark.db
async def test_head_is_get_without_the_body(client: httpx.AsyncClient) -> None:
    get = await client.get("/v1/competitions?limit=1")
    head = await client.head("/v1/competitions?limit=1")
    assert (head.status_code, head.content) == (200, b"")
    for name in ("content-type", "etag", "cache-control"):
        assert head.headers[name] == get.headers[name], name
    assert (await client.head("/healthz")).status_code == 200
    page = await client.head("/mcp.html")
    assert (page.status_code, page.content) == (200, b"")
    missing = await client.head("/v1/nothing")
    assert (missing.status_code, missing.content) == (404, b"")


@pytest.mark.db
async def test_head_of_mcp_stays_the_mcp_servers(synced_db: str) -> None:
    import asyncio

    from football_api.api.app import create_app

    app = create_app()
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://football.example.org") as http:
            resp = await asyncio.wait_for(http.head("/mcp"), timeout=5)  # never the GET event stream
    assert resp.status_code != 200

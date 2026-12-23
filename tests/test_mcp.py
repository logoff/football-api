"""The MCP server: tools return the REST responses (mcp spec, mcp-server design)."""

from typing import Any, cast

import httpx
import pytest
from mcp import Client
from test_api import UNKNOWN, competition_id, get, season_id, team_id

from football_api.api.mcp_server import create_mcp_server

pytestmark = pytest.mark.db

TOOLS = {
    "search", "list_competitions", "list_seasons", "get_standings", "list_matches", "get_match", "get_team",
    "get_team_record", "top_scorers", "get_player", "get_coach",
}


def connect() -> Client:
    """An in-process MCP client, opened in the test's own task (anyio cancel scopes can't span fixtures)."""
    return Client(create_mcp_server())


async def call(mcp: Client, tool: str, **arguments: Any) -> dict[str, Any]:
    result = await mcp.call_tool(tool, {k: str(v) if hasattr(v, "hex") else v for k, v in arguments.items()})
    assert not result.is_error, result.content
    return cast(dict[str, Any], result.structured_content)


async def error(mcp: Client, tool: str, **arguments: Any) -> str:
    result = await mcp.call_tool(tool, arguments)
    assert result.is_error
    return cast(Any, result.content[0]).text


async def test_tools_are_read_only(client: httpx.AsyncClient) -> None:
    async with connect() as mcp:
        tools = (await mcp.list_tools()).tools
        assert {t.name for t in tools} == TOOLS
        assert all(t.annotations and t.annotations.read_only_hint and not t.annotations.destructive_hint for t in tools)
        assert all(t.description for t in tools)


async def test_instructions(client: httpx.AsyncClient) -> None:
    async with connect() as mcp:
        text = mcp.instructions or ""
        for needle in ("`search`", "`coverage`", "CC BY-SA 4.0", "openfootball", "Wikidata", "undated"):
            assert needle in text


async def test_search_to_a_head_to_head(client: httpx.AsyncClient) -> None:
    async with connect() as mcp:
        hits = (await call(mcp, "search", q="argentina", kinds=["team"], limit=1))["data"]
        assert hits == (await get(client, "/v1/search?q=argentina&kind=team&limit=1"))["data"]
        arg, fra = hits[0]["id"], await team_id(client, "France")
        record = await call(mcp, "get_team_record", team_id=arg, opponent_id=fra)
        assert record == await get(client, f"/v1/teams/{arg}/record?opponent_id={fra}")
        matches = await call(mcp, "list_matches", team_id=arg, opponent_id=fra)
        assert matches == await get(client, f"/v1/matches?team_id={arg}&opponent_id={fra}&expand=teams&limit=20")
        assert matches["data"][0]["home_team"]["name"] in {"Argentina", "France"}


async def test_tools_match_rest(client: httpx.AsyncClient) -> None:
    async with connect() as mcp:
        wc = await season_id(client, "FIFA World Cup")
        comp = await competition_id(client, "FIFA World Cup")
        arg = await team_id(client, "Argentina")
        pairs: list[tuple[str, dict[str, Any], str]] = [
            ("list_competitions", {}, "/v1/competitions?limit=200"),
            ("list_seasons", {"competition_id": comp}, f"/v1/seasons?competition_id={comp}&limit=200"),
            ("get_standings", {"season_id": wc}, f"/v1/seasons/{wc}/standings?expand=teams"),
            ("get_team", {"team_id": arg}, f"/v1/teams/{arg}?expand=seasons"),
            ("top_scorers", {"season_id": wc, "limit": 5}, f"/v1/scorers?season_id={wc}&limit=5"),
            ("list_matches", {"season_id": wc, "stage": "FINAL"}, f"/v1/matches?season_id={wc}&stage=FINAL&expand=teams&limit=20"),
        ]
        for tool, arguments, url in pairs:
            assert await call(mcp, tool, **arguments) == await get(client, url), tool
        [final] = (await get(client, f"/v1/matches?season_id={wc}&stage=FINAL"))["data"]
        expand = "cards,lineups,scorers,substitutions,teams,venue"
        assert await call(mcp, "get_match", match_id=final["id"]) == await get(client, f"/v1/matches/{final['id']}?expand={expand}")
        scorer = (await call(mcp, "top_scorers", season_id=wc, limit=1))["data"][0]["player"]["id"]
        assert await call(mcp, "get_player", player_id=scorer) == await get(client, f"/v1/players/{scorer}?expand=squads")


async def test_cursor_continues_a_list(client: httpx.AsyncClient) -> None:
    async with connect() as mcp:
        wc = await season_id(client, "FIFA World Cup")
        first = await call(mcp, "list_matches", season_id=wc, limit=2)
        second = await call(mcp, "list_matches", season_id=wc, limit=2, cursor=first["next_cursor"])
        rest = await get(client, f"/v1/matches?season_id={wc}&expand=teams&limit=4")
        assert first["data"] + second["data"] == rest["data"]


async def test_refusals_are_tool_errors(client: httpx.AsyncClient) -> None:
    async with connect() as mcp:
        assert (await error(mcp, "get_match", match_id=UNKNOWN)).endswith(f"not_found: match {UNKNOWN} not found")
        assert "query_too_short" in await error(mcp, "search", q="a")
        assert "opponent_without_team" in await error(mcp, "list_matches", opponent_id=UNKNOWN)
        assert "greater than or equal to 1" in await error(mcp, "top_scorers", limit=0)


async def test_over_http_with_any_host(client: httpx.AsyncClient) -> None:
    """`/mcp` in the app: stateless JSON, whatever the Host header (D1)."""
    from football_api.api.app import create_app

    app = create_app()
    headers = {"accept": "application/json, text/event-stream", "content-type": "application/json"}
    init = {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "0"}},
    }
    call_tool = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "search", "arguments": {"q": "argentina", "limit": 1}}}
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://football.example.org") as http:
            resp = await http.post("/mcp", json=init, headers=headers)
            assert resp.status_code == 200 and resp.headers["content-type"].startswith("application/json")
            assert "search" in resp.json()["result"]["instructions"]
            resp = await http.post("/mcp", json=call_tool, headers=headers)
            assert resp.json()["result"]["structuredContent"]["data"][0]["name"] == "Argentina"

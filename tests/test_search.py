"""Name search against the fixture-synced database (search spec, name-search design)."""

from typing import Any, cast

import httpx
import pytest

pytestmark = pytest.mark.db


async def search(client: httpx.AsyncClient, query: str, status: int = 200) -> list[dict[str, Any]]:
    resp = await client.get(f"/v1/search?{query}")
    assert resp.status_code == status, resp.text
    return cast(list[dict[str, Any]], resp.json().get("data"))


async def test_part_of_a_name(client: httpx.AsyncClient) -> None:
    [hit, *_] = await search(client, "q=leverkusen")
    assert hit | {"id": None} == {
        "kind": "team", "id": None, "name": "Bayer 04 Leverkusen", "matched_name": "Bayer 04 Leverkusen", "score": 1.0,
        "country": "DE", "seasons": 1, "first_year": 2024, "last_year": 2024,
    }
    team = (await client.get(f"/v1/teams/{hit['id']}")).json()
    assert team["name"] == "Bayer 04 Leverkusen"


@pytest.mark.parametrize(
    ("q", "name"),
    [
        ("monchengladbach", "Borussia Mönchengladbach"),  # without accents
        ("BORUSSIA MÖNCHENGLADBACH", "Borussia Mönchengladbach"),  # any case
        ("borusia dortmund", "Borussia Dortmund"),  # a typo
        ("copa america", "CONMEBOL Copa América"),
        ("enzo fernandez", "Enzo Fernández"),
    ],
)
async def test_first_hit(client: httpx.AsyncClient, q: str, name: str) -> None:
    hits = await search(client, f"q={q}")
    assert hits[0]["name"] == name


async def test_a_source_spelling(client: httpx.AsyncClient) -> None:
    """openfootball's `Olimpia Asuncion (PAR)`, without its country code (D2)."""
    [hit, *_] = await search(client, "q=olimpia asuncion")
    assert (hit["name"], hit["matched_name"]) == ("Club Olimpia", "Olimpia Asuncion")


async def test_each_entity_once_with_its_best_name(client: httpx.AsyncClient) -> None:
    hits = await search(client, "q=arsenal&limit=50")
    arsenal = [h for h in hits if h["name"] == "Arsenal"]
    assert len(arsenal) == 1 and arsenal[0]["matched_name"] == "Arsenal"


async def test_order_score_then_seasons(client: httpx.AsyncClient) -> None:
    hits = await search(client, "q=borussia&limit=50")
    keys = [(-h["score"], -h["seasons"], h["name"]) for h in hits]
    assert len(hits) >= 2 and keys == sorted(keys)


async def test_kind_filter_and_limit(client: httpx.AsyncClient) -> None:
    hits = await search(client, "q=copa&kind=competition,player&limit=1")
    assert [h["kind"] for h in hits] == ["competition"]
    assert all(h["kind"] == "player" for h in await search(client, "q=martinez&kind=player&limit=50"))


async def test_no_hits(client: httpx.AsyncClient) -> None:
    assert await search(client, "q=zzqqxx") == []


@pytest.mark.parametrize(
    ("query", "code"),
    [
        ("q=a", "query_too_short"),
        ("q=%20a%20", "query_too_short"),  # trimmed first
        ("q=ajax&kind=venue", "invalid_expand"),
        ("q=" + "x" * 101, "query_too_long"),
        ("q=ajax&limit=51", None),
        ("", None),
    ],
)
async def test_refused(client: httpx.AsyncClient, query: str, code: str | None) -> None:
    resp = await client.get(f"/v1/search?{query}")
    assert resp.status_code == 422, resp.text
    if code:
        assert resp.json()["error"]["code"] == code

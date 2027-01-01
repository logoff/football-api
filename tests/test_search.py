"""Name search against the fixture-synced database (search spec, name-search design)."""

from typing import Any, cast

import httpx
import pytest
from sqlalchemy import select

from football_api.domain.enums import TeamKind
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Season, Team, TeamSeason
from football_api.ingestion.seeds import CompetitionSeed, TeamSeed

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


# --- GraphQL (graphql-api spec, Top-level queries; name-search D7) --------------------------

HIT_FIELDS = "kind id name matchedName score country seasons firstYear lastYear"


@pytest.mark.parametrize(
    ("rest", "args"),
    [
        ("q=borussia&limit=50", 'q: "borussia", first: 50'),
        ("q=martinez&kind=player,coach", 'q: "martinez", kinds: [player, coach]'),
        ("q=copa", 'q: "copa"'),
    ],
)
async def test_graphql_same_hits_as_rest(client: httpx.AsyncClient, rest: str, args: str) -> None:
    from test_graphql import camel, gql

    data = await gql(client, f"{{ search({args}) {{ {HIT_FIELDS} }} }}")
    expected = camel(await search(client, rest))
    assert len(expected) > 1 and data["search"] == expected


async def test_graphql_hit_to_its_entity(client: httpx.AsyncClient) -> None:
    from test_graphql import gql

    query = """{
      teams: search(q: "leverkusen", kinds: [team], first: 1) { node { __typename ... on Team { name seasons { label } } } }
      players: search(q: "enzo fernandez", kinds: [player], first: 1) { node { ... on Player { displayName squads { shirtNumber } } } }
      competitions: search(q: "copa america", first: 1) { node { ... on Competition { name } } }
    }"""
    data = await gql(client, query)
    [team] = data["teams"]
    assert team["node"]["__typename"] == "Team" and team["node"]["name"] == "Bayer 04 Leverkusen"
    rest_id = (await search(client, "q=leverkusen&kind=team&limit=1"))[0]["id"]
    seasons = (await client.get(f"/v1/teams/{rest_id}?expand=seasons")).json()["seasons"]
    assert team["node"]["seasons"] == [{"label": s["label"]} for s in seasons]
    assert data["players"][0]["node"]["displayName"] == "Enzo Fernández" and data["players"][0]["node"]["squads"]
    assert data["competitions"] == [{"node": {"name": "CONMEBOL Copa América"}}]


@pytest.mark.parametrize(
    ("args", "code"),
    [
        ('q: "a"', "query_too_short"),
        ('q: "ajax", first: 51', "page_too_large"),
        ('q: "ajax", first: 0', "invalid_request"),
    ],
)
async def test_graphql_refused(client: httpx.AsyncClient, args: str, code: str) -> None:
    from test_graphql import codes, gql

    body = await gql(client, f"{{ search({args}) {{ name }} }}", errors=True)
    assert codes(body) == [code]


async def test_a_whole_name_first(
    fresh_db: object, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """`france` finds France before a club with more seasons whose name contains it (mcp-server D5)."""
    from football_api.api.app import create_app
    from football_api.sync import refresh_search, run_sync

    await run_sync(competitions=fixture_competitions, teams=fixture_teams, refresh_sources=False)
    async with get_sessionmaker()() as session, session.begin():
        club = Team(name="Racing Club de France", country="FR", kind=TeamKind.CLUB)
        session.add(club)
        await session.flush()
        for season in (await session.scalars(select(Season))).all():
            session.add(TeamSeason(team_id=club.id, season_id=season.id))
        await refresh_search(session)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        hits = await search(client, "q=france&kind=team")
    assert [(h["name"], h["score"]) for h in hits[:2]] == [("France", 1.0), ("Racing Club de France", 1.0)]
    assert hits[0]["seasons"] < hits[1]["seasons"]


async def test_an_undated_season_gives_the_years_of_its_label(
    fresh_db: object, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """A season without dates counts the years its label gives: `1991-92` starts in 1991, ends in 1992."""
    from football_api.api.app import create_app
    from football_api.domain.enums import SeasonStatus
    from football_api.sync import refresh_search, run_sync

    await run_sync(competitions=fixture_competitions, teams=fixture_teams, refresh_sources=False)
    async with get_sessionmaker()() as session, session.begin():
        dated = (await session.scalars(select(Season))).first()
        assert dated is not None
        club = Team(name="Undated Rovers", country="GB-ENG", kind=TeamKind.CLUB)
        session.add(club)
        for label in ("1991-92", "1929"):
            season = Season(
                competition_id=dated.competition_id, label=label, status=SeasonStatus.COMPLETED,
                scorers_coverage=dated.scorers_coverage, players_coverage=dated.players_coverage, source={},
            )  # fmt: skip
            session.add(season)
            await session.flush()
            session.add(TeamSeason(team_id=club.id, season_id=season.id))
        await refresh_search(session)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        [hit] = await search(client, "q=undated rovers&kind=team")
    assert (hit["seasons"], hit["first_year"], hit["last_year"]) == (2, 1929, 1992)

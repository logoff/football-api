"""Team records and scorer tallies against the fixture-synced database (records spec)."""

from typing import Any

import httpx
import pytest
from sqlalchemy import select
from test_api import UNKNOWN, assert_error, competition_id, get, season_id, team_id

from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Goal, Person
from football_api.ingestion.seeds import CompetitionSeed, TeamSeed

pytestmark = pytest.mark.db

LINE = ("played", "won", "drawn", "lost", "goals_for", "goals_against", "won_on_penalties", "lost_on_penalties", "awarded")


def line(**values: int) -> dict[str, int]:
    return {k: values.get(k, 0) for k in LINE}


async def test_head_to_head_shootout_is_a_draw(client: httpx.AsyncClient) -> None:
    """The 2022 World Cup final, 3–3 and won by Argentina on penalties (D2)."""
    arg, fra = await team_id(client, "Argentina"), await team_id(client, "France")
    rec = await get(client, f"/v1/teams/{arg}/record?opponent_id={fra}")
    final = line(played=1, drawn=1, goals_for=3, goals_against=3, won_on_penalties=1)
    assert rec["total"] == final
    assert rec["seasons"] == 1 and rec["first_kickoff"] == rec["last_kickoff"] is not None
    other_side = await get(client, f"/v1/teams/{fra}/record?opponent_id={arg}")
    assert other_side["total"] == line(played=1, drawn=1, goals_for=3, goals_against=3, lost_on_penalties=1)
    matches = (await get(client, f"/v1/matches?team_id={arg}&opponent_id={fra}"))["data"]
    assert len(matches) == 1 and {matches[0]["home_team_id"], matches[0]["away_team_id"]} == {arg, fra}


async def test_totals_add_up(client: httpx.AsyncClient) -> None:
    arg = await team_id(client, "Argentina")
    rec = await get(client, f"/v1/teams/{arg}/record")
    total = rec["total"]
    assert total["played"] == total["won"] + total["drawn"] + total["lost"] > 0
    assert total == {k: rec["home"][k] + rec["away"][k] for k in LINE}
    completed = [m for m in (await get(client, f"/v1/matches?team_id={arg}&limit=200"))["data"] if m["status"] == "COMPLETED"]
    assert total["played"] == len(completed)


async def test_record_filters(client: httpx.AsyncClient) -> None:
    arg = await team_id(client, "Argentina")
    finals = await get(client, f"/v1/teams/{arg}/record?stage=FINAL")
    assert finals["total"]["played"] == 2 and finals["seasons"] == 2  # the 2022 World Cup and the 2024 Copa América
    wc = await season_id(client, "FIFA World Cup")
    assert (await get(client, f"/v1/teams/{arg}/record?stage=FINAL&season_id={wc}"))["total"]["played"] == 1
    assert (await get(client, f"/v1/teams/{arg}/record?from=2030-01-01"))["total"] == line()
    assert (await get(client, f"/v1/teams/{arg}/record?from=2030-01-01"))["first_kickoff"] is None


async def test_record_refusals(client: httpx.AsyncClient) -> None:
    assert_error(await get(client, f"/v1/teams/{UNKNOWN}/record", 404), "not_found")
    arg = await team_id(client, "Argentina")
    assert_error(await get(client, f"/v1/matches?opponent_id={arg}", 422), "opponent_without_team")


async def test_season_top_scorers(client: httpx.AsyncClient) -> None:
    """Three scorers with 3 goals: fewer penalties first (D3). The fixture holds part of the 2022 World Cup."""
    wc = await season_id(client, "FIFA World Cup")
    tally = await get(client, f"/v1/scorers?season_id={wc}&limit=3")
    assert [(s["name"], s["goals"], s["penalties"], s["matches"]) for s in tally["data"]] == [
        ("Cody Gakpo", 3, 0, 3), ("Enner Valencia", 3, 1, 2), ("Kylian Mbappe", 3, 2, 1),
    ]
    first = tally["data"][0]
    assert first["player"]["display_name"] == "Cody Gakpo" and [t["name"] for t in first["teams"]] == ["Netherlands"]
    assert tally["coverage"] == {"seasons": 1, "seasons_with_scorers": 1, "seasons_with_partial_scorers": 0}


async def test_scorer_goals_match_the_matches(client: httpx.AsyncClient) -> None:
    """Every goal of the season that isn't an own goal is someone's, once (D3)."""
    wc = await season_id(client, "FIFA World Cup")
    tally = await get(client, f"/v1/scorers?season_id={wc}&limit=200")
    goals: list[dict[str, Any]] = []
    cursor = ""
    while True:
        page = await get(client, f"/v1/matches?season_id={wc}&expand=scorers&limit=200{'&cursor=' + cursor if cursor else ''}")
        goals += [g for m in page["data"] if m["status"] == "COMPLETED" for g in m["scorers"]]
        if not (cursor := page["next_cursor"]):
            break
    assert goals
    assert sum(s["goals"] for s in tally["data"]) == sum(1 for g in goals if not g["is_own_goal"])


async def test_scorer_filters(client: httpx.AsyncClient) -> None:
    fra = await team_id(client, "France")
    for_france = await get(client, f"/v1/scorers?team_id={fra}&limit=200")
    assert all(t["name"] == "France" for s in for_france["data"] for t in s["teams"])
    mbappe = for_france["data"][0]["player"]["id"]
    alone = await get(client, f"/v1/scorers?player_id={mbappe}")
    assert [(s["name"], s["goals"]) for s in alone["data"]] == [(for_france["data"][0]["name"], for_france["data"][0]["goals"])]


async def test_coverage_counts_seasons_without_scorers(client: httpx.AsyncClient) -> None:
    cl = await competition_id(client, "CONMEBOL Copa Libertadores")
    seasons = (await get(client, f"/v1/seasons?competition_id={cl}"))["data"]
    tally = await get(client, f"/v1/scorers?competition_id={cl}")
    without = sum(1 for s in seasons if s["coverage"]["scorers"] == "none")
    assert tally["coverage"]["seasons"] - tally["coverage"]["seasons_with_scorers"] == without


@pytest.mark.parametrize("query", ["limit=0", "limit=201"])
async def test_scorer_refusals(client: httpx.AsyncClient, query: str) -> None:
    assert (await client.get(f"/v1/scorers?{query}")).status_code == 422


async def test_own_goals_dont_count(
    fresh_db: object, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    from football_api.api.app import create_app
    from football_api.sync import run_sync

    await run_sync(competitions=[c for c in fixture_competitions if c.name == "FIFA World Cup"], teams=fixture_teams, refresh_sources=False)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        wc = await season_id(client, "FIFA World Cup")
        before = {s["name"]: s["goals"] for s in (await get(client, f"/v1/scorers?season_id={wc}&limit=200"))["data"]}
        async with get_sessionmaker()() as session, session.begin():
            goal = (await session.scalars(select(Goal).join(Person, Person.id == Goal.scorer_player_id).where(Person.display_name == "Cody Gakpo").limit(1))).one()
            goal.is_own_goal = True
        after = {s["name"]: s["goals"] for s in (await get(client, f"/v1/scorers?season_id={wc}&limit=200"))["data"]}
    assert after == before | {"Cody Gakpo": before["Cody Gakpo"] - 1}


# --- GraphQL (records spec, Records through GraphQL) -------------------------------------

LINE_FIELDS = "played won drawn lost goalsFor goalsAgainst wonOnPenalties lostOnPenalties awarded"


@pytest.mark.parametrize("filters", ["opponent", "", "stage"])
async def test_graphql_record_as_rest(client: httpx.AsyncClient, filters: str) -> None:
    from test_graphql import camel, gql

    arg, fra = await team_id(client, "Argentina"), await team_id(client, "France")
    rest, args = {"opponent": (f"opponent_id={fra}", f'opponentId: "{fra}"'), "": ("", ""), "stage": ("stage=FINAL", "stage: FINAL")}[filters]
    expected = await get(client, f"/v1/teams/{arg}/record?{rest}")
    fields = f"total {{ {LINE_FIELDS} }} home {{ {LINE_FIELDS} }} away {{ {LINE_FIELDS} }} firstKickoff lastKickoff seasons"
    data = await gql(client, f'{{ team(id: "{arg}") {{ record{f"({args})" if args else ""} {{ {fields} }} }} }}')
    assert data["team"]["record"] == camel(expected)


async def test_graphql_scorers_as_rest(client: httpx.AsyncClient) -> None:
    from test_graphql import gql

    wc = await season_id(client, "FIFA World Cup")
    expected = await get(client, f"/v1/scorers?season_id={wc}&limit=30")
    query = f"""{{ scorers(seasonId: "{wc}", first: 30) {{
      scorers {{ name goals penalties matches player {{ id displayName }} teams {{ id name }} }}
      coverage {{ seasons seasonsWithScorers }} }} }}"""
    data = (await gql(client, query))["scorers"]
    assert data["coverage"] == {"seasons": 1, "seasonsWithScorers": 1}
    assert data["scorers"] == [
        {
            "name": s["name"], "goals": s["goals"], "penalties": s["penalties"], "matches": s["matches"],
            "player": {"id": s["player"]["id"], "displayName": s["player"]["display_name"]} if s["player"] else None,
            "teams": s["teams"],
        }
        for s in expected["data"]
    ]


async def test_graphql_head_to_head_matches(client: httpx.AsyncClient) -> None:
    from test_graphql import codes, gql, nodes

    arg, fra = await team_id(client, "Argentina"), await team_id(client, "France")
    data = await gql(client, f'{{ matches(teamId: "{arg}", opponentId: "{fra}") {{ edges {{ node {{ id }} }} }} }}')
    rest = (await get(client, f"/v1/matches?team_id={arg}&opponent_id={fra}"))["data"]
    assert [n["id"] for n in nodes(data["matches"])] == [m["id"] for m in rest]
    body = await gql(client, f'{{ matches(opponentId: "{fra}") {{ edges {{ node {{ id }} }} }} }}', errors=True)
    assert codes(body) == ["opponent_without_team"]

"""API smoke tests against the fixture-synced database (catalog and matches specs).

IDs are found the way a client finds them: by listing a resource and reading names.
"""

import uuid
from datetime import UTC, datetime
from typing import Any, cast

import httpx
import pytest
from sqlalchemy import delete

from football_api.domain.enums import Stage, VerificationAspect, VerificationReference, VerificationStatus
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import MatchVerification, StandingVerification

pytestmark = pytest.mark.db

UNKNOWN = "00000000-0000-7000-8000-000000000000"


async def get(client: httpx.AsyncClient, url: str, status: int = 200) -> dict[str, Any]:
    resp = await client.get(url)
    assert resp.status_code == status, resp.text
    return cast(dict[str, Any], resp.json())


async def find(client: httpx.AsyncClient, url: str, name: str) -> dict[str, Any]:
    """Walk every page of a listing and return the item with this name."""
    cursor = ""
    while True:
        page = await get(client, f"{url}{'&' if '?' in url else '?'}limit=200{'&cursor=' + cursor if cursor else ''}")
        for item in page["data"]:
            if item.get("name") == name:
                return cast(dict[str, Any], item)
        if not page["next_cursor"]:
            raise AssertionError(f"{name} not found at {url}")
        cursor = cast(str, page["next_cursor"])


async def competition_id(client: httpx.AsyncClient, name: str) -> str:
    return cast(str, (await find(client, "/v1/competitions", name))["id"])


async def season_id(client: httpx.AsyncClient, competition: str) -> str:
    [season] = (await get(client, f"/v1/seasons?competition_id={await competition_id(client, competition)}"))["data"]
    return cast(str, season["id"])


async def team_id(client: httpx.AsyncClient, name: str) -> str:
    return cast(str, (await find(client, "/v1/teams", name))["id"])


def assert_error(body: dict[str, Any], code: str) -> None:
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)


async def test_healthz(client: httpx.AsyncClient) -> None:
    assert await get(client, "/healthz") == {"status": "ok"}


async def test_competitions_list_paginates(client: httpx.AsyncClient) -> None:
    first = await get(client, "/v1/competitions?limit=4")
    assert len(first["data"]) == 4 and first["next_cursor"]
    second = await get(client, f"/v1/competitions?limit=4&cursor={first['next_cursor']}")
    seen = [c["id"] for c in first["data"] + second["data"]]
    assert len(seen) == 8 and len(set(seen)) == 8
    assert second["next_cursor"] is None
    assert all("slug" not in c for c in first["data"])


async def test_competition_by_id_and_errors(client: httpx.AsyncClient) -> None:
    comp = await find(client, "/v1/competitions", "FIFA World Cup")
    assert (comp["team_kind"], comp["scope"], comp["country"]) == ("NATIONAL", "INTERCONTINENTAL", None)
    assert await get(client, f"/v1/competitions/{comp['id']}") == comp

    assert_error(await get(client, f"/v1/competitions/{UNKNOWN}", 404), "not_found")
    assert_error(await get(client, "/v1/competitions/premier-league", 422), "invalid_request")
    assert_error(await get(client, "/v1/seasons?competition_id=premier-league", 422), "invalid_request")
    assert_error(await get(client, "/v1/competitions?cursor=not-a-cursor", 422), "invalid_cursor")
    assert_error(await get(client, "/v1/competitions?limit=500", 422), "invalid_request")


async def test_competition_format_and_filter(client: httpx.AsyncClient) -> None:
    """catalog spec: `format` on competitions and the `?format=` filter."""
    cups = (await get(client, "/v1/competitions?format=CUP"))["data"]
    assert [c["name"] for c in cups] == ["FA Cup"]
    leagues = (await get(client, "/v1/competitions?format=LEAGUE"))["data"]
    assert sorted(c["name"] for c in leagues) == ["Bundesliga", "Premier League"]
    wc = await find(client, "/v1/competitions", "FIFA World Cup")
    assert wc["format"] == "TOURNAMENT"
    assert_error(await get(client, "/v1/competitions?format=FRIENDLY", 422), "invalid_request")


async def test_cup_rounds_and_repeated_pairing(client: httpx.AsyncClient) -> None:
    """matches spec: numbered cup rounds and a pairing played twice with the same home team."""
    fa_cup = await season_id(client, "FA Cup")
    round_1 = (await get(client, f"/v1/matches?season_id={fa_cup}&stage=ROUND"))["data"]
    assert [(m["matchday"], m["occurrence"], m["home_score"], m["away_score"]) for m in round_1] == [
        (1, 1, 1, 1),
        (1, 2, 2, 4),
    ]
    assert len({m["id"] for m in round_1}) == 2
    [semi] = (await get(client, f"/v1/matches?season_id={fa_cup}&stage=SF"))["data"]
    assert (semi["occurrence"], semi["decided_by"], semi["home_pens"], semi["away_pens"]) == (1, "PENALTIES", 2, 4)


async def test_awarded_flag(client: httpx.AsyncClient) -> None:
    """matches spec: `awarded` marks results decided off the pitch."""
    bundesliga = await season_id(client, "Bundesliga")
    matches = (await get(client, f"/v1/matches?season_id={bundesliga}&limit=200"))["data"]
    union, bochum = await team_id(client, "1. FC Union Berlin"), await team_id(client, "VfL Bochum")
    [awarded] = [m for m in matches if m["awarded"]]
    assert (awarded["home_team_id"], awarded["away_team_id"], awarded["home_score"], awarded["away_score"]) == (
        union,
        bochum,
        0,
        2,
    )
    assert awarded["status"] == "COMPLETED"
    assert awarded["played"] == "FULL"  # curated in the fixture awarded.yaml


async def test_played(client: httpx.AsyncClient) -> None:
    """matches spec: `played` is FULL for a match that isn't awarded, null unless COMPLETED."""
    matches = (await get(client, "/v1/matches?limit=200"))["data"]
    assert {m["played"] for m in matches if m["status"] == "COMPLETED" and not m["awarded"]} == {"FULL"}
    assert {m["played"] for m in matches if m["status"] != "COMPLETED"} == {None}


async def test_seasons(client: httpx.AsyncClient) -> None:
    pl = await competition_id(client, "Premier League")
    [season] = (await get(client, f"/v1/seasons?competition_id={pl}"))["data"]
    assert (season["label"], season["competition_id"]) == ("2024-25", pl)
    assert season["coverage"] == {"scorers": "none", "players": "none", "lineups": "none", "substitutions": "none", "cards": "none"}
    assert await get(client, f"/v1/seasons/{season['id']}") == season

    wc = await get(client, f"/v1/seasons/{await season_id(client, 'FIFA World Cup')}")
    assert (wc["starts_on"], wc["status"], wc["coverage"]) == ("2022-11-20", "COMPLETED", {"scorers": "full", "players": "full", "lineups": "full", "substitutions": "full", "cards": "full"})


async def test_season_source_and_match_license(client: httpx.AsyncClient) -> None:
    """season-sources spec: every season names its source and license, and every match carries that license."""
    pl = await get(client, f"/v1/seasons/{await season_id(client, 'Premier League')}")
    assert pl["source"] == {
        "publisher": "openfootball",
        "license": "CC0-1.0",
        "pages": [
            {
                "title": "england/2024-25/1-premierleague.txt",
                "url": "https://github.com/openfootball/england/blob/master/2024-25/1-premierleague.txt",
            },
            {
                "title": "football.json/2024-25/en.1.json",
                "url": "https://github.com/openfootball/football.json/blob/master/2024-25/en.1.json",
            },
        ],
        "also": [],
    }
    matches = (await get(client, "/v1/matches?limit=200"))["data"]
    assert matches and {m["license"] for m in matches} == {"CC0-1.0"}


async def test_teams(client: httpx.AsyncClient) -> None:
    united = await find(client, "/v1/teams?expand=seasons", "Manchester United")
    assert (united["country"], united["kind"]) == ("GB-ENG", "CLUB")
    pl_season, fa_cup = await season_id(client, "Premier League"), await season_id(client, "FA Cup")
    assert sorted(s["season_id"] for s in united["seasons"]) == sorted([pl_season, fa_cup])

    by_id = await get(client, f"/v1/teams/{united['id']}")
    assert by_id["seasons"] is None
    assert (await get(client, f"/v1/teams/{united['id']}?expand=seasons"))["seasons"] == united["seasons"]

    euro = await season_id(client, "UEFA European Championship")
    nationals = await get(client, f"/v1/teams?season_id={euro}&kind=NATIONAL")
    assert [t["name"] for t in nationals["data"]] == ["England", "Spain"]

    euro_competition = await competition_id(client, "UEFA European Championship")
    assert (await get(client, f"/v1/teams?competition_id={euro_competition}"))["data"] == nationals["data"]


async def test_players_coverage(client: httpx.AsyncClient) -> None:
    united, pl = await team_id(client, "Manchester United"), await season_id(client, "Premier League")
    none = await get(client, f"/v1/players?team_id={united}&season_id={pl}")
    assert none == {"data": [], "next_cursor": None, "coverage": {"players": "none"}}

    spain, euro = await team_id(client, "Spain"), await season_id(client, "UEFA European Championship")
    squad = await get(client, f"/v1/players?team_id={spain}&season_id={euro}&limit=200")
    assert squad["coverage"] == {"players": "full"}
    assert len(squad["data"]) == 26
    assert all(p["nationality"] == "ES" for p in squad["data"])

    argentina, wc = await team_id(client, "Argentina"), await season_id(client, "FIFA World Cup")
    players = await get(client, f"/v1/players?team_id={argentina}&season_id={wc}&limit=200")
    messi = next(p for p in players["data"] if p["display_name"] == "Lionel Messi")
    assert (messi["given_name"], messi["family_name"], messi["dob"]) == ("Lionel", "Messi", "1987-06-24")
    assert await get(client, f"/v1/players/{messi['id']}") == messi


async def test_matches_filters(client: httpx.AsyncClient) -> None:
    pl_season = await season_id(client, "Premier League")
    pl = await get(client, f"/v1/matches?season_id={pl_season}&limit=200")
    assert len(pl["data"]) == 20
    assert pl["data"][0]["kickoff_utc"] == "2024-08-16T19:00:00Z"
    assert {m["competition_id"] for m in pl["data"]} == {await competition_id(client, "Premier League")}

    united = await team_id(client, "Manchester United")
    theirs = await get(client, f"/v1/matches?team_id={united}")
    assert len(theirs["data"]) == 4  # two Premier League, the FA Cup semi-final and final
    assert all(united in (m["home_team_id"], m["away_team_id"]) for m in theirs["data"])

    window = await get(client, "/v1/matches?from=2024-08-16&to=2024-08-16")
    assert [m["kickoff_utc"][:10] for m in window["data"]] == ["2024-08-16"]

    finals = await get(client, "/v1/matches?stage=FINAL&limit=200")
    assert len(finals["data"]) == 5


async def test_match_expand_and_penalties(client: httpx.AsyncClient) -> None:
    wc = await season_id(client, "FIFA World Cup")
    [final] = (await get(client, f"/v1/matches?season_id={wc}&stage=FINAL&expand=teams,venue,scorers"))["data"]
    assert (final["home_team"]["name"], final["away_team"]["name"]) == ("Argentina", "France")
    assert (final["home_score"], final["away_score"], final["decided_by"], final["home_pens"], final["away_pens"]) == (
        3, 3, "PENALTIES", 4, 2,
    )
    assert final["venue"]["name"] == "Lusail Stadium"
    assert final["coverage"] == {"scorers": "full", "lineups": "full", "substitutions": "full", "cards": "full"}
    assert [(g["name"], g["minute"], g["is_penalty"], g["side"]) for g in final["scorers"]] == [
        ("Lionel Messi", 23, True, "HOME"),
        ("Lionel Messi", 108, False, "HOME"),
        ("Ángel Di María", 36, False, "HOME"),  # the person's accented spelling, from Copa América 2024
        ("Kylian Mbappe", 80, True, "AWAY"),
        ("Kylian Mbappe", 81, False, "AWAY"),
        ("Kylian Mbappe", 118, True, "AWAY"),
    ]
    assert all(g["player"] for g in final["scorers"])

    plain = await get(client, f"/v1/matches/{final['id']}")
    assert plain["home_team"] is None and plain["scorers"] is None
    assert_error(await get(client, f"/v1/matches/{final['id']}?expand=bench", 422), "invalid_expand")


async def test_match_events(client: httpx.AsyncClient) -> None:
    """match-events spec: lineups, substitutions, cards, referee and attendance on the match."""
    cwc = await season_id(client, "FIFA Club World Cup")
    url = f"/v1/matches?season_id={cwc}&stage=FINAL"
    [final] = (await get(client, f"{url}&expand=lineups,substitutions,cards"))["data"]
    assert (final["referee"], final["attendance"]) == ("Alireza Faghani", 81118)
    assert final["coverage"] == {"scorers": "full", "lineups": "full", "substitutions": "full", "cards": "full"}

    chelsea, psg = final["lineups"]["home"], final["lineups"]["away"]
    assert (chelsea["formation"], psg["formation"]) == ("5-3-2", "4-3-3")
    james = next(e for e in chelsea["entries"] if e["name"] == "Reece James")
    assert (james["role"], james["line"], james["is_captain"]) == ("STARTER", 2, True)
    assert james["player"]["display_name"] == "Reece James"
    assert [e["role"] for e in chelsea["entries"]] == ["STARTER"] * 11 + ["SUBSTITUTE"] * 4

    assert {"side": "AWAY", "minute": 85, "added_minute": None, "kind": "RED", "name": "Joao Neves"} == {
        k: v for k, v in next(c for c in final["cards"] if c["kind"] == "RED").items() if k != "player"
    }
    minutes = [(c["minute"], c["added_minute"] or 0) for c in final["cards"]]
    assert minutes == sorted(minutes)
    subs = final["substitutions"]
    assert [(s["minute"], s["side"]) for s in subs][:2] == [(58, "AWAY"), (61, "HOME")]
    assert (subs[1]["player_off_name"], subs[1]["player_on_name"]) == ("Enzo Fernandez", "Andrey Santos")
    assert subs[1]["player_off"]["display_name"] == "Enzo Fernández"  # the person's accented spelling

    [plain] = (await get(client, url))["data"]
    assert plain["lineups"] is None and plain["substitutions"] is None and plain["cards"] is None
    assert plain["referee"] == "Alireza Faghani"


async def test_match_without_events(client: httpx.AsyncClient) -> None:
    pl_season = await season_id(client, "Premier League")
    [match] = (await get(client, f"/v1/matches?season_id={pl_season}&limit=1&expand=lineups,substitutions,cards"))["data"]
    assert match["lineups"] == {"home": {"formation": None, "entries": []}, "away": {"formation": None, "entries": []}}
    assert match["substitutions"] == match["cards"] == []
    assert (match["referee"], match["attendance"]) == (None, None)


async def test_openapi_documents_match_events(client: httpx.AsyncClient) -> None:
    spec = await get(client, "/openapi.json")
    schemas = spec["components"]["schemas"]
    assert {"referee", "attendance", "lineups", "substitutions", "cards"} <= set(schemas["MatchOut"]["properties"])
    assert set(schemas["MatchCoverage"]["properties"]) == {"scorers", "lineups", "substitutions", "cards"}
    assert {"lineups", "substitutions", "cards"} <= set(schemas["SeasonCoverage"]["properties"])
    assert "source groups" in schemas["LineupOut"]["properties"]["formation"]["description"]
    assert "Club World Cup" in schemas["SeasonCoverage"]["properties"]["lineups"]["description"]


async def test_partial_coverage_is_exposed_honestly(client: httpx.AsyncClient) -> None:
    pl_season = await season_id(client, "Premier League")
    [match] = (await get(client, f"/v1/matches?season_id={pl_season}&limit=1&expand=scorers"))["data"]
    assert match["scorers"] == []
    assert match["coverage"] == {"scorers": "none", "lineups": "none", "substitutions": "none", "cards": "none"}


async def test_venues(client: httpx.AsyncClient) -> None:
    venues = await get(client, "/v1/venues?limit=200")
    berlin = next(v for v in venues["data"] if v["city"] == "Berlin")
    assert berlin["name"] == "Olympiastadion"
    assert await get(client, f"/v1/venues/{berlin['id']}") == berlin
    assert_error(await get(client, f"/v1/venues/{UNKNOWN}", 404), "not_found")


async def test_openapi_documents_every_endpoint(client: httpx.AsyncClient) -> None:
    spec = await get(client, "/openapi.json")
    assert set(spec["paths"]) >= {
        "/v1/competitions", "/v1/competitions/{id}", "/v1/seasons", "/v1/seasons/{id}",
        "/v1/teams", "/v1/teams/{id}", "/v1/players", "/v1/players/{id}",
        "/v1/venues", "/v1/venues/{id}", "/v1/matches", "/v1/matches/{id}",
    }
    params = {p["name"] for p in spec["paths"]["/v1/matches"]["get"]["parameters"]}
    assert {"competition_id", "season_id", "team_id"} <= params
    assert "slug" not in str(spec).lower()
    assert "coverage" in spec["info"]["description"].lower()


async def test_verification_field_and_filter(client: httpx.AsyncClient) -> None:
    """match-verification spec: `verification`, `events_verification` and `goals_verification` on matches, and their filters."""
    pl_season = await season_id(client, "Premier League")
    first, second, *_ = (await get(client, f"/v1/matches?season_id={pl_season}&limit=3"))["data"]
    checked = datetime(2026, 10, 10, 12, 0, tzinfo=UTC)
    rows = (
        (first, VerificationAspect.RESULT, VerificationStatus.VERIFIED),
        (second, VerificationAspect.RESULT, VerificationStatus.MISMATCH),
        (first, VerificationAspect.EVENTS, VerificationStatus.MISMATCH),
        (second, VerificationAspect.GOALS, VerificationStatus.UNCONFIRMED),
    )
    async with get_sessionmaker()() as session, session.begin():
        for match, aspect, status in rows:
            session.add(
                MatchVerification(
                    match_id=match["id"], reference=VerificationReference.WIKIPEDIA, aspect=aspect, status=status, checked_at=checked
                )
            )
    try:
        got = await get(client, f"/v1/matches/{first['id']}")
        assert got["verification"] == {"status": "VERIFIED", "reference": "wikipedia", "checked_at": "2026-10-10T12:00:00Z"}
        assert got["events_verification"] == {"status": "MISMATCH", "reference": "wikipedia", "checked_at": "2026-10-10T12:00:00Z"}
        assert got["home_score"] == first["home_score"]
        assert got["goals_verification"] is None
        assert (await get(client, f"/v1/matches/{second['id']}"))["events_verification"] is None
        assert (await get(client, f"/v1/matches/{second['id']}"))["goals_verification"]["status"] == "UNCONFIRMED"
        goals = (await get(client, "/v1/matches?goals_verification=UNCONFIRMED&limit=200"))["data"]
        assert [m["id"] for m in goals] == [second["id"]]

        mismatches = (await get(client, "/v1/matches?verification=MISMATCH&limit=200"))["data"]
        assert [m["id"] for m in mismatches] == [second["id"]]
        events = (await get(client, "/v1/matches?events_verification=MISMATCH&limit=200"))["data"]
        assert [m["id"] for m in events] == [first["id"]]
        assert (await get(client, "/v1/matches?verification=SOURCE_BEHIND"))["data"] == []

        wc = await season_id(client, "FIFA World Cup")
        [final] = (await get(client, f"/v1/matches?season_id={wc}&stage=FINAL"))["data"]
        assert final["verification"] is None

        assert_error(await get(client, "/v1/matches?verification=MAYBE", 422), "invalid_request")
    finally:
        async with get_sessionmaker()() as session, session.begin():
            await session.execute(delete(MatchVerification))


async def test_openapi_lists_verification_statuses(client: httpx.AsyncClient) -> None:
    spec = await get(client, "/openapi.json")
    params = {p["name"]: p for p in spec["paths"]["/v1/matches"]["get"]["parameters"]}
    schema = params["verification"]["schema"]
    enum_ref = next(s["$ref"] for s in schema["anyOf"] if "$ref" in s).rsplit("/", 1)[-1]
    assert spec["components"]["schemas"][enum_ref]["enum"] == ["VERIFIED", "MISMATCH", "UNCONFIRMED", "SOURCE_BEHIND"]
    assert {"verification", "events_verification", "goals_verification"} <= set(spec["components"]["schemas"]["MatchOut"]["properties"])
    assert {"events_verification", "goals_verification"} <= set(params)


async def test_league_standings(client: httpx.AsyncClient, fixture_seeds: None) -> None:
    sid = await season_id(client, "Premier League")
    body = await get(client, f"/v1/seasons/{sid}/standings?expand=teams")
    assert body["season_id"] == sid and body["as_of"] is None
    [table] = body["tables"]
    assert (table["stage"], table["phase"], table["group"]) == ("LEAGUE", 1, None)
    rows = table["rows"]
    assert [r["position"] for r in rows] == list(range(1, len(rows) + 1))
    for r in rows:
        assert r["played"] == r["won"] + r["drawn"] + r["lost"]
        assert r["goal_difference"] == r["goals_for"] - r["goals_against"]
        assert r["points"] == 3 * r["won"] + r["drawn"] + sum(a["points"] for a in r["adjustments"])
    arsenal = next(r for r in rows if r["team"]["name"] == "Arsenal")
    assert arsenal["adjustments"] == [{"points": -2, "reason": "Test deduction", "source": "https://example.org/test-deduction"}]
    points = [r["points"] for r in rows]
    assert points == sorted(points, reverse=True)


async def test_standings_as_of_a_date(client: httpx.AsyncClient, fixture_seeds: None) -> None:
    sid = await season_id(client, "Premier League")
    body = await get(client, f"/v1/seasons/{sid}/standings?as_of=2024-08-20&expand=teams")
    [table] = body["tables"]
    assert body["as_of"] == "2024-08-20" and table["status"] == "provisional"
    assert all(r["played"] <= 1 for r in table["rows"])
    arsenal = next(r for r in table["rows"] if r["team"]["name"] == "Arsenal")
    assert arsenal["adjustments"] == []  # effective from 21 August


async def test_group_standings(client: httpx.AsyncClient, fixture_seeds: None) -> None:
    sid = await season_id(client, "FIFA World Cup")
    body = await get(client, f"/v1/seasons/{sid}/standings?expand=teams")
    [table] = body["tables"]
    assert (table["stage"], table["phase"], table["group"]) == ("GROUP", 1, "A")
    assert [r["team"]["name"] for r in table["rows"]] == ["Netherlands", "Senegal", "Ecuador", "Qatar"]
    assert [r["points"] for r in table["rows"]] == [7, 6, 4, 0]


async def test_standings_without_tables_and_unknown_season(client: httpx.AsyncClient, fixture_seeds: None) -> None:
    sid = await season_id(client, "FA Cup")
    assert (await get(client, f"/v1/seasons/{sid}/standings"))["tables"] == []
    assert_error(await get(client, f"/v1/seasons/{UNKNOWN}/standings", status=404), "not_found")


async def test_standings_rows_show_their_verification(client: httpx.AsyncClient, fixture_seeds: None) -> None:
    sid = await season_id(client, "FIFA World Cup")
    netherlands = await team_id(client, "Netherlands")
    async with get_sessionmaker()() as session, session.begin():
        session.add(
            StandingVerification(
                season_id=uuid.UUID(sid),
                team_id=uuid.UUID(netherlands),
                stage=Stage.GROUP,
                phase=1,
                group_name="A",
                reference=VerificationReference.WIKIPEDIA,
                status=VerificationStatus.VERIFIED,
                checked_at=datetime(2031, 1, 1, tzinfo=UTC),
            )
        )
    try:
        [table] = (await get(client, f"/v1/seasons/{sid}/standings"))["tables"]
        rows = {r["team_id"]: r for r in table["rows"]}
        assert rows[netherlands]["verification"] == {"status": "VERIFIED", "reference": "wikipedia", "checked_at": "2031-01-01T00:00:00Z"}
        assert all(r["verification"] is None for t, r in rows.items() if t != netherlands)
        [dated] = (await get(client, f"/v1/seasons/{sid}/standings?as_of=2022-12-31"))["tables"]
        assert all(r["verification"] is None for r in dated["rows"])  # statuses are for the final table only
    finally:
        async with get_sessionmaker()() as session, session.begin():
            await session.execute(delete(StandingVerification))

"""Goals from an openliga file (league-goals-from-openliga): the reader, then a season synced with one."""

from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from football_api.api.app import create_app
from football_api.domain.enums import ScorersCoverage, Side
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Goal, Match, Season, Team
from football_api.ingestion.openfootball.openliga import GoalLine, adding_up, goal_lines, parse_openliga_file
from football_api.ingestion.openfootball.text_parser import ParsedGoal
from football_api.ingestion.seeds import CompetitionSeed, TeamSeed, load_competitions
from football_api.sync import run_sync

FIXTURES = Path(__file__).parent / "fixtures"
OPENLIGA = FIXTURES / "sources" / "deutschland" / "openliga" / "2024-25_de.1.txt"


def lines(*scores: tuple[int, int, str]) -> list[GoalLine]:
    return [GoalLine(n, h, a, text) for n, (h, a, text) in enumerate(scores, 1)]


# --- the reader ------------------------------------------------------------------------------


def test_running_scores_give_each_goal_its_side() -> None:
    goals = adding_up(lines((0, 1, "Attila Szalai 39' (og)"), (0, 2, "R. Sallai 45+3'"), (1, 2, "O. Kabak 50'")), 1, 2)
    assert goals == [
        ParsedGoal(Side.AWAY, "Attila Szalai", 39, None, is_penalty=False, is_own_goal=True),
        ParsedGoal(Side.AWAY, "R. Sallai", 45, 3, is_penalty=False, is_own_goal=False),
        ParsedGoal(Side.HOME, "O. Kabak", 50, None, is_penalty=False, is_own_goal=False),
    ]


def test_a_line_that_leaves_the_score_unchanged_is_skipped() -> None:
    goals = adding_up(lines((0, 0, "Kamada 34'"), (0, 1, "Sargent 51'"), (1, 1, "Silva 65'")), 1, 1)
    assert goals is not None and [g.name for g in goals] == ["Sargent", "Silva"]


@pytest.mark.parametrize(
    "scores",
    [
        [(1, 0, "A 1'"), (1, 1, "B 2'")],  # ends short of 2-1
        [(1, 0, "A 1'"), (1, 1, "B 2'"), (2, 1, "C 3'"), (3, 1, "D 4'")],  # one too many
        [(2, 0, "A 1'"), (2, 1, "B 2'")],  # skips 1-0
    ],
)
def test_a_list_that_does_not_add_up_gives_no_goals(scores: list[tuple[int, int, str]]) -> None:
    assert adding_up(lines(*scores), 2, 1) is None


def test_unknown_scorer_and_missing_minute() -> None:
    [unknown, no_minute] = adding_up(lines((0, 1, "N.N."), (0, 2, "T. Cvancara (p)")), 0, 2) or []
    assert (unknown.name, unknown.minute) == (None, None)
    assert (no_minute.name, no_minute.minute, no_minute.is_penalty) == ("T. Cvancara", None, True)


def test_goal_lines_stop_at_the_closing_parenthesis() -> None:
    text = ["  A  v  B  1-1", "     (0-1  X 3'", "      1-1  Y 9')", "  C  v  D  2-0"]
    assert [(g.home, g.away, g.text) for g in goal_lines(text, 1) or []] == [(0, 1, "X 3'"), (1, 1, "Y 9'")]
    assert goal_lines(text, 4) is None


def test_extra_time_and_penalties_notation_is_read() -> None:
    text = OPENLIGA.read_text(encoding="utf-8").replace(
        "v Bayer 04 Leverkusen        0-2 (0-2)", "v Bayer 04 Leverkusen        0-2 aet (0-0, 0-0), 4-3 pen"
    )
    path = OPENLIGA.parent / "aet.txt"
    try:
        path.write_text(text, encoding="utf-8")
        matches = {(m.home, m.away): (m, g) for m, g in parse_openliga_file(path, start_year=2024, display_path="aet.txt")}
    finally:
        path.unlink()
    match, goals = matches[("FC Augsburg", "Bayer 04 Leverkusen")]
    assert match.score is not None and (match.score.home_pens, match.score.away_pens) == (4, 3)
    assert goals is not None and len(goals) == 2


# --- a season with a `goals` file ------------------------------------------------------------


@pytest.fixture(scope="session")
def openliga_competitions() -> list[CompetitionSeed]:
    return load_competitions(FIXTURES / "seeds" / "openliga-competitions.yaml")


async def goals_of(home: str, away: str) -> list[Goal]:
    async with get_sessionmaker()() as session:
        home_id = select(Team.id).where(Team.name == home).scalar_subquery()
        away_id = select(Team.id).where(Team.name == away).scalar_subquery()
        match_id = select(Match.id).where(Match.home_team_id == home_id, Match.away_team_id == away_id).scalar_subquery()
        return list(await session.scalars(select(Goal).where(Goal.match_id == match_id).order_by(Goal.ordinal)))


@pytest.mark.db
async def test_season_takes_its_goals_from_the_openliga_file(
    fresh_db: Path, openliga_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    report = await run_sync(competitions=openliga_competitions, teams=fixture_teams, refresh_sources=False)
    assert not report.failed, report.failed

    freiburg = await goals_of("SC Freiburg", "VfL Wolfsburg")
    assert [(g.scorer_listed_name, g.side, g.minute) for g in freiburg] == [
        ("L. Kübler", Side.HOME, 42), ("L. Kübler", Side.HOME, 50), ("Michael Gregoritsch", Side.HOME, 61),
        ("J. Wind", Side.AWAY, 75), ("M. Svanberg", Side.AWAY, 83),
    ]  # the disallowed `0-0  J. Wind 10'` skipped
    [own_goal, _] = await goals_of("FC Augsburg", "Bayer 04 Leverkusen")
    assert (own_goal.side, own_goal.is_own_goal) == (Side.AWAY, True)
    [_, unknown, no_minute] = await goals_of("RB Leipzig", "Eintracht Frankfurt")
    assert (unknown.scorer_listed_name, unknown.minute, no_minute.scorer_listed_name, no_minute.minute) == (None, None, "L. Openda", None)
    assert await goals_of("1. FC Heidenheim 1846", "VfB Stuttgart") == []  # 1-1 then 1-3: doesn't add up
    assert await goals_of("1. FC Union Berlin", "VfL Bochum") == []  # awarded: openliga's goals aren't the score's

    async with get_sessionmaker()() as session:
        season = await session.scalar(select(Season))
    assert season is not None and season.scorers_coverage is ScorersCoverage.PARTIAL

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        rest = (await client.get(f"/v1/seasons/{season.id}")).json()
        tally = (await client.get(f"/v1/scorers?season_id={season.id}&limit=1")).json()
        query = f'{{ scorers(seasonId: "{season.id}", first: 1) {{ coverage {{ seasonsWithPartialScorers }} }} }}'
        graphql = (await client.post("/graphql", json={"query": query})).json()
    assert rest["coverage"]["scorers"] == "partial"
    assert tally["coverage"] == {"seasons": 1, "seasons_with_scorers": 0, "seasons_with_partial_scorers": 1}
    assert (tally["data"][0]["name"], tally["data"][0]["goals"]) == ("A. Plea", 2)  # ahead of L. Kübler by name
    assert graphql == {"data": {"scorers": {"coverage": {"seasonsWithPartialScorers": 1}}}}


@pytest.mark.db
async def test_every_match_listed_makes_the_season_full(
    fresh_db: Path, openliga_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    path = fresh_db / "deutschland/openliga/2024-25_de.1.txt"
    text = path.read_text(encoding="utf-8").replace("             1-1  P. Wanner 45+1'\n", "             1-1  P. Wanner 45+1'\n             1-2  E. Millot 45+2'\n")
    path.write_text(text, encoding="utf-8")
    report = await run_sync(competitions=openliga_competitions, teams=fixture_teams, refresh_sources=False)
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        assert await session.scalar(select(Season.scorers_coverage)) is ScorersCoverage.FULL


@pytest.mark.db
async def test_played_match_dated_differently_pairs_by_its_teams(
    fresh_db: Path, openliga_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    # goals-files-for-wikipedia-seasons D2: a league pairs two teams once each way.
    path = fresh_db / "deutschland/openliga/2024-25_de.1.txt"
    path.write_text(path.read_text(encoding="utf-8").replace("Fri Dec 13", "Fri Dec 6"), encoding="utf-8")
    report = await run_sync(competitions=openliga_competitions, teams=fixture_teams, refresh_sources=False)
    assert not report.failed, report.failed
    assert [g.scorer_listed_name for g in await goals_of("SC Freiburg", "VfL Wolfsburg")][:2] == ["L. Kübler", "L. Kübler"]


@pytest.mark.db
async def test_played_match_not_in_the_season_fails_it(
    fresh_db: Path, openliga_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    path = fresh_db / "deutschland/openliga/2024-25_de.1.txt"
    text = path.read_text(encoding="utf-8").replace("SC Freiburg              v VfL Wolfsburg", "VfL Wolfsburg            v SC Freiburg   ")
    path.write_text(text.replace("Fri Dec 13", "Fri Dec 6"), encoding="utf-8")
    report = await run_sync(competitions=openliga_competitions, teams=fixture_teams, refresh_sources=False)
    assert [str(exc) for _, _, exc in report.failed] == [
        "deutschland/openliga/2024-25_de.1.txt:9: VfL Wolfsburg v SC Freiburg on 2024-12-06 links to no match of the season"
    ]


@pytest.mark.db
async def test_unplayed_fixture_dated_differently_is_skipped(
    fresh_db: Path, openliga_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    path = fresh_db / "deutschland/openliga/2024-25_de.1.txt"
    fixture = "\n▪ 15. Spieltag\nFri Dec 20\n  20:30  FC Bayern München        v RB Leipzig\n"
    path.write_text(path.read_text(encoding="utf-8") + fixture, encoding="utf-8")
    report = await run_sync(competitions=openliga_competitions, teams=fixture_teams, refresh_sources=False)
    assert not report.failed, report.failed

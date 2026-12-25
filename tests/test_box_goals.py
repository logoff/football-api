"""Goals from pinned match boxes for an openfootball season (fill-goals-from-match-boxes): pairing and
filling, then a season synced with goal pages."""

import uuid
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from football_api.api.app import create_app
from football_api.box_goals import fill
from football_api.domain.enums import DecidedBy, Publisher, ScorersCoverage, Side
from football_api.goal_pages import insert
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Goal, Match, Season, Team
from football_api.ingestion.openfootball.text_parser import ParsedGoal, ParsedMatch, ParsedScore
from football_api.ingestion.seeds import CompetitionSeed, TeamSeed, WikipediaPin, load_competitions
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia import BoxGoal, MatchBox
from football_api.sync import run_sync

FIXTURES = Path(__file__).parent / "fixtures"
A, B = uuid.uuid4(), uuid.uuid4()
DAY = date(2031, 5, 20)
GOALS = (BoxGoal(True, "Ann Alpha", 10, None, False, False, "Ann Alpha"), BoxGoal(False, "Bo Beta", 80, 2, True, False))
SCORERS = {"Ann Alpha": ("Q1", "Ann Alpha")}


def match(score: tuple[int, int] | None = (1, 1), day: date = DAY, goals: list[ParsedGoal] | None = None, awarded: bool = False) -> ParsedMatch:
    parsed = ParsedScore(*score, DecidedBy.REGULAR) if score else None
    return ParsedMatch(1, "Final", day, None, None, "A", "B", parsed, goals=goals or [], goals_listed=goals is not None, awarded=awarded)


def box(score: tuple[int, int] | None = (1, 1), goals: tuple[BoxGoal, ...] | None = GOALS, day: date = DAY) -> MatchBox:
    return MatchBox(day, "A FC", "B FC", score, goals=goals)


# --- pairing and filling (D2, D3) --------------------------------------------------------------


def test_match_without_goals_takes_the_boxes() -> None:
    m = match()
    assert fill({(A, B): [m]}, {(A, B): [box()]}, SCORERS) == 1
    assert m.goals == [
        ParsedGoal(Side.HOME, "Ann Alpha", 10, None, False, False, "Q1", "Ann Alpha"),
        ParsedGoal(Side.AWAY, "Bo Beta", 80, 2, True, False),
    ]
    assert m.goals_listed and m.goals_from_boxes


def test_goals_that_add_up_are_kept() -> None:
    own = [ParsedGoal(Side.HOME, "X", 1, None, False, False), ParsedGoal(Side.AWAY, "Y", 2, None, False, False)]
    m = match(goals=own)
    assert fill({(A, B): [m]}, {(A, B): [box()]}, SCORERS) == 0
    assert m.goals == own and not m.goals_from_boxes


def test_goals_that_fall_short_are_replaced() -> None:
    m = match(goals=[ParsedGoal(Side.HOME, "X", 1, None, False, False)])
    assert fill({(A, B): [m]}, {(A, B): [box()]}, SCORERS) == 1
    assert len(m.goals) == 2


@pytest.mark.parametrize(
    "the_box",
    [
        box(score=(2, 1)),  # another score
        box(goals=None),  # the box lists no scorers
        box(score=None),  # no result in the box
    ],
)
def test_box_that_does_not_give_the_goals(the_box: MatchBox) -> None:
    m = match()
    assert fill({(A, B): [m]}, {(A, B): [the_box]}, SCORERS) == 0
    assert not m.goals_listed


def test_awarded_or_unplayed_match_takes_nothing() -> None:
    awarded, unplayed = match(awarded=True), match(score=None)
    assert fill({(A, B): [awarded, unplayed]}, {(A, B): [box()]}, SCORERS) == 0


def test_goalless_match_already_adds_up() -> None:
    m = match(score=(0, 0))
    assert fill({(A, B): [m]}, {(A, B): [box(score=(0, 0), goals=())]}, SCORERS) == 0


def test_teams_the_other_way_round_swap_the_sides() -> None:
    m = match(score=(1, 1))
    reversed_box = MatchBox(DAY, "B FC", "A FC", (1, 1), goals=GOALS)
    assert fill({(A, B): [m]}, {(B, A): [reversed_box]}, SCORERS) == 1
    assert [g.side for g in m.goals] == [Side.AWAY, Side.HOME]


def test_reversed_box_must_be_on_the_day() -> None:
    m = match()
    assert fill({(A, B): [m]}, {(B, A): [MatchBox(date(2031, 5, 25), "B FC", "A FC", (1, 1), goals=GOALS)]}, SCORERS) == 0


def test_two_legs_pair_by_day() -> None:
    first, replay = match(day=date(2031, 5, 1)), match(score=(2, 1), day=date(2031, 5, 9))
    boxes = [box(score=(2, 1), goals=GOALS + (BoxGoal(True, "Cy", 50, None, False, False),), day=date(2031, 5, 10)), box(day=date(2031, 5, 1))]
    assert fill({(A, B): [first, replay]}, {(A, B): boxes}, SCORERS) == 2
    assert (len(first.goals), len(replay.goals)) == (2, 3)


# --- the pinning tool (D7) -----------------------------------------------------------------------


def test_pins_go_after_the_seasons_article() -> None:
    text = '- name: X\n  wikidata: Q1\n  seasons:\n    - label: "2015"\n      wikipedia: "2015 X"\n- name: Y\n  wikidata: Q2\n'
    pins = [WikipediaPin(title="2015 X", revision=7), WikipediaPin(title="2015 X final stages", revision=8)]
    assert insert(text, "Q1", "2015 X", pins) == (
        '- name: X\n  wikidata: Q1\n  seasons:\n    - label: "2015"\n      wikipedia: "2015 X"\n'
        '      goals_wikipedia:\n        - {title: "2015 X", revision: 7}\n        - {title: "2015 X final stages", revision: 8}\n'
        "- name: Y\n  wikidata: Q2\n"
    )


# --- a season with goal pages ----------------------------------------------------------------------

_BALL = '<span typeof="mw:File"><span title="Goal"><img alt="" src="ball.png"/></span></span><span> </span>'


def _goal(scorer: str, minute: str) -> str:
    return f'<a href="./{scorer}" title="{scorer}">{scorer}</a> <span class="fb-goal">{_BALL}<span>{minute}</span></span><br/>'


def _box(day: str, home: str, score: str, away: str, home_goals: str, away_goals: str) -> str:
    """A `Football box` as rendered, with its scorer row; values made up."""
    return (
        f'<div class="footballbox"><div class="fleft"><time><div class="fdate">{day}<span style="display: none;"> '
        f'(<span class="bday dtstart">{day}</span>)</span></div></time></div><table class="fevent"><tbody><tr>'
        f'<th class="fhome"><span><a href="./{home}" title="{home}">{home}</a></span></th><th class="fscore">{score}</th>'
        f'<th class="faway"><span><a href="./{away}" title="{away}">{away}</a></span></th></tr>'
        f'<tr class="fgoals"><td class="fhgoal">{home_goals}</td><td></td><td class="fagoal">{away_goals}</td></tr></tbody></table></div>'
    )


PAGE = "<html><body>" + "".join(
    (
        # 1-3 in the file, whose openliga goals don't add up: filled.
        _box("2024-12-15", "1. FC Heidenheim 1846", "1–3", "VfB Stuttgart", _goal("Han Heid", "20'"),
             _goal("Sam Stutt", "5'") + _goal("Sam Stutt", "30'") + _goal("Tom Stutt", "88'")),
        # 3-2, whose openliga goals add up: kept.
        _box("2024-12-13", "SC Freiburg", "3–2", "VfL Wolfsburg", _goal("Fritz Frei", "1'") * 3, _goal("Wolf Gang", "2'") * 2),
        # A club without an item: pairs with nothing.
        _box("2024-12-14", "Nowhere FC", "1–0", "FC Augsburg", _goal("Nat Nowhere", "9'"), ""),
    )
) + "</body></html>"
TITLES = {
    "1. FC Heidenheim 1846": "Q162251", "VfB Stuttgart": "Q4512", "SC Freiburg": "Q106394", "VfL Wolfsburg": "Q101859",
    "FC Augsburg": "Q15755", "Nowhere FC": None,
    "Han Heid": "Q901", "Sam Stutt": "Q902", "Tom Stutt": None, "Fritz Frei": "Q903", "Wolf Gang": "Q904", "Nat Nowhere": None,
}


class NoWikipedia:
    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        raise AssertionError(f"{title} {revision} should come from the revision cache")


async def goals_of(home: str, away: str) -> tuple[Match, list[Goal]]:
    async with get_sessionmaker()() as session:
        home_id = select(Team.id).where(Team.name == home).scalar_subquery()
        away_id = select(Team.id).where(Team.name == away).scalar_subquery()
        m = await session.scalar(select(Match).where(Match.home_team_id == home_id, Match.away_team_id == away_id))
        assert m is not None
        return m, list(await session.scalars(select(Goal).where(Goal.match_id == m.id).order_by(Goal.ordinal)))


@pytest.mark.db
async def test_season_fills_its_matches_from_its_goal_pages(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    [bundesliga] = load_competitions(FIXTURES / "seeds" / "openliga-competitions.yaml")
    pin = WikipediaPin(title="2024–25 Bundesliga", revision=4242)
    season_seed = bundesliga.seasons[0].model_copy(update={"goals_wikipedia": [pin]})
    competitions: list[CompetitionSeed] = [bundesliga.model_copy(update={"seasons": [season_seed]})]
    (fresh_db / "wikipedia").mkdir(exist_ok=True)
    (fresh_db / "wikipedia" / "4242.html").write_text(PAGE, encoding="utf-8")

    report = await run_sync(
        competitions=competitions, teams=fixture_teams, refresh_sources=False, wikipedia=NoWikipedia(), wikipedia_qids=TitleQids(TITLES)
    )
    assert not report.failed, report.failed

    heidenheim, goals = await goals_of("1. FC Heidenheim 1846", "VfB Stuttgart")
    assert heidenheim.goals_source is Publisher.WIKIPEDIA
    assert [(g.scorer_listed_name, g.side, g.minute) for g in goals] == [
        ("Han Heid", Side.HOME, 20), ("Sam Stutt", Side.AWAY, 5), ("Sam Stutt", Side.AWAY, 30), ("Tom Stutt", Side.AWAY, 88),
    ]
    assert goals[0].scorer_qid == "Q901" and goals[0].scorer_player_id is not None  # linked by the article's item
    freiburg, kept = await goals_of("SC Freiburg", "VfL Wolfsburg")
    assert freiburg.goals_source is None and kept[0].scorer_listed_name == "L. Kübler"

    async with get_sessionmaker()() as session:
        season = await session.scalar(select(Season))
    assert season is not None and season.scorers_coverage is ScorersCoverage.FULL  # Heidenheim was its only short match

    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        rest = (await client.get(f"/v1/seasons/{season.id}")).json()
        filled = (await client.get(f"/v1/matches/{heidenheim.id}")).json()
        other = (await client.get(f"/v1/matches/{freiburg.id}")).json()
        query = f'{{ match(id: "{heidenheim.id}") {{ license season {{ source {{ also {{ part license pages {{ title }} }} }} }} }} }}'
        graphql = (await client.post("/graphql", json={"query": query})).json()
    assert rest["source"]["also"] == [
        {
            "part": "scorers", "publisher": "Wikipedia", "license": "CC-BY-SA-4.0",
            "pages": [{"title": "2024–25 Bundesliga", "url": "https://en.wikipedia.org/w/index.php?oldid=4242"}],
        }
    ]
    assert (filled["license"], other["license"]) == ("CC-BY-SA-4.0", "CC0-1.0")
    assert graphql == {
        "data": {
            "match": {
                "license": "CC-BY-SA-4.0",
                "season": {"source": {"also": [{"part": "scorers", "license": "CC-BY-SA-4.0", "pages": [{"title": "2024–25 Bundesliga"}]}]}},
            }
        }
    }

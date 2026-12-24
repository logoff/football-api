"""Scorers by name (link-scorers-by-name): the steps, then the pass over a synced openliga season."""

import uuid
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select

from football_api.domain.enums import Coverage, ScorersCoverage
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Goal, Person, PlayerTeamSeason, Season, Team
from football_api.ingestion.seeds import CompetitionSeed, PlayerSeeds, TeamSeed, load_competitions
from football_api.people import assign_people
from football_api.scorer_names import Known, NamedGoal, link_scorers_by_name, resolve_names, spelling_matches
from football_api.sync import run_sync

FIXTURES = Path(__file__).parent / "fixtures"

BAYERN, DORTMUND, STUTTGART = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
KANE, GUIRASSY, RONALD, RUBEN, THOMAS = (uuid.uuid4() for _ in range(5))


def goal(name: str, team: uuid.UUID, year: int = 2023) -> NamedGoal:
    return NamedGoal(uuid.uuid4(), name, team, year)


def one(goals: list[NamedGoal], known: list[Known]) -> tuple[uuid.UUID | None, str]:
    return resolve_names(goals, known)[goals[0].id]


# --- the steps -------------------------------------------------------------------------------


def test_spellings_match_folded_or_aligned_from_the_surname() -> None:
    assert spelling_matches("H. Kane", "Harry Kane")
    assert spelling_matches("A. Kramaric", "Andrej Kramarić")
    assert spelling_matches("Kane", "Harry Kane")
    assert not spelling_matches("T. Kane", "Harry Kane")
    assert not spelling_matches("Harry Kane", "Kane")


def test_a_person_known_at_the_club() -> None:
    assert one([goal("H. Kane", BAYERN)], [Known(KANE, "Harry Kane", BAYERN, 2024)]) == (KANE, "H. Kane")


def test_the_club_first_then_anywhere_for_two_words() -> None:
    known = [Known(GUIRASSY, "Serhou Guirassy", DORTMUND, 2024)]
    assert one([goal("S. Guirassy", STUTTGART)], known) == (GUIRASSY, "S. Guirassy")
    assert one([goal("Guirassy", STUTTGART)], known) == (None, "Guirassy")  # a surname alone stays at the club


def test_ten_years_either_way() -> None:
    known = [Known(KANE, "Harry Kane", BAYERN, 2013)]
    assert one([goal("H. Kane", BAYERN, 2023)], known) == (KANE, "H. Kane")
    assert one([goal("H. Kane", BAYERN, 2024)], known) == (None, "H. Kane")


def test_a_tie_keeps_the_name() -> None:
    known = [Known(RONALD, "Ronald Vargas", DORTMUND, 2022), Known(RUBEN, "Ruben Vargas", BAYERN, 2023)]
    assert one([goal("R. Vargas", STUTTGART)], known) == (None, "R. Vargas")


def test_a_tie_at_the_club_stops_before_anywhere() -> None:
    known = [
        Known(THOMAS, "Thomas Müller", BAYERN, 2023),
        Known(uuid.uuid4(), "Timo Müller", BAYERN, 2023),
        Known(uuid.uuid4(), "T. Müller", DORTMUND, 2023),
    ]
    assert one([goal("T. Müller", BAYERN)], known) == (None, "T. Müller")


def test_two_spellings_of_one_person_are_one_candidate() -> None:
    known = [Known(KANE, "Harry Kane", BAYERN, 2024), Known(KANE, "Kane", BAYERN, 2024)]
    assert one([goal("Kane", BAYERN)], known) == (KANE, "Kane")


def test_an_abbreviated_name_takes_the_clubs_full_spelling() -> None:
    goals = [goal("J. Burkardt", STUTTGART, 2023), goal("Jonathan Burkardt", STUTTGART, 2025), goal("Jonathan Burkardt", STUTTGART, 2025)]
    outcomes = resolve_names(goals, [])
    assert [outcomes[g.id] for g in goals] == [(None, "Jonathan Burkardt")] * 3
    # Another club's spelling doesn't count, nor two spellings of different people.
    assert one([goal("J. Burkardt", BAYERN), goal("Jonathan Burkardt", STUTTGART)], []) == (None, "J. Burkardt")
    tie = [goal("J. Burkardt", STUTTGART), goal("Jonathan Burkardt", STUTTGART), goal("Jan Burkardt", STUTTGART)]
    assert one(tie, []) == (None, "J. Burkardt")


def test_accented_spellings_of_one_name_are_one_spelling() -> None:
    goals = [goal("A. Kramaric", STUTTGART), goal("Andrej Kramarić", STUTTGART), goal("Andrej Kramaric", STUTTGART)]
    assert one(goals, []) == (None, "Andrej Kramaric")  # the most written, then the alphabetically first


# --- the pass --------------------------------------------------------------------------------


@pytest.fixture
def openliga_competitions() -> list[CompetitionSeed]:
    return load_competitions(FIXTURES / "seeds" / "openliga-competitions.yaml")


async def goals_by_listed(name: str) -> list[Goal]:
    async with get_sessionmaker()() as session:
        return list(await session.scalars(select(Goal).where(Goal.scorer_listed_name == name)))


async def add_entry(team: str, name: str, qid: str | None = None) -> uuid.UUID:
    """A squad entry for `team` in the synced season, with a person of its own."""
    async with get_sessionmaker()() as session, session.begin():
        season_id = await session.scalar(select(Season.id).order_by(Season.label.desc()))
        team_id = await session.scalar(select(Team.id).where(Team.name == team))
        assert season_id is not None and team_id is not None
        person = Person(display_name=name)
        session.add(person)
        await session.flush()
        session.add(PlayerTeamSeason(team_id=team_id, season_id=season_id, listed_name=name, player_id=person.id, wikidata_id=qid))
        return person.id


@pytest.mark.db
async def test_the_pass_links_respells_and_keeps_the_source_spelling(
    fresh_db: Path, openliga_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    path = fresh_db / "deutschland/openliga/2024-25_de.1.txt"
    path.write_text(path.read_text(encoding="utf-8").replace("4-1  A. Plea 79'", "4-1  Alassane Plea 79'"), encoding="utf-8")
    report = await run_sync(competitions=openliga_competitions, teams=fixture_teams, refresh_sources=False)
    assert not report.failed, report.failed

    # The club's one full spelling, without a person.
    plea = await goals_by_listed("A. Plea") + await goals_by_listed("Alassane Plea")
    assert sorted((g.scorer_listed_name, g.scorer_name, g.scorer_player_id) for g in plea) == [
        ("A. Plea", "Alassane Plea", None), ("Alassane Plea", "Alassane Plea", None),
    ]

    # A person known at another club in the season: Leverkusen's `F. Wirtz` links to Bayern's entry.
    wirtz = await add_entry("FC Bayern Munich", "Florian Wirtz")
    async with get_sessionmaker()() as session, session.begin():
        first = await link_scorers_by_name(session)
    [goal] = await goals_by_listed("F. Wirtz")
    assert (goal.scorer_player_id, goal.scorer_name) == (wirtz, None)
    # Bayern now has a squad: its goals are the squad's to resolve, and the pass leaves them.
    [sane] = await goals_by_listed("Leroy Sané")
    assert (sane.scorer_player_id, sane.scorer_name) == (None, "Leroy Sané")
    assert first.changed == 1 and first.linked == 1

    async with get_sessionmaker()() as session, session.begin():
        again = await link_scorers_by_name(session)
    assert again.changed == 0

    # A full sync relinks it the same way: the season's goals are rewritten, then the pass runs.
    report = await run_sync(competitions=openliga_competitions, teams=fixture_teams, refresh_sources=False)
    assert not report.failed, report.failed
    [goal] = await goals_by_listed("F. Wirtz")
    assert goal.scorer_player_id is not None


async def entry_in(year: int, team: str, person_id: uuid.UUID) -> None:
    """A squad entry with QID Q1 in a season `year` of the synced competition, added if missing."""
    async with get_sessionmaker()() as session, session.begin():
        synced = await session.scalar(select(Season).order_by(Season.starts_on.desc()))
        team_id = await session.scalar(select(Team.id).where(Team.name == team))
        assert synced is not None and team_id is not None
        season = Season(
            competition_id=synced.competition_id, label=f"{year}-{year - 1999}", starts_on=date(year, 8, 18),
            ends_on=date(year + 1, 5, 18), status=synced.status, scorers_coverage=ScorersCoverage.NONE,
            players_coverage=Coverage.FULL, source={},
        )
        session.add(season)
        await session.flush()
        session.add(PlayerTeamSeason(team_id=team_id, season_id=season.id, listed_name="Florian Wirtz", player_id=person_id, wikidata_id="Q1"))


async def new_person() -> uuid.UUID:
    async with get_sessionmaker()() as session, session.begin():
        person = Person(display_name="Florian Wirtz")
        session.add(person)
        await session.flush()
        return person.id


@pytest.mark.db
async def test_a_merged_person_passes_on_their_goals(
    fresh_db: Path, openliga_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    report = await run_sync(competitions=openliga_competitions, teams=fixture_teams, refresh_sources=False)
    assert not report.failed, report.failed
    # Leverkusen's 2024-25 `F. Wirtz` links by name to a person whose only entry is of 2022-23.
    first = await new_person()
    await entry_in(2022, "FC Bayern Munich", first)
    async with get_sessionmaker()() as session, session.begin():
        await link_scorers_by_name(session)
    [goal] = await goals_by_listed("F. Wirtz")
    assert goal.scorer_player_id == first
    # Two entries of other seasons with the same QID and a person of their own: the identity pass
    # makes them one person, theirs (most entries); the goal, in a season where the first person
    # has no entry, follows them.
    other = await new_person()
    await entry_in(2021, "1. FSV Mainz 05", other)
    await entry_in(2023, "1. FSV Mainz 05", other)
    async with get_sessionmaker()() as session, session.begin():
        identity = await assign_people(session, PlayerSeeds())
        await link_scorers_by_name(session)
    assert identity.merged == 1
    async with get_sessionmaker()() as session:
        people = set(await session.scalars(select(PlayerTeamSeason.player_id)))
    [goal] = await goals_by_listed("F. Wirtz")
    assert people == {other} and goal.scorer_player_id == other

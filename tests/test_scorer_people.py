"""People of box scorers' QIDs (link-box-scorers-by-qid D3–D5)."""

import uuid
from pathlib import Path

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from football_api.api.queries import search
from football_api.domain.enums import EntityType, SearchKind
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import ExternalRef, Goal, Person, PersonAlias, PlayerTeamSeason
from football_api.ingestion.seeds import CompetitionSeed, PlayerSeeds, TeamSeed
from football_api.people import assign_people, scorer_name
from football_api.sync import refresh_search, run_sync

WC = "Q19317"
GERD, THOMAS, RAUL = "Q76820", "Q43666", "Q36553"


def test_scorer_name_drops_the_disambiguation_and_the_wiki() -> None:
    from collections import Counter

    assert scorer_name(Counter({"Raúl (footballer)": 3, "Raúl González": 1})) == "Raúl"
    assert scorer_name(Counter({"[nl] Graziano Pellè": 2})) == "Graziano Pellè"
    assert scorer_name(Counter({"B (x)": 1, "A (y)": 1})) == "A"  # a tie: the alphabetically first


async def _goals(session: AsyncSession, n: int) -> list[uuid.UUID]:
    return list((await session.scalars(select(Goal.id).order_by(Goal.id).limit(n))).all())


async def _as_box_goal(session: AsyncSession, goal: uuid.UUID, qid: str, article: str, written: str) -> None:
    """A goal as a box no squad links writes it: the scorer's name, QID and article."""
    await session.execute(
        update(Goal).where(Goal.id == goal).values(scorer_player_id=None, scorer_name=written, scorer_qid=qid, scorer_article=article)
    )


async def _scorer(session: AsyncSession, goal: uuid.UUID) -> tuple[uuid.UUID | None, str | None]:
    row = (await session.execute(select(Goal.scorer_player_id, Goal.scorer_name).where(Goal.id == goal))).one()
    return row[0], row[1]


@pytest.mark.db
async def test_scorer_people(fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]) -> None:
    report = await run_sync(
        competitions=[c for c in fixture_competitions if c.wikidata == WC], teams=fixture_teams, players=PlayerSeeds(), refresh_sources=False
    )
    assert not report.failed, report.failed
    maker = get_sessionmaker()
    async with maker() as session:
        g1, g2, g3, g4, g5 = await _goals(session, 5)
        await _as_box_goal(session, g1, GERD, "Gerd Müller", "Gerd Müller")
        await _as_box_goal(session, g2, GERD, "Gerd Müller", "Müller")
        await _as_box_goal(session, g3, THOMAS, "Thomas Müller", "Müller")
        await _as_box_goal(session, g4, RAUL, "Raúl (footballer)", "Raúl")
        # A goal whose QID a squad entry holds goes to that entry's player.
        entry = await session.scalar(select(PlayerTeamSeason).order_by(PlayerTeamSeason.listed_name).limit(1))
        assert entry is not None
        entry.wikidata_id = "Q615"
        await _as_box_goal(session, g5, "Q615", "Lionel Messi", "Messi")
        await session.commit()

        identity = await assign_people(session, PlayerSeeds())
        await session.commit()
        assert identity.scorers == 3

        gerd, name = await _scorer(session, g1)
        assert gerd is not None and name is None
        assert await _scorer(session, g2) == (gerd, None)  # two spellings, one QID: one player
        thomas, _ = await _scorer(session, g3)
        assert thomas not in (None, gerd)  # namesakes stay apart
        raul, _ = await _scorer(session, g4)
        assert raul is not None
        names = {p.id: p.display_name for p in await session.scalars(select(Person).where(Person.id.in_([gerd, thomas, raul])))}
        assert names == {gerd: "Gerd Müller", thomas: "Thomas Müller", raul: "Raúl"}
        refreshed = await session.get(PlayerTeamSeason, (entry.team_id, entry.season_id, entry.listed_name))
        assert refreshed is not None and await _scorer(session, g5) == (refreshed.player_id, None)
        ref = await session.scalar(
            select(ExternalRef.entity_id).where(ExternalRef.entity_type == EntityType.PLAYER, ExternalRef.source_id == GERD)
        )
        assert ref == gerd

        # An unchanged run keeps every UUID and creates nobody.
        again = await assign_people(session, PlayerSeeds())
        await session.commit()
        assert again.created == 0 and await _scorer(session, g1) == (gerd, None)

        # Search finds a person of goals alone, with the seasons of their goals.
        await refresh_search(session)
        await session.commit()
        hits = await search(session, "gerd muller", kinds={SearchKind.PLAYER}, limit=5)
        assert hits and hits[0].id == gerd and hits[0].seasons == 1

        # A squad entry that later holds the QID takes the goals; the old UUID becomes its alias.
        other = await session.scalar(
            select(PlayerTeamSeason).where(PlayerTeamSeason.wikidata_id.is_(None)).order_by(PlayerTeamSeason.listed_name.desc()).limit(1)
        )
        assert other is not None
        other.wikidata_id = GERD
        await session.commit()
        await assign_people(session, PlayerSeeds())
        await session.commit()
        squad_gerd = await session.scalar(
            select(PlayerTeamSeason.player_id).where(PlayerTeamSeason.wikidata_id == GERD)
        )
        assert squad_gerd is not None and squad_gerd != gerd
        assert await _scorer(session, g1) == (squad_gerd, None) and await _scorer(session, g2) == (squad_gerd, None)
        assert await session.scalar(select(PersonAlias.person_id).where(PersonAlias.alias_id == gerd)) == squad_gerd
        assert await session.scalar(select(func.count()).select_from(Person).where(Person.id == gerd)) == 0


@pytest.mark.db
async def test_person_of_goals_that_lost_their_qid(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """A person of goals alone whose goals no longer keep the QID goes; the goals keep the name."""
    report = await run_sync(
        competitions=[c for c in fixture_competitions if c.wikidata == WC], teams=fixture_teams, players=PlayerSeeds(), refresh_sources=False
    )
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        (goal,) = await _goals(session, 1)
        await _as_box_goal(session, goal, GERD, "Gerd Müller", "Müller")
        await session.commit()
        await assign_people(session, PlayerSeeds())
        await session.commit()
        gerd, _ = await _scorer(session, goal)
        assert gerd is not None
        await session.execute(update(Goal).where(Goal.id == goal).values(scorer_qid=None, scorer_article=None))
        await session.commit()
        await assign_people(session, PlayerSeeds())
        await session.commit()
        assert await _scorer(session, goal) == (None, "Gerd Müller")
        assert await session.get(Person, gerd) is None


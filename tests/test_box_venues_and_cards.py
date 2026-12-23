"""Venues of Wikipedia box seasons, by their stadium's QID, and their sendings-off
(eredivisie-venues-and-red-cards D1, D2, D4, D5)."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from football_api import sync
from football_api.domain.enums import CardCoverage, CardKind, EntityType, Side
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Card, ExternalRef, Match, Season, Venue
from football_api.ingestion.openfootball.text_parser import ParsedBoxCard, ParsedMatch
from football_api.ingestion.seeds import CompetitionSeed, TeamSeed, VenueSeed
from football_api.sync import run_sync, select_competitions

PREMIER_LEAGUE = "Q9448"
KUIP = VenueSeed(name="Stadion Feijenoord", city="Rotterdam", country="NL")


def with_venues(monkeypatch: pytest.MonkeyPatch, qids: dict[int, str]) -> None:
    """Read the fixture files as usual, then give the first matches the stadium QIDs a box would."""
    read = sync.read_matches

    def venued(*args: Any) -> tuple[list[ParsedMatch], str]:
        matches, path = read(*args)
        return [replace(m, venue_name="De Kuip", venue_qid=qids[i]) if i in qids else m for i, m in enumerate(matches)], path

    monkeypatch.setattr(sync, "read_matches", venued)


async def sync_with(competitions: list[CompetitionSeed], teams: list[TeamSeed], venues: dict[str, VenueSeed]) -> sync.SyncReport:
    return await run_sync(
        competitions=select_competitions(competitions, [PREMIER_LEAGUE]), teams=teams, venues=venues, refresh_sources=False
    )


@pytest.mark.db
async def test_one_venue_per_stadium_named_from_the_seed(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed], monkeypatch: pytest.MonkeyPatch
) -> None:
    with_venues(monkeypatch, {0: "Q330298", 1: "Q330298"})
    async with get_sessionmaker()() as session, session.begin():
        session.add(Venue(name="Stadion Feijenoord", city="Rotterdam"))  # as an openfootball line would have made it
    report = await sync_with(fixture_competitions, fixture_teams, {"Q330298": KUIP})
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        [venue] = (await session.scalars(select(Venue))).all()  # the existing one took the QID
        assert (venue.name, venue.city, venue.country) == ("Stadion Feijenoord", "Rotterdam", "NL")
        ref = await session.scalar(select(ExternalRef).where(ExternalRef.entity_type == EntityType.VENUE))
        assert ref is not None and (ref.source, ref.source_id, ref.entity_id) == ("wikidata", "Q330298", venue.id)
        venued = (await session.scalars(select(Match).where(Match.venue_id == venue.id))).all()
        assert len(venued) == 2

    renamed = {"Q330298": KUIP.model_copy(update={"name": "De Kuip"})}
    report = await run_sync(
        competitions=select_competitions(fixture_competitions, [PREMIER_LEAGUE]), teams=fixture_teams, venues=renamed,
        refresh_sources=False, full=True,
    )
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        [again] = (await session.scalars(select(Venue))).all()
        assert (again.id, again.name) == (venue.id, "De Kuip")  # the seed renames it, same UUID


@pytest.mark.db
async def test_stadium_missing_from_the_seed_fails_the_season(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed], monkeypatch: pytest.MonkeyPatch
) -> None:
    with_venues(monkeypatch, {0: "Q330298"})
    report = await sync_with(fixture_competitions, fixture_teams, {})
    [(_, _, error)] = report.failed
    assert "stadium De Kuip (Q330298) has no entry in seeds/venues.yaml" in str(error)


@pytest.mark.db
async def test_box_sendings_off_are_stored_with_dismissals_coverage(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A season without an events file stores its boxes' cards, and its `cards` coverage says only
    sendings-off are listed; a match without cards there had nobody sent off."""
    read = sync.read_matches
    janse = [
        ParsedBoxCard(Side.AWAY, "Jens Janse", 48, None, CardKind.YELLOW),
        ParsedBoxCard(Side.AWAY, "Jens Janse", 68, None, CardKind.SECOND_YELLOW),
    ]

    def carded(*args: Any) -> tuple[list[ParsedMatch], str]:
        matches, path = read(*args)
        return [replace(m, cards=janse if i == 0 else []) for i, m in enumerate(matches)], path

    monkeypatch.setattr(sync, "read_matches", carded)
    report = await sync_with(fixture_competitions, fixture_teams, {})
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        season = (await session.scalars(select(Season))).one()
        assert season.cards_coverage is CardCoverage.DISMISSALS
        cards = (await session.scalars(select(Card).order_by(Card.ordinal))).all()
        assert [(c.side, c.player_name, c.minute, c.kind) for c in cards] == [
            (Side.AWAY, "Jens Janse", 48, CardKind.YELLOW),
            (Side.AWAY, "Jens Janse", 68, CardKind.SECOND_YELLOW),
        ]


@pytest.mark.db
async def test_season_without_box_cards_keeps_coverage_none(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    report = await sync_with(fixture_competitions, fixture_teams, {})
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        season = (await session.scalars(select(Season))).one()
        assert season.cards_coverage is CardCoverage.NONE

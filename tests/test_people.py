"""Person identity (change players-as-persons): the grouping rule, overrides and the pass in the database."""

import uuid
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select

from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Competition, Goal, Person, PersonAlias, PlayerTeamSeason, Season, Team
from football_api.ingestion.seeds import CompetitionSeed, EntryRef, PlayerOverride, PlayerSeeds, TeamSeed
from football_api.people import Entry, IdentityError, assign_ids, display_spelling, group_entries
from football_api.sync import SyncError, run_sync
from conftest import create_database, drop_database, point_app_at

WC, EURO, COPA = "Q19317", "Q260858", "Q178750"
SEASONS: dict[str, uuid.UUID] = {}


def season(label: str) -> uuid.UUID:
    return SEASONS.setdefault(label, uuid.uuid4())


def entry(
    name: str,
    label: str,
    *,
    year: int,
    dob: date | None = None,
    nat: str | None = None,
    team: str = "T",
    person: uuid.UUID | None = None,
    start: date | None = None,
) -> Entry:
    competition = label.split()[0]
    return Entry(
        key=(uuid.uuid5(uuid.NAMESPACE_DNS, team), season(label), name),
        name=name,
        birth_year=year,
        dob=dob,
        nationality=nat,
        person_id=person,
        recency=(start or date(int(label.split()[-1]), 1, 1), label),
        ref=EntryRef(competition=competition, season=label.split()[-1], team=team, name=name),
    )


def people(entries: list[Entry], seeds: PlayerSeeds | None = None) -> set[frozenset[str]]:
    return {frozenset(f"{e.name}@{e.recency[1]}" for e in g) for g in group_entries(entries, seeds or PlayerSeeds())}


# --- the rule ---------------------------------------------------------------------------


def test_same_name_year_and_dob_or_nationality() -> None:
    """Cristiano Ronaldo: a dated World Cup entry and a Euro entry with only the year, both Portugal."""
    entries = [
        entry("Cristiano Ronaldo", "WC 2022", year=1985, dob=date(1985, 2, 5), nat="PT"),
        entry("Cristiano Ronaldo", "EURO 2024", year=1985, nat="PT"),
    ]
    assert people(entries) == {frozenset({"Cristiano Ronaldo@WC 2022", "Cristiano Ronaldo@EURO 2024"})}


def test_different_dates_of_birth_are_different_people() -> None:
    entries = [
        entry("Danilo", "WC 2018", year=1991, dob=date(1991, 7, 15), nat="BR"),
        entry("Danilo", "WC 2022", year=1991, dob=date(1991, 9, 9), nat="BR"),
    ]
    assert len(people(entries)) == 2


def test_ambiguous_entry_without_dob_stays_its_own() -> None:
    entries = [
        entry("Danilo", "WC 2018", year=1991, dob=date(1991, 7, 15), nat="BR"),
        entry("Danilo", "WC 2022", year=1991, dob=date(1991, 9, 9), nat="BR"),
        entry("Danilo", "COPA 2024", year=1991, nat="BR"),
    ]
    assert frozenset({"Danilo@COPA 2024"}) in people(entries)
    assert len(people(entries)) == 3


def test_without_dob_needs_the_same_nationality() -> None:
    entries = [
        entry("Ali Hassan", "WC 2022", year=1990, dob=date(1990, 1, 1), nat="QA"),
        entry("Ali Hassan", "COPA 2024", year=1990, nat="EG"),
    ]
    assert len(people(entries)) == 2


def test_same_dob_and_surname_different_names() -> None:
    """Twins: René and Willy van de Kerkhof."""
    entries = [
        entry("Rene Van De Kerkhof", "WC 1978", year=1951, dob=date(1951, 9, 16), nat="NL"),
        entry("Willy Van De Kerkhof", "WC 1978", year=1951, dob=date(1951, 9, 16), nat="NL", team="U"),
    ]
    assert len(people(entries)) == 2


def test_spellings_that_differ_only_in_accents_show_the_accented_one() -> None:
    entries = [
        entry("Luka Modric", "WC 2022", year=1985, dob=date(1985, 9, 9), nat="HR"),
        entry("Luka Modrić", "EURO 2024", year=1985, nat="HR"),
        entry("Luka Modric", "WC 2026", year=1985, dob=date(1985, 9, 9), nat="HR"),
    ]
    [group] = group_entries(entries, PlayerSeeds())
    assert display_spelling(group).name == "Luka Modrić"


def test_nationality_per_squad_dob_joins_across_countries() -> None:
    """Puskás played for Hungary and Spain: the same date of birth joins them."""
    entries = [
        entry("Ferenc Puskas", "WC 1954", year=1927, dob=date(1927, 4, 2), nat="HU"),
        entry("Ferenc Puskas", "WC 1962", year=1927, dob=date(1927, 4, 2), nat="ES"),
    ]
    [group] = group_entries(entries, PlayerSeeds())
    assert max(group, key=lambda e: e.recency).nationality == "ES"


def test_never_twice_in_one_season() -> None:
    entries = [
        entry("Rodri", "WC 2022", year=1996, nat="ES"),
        entry("Rodri", "WC 2022", year=1996, nat="ES", team="U"),
    ]
    assert len(group_entries(entries, PlayerSeeds())) == 2


def test_order_does_not_matter() -> None:
    entries = [
        entry("Cristiano Ronaldo", "WC 2022", year=1985, dob=date(1985, 2, 5), nat="PT"),
        entry("Cristiano Ronaldo", "EURO 2024", year=1985, nat="PT"),
        entry("Danilo", "WC 2018", year=1991, dob=date(1991, 7, 15), nat="BR"),
        entry("Danilo", "COPA 2024", year=1991, nat="BR"),
    ]
    assert people(entries) == people(list(reversed(entries)))


# --- overrides --------------------------------------------------------------------------


def ref(e: Entry) -> EntryRef:
    assert e.ref is not None
    return e.ref


def test_same_joins_two_spellings() -> None:
    willi = entry("Willi Schmaus", "WC 1934", year=1911, dob=date(1911, 6, 16), nat="AT")
    willibald = entry("Willibald Schmaus", "WC 1938", year=1911, dob=date(1911, 6, 16), nat="DE")
    seeds = PlayerSeeds(same=[PlayerOverride(entries=[ref(willi), ref(willibald)], source="test")])
    assert people([willi, willibald]) != people([willi, willibald], seeds)
    assert len(people([willi, willibald], seeds)) == 1


def test_distinct_keeps_entries_apart() -> None:
    a = entry("Alex", "WC 2006", year=1982, dob=date(1982, 3, 25), nat="BR")
    b = entry("Alex", "WC 2010", year=1982, dob=date(1982, 3, 25), nat="BR")
    seeds = PlayerSeeds(distinct=[PlayerOverride(entries=[ref(b)], source="test")])
    assert len(people([a, b])) == 1
    assert len(people([a, b], seeds)) == 2


def test_override_naming_a_missing_entry_of_a_synced_season_fails() -> None:
    a = entry("Alex", "WC 2006", year=1982, dob=date(1982, 3, 25), nat="BR")
    ghost = EntryRef(competition="WC", season="2006", team="T", name="Nobody")
    with pytest.raises(IdentityError, match="Nobody"):
        group_entries([a], PlayerSeeds(distinct=[PlayerOverride(entries=[ghost], source="test")]))


def test_override_of_a_season_not_synced_is_skipped() -> None:
    a = entry("Alex", "WC 2006", year=1982, dob=date(1982, 3, 25), nat="BR")
    elsewhere = EntryRef(competition="WC", season="1934", team="T", name="Willi Schmaus")
    seeds = PlayerSeeds(same=[PlayerOverride(entries=[ref(a), elsewhere], source="test")])
    assert len(group_entries([a], seeds)) == 1


# --- UUIDs ------------------------------------------------------------------------------


def test_majority_uuid_then_oldest() -> None:
    a, b = uuid.UUID(int=1), uuid.UUID(int=2)
    group = [
        entry("X", "WC 2014", year=1990, dob=date(1990, 1, 1), person=b),
        entry("X", "WC 2018", year=1990, dob=date(1990, 1, 1), person=b),
        entry("X", "WC 2022", year=1990, dob=date(1990, 1, 1), person=a),
    ]
    assert assign_ids([group]) == [b]
    assert assign_ids([group[1:]]) == [a]  # a tie: the oldest


def test_uuid_two_groups_want_goes_to_the_larger() -> None:
    a = uuid.UUID(int=1)
    big = [entry("X", f"WC {y}", year=1990, dob=date(1990, 1, 1), person=a) for y in (2014, 2018)]
    small = [entry("Y", "WC 2022", year=1990, dob=date(1990, 1, 1), person=a)]
    assert assign_ids([small, big]) == [None, a]


# --- in the database --------------------------------------------------------------------


async def groups_in_db() -> set[frozenset[tuple[str, str, str, str]]]:
    async with get_sessionmaker()() as session:
        rows = await session.execute(
            select(PlayerTeamSeason.player_id, Competition.name, Season.label, Team.name, PlayerTeamSeason.listed_name)
            .join(Season, Season.id == PlayerTeamSeason.season_id)
            .join(Competition, Competition.id == Season.competition_id)
            .join(Team, Team.id == PlayerTeamSeason.team_id)
        )
        by_person: dict[uuid.UUID, set[tuple[str, str, str, str]]] = {}
        for person_id, *rest in rows:
            by_person.setdefault(person_id, set()).add((rest[0], rest[1], rest[2], rest[3]))
    return {frozenset(g) for g in by_person.values()}


async def sync(competitions: list[CompetitionSeed], teams: list[TeamSeed], seeds: PlayerSeeds | None = None) -> None:
    report = await run_sync(competitions=competitions, teams=teams, players=seeds or PlayerSeeds(), refresh_sources=False)
    assert not report.failed, report.failed


@pytest.mark.db
async def test_order_of_syncs_does_not_matter(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    wc = [c for c in fixture_competitions if c.wikidata == WC]
    rest = [c for c in fixture_competitions if c.wikidata != WC]
    await sync(wc, fixture_teams)
    await sync(rest, fixture_teams)
    first = await groups_in_db()
    assert any(len({c for c, *_ in g}) > 1 for g in first), "some people play in two competitions"

    url = await create_database()
    try:
        point_app_at(url, fresh_db)
        await sync(rest, fixture_teams)
        await sync(wc, fixture_teams)
        assert await groups_in_db() == first
    finally:
        await drop_database(url)


@pytest.mark.db
async def test_merge_keeps_the_older_uuid_and_aliases_the_other(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """Di María: synced at the World Cup first, then joined by his Copa América entry."""
    wc = [c for c in fixture_competitions if c.wikidata == WC]
    copa = [c for c in fixture_competitions if c.wikidata == COPA]
    await sync(wc, fixture_teams)
    async with get_sessionmaker()() as session:
        di_maria = await session.scalar(select(Person.id).where(Person.display_name == "Angel Di Maria"))
    assert di_maria is not None
    await sync(copa, fixture_teams)
    async with get_sessionmaker()() as session:
        person = await session.get(Person, di_maria)
        assert person is not None and person.display_name == "Ángel Di María"
        entries = (await session.scalars(select(PlayerTeamSeason).where(PlayerTeamSeason.player_id == di_maria))).all()
        assert {e.listed_name for e in entries} == {"Angel Di Maria", "Ángel Di María"}
        goals = await session.scalar(select(func.count()).select_from(Goal).where(Goal.scorer_player_id == di_maria))
        assert goals is not None and goals >= 1
        # The Copa América entry's provisional person was merged into him.
        assert await session.scalar(select(func.count()).select_from(PersonAlias).where(PersonAlias.person_id == di_maria)) == 1


@pytest.mark.db
async def test_override_naming_a_missing_entry_fails_the_sync(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    ghost = EntryRef(competition=WC, season="2022", team="Q79800", name="Nobody")  # Argentina
    seeds = PlayerSeeds(distinct=[PlayerOverride(entries=[ghost], source="test")])
    with pytest.raises(SyncError, match="Nobody"):
        await sync([c for c in fixture_competitions if c.wikidata == WC], fixture_teams, seeds)


@pytest.mark.db
async def test_lookup_by_a_merged_uuid(client: httpx.AsyncClient) -> None:
    async with get_sessionmaker()() as session:
        alias = await session.scalar(select(PersonAlias).limit(1))
    assert alias is not None, "the shared sync merges people across competitions"
    rest = (await client.get(f"/v1/players/{alias.alias_id}?expand=squads")).json()
    assert rest["id"] == str(alias.person_id) and len(rest["squads"]) > 1
    query = f'{{ player(id: "{alias.alias_id}") {{ id }} }}'
    data = (await client.post("/graphql", json={"query": query})).json()["data"]
    assert data["player"]["id"] == str(alias.person_id)


# --- club nationality ------------------------------------------------------------------


async def test_club_entry_nationality_from_the_fifa_code() -> None:
    from types import SimpleNamespace
    from typing import Any, cast

    from football_api.domain.enums import TeamKind
    from football_api.ingestion.openfootball.squads import parse_more_squads
    from football_api.sync import squad_nationality

    ctx = cast(Any, SimpleNamespace(seed=SimpleNamespace(team_kind=TeamKind.CLUB)))
    session = cast(Any, None)  # a line with a code needs no lookup
    [donnarumma, unknown, wales] = parse_more_squads(
        "== Paris Saint-Germain (FRA)\n"
        "  1, Gianluigi DONNARUMMA (ITA), GK, b. 1999/02/25\n"
        "  2, Nobody KNOWN (XYZ), DF, b. 1999/02/25\n"
        "  3, Gareth BALE (WAL), FW, b. 1989/07/16\n"
    )
    assert await squad_nationality(session, ctx, uuid.uuid4(), donnarumma) == "IT"
    assert await squad_nationality(session, ctx, uuid.uuid4(), wales) == "GB-WLS"
    with pytest.raises(SyncError, match="XYZ"):
        await squad_nationality(session, ctx, uuid.uuid4(), unknown)


@pytest.mark.db
async def test_club_entries_carry_a_nationality(synced_db: str) -> None:
    async with get_sessionmaker()() as session:
        missing = await session.scalar(
            select(func.count())
            .select_from(PlayerTeamSeason)
            .join(Season, Season.id == PlayerTeamSeason.season_id)
            .join(Competition, Competition.id == Season.competition_id)
            .where(Competition.name == "FIFA Club World Cup", PlayerTeamSeason.nationality.is_(None))
        )
    assert missing == 0

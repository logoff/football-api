"""Person identity (change players-as-persons): the grouping rule, overrides and the pass in the database."""

import uuid
from collections.abc import AsyncIterator, Iterable
from datetime import date
from pathlib import Path

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from football_api.domain.enums import CoachRole, EntityType

from football_api.ingestion.title_qids import TitleQids
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import (
    CoachTeamSeason,
    Competition,
    ExternalRef,
    Goal,
    Person,
    PersonAlias,
    PlayerTeamSeason,
    Season,
    Team,
)
from football_api.ingestion.seeds import CompetitionSeed, EntryRef, PlayerOverride, PlayerSeeds, SeasonSource, SquadSource, TeamSeed, WikipediaPin
from football_api.people import (
    COACH,
    Entry,
    IdentityError,
    assign_ids,
    coach_key,
    derived,
    display_spelling,
    group_entries,
    person_qid,
)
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
    year: int | None,
    dob: date | None = None,
    nat: str | None = None,
    team: str = "T",
    person: uuid.UUID | None = None,
    start: date | None = None,
    qid: str | None = None,
    wiki: str | None = None,
    wiki_dob: date | None = None,
) -> Entry:
    competition = label.split()[0]
    return Entry(
        qid=qid,
        wiki_name=wiki,
        wiki_dob=wiki_dob,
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


def coach(name: str, label: str, *, qid: str | None, team: str = "T", ordinal: int = 1) -> Entry:
    return Entry(
        key=coach_key(uuid.uuid5(uuid.NAMESPACE_DNS, team), season(label), ordinal),
        name=name,
        birth_year=None,
        dob=None,
        nationality=None,
        recency=(date(int(label.split()[-1]), 1, 1), label),
        ref=EntryRef(competition=label.split()[0], season=label.split()[-1], team=team, name=name, role=COACH),
        role=COACH,
        qid=qid,
    )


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


# --- QIDs and coaches (wikipedia-squads-and-coaches D6–D8) ------------------------------------


def test_spellings_joined_by_their_qid() -> None:
    entries = [
        entry("Thomas Mueller", "WC 2014", year=1989, dob=date(1989, 9, 13), nat="DE", qid="Q43666"),
        entry("Thomas Müller", "EURO 2024", year=1989, nat="DE", qid="Q43666"),
        entry("Mueller Thomas", "WC 2010", year=1989, dob=date(1989, 9, 13), nat="DE", qid="Q43666"),
    ]
    assert len(people(entries)) == 1


def test_different_qids_stay_apart() -> None:
    """Two Swedish Jan Olssons: the squad files give both the same date of birth."""
    entries = [
        entry("Jan Olsson", "WC 1970", year=1944, dob=date(1944, 3, 18), nat="SE", qid="Q1370110", wiki_dob=date(1944, 3, 18)),
        entry("Jan Olsson", "WC 1974", year=1944, dob=date(1944, 3, 18), nat="SE", qid="Q350971", wiki_dob=date(1942, 3, 30)),
    ]
    assert len(people(entries)) == 2


def test_different_qids_apart_even_when_the_rule_would_join() -> None:
    entries = [
        entry("Jan Olsson", "WC 1970", year=1944, dob=date(1944, 3, 18), nat="SE", qid="Q1"),
        entry("Jan Olsson", "WC 1974", year=1944, dob=date(1944, 3, 18), nat="SE", qid="Q2"),
        entry("Jan Olsson", "EURO 1976", year=1944, nat="SE"),  # would join either: stays its own
    ]
    assert people(entries) == {
        frozenset({"Jan Olsson@WC 1970"}),
        frozenset({"Jan Olsson@WC 1974"}),
        frozenset({"Jan Olsson@EURO 1976"}),
    }


def test_entry_without_qid_joins_its_qid_person_by_the_rule() -> None:
    entries = [
        entry("Luka Modric", "WC 2018", year=1985, dob=date(1985, 9, 9), nat="HR", qid="Q186224"),
        entry("Luka Modric", "WC 2022", year=1985, dob=date(1985, 9, 9), nat="HR"),
    ]
    assert len(people(entries)) == 1


def test_wikipedia_date_of_birth_decides_the_rule() -> None:
    """The squad file's dates differ, Wikipedia's agree: one person."""
    entries = [
        entry("Guillermo Stabile", "WC 1930", year=1906, dob=date(1906, 1, 17), nat="AR", wiki_dob=date(1905, 1, 17)),
        entry("Guillermo Stabile", "COPA 1935", year=1905, dob=date(1905, 1, 17), nat="AR"),
    ]
    assert len(people(entries)) == 1


def test_a_coach_who_was_a_player() -> None:
    entries = [
        entry("Didier Deschamps", "WC 1998", year=1968, dob=date(1968, 10, 15), nat="FR", qid="Q508711"),
        coach("Didier Deschamps", "WC 2018", qid="Q508711"),
        coach("Didier Deschamps", "WC 2022", qid="Q508711"),
    ]
    assert len(people(entries)) == 1


def test_coach_without_a_qid_is_their_own_person() -> None:
    entries = [
        entry("Chris Milicich", "CWC 1995", year=1970, dob=date(1970, 1, 1), nat="NZ"),
        coach("Chris Milicich", "CWC 2007", qid=None),
        coach("Chris Milicich", "CWC 2008", qid=None),
    ]
    assert len(people(entries)) == 3


def test_player_coach_in_one_season_is_one_person() -> None:
    entries = [
        entry("Player Manager", "WC 1934", year=1900, dob=date(1900, 1, 1), qid="Q9"),
        coach("Player Manager", "WC 1934", qid="Q9"),
    ]
    assert len(people(entries)) == 1


def test_one_qid_twice_in_a_season_is_kept_apart() -> None:
    entries = [
        entry("Silva", "WC 2010", year=1980, dob=date(1980, 1, 1), team="A", qid="Q5"),
        entry("Silva Junior", "WC 2010", year=1981, dob=date(1981, 1, 1), team="B", qid="Q5"),
    ]
    assert len(people(entries)) == 2


def test_distinct_beats_a_qid() -> None:
    a = entry("Silva", "WC 2010", year=1980, dob=date(1980, 1, 1), qid="Q5")
    b = entry("Silva", "WC 2014", year=1980, dob=date(1980, 1, 1), qid="Q5")
    assert b.ref is not None
    seeds = PlayerSeeds(distinct=[PlayerOverride(entries=[b.ref], source="test")])
    assert len(people([a, b], seeds)) == 2


def test_derived_fields_from_wikipedia() -> None:
    group = [
        entry("Kim Teaho", "CWC 2016", year=1992, team="J", qid="Q1", wiki="Kim Tae-ho"),
        entry("Guillermo Stabile", "WC 1930", year=1906, dob=date(1906, 1, 17), wiki="Guillermo Stábile", wiki_dob=date(1905, 1, 17)),
    ]
    out = derived(group)
    assert out["display_name"] == "Kim Tae-ho"  # the most recent entry with a Wikipedia name
    assert out["dob"] == date(1905, 1, 17) and out["birth_year"] == 1905
    assert out["given_name"] is None and out["family_name"] is None
    assert person_qid(group) == "Q1"


def test_derived_keeps_marked_names_that_spell_the_shown_one() -> None:
    e = Entry(
        key=(uuid.uuid4(), season("CWC 2025"), "Lionel Messi"),
        name="Lionel Messi",
        birth_year=1987,
        dob=None,
        nationality="AR",
        given_name="Lionel",
        family_name="Messi",
        wiki_name="Lionel Messi",
    )
    assert derived([e])["given_name"] == "Lionel"


def test_coach_only_person_has_no_player_fields() -> None:
    out = derived([coach("Ann Coach", "WC 2010", qid="Q7"), coach("Ann Coach-Smith", "WC 2014", qid="Q7")])
    assert out["display_name"] == "Ann Coach-Smith"
    assert out["dob"] is None and out["nationality"] is None and out["position"] is None


# --- Wikipedia squads in the database (wikipedia-squads-and-coaches) -----------------------

SQUADS_TITLE, SQUADS_REVISION = "2022 FIFA World Cup squads", 7001


def squads_row(shirt: int, pos: str, name: str, dob: str) -> str:
    link = f'<a href="./{name.replace(" ", "_")}" title="{name}">{name}</a>'
    return (
        f'<tr><td>{shirt}</td><td>{pos}</td><th scope="row">{link}</th>'
        f'<td><span style="display:none">(<span class="bday">{dob}</span>)</span>{dob}</td><td>1</td><td>Club</td></tr>'
    )


def squads_section(team: str, coach: str, rows: list[str]) -> str:
    header = "<tr><th>No.</th><th>Pos.</th><th>Player</th><th>Date of birth (age)</th><th>Caps</th><th>Club</th></tr>"
    return (
        f'<section><h3>{team}</h3><p>Head coach: <a href="./{coach.replace(" ", "_")}" title="{coach}">{coach}</a></p>'
        f'<table class="wikitable">{header}{"".join(rows)}</table></section>'
    )


SQUADS_HTML = "<html><body>" + squads_section(
    "Argentina",
    "Lionel Scaloni",
    [
        squads_row(10, "FW", "Lionel Messi", "1987-06-24"),
        squads_row(11, "FW", "Ángel Di María", "1988-02-14"),
        squads_row(18, "MF", "Guido Rodríguez", "1994-04-12"),  # the squad file reverses his names
        squads_row(9, "FW", "Julián Álvarez", "2000-01-31"),
        squads_row(27, "DF", "Not In The File", "2000-01-01"),
    ],
) + squads_section(
    "Croatia",
    "Zlatko Dalić",
    # The second row links an article without a Wikidata item: cached as such, never looked up again.
    [squads_row(10, "MF", "Luka Modrić", "1985-09-09"), squads_row(99, "FW", "No Item Anywhere", "2001-01-01")],
) + "</body></html>"

SQUADS_QIDS = {
    "Lionel Messi": "Q615",
    "Ángel Di María": "Q193012",
    "Guido Rodríguez": "Q18631520",
    "Julián Álvarez": "Q65567580",
    "Not In The File": "Q1",
    "Luka Modrić": "Q186224",
    "Lionel Scaloni": "Q311097",
    "Zlatko Dalić": "Q732693",
}
# The title seed (pinned-wikipedia-qids): every title the article links, `No Item Anywhere` without an item.
SQUADS_SEED: dict[str, str | None] = {**SQUADS_QIDS, "No Item Anywhere": None}


class FakeSquadsWiki:
    def __init__(self, html: str = SQUADS_HTML) -> None:
        self.html, self.requests = html, list[str]()

    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        self.requests.append(f"html {title} {revision}")
        return self.html

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        wanted = list(titles)
        self.requests.append(f"qids {len(wanted)}")
        return {t: SQUADS_QIDS[t] for t in wanted if t in SQUADS_QIDS}


def with_squads_pin(competitions: list[CompetitionSeed]) -> list[CompetitionSeed]:
    out: list[CompetitionSeed] = []
    for comp in competitions:
        if comp.wikidata == WC:
            seasons: list[SeasonSource] = []
            for src in comp.seasons:
                assert src.squads is not None
                pin = WikipediaPin(title=SQUADS_TITLE, revision=SQUADS_REVISION)
                seasons.append(src.model_copy(update={"squads": src.squads.model_copy(update={"wikipedia": pin})}))
            comp = comp.model_copy(update={"seasons": seasons})
        out.append(comp)
    return out


async def sync_with(competitions: list[CompetitionSeed], teams: list[TeamSeed], wiki: FakeSquadsWiki) -> None:
    report = await run_sync(competitions=competitions, teams=teams, players=PlayerSeeds(), refresh_sources=False, wikipedia=wiki, wikipedia_qids=TitleQids(SQUADS_SEED))
    assert not report.failed, report.failed


async def person_named(session: AsyncSession, listed: str) -> Person:
    entry = await session.scalar(select(PlayerTeamSeason).where(PlayerTeamSeason.listed_name == listed).limit(1))
    assert entry is not None, listed
    person = await session.get(Person, entry.player_id)
    assert person is not None
    return person


async def wikidata_of(session: AsyncSession, person_id: uuid.UUID) -> list[str]:
    rows = await session.scalars(
        select(ExternalRef.source_id).where(
            ExternalRef.entity_type == EntityType.PLAYER, ExternalRef.source == "wikidata", ExternalRef.entity_id == person_id
        )
    )
    return list(rows)


@pytest.mark.db
async def test_squads_article_annotates_entries_and_names_coaches(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    comps = with_squads_pin([c for c in fixture_competitions if c.wikidata in (WC, COPA)])
    wiki = FakeSquadsWiki()
    await sync_with(comps, fixture_teams, wiki)
    async with get_sessionmaker()() as session:
        rodriguez = await person_named(session, "Rodriguez Guido")
        assert rodriguez.display_name == "Guido Rodríguez"
        assert rodriguez.given_name is None and rodriguez.family_name is None  # they spell another order
        assert rodriguez.dob == date(1994, 4, 12)
        messi = await person_named(session, "Lionel Messi")
        assert await wikidata_of(session, messi.id) == ["Q615"]
        squads = (await session.scalars(select(PlayerTeamSeason).where(PlayerTeamSeason.player_id == messi.id))).all()
        assert len(squads) == 2, "the Copa América entry, without a QID, joins him by the rule"
        modric = await person_named(session, "Luka Modric")
        assert modric.display_name == "Luka Modrić"
        coaches = (await session.scalars(select(CoachTeamSeason).order_by(CoachTeamSeason.listed_name))).all()
        assert [(c.listed_name, c.role, c.wikidata_id) for c in coaches] == [
            ("Lionel Scaloni", CoachRole.HEAD_COACH, "Q311097"),
            ("Zlatko Dalić", CoachRole.HEAD_COACH, "Q732693"),
        ]
        assert await wikidata_of(session, coaches[0].person_id) == ["Q311097"]
        unmatched = await session.scalar(
            select(func.count()).select_from(PlayerTeamSeason).where(PlayerTeamSeason.listed_name == "Not In The File")
        )
        assert unmatched == 0, "a row without an entry adds none"

    # A second run reads the cache only and changes nothing.
    before = await groups_in_db()
    again = FakeSquadsWiki()
    await sync_with(comps, fixture_teams, again)
    assert again.requests == []
    assert await groups_in_db() == before


@pytest.mark.db
async def test_squads_section_matching_no_team_fails_the_season(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    html = SQUADS_HTML.replace(
        "</body>",
        squads_section("Atlantis", "Nemo", [squads_row(i, "FW", f"Fish {i}", "2000-01-01") for i in range(1, 4)]) + "</body>",
    )
    comps = with_squads_pin([c for c in fixture_competitions if c.wikidata == WC])
    report = await run_sync(
        competitions=comps, teams=fixture_teams, players=PlayerSeeds(), refresh_sources=False, wikipedia=FakeSquadsWiki(html),
        wikipedia_qids=TitleQids(SQUADS_SEED | dict.fromkeys(["Nemo", "Fish 1", "Fish 2", "Fish 3"])),
    )
    assert [str(exc) for *_, exc in report.failed] == [f"{SQUADS_TITLE}: section 'Atlantis' matches no squad of the season"]


@pytest.mark.db
async def test_two_rows_linking_one_article_stay_two_people(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """Wikipedia can link two players of one squad to one article: the QID goes to one of them."""
    html = SQUADS_HTML.replace('href="./Ángel_Di_María" title="Ángel Di María"', 'href="./Lionel_Messi" title="Lionel Messi"')
    comps = with_squads_pin([c for c in fixture_competitions if c.wikidata == WC])
    await sync_with(comps, fixture_teams, FakeSquadsWiki(html))
    await sync_with(comps, fixture_teams, FakeSquadsWiki(html))  # and again, with references in place
    async with get_sessionmaker()() as session:
        messi = await person_named(session, "Lionel Messi")
        di_maria = await person_named(session, "Angel Di Maria")
        assert messi.id != di_maria.id
        assert sorted([*await wikidata_of(session, messi.id), *await wikidata_of(session, di_maria.id)]) == ["Q615"]



@pytest.mark.db
async def test_squad_file_rows_as_entries(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """One name twice in a squad is two entries told apart by shirt number; a row without a birth date
    is an entry; a manager line is none (squad-file-rows)."""
    squads = fresh_db / "worldcup/more/2022_squads.txt"
    text = squads.read_text(encoding="utf-8")
    old = "      12, Geronimo RULLI,                GK,  b. 1992/05/20\n"
    assert old in text
    new = "      12, Franco ARMANI,                 GK,  b. 1992/05/20\n   Alberto DENEGRI,               MF,\n   Lionel SCALONI,                MG,  b. 1978/05/16\n"
    squads.write_text(text.replace(old, new), encoding="utf-8")
    await sync_with([c for c in fixture_competitions if c.wikidata == WC], fixture_teams, FakeSquadsWiki())
    async with get_sessionmaker()() as session:
        listed = set(await session.scalars(select(PlayerTeamSeason.listed_name)))
        assert {"Franco Armani (1)", "Franco Armani (12)", "Alberto Denegri"} <= listed
        assert not {"Franco Armani", "Lionel Scaloni"} & listed
        first, second = await person_named(session, "Franco Armani (1)"), await person_named(session, "Franco Armani (12)")
        assert first.id != second.id and first.display_name == second.display_name == "Franco Armani"
        denegri = await person_named(session, "Alberto Denegri")
        assert (denegri.birth_year, denegri.dob) == (None, None)


# --- coaches in the API --------------------------------------------------------------------


@pytest.fixture
async def coach_client(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> AsyncIterator[httpx.AsyncClient]:
    """World Cup 2022 with its squads article, and the Copa América 2024 without one."""
    from football_api.api.app import create_app

    await sync_with(with_squads_pin([c for c in fixture_competitions if c.wikidata in (WC, COPA)]), fixture_teams, FakeSquadsWiki())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as c:
        yield c


async def ids_of(client: httpx.AsyncClient) -> dict[str, str]:
    teams = (await client.get("/v1/teams?limit=200")).json()["data"]
    seasons = (await client.get("/v1/seasons?limit=200")).json()["data"]
    comps = {c["id"]: c["name"] for c in (await client.get("/v1/competitions?limit=200")).json()["data"]}
    out = {t["name"]: t["id"] for t in teams}
    out |= {f"{comps.get(s['competition_id'], '?')} {s['label']}": s["id"] for s in seasons}
    return out


@pytest.mark.db
async def test_coaches_of_a_team_season(coach_client: httpx.AsyncClient) -> None:
    ids = await ids_of(coach_client)
    body = (await coach_client.get(f"/v1/coaches?team_id={ids['Argentina']}&season_id={ids['FIFA World Cup 2022']}")).json()
    assert body["coverage"] == {"coaches": "full"}
    [scaloni] = body["data"]
    assert scaloni["display_name"] == "Lionel Scaloni" and scaloni["wikidata_id"] == "Q311097"
    assert [(c["label"], c["role"], c["listed_name"]) for c in scaloni["coaching"]] == [("2022", "HEAD_COACH", "Lionel Scaloni")]
    copa = (await coach_client.get(f"/v1/coaches?team_id={ids['Argentina']}&season_id={ids['CONMEBOL Copa América 2024']}")).json()
    assert copa["data"] == [] and copa["coverage"] == {"coaches": "none"}


@pytest.mark.db
async def test_coach_and_player_are_separate_roles(coach_client: httpx.AsyncClient) -> None:
    coaches = (await coach_client.get("/v1/coaches")).json()["data"]
    scaloni = next(c for c in coaches if c["display_name"] == "Lionel Scaloni")
    assert (await coach_client.get(f"/v1/players/{scaloni['id']}")).status_code == 404  # never played here
    players = (await coach_client.get("/v1/players?limit=200")).json()["data"]
    assert all(p["display_name"] != "Lionel Scaloni" for p in players)
    messi = next(p for p in players if p["display_name"] == "Lionel Messi")
    assert messi["wikidata_id"] == "Q615"
    assert (await coach_client.get(f"/v1/coaches/{messi['id']}")).status_code == 404
    squads = (await coach_client.get(f"/v1/players/{messi['id']}?expand=squads")).json()["squads"]
    assert {s["wikipedia_name"] for s in squads} == {"Lionel Messi", None}  # the Copa América has no article


@pytest.mark.db
async def test_graphql_coaches_and_roles(coach_client: httpx.AsyncClient) -> None:
    ids = await ids_of(coach_client)
    query = f"""{{
      coaches(teamId: "{ids['Croatia']}", seasonId: "{ids['FIFA World Cup 2022']}") {{
        coverage {{ coaches }}
        edges {{ node {{ id displayName wikidataId player {{ id }} coaching {{ role listedName team {{ name }} season {{ label }} }} }} }}
      }}
    }}"""
    data = (await coach_client.post("/graphql", json={"query": query})).json()["data"]["coaches"]
    assert data["coverage"] == {"coaches": "full"}
    [node] = [e["node"] for e in data["edges"]]
    assert node["displayName"] == "Zlatko Dalić" and node["wikidataId"] == "Q732693" and node["player"] is None
    assert node["coaching"] == [{"role": "HEAD_COACH", "listedName": "Zlatko Dalić", "team": {"name": "Croatia"}, "season": {"label": "2022"}}]
    rest = (await coach_client.get(f"/v1/coaches/{node['id']}")).json()
    assert rest["display_name"] == node["displayName"]

    query = f'{{ player(id: "{node["id"]}") {{ id }} coach(id: "{node["id"]}") {{ id }} }}'
    data = (await coach_client.post("/graphql", json={"query": query})).json()["data"]
    assert data == {"player": None, "coach": {"id": node["id"]}}

    query = f'{{ season(id: "{ids["FIFA World Cup 2022"]}") {{ coaches(first: 5) {{ edges {{ node {{ displayName }} }} }} }} }}'
    data = (await coach_client.post("/graphql", json={"query": query})).json()["data"]
    assert [e["node"]["displayName"] for e in data["season"]["coaches"]["edges"]] == ["Lionel Scaloni", "Zlatko Dalić"]


@pytest.mark.db
async def test_graphql_player_to_coach(fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]) -> None:
    """A coach who was a player: one person, reachable from either role."""
    from football_api.api.app import create_app

    html = SQUADS_HTML.replace('href="./Lionel_Scaloni" title="Lionel Scaloni"', 'href="./Lionel_Messi" title="Lionel Messi"')
    await sync_with(with_squads_pin([c for c in fixture_competitions if c.wikidata == WC]), fixture_teams, FakeSquadsWiki(html))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        players = (await client.get("/v1/players?limit=200")).json()["data"]
        messi = next(p for p in players if p["display_name"] == "Lionel Messi")
        query = f'{{ player(id: "{messi["id"]}") {{ coach {{ id coaching {{ listedName }} player {{ id }} }} }} }}'
        data = (await client.post("/graphql", json={"query": query})).json()["data"]
        assert data["player"]["coach"] == {"id": messi["id"], "coaching": [{"listedName": "Lionel Scaloni"}], "player": {"id": messi["id"]}}
        coach = (await client.get(f"/v1/coaches/{messi['id']}")).json()
        assert coach["id"] == messi["id"] and coach["dob"] == "1987-06-24"


@pytest.mark.db
async def test_search_finds_a_coach_who_played_as_both(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """One person, a player hit and a coach hit with one UUID, from the index the sync rebuilt (name-search D1, D2)."""
    from football_api.api.app import create_app

    html = SQUADS_HTML.replace('href="./Lionel_Scaloni" title="Lionel Scaloni"', 'href="./Lionel_Messi" title="Lionel Messi"')
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        assert (await client.get("/v1/search?q=messi")).json()["data"] == []
        await sync_with(with_squads_pin([c for c in fixture_competitions if c.wikidata == WC]), fixture_teams, FakeSquadsWiki(html))
        hits = (await client.get("/v1/search?q=lionel")).json()["data"]
        messi = {h["kind"]: h for h in hits if h["name"] == "Lionel Messi"}
        assert messi.keys() == {"player", "coach"} and messi["player"]["id"] == messi["coach"]["id"]
        assert messi["coach"]["matched_name"] in {"Lionel Messi", "Lionel Scaloni"}
        [coach] = (await client.get("/v1/search?q=lionel scaloni&kind=coach")).json()["data"]
        assert (coach["name"], coach["matched_name"], coach["seasons"]) == ("Lionel Messi", "Lionel Scaloni", 1)


# --- squads from the squads article alone (euro-and-copa-america-squads) -------------------


def wikipedia_only(competitions: list[CompetitionSeed], sections: dict[str, str | None] | None = None) -> list[CompetitionSeed]:
    """The World Cup with its squad files replaced by the squads article."""
    out: list[CompetitionSeed] = []
    for comp in competitions:
        if comp.wikidata == WC:
            pin = WikipediaPin(title=SQUADS_TITLE, revision=SQUADS_REVISION)
            squads = SquadSource(style="wikipedia", wikipedia=pin, sections=sections)
            comp = comp.model_copy(update={"seasons": [s.model_copy(update={"squads": squads}) for s in comp.seasons]})
        out.append(comp)
    return out


@pytest.mark.db
async def test_squads_read_from_the_article_alone(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    comps = wikipedia_only([c for c in fixture_competitions if c.wikidata == WC])
    await sync_with(comps, fixture_teams, FakeSquadsWiki())
    async with get_sessionmaker()() as session:
        entries = (await session.scalars(select(PlayerTeamSeason).order_by(PlayerTeamSeason.listed_name))).all()
        assert sorted(e.listed_name for e in entries) == sorted(
            ["Guido Rodríguez", "Julián Álvarez", "Lionel Messi", "Luka Modrić", "No Item Anywhere", "Not In The File", "Ángel Di María"]
        )
        messi = next(e for e in entries if e.listed_name == "Lionel Messi")
        assert (messi.shirt_number, messi.position, messi.dob, messi.birth_year) == (10, "FW", date(1987, 6, 24), 1987)
        assert (messi.wikipedia_name, messi.wikipedia_dob, messi.wikidata_id, messi.nationality) == ("Lionel Messi", date(1987, 6, 24), "Q615", "AR")
        assert await wikidata_of(session, messi.player_id) == ["Q615"]
        coaches = (await session.scalars(select(CoachTeamSeason).order_by(CoachTeamSeason.listed_name))).all()
        assert [c.listed_name for c in coaches] == ["Lionel Scaloni", "Zlatko Dalić"]
    before = await groups_in_db()
    again = FakeSquadsWiki()
    await sync_with(comps, fixture_teams, again)
    assert again.requests == [] and await groups_in_db() == before


ATLANTIS_HTML = SQUADS_HTML.replace(
    "</body>", squads_section("Atlantis", "Nemo", [squads_row(1, "FW", "Fish 1", "2000-01-01")]) + "</body>"
)
ATLANTIS_SEED = SQUADS_SEED | dict.fromkeys(["Nemo", "Fish 1"])


@pytest.mark.db
async def test_section_of_no_team_fails_unless_the_seed_leaves_it_out(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """Euro 1992's squads article keeps expelled Yugoslavia's squad (euro-and-copa-america-squads D2)."""
    wc = [c for c in fixture_competitions if c.wikidata == WC]
    report = await run_sync(
        competitions=wikipedia_only(wc), teams=fixture_teams, players=PlayerSeeds(), refresh_sources=False,
        wikipedia=FakeSquadsWiki(ATLANTIS_HTML), wikipedia_qids=TitleQids(ATLANTIS_SEED),
    )
    assert [str(exc) for *_, exc in report.failed] == [f"{SQUADS_TITLE}: section 'Atlantis' names no team of the season"]
    report = await run_sync(
        competitions=wikipedia_only(wc, {"Atlantis": None}), teams=fixture_teams, players=PlayerSeeds(), refresh_sources=False,
        wikipedia=FakeSquadsWiki(ATLANTIS_HTML), wikipedia_qids=TitleQids(ATLANTIS_SEED),
    )
    assert not report.failed
    async with get_sessionmaker()() as session:
        assert await session.scalar(select(func.count()).select_from(PlayerTeamSeason).where(PlayerTeamSeason.listed_name == "Fish 1")) == 0


@pytest.mark.db
async def test_section_renamed_to_a_team_by_the_seed(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """`West Germany` is Germany's spelling; a heading that is no spelling, such as `FR Yugoslavia`, takes the seed's QID."""
    argentina = next(t for t in fixture_teams if t.name == "Argentina")
    html = SQUADS_HTML.replace("<h3>Argentina</h3>", "<h3>Argentine Republic</h3>")
    wc = [c for c in fixture_competitions if c.wikidata == WC]
    await sync_with(wikipedia_only(wc, {"Argentine Republic": argentina.wikidata or ""}), fixture_teams, FakeSquadsWiki(html))
    async with get_sessionmaker()() as session:
        messi = await session.scalar(select(PlayerTeamSeason).where(PlayerTeamSeason.listed_name == "Lionel Messi"))
        team = await session.get(Team, messi.team_id) if messi else None
        assert team is not None and team.name == "Argentina"


# --- year-less entries (join-yearless-squad-entries) ---------------------------------------


def test_yearless_entries_of_a_team_join_by_name_nearby() -> None:
    """Chile's Manuel Ramírez in 1922 and 1926, with no QID or birth year in either squad."""
    entries = [entry("Manuel Ramírez", "COPA 1922", year=None), entry("Manuel Ramirez", "COPA 1926", year=None)]
    assert people(entries) == {frozenset({"Manuel Ramírez@COPA 1922", "Manuel Ramirez@COPA 1926"})}


def test_yearless_entry_joins_the_one_dated_person() -> None:
    entries = [
        entry("Roque Centurión", "COPA 1922", year=1900, qid="Q1"),
        entry("Roque Centurión", "COPA 1923", year=None),
        entry("Roque Centurión", "COPA 1924", year=None, qid="Q1"),
    ]
    assert len(people(entries)) == 1


@pytest.mark.parametrize(
    "others",
    [
        [("Jair", "COPA 1945", 1921, "Q1"), ("Jair", "COPA 1949", 1953, "Q2")],  # two people have the name
        [("Jair", "COPA 1960", 1940, None)],  # further than 10 years away
    ],
)
def test_yearless_entry_stays_its_own(others: list[tuple[str, str, int, str | None]]) -> None:
    entries = [entry(n, label, year=y, qid=q) for n, label, y, q in others] + [entry("Jair", "COPA 1947", year=None)]
    assert frozenset({"Jair@COPA 1947"}) in people(entries)


def test_yearless_entries_of_other_teams_or_one_season_stay_apart() -> None:
    entries = [
        entry("Juan Pérez", "COPA 1920", year=None, team="Uruguay"),
        entry("Juan Pérez", "COPA 1921", year=None, team="Chile"),
        entry("Juan Perez", "COPA 1921", year=None, team="Uruguay"),
        entry("Juan PEREZ", "COPA 1921", year=None, team="Uruguay"),  # the same squad lists the name twice
    ]
    groups = people(entries)
    assert frozenset({"Juan Pérez@COPA 1921"}) in groups  # Chile's
    assert len(groups) == 3  # Uruguay's 1920 joins one of its two 1921 entries, never both


# --- one Wikipedia name and date of birth (people-from-scorer-names D6) ----------------------


def test_one_wikipedia_name_and_dob_at_a_team_is_one_person() -> None:
    """Auckland City's Alfred Rogers (2015, England) and Alfie Rogers (2017, New Zealand), and its
    Joseph Lee (2022) and Joe Lee (2025, with a QID)."""
    born = date(1995, 2, 6)
    rogers = [
        entry("Alfred Rogers", "CWC 2015", year=1995, dob=born, nat="GB-ENG", wiki="Alfie Rogers"),
        entry("Alfie Rogers", "CWC 2017", year=1995, dob=born, nat="NZ", wiki="Alfie Rogers"),
    ]
    lee = [
        entry("Joseph Lee", "CWC 2022", year=2002, dob=date(2002, 7, 12), nat="NZ", wiki="Joseph Lee"),
        entry("Joe Lee", "CWC 2025", year=2002, dob=date(2002, 7, 12), nat="NZ", wiki="Joseph Lee", qid="Q1"),
    ]
    assert len(people(rogers)) == 1 and len(people(lee)) == 1


@pytest.mark.parametrize(
    "other",
    [
        {"team": "Waitakere"},  # another team
        {"qid": "Q2"},  # another QID than the first's
        {"label": "CWC 2015"},  # the same season
        {"wiki_dob": date(1996, 1, 1)},  # Wikipedia gives another date of birth
    ],
)
def test_one_wikipedia_name_stays_apart(other: dict[str, object]) -> None:
    born = date(1995, 2, 6)
    first = entry("Alfred Rogers", "CWC 2015", year=1995, dob=born, wiki="Alfie Rogers", qid="Q1")
    kw: dict[str, object] = {"year": 1995, "dob": born, "wiki": "Alfie Rogers"} | other
    label = str(kw.pop("label", "CWC 2017"))
    second = entry("Alfie Rogers", label, **kw)  # pyright: ignore[reportArgumentType]
    assert len(people([first, second])) == 2

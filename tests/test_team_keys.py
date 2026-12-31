"""Team entries named by Wikipedia titles: clubs without a Wikidata item, identified by the title-map keys
of the articles boxes link for them (copa-del-rey-from-spanish-wikipedia D2)."""

from collections.abc import Iterable
from pathlib import Path

import pytest
from sqlalchemy import select

from football_api.domain.enums import EntityType
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import ExternalRef
from football_api.ingestion.seeds import SeasonSource, TeamSeed, WikipediaPin, load_teams
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia_season import RevisionStore, read_season, seeded_qids, team_keys
from football_api.sync import SyncError, check_team_keys, resolve_side, sync_teams
from football_api.team_refs import ref_source

LARRAMENDI, MELILLA, VALENCIA = "[es] Club Deportivo Larramendi", "[es] Melilla Club de Fútbol", "[es] Valencia Club de Fútbol"
TITLES = TitleQids({LARRAMENDI: None, MELILLA: None, VALENCIA: "Q10333", "[es] Club Deportivo Otro": None})
PIN = WikipediaPin(title="Copa del Rey de fútbol 1990-91", revision=1, wiki="es")


def team(name: str, **fields: object) -> TeamSeed:
    return TeamSeed.model_validate({"name": name, "kind": "CLUB", "country": "ES"} | fields)


TEAMS = [
    team("Larramendi", wikipedia=[LARRAMENDI]),
    team("Melilla CF", wikidata="Q109727833", wikipedia=[MELILLA]),
    team("Valencia", wikidata="Q10333"),
]


class FakeWikis:
    def __init__(self, html: str = "") -> None:
        self.html = html

    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        return self.html

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        return {}


def test_an_entry_needs_a_spelling_a_qid_or_a_title() -> None:
    assert team("Larramendi", wikipedia=[LARRAMENDI]).identity == LARRAMENDI
    assert team("Melilla CF", wikidata="Q109727833", wikipedia=[MELILLA]).identity == "Q109727833"
    with pytest.raises(ValueError, match="needs an openfootball spelling, a Wikidata QID or a Wikipedia title"):
        team("Nobody")


def test_two_entries_with_one_title_fail(tmp_path: Path) -> None:
    path = tmp_path / "teams.yaml"
    path.write_text(
        f'- {{name: A, kind: CLUB, country: ES, wikipedia: ["{LARRAMENDI}"]}}\n'
        f'- {{name: B, kind: CLUB, country: ES, wikipedia: ["{LARRAMENDI}"]}}\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="listed under both A and B"):
        load_teams(path)


def test_a_title_must_be_in_the_title_seed_without_an_item() -> None:
    check_team_keys(TEAMS, TITLES)
    with pytest.raises(SyncError, match="has the item Q10333; name the team by it"):
        check_team_keys([team("Valencia", wikipedia=[VALENCIA])], TITLES)
    with pytest.raises(SyncError, match="is not in seeds/wikipedia_qids.yaml"):
        check_team_keys([team("New", wikipedia=["[es] Club Deportivo Nuevo"])], TITLES)


async def test_store_names_clubs_by_qid_else_by_a_listed_title(tmp_path: Path) -> None:
    store = RevisionStore(tmp_path, FakeWikis(), TITLES, team_keys(TEAMS))
    titles = {"Club Deportivo Larramendi", "Melilla Club de Fútbol", "Valencia Club de Fútbol", "Club Deportivo Otro"}
    assert await store.clubs(PIN, titles) == {
        "Club Deportivo Larramendi": LARRAMENDI,  # no item: the entry's title is its identity
        "Melilla Club de Fútbol": "Q109727833",  # a red link to a club with an item
        "Valencia Club de Fútbol": "Q10333",
    }  # a title no entry lists stays without one, so its season fails as before
    assert seeded_qids(TEAMS)[LARRAMENDI] == LARRAMENDI


async def test_a_box_season_takes_a_club_named_by_its_title(tmp_path: Path) -> None:
    from test_spanish_boxes import box, section  # the Spanish box as Parsoid renders it

    page = section("Final", box(local="[[Club Deportivo Larramendi|Larramendi]]", visita="[[Melilla Club de Fútbol|Melilla]]"))
    src = SeasonSource.model_validate(
        {"label": "1990-91", "start_year": 1990, "wikipedia_layout": "boxes", "wikipedia_source": [PIN.model_dump()]}
    )
    read = await read_season(src, RevisionStore(tmp_path, FakeWikis(page), TITLES, team_keys(TEAMS)), seeded_qids(TEAMS))
    [m] = read.matches
    assert (m.home, m.away) == (LARRAMENDI, "Q109727833")


def test_an_identity_is_stored_by_its_kind() -> None:
    assert (ref_source("Q8682"), ref_source(LARRAMENDI)) == ("wikidata", "wikipedia")


@pytest.mark.db
async def test_a_team_keeps_its_row_when_it_gets_a_qid(fresh_db: Path) -> None:
    async with get_sessionmaker()() as session, session.begin():
        await sync_teams(session, [team("Larramendi", wikipedia=[LARRAMENDI])])
        src = SeasonSource.model_validate({"label": "1990-91", "start_year": 1990, "wikipedia_source": [PIN.model_dump()]})
        first = await resolve_side(session, src, "x", 1, LARRAMENDI, {})
        await sync_teams(session, [team("CD Larramendi", wikidata="Q999999999", wikipedia=[LARRAMENDI])])
        assert await resolve_side(session, src, "x", 1, "Q999999999", {}) == first
        refs = set(
            await session.execute(
                select(ExternalRef.source, ExternalRef.source_id).where(
                    ExternalRef.entity_type == EntityType.TEAM, ExternalRef.entity_id == first
                )
            )
        )
        assert refs == {("wikidata", "Q999999999"), ("wikipedia", LARRAMENDI)}

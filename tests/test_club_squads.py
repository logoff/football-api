"""Squads from line-ups, annotated by club season articles (club-squads-from-lineups)."""

from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select

from football_api.domain.enums import PlayersCoverage, ScorersCoverage
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Card, LineupEntry, Person, PlayerTeamSeason, Season, Team
from football_api.ingestion.seeds import CompetitionSeed, SquadSource, TeamSeed, WikipediaPin
from football_api.ingestion.title_qids import TitleQids
from football_api.scorer_names import annotate_lineup_entries
from football_api.sync import run_sync

from football_api.ingestion.club_articles import Candidate, candidates, match_candidate, plain_title
from football_api.ingestion.seeds import PlayerSeeds, SeasonSource, load_competitions
from football_api.club_season_pins import season_title
from football_api.people import group_entries
from test_people import entry
from test_wikipedia_season import FakeWikipedia
from test_events_sync import EVENTS_SEEDS

ARTICLE = """
<h2>Season summary</h2><p><a href="./Antoine_Semenyo" title="Antoine Semenyo">Semenyo</a></p>
<h2>Transfers</h2><h3>In</h3><p><a href="./Ben_Gannon-Doak" title="Ben Gannon-Doak">Ben Gannon-Doak</a></p>
<h2>Competitions</h2><h3>Premier League</h3><h4>Matches</h4>
<p><a href="./Kaoru_Mitoma" title="Kaoru Mitoma">Mitoma</a></p>
<h2>Statistics</h2><h3>Appearances and goals</h3>
<table><tr><td><a href="./Marcos_Senesi" title="Marcos Senesi">Marcos Senesi</a></td></tr>
<tr><td><a href="./Alex_Scott_(footballer,_born_2003)" title="Alex Scott (footballer, born 2003)">Alex Scott</a></td></tr>
<tr><td><a href="./Fabian_Sch%C3%A4r">Fabian Schär</a></td></tr>
<tr><td><a href="./Category:Foo" title="Category:Foo">x</a></td></tr></table>
<h3>Disciplinary record</h3><p><a href="./Tyler_Adams" title="Tyler Adams">Tyler Adams</a></p>
<h3>Goalscorers</h3><p><a href="./Marcos_Senesi" title="Marcos Senesi">Senesi</a></p>
"""


def test_candidates_come_from_squad_and_statistics_sections() -> None:
    found = [c.title for c in candidates(ARTICLE)]
    assert found == ["Marcos Senesi", "Alex Scott (footballer, born 2003)", "Fabian Schär"]


def test_a_heading_naming_neither_takes_its_parent_section() -> None:
    html = "<h2>Players</h2><h3>First team</h3><p><a title='Jordan Pickford' href='./x'>J</a></p>"
    assert [c.title for c in candidates(html)] == ["Jordan Pickford"]


def test_match_by_title_without_qualifier_and_umlauts() -> None:
    found = candidates(ARTICLE)
    assert match_candidate("Alex Scott", found) == found[1]
    assert match_candidate("Fabian Schaer", found) == found[2]
    assert match_candidate("Kaoru Mitoma", found) is None
    assert plain_title(found[1].title) == "Alex Scott"


def test_punctuation_and_link_text() -> None:
    found = [Candidate("Jake O'Brien", "Jake O'Brien"), Candidate("Dan Ballard", "Daniel Ballard")]
    assert match_candidate("Jake Obrien", found) == found[0]
    assert match_candidate("Daniel Ballard", found) == found[1]


def test_several_candidates_name_none() -> None:
    found = [Candidate("Adam Smith (footballer, born 1991)", "Adam Smith"), Candidate("Adam Smith (footballer, born 2001)", "Adam Smith")]
    assert match_candidate("Adam Smith", found) is None


def test_short_name_match_when_no_spelling_matches() -> None:
    found = [Candidate("Lautaro Martínez", "Lautaro Martínez"), Candidate("Marcus Thuram", "Marcus Thuram")]
    assert match_candidate("Martinez", found) == found[0]


def test_season_title() -> None:
    assert season_title("2025-26", "AFC Bournemouth") == "2025–26 AFC Bournemouth season"


def _season(**squads: object) -> dict[str, object]:
    return {"label": "2025-26", "start_year": 2025, "file": "x.txt", "tz": "Europe/London", "squads": squads}


def test_lineups_squads_need_an_events_file() -> None:
    with pytest.raises(ValidationError, match="need an `events` file"):
        SeasonSource.model_validate(_season(style="lineups"))
    src = SeasonSource.model_validate({**_season(style="lineups", clubs={"Bournemouth": {"title": "T", "revision": 1}}), "events": "e.txt"})
    assert src.squads is not None and src.squads.clubs["Bournemouth"].revision == 1


def test_club_pins_only_with_lineups() -> None:
    with pytest.raises(ValidationError, match="only for squads with style `lineups`"):
        SeasonSource.model_validate(_season(style="more", files=["s.txt"], clubs={"A": {"title": "T", "revision": 1}}))


def test_a_player_moving_club_mid_season_is_one_person() -> None:
    a = replace(entry("Antoine Semenyo", "PL 2025", year=None, team="Bournemouth", qid="Q52990659"), transfers=True)
    b = replace(entry("Antoine Semenyo", "PL 2025", year=None, team="Man City", qid="Q52990659"), transfers=True)
    wc = entry("Antoine Semenyo", "WC 2026", year=2000, qid="Q52990659", dob=date(2000, 1, 7))
    assert len(group_entries([a, b, wc], PlayerSeeds())) == 1


def test_without_transfers_two_squads_of_a_season_stay_apart() -> None:
    a = entry("Rodri", "WC 2022", year=1996, qid="Q20994118")
    b = entry("Rodri", "WC 2022", year=1996, qid="Q20994118", team="U")
    assert len(group_entries([a, b], PlayerSeeds())) == 2


# --- the sync ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def events_competitions() -> list[CompetitionSeed]:
    return load_competitions(EVENTS_SEEDS)


LIVERPOOL = "2025–26 Liverpool F.C. season"
LIVERPOOL_HTML = """<h2>Statistics</h2><h3>Appearances and goals</h3><table>
<tr><td><a href="./Ibrahima_Konat%C3%A9" title="Ibrahima Konaté">Ibrahima Konaté</a></td></tr>
<tr><td><a href="./Alisson_Becker" title="Alisson Becker">Alisson</a></td></tr>
<tr><td><a href="./Mohamed_Salah" title="Mohamed Salah">Mohamed Salah</a></td></tr></table>
<h2>Matches</h2><p><a href="./Antoine_Semenyo" title="Antoine Semenyo">Semenyo</a></p>"""
CLUB_QIDS = {"Ibrahima Konaté": "Q30301454", "Alisson Becker": "Q18237361", "Mohamed Salah": "Q1354960", "Antoine Semenyo": "Q52990659"}


def _with_lineup_squads(competitions: list[CompetitionSeed]) -> list[CompetitionSeed]:
    pl = next(c for c in competitions if c.wikidata == "Q9448")
    squads = SquadSource(style="lineups", clubs={"Liverpool": WikipediaPin(title=LIVERPOOL, revision=7)})
    season = pl.seasons[0].model_copy(update={"squads": squads})
    return [pl.model_copy(update={"seasons": [season]})]


async def test_line_up_squads_take_accents_and_qids_from_the_club_article(
    fresh_db: Path, events_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    wiki = FakeWikipedia({(LIVERPOOL, 7): LIVERPOOL_HTML}, CLUB_QIDS)
    report = await run_sync(
        competitions=_with_lineup_squads(events_competitions), teams=fixture_teams, players=PlayerSeeds(),
        refresh_sources=False, wikipedia=wiki, wikipedia_qids=TitleQids(CLUB_QIDS),
    )
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        season = await session.scalar(select(Season))
        assert season is not None and season.players_coverage is PlayersCoverage.APPEARED
        entries = {
            (team, e.listed_name): e
            for e, team in await session.execute(select(PlayerTeamSeason, Team.name).join(Team, Team.id == PlayerTeamSeason.team_id))
        }
        konate = entries[("Liverpool", "Ibrahima Konate")]
        assert (konate.wikipedia_name, konate.wikidata_id) == ("Ibrahima Konaté", "Q30301454")
        assert entries[("Liverpool", "Alisson")].wikidata_id == "Q18237361"
        # Semenyo is linked in Liverpool's match section only: not Bournemouth's player there.
        assert entries[("AFC Bournemouth", "Antoine Semenyo")].wikidata_id is None
        person = await session.get(Person, konate.player_id)
        assert person is not None and person.display_name == "Ibrahima Konaté"
        unlinked = await session.scalar(select(func.count()).select_from(LineupEntry).where(LineupEntry.player_id.is_(None)))
        assert unlinked == 0
        assert await session.scalar(select(func.count()).select_from(Card).where(Card.player_id.is_(None))) == 0


async def test_known_people_name_entries_no_article_does(
    fresh_db: Path, events_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    wiki = FakeWikipedia({(LIVERPOOL, 7): LIVERPOOL_HTML}, CLUB_QIDS)
    competitions = _with_lineup_squads(events_competitions)
    await run_sync(competitions=competitions, teams=fixture_teams, players=PlayerSeeds(), refresh_sources=False, wikipedia=wiki, wikipedia_qids=TitleQids(CLUB_QIDS))
    async with get_sessionmaker()() as session, session.begin():
        bournemouth = await session.scalar(select(Team.id).where(Team.name == "AFC Bournemouth"))
        pl = await session.scalar(select(Season))
        assert bournemouth is not None and pl is not None
        # Senesi known with his QID from another season of the club (a squads article's row).
        other = Season(
            competition_id=pl.competition_id, label="2024-25", starts_on=date(2024, 8, 16), ends_on=date(2025, 5, 25),
            status=pl.status, scorers_coverage=ScorersCoverage.NONE, players_coverage=PlayersCoverage.FULL, source={},
        )
        session.add(other)
        person = Person(display_name="Marcos Senesi")
        session.add(person)
        await session.flush()
        session.add(PlayerTeamSeason(
            team_id=bournemouth, season_id=other.id, listed_name="Marcos Senesi", player_id=person.id,
            wikipedia_name="Marcos Senesi", wikidata_id="Q23413053",
        ))
        await session.flush()
        assert await annotate_lineup_entries(session) >= 1
        senesi = await session.scalar(
            select(PlayerTeamSeason).where(PlayerTeamSeason.season_id == pl.id, PlayerTeamSeason.listed_name == "Marcos Senesi")
        )
        assert senesi is not None and senesi.wikidata_id == "Q23413053" and senesi.wikipedia_name is None
        # Decided again each time: the same result, nothing else changed.
        before = await annotate_lineup_entries(session)
        assert await annotate_lineup_entries(session) == before

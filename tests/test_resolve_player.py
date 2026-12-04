"""Player name resolution (change resolve-player-names): the steps, folding and overrides."""

import uuid

import pytest

from football_api.ingestion.openfootball.names import fold
from football_api.sync import resolve_player


def squad(*names: str) -> list[tuple[str, str]]:
    """Squad entries whose person is their own listed name, for readable assertions."""
    return [(n, n) for n in names]


def test_fold_maps_letters_without_a_decomposed_form() -> None:
    assert fold("Mæhle") == fold("Maehle") == "maehle"
    assert fold("Kjær") == "kjaer" and fold("Ødegaard") == "odegaard" and fold("Błaszczykowski") == "blaszczykowski"
    assert fold("Suárez") == fold("SUAREZ") == "suarez"  # unchanged


@pytest.mark.parametrize(
    ("name", "listed", "expected"),
    [
        ("Park Jisung", ("Park Ji Sung", "Lee Young Pyo"), "Park Ji Sung"),  # equal without spaces
        ("Rodríguez", ("Guido Rodríguez", "Rodrigo De Paul"), "Guido Rodríguez"),  # surname
        ("La. Martínez", ("Lautaro Martínez", "Lisandro Martínez"), "Lautaro Martínez"),  # abbreviation
        ("Mueller Thomas", ("Thomas Mueller", "Thomas Muller"), "Thomas Mueller"),  # same words
        ("Vinícius", ("Vinícius Júnior", "Rodrygo"), "Vinícius Júnior"),  # given name
        ("Fabián", ("Fabián Ruiz", "Fabian Ruiz Junior Jr"), None),  # two given names: no guess
        ("Hadi Aghily", ("Hadi Aghili", "Hadi Jafari"), "Hadi Aghili"),  # close spelling
        ("Akaydian", ("Samet Akaydin", "Merih Demiral"), "Samet Akaydin"),
        ("Mæhle", ("Joakim Mæhle", "Simon Kjær"), "Joakim Mæhle"),  # æ
        ("Silva", ("António Silva", "Bernardo Silva"), None),  # two surnames
        ("Hamdou Elhouni", ("Hamdou Mohamed", "Youcef Belaïli"), "Hamdou Mohamed"),  # close enough, and the same man
        ("Carlos Tenorio", ("Tenorio", "Edwin Tenorio"), "Tenorio"),  # a known-as name inside the source's
        ("Andreas Ogris", ("Andreas Herzog", "Andreas Reisinger"), None),  # a shared given name isn't close
        ("N.N.", ("Anyone", "Someone Else"), None),
    ],
)
def test_steps(name: str, listed: tuple[str, ...], expected: str | None) -> None:
    assert resolve_player(name, squad(*listed)) == expected


def test_a_tie_stops_resolution_before_looser_steps() -> None:
    """Two surnames match at step 3: the close spelling of step 6 can't pick one."""
    assert resolve_player("Silva", squad("António Silva", "Bernardo Silva", "Silvo")) is None


def test_close_spelling_needs_a_clear_lead() -> None:
    assert resolve_player("Kim Nam", squad("Kim Nam Il", "Kim Nam Jo")) is None


def test_override_wins() -> None:
    nn = uuid.uuid4()
    entries = [(nn, "Rafael Ferreira"), (uuid.uuid4(), "Rafael Veiga")]
    assert resolve_player("Rafinha", entries) is None
    assert resolve_player("Rafinha", entries, {fold("Rafinha"): nn}) == nn


# --- names overrides in a sync -----------------------------------------------------------


@pytest.mark.db
async def test_names_override_links_goals_and_an_unknown_entry_fails_the_season(fresh_db: object) -> None:
    from sqlalchemy import select

    from conftest import FIXTURES
    from football_api.infra.db import get_sessionmaker
    from football_api.infra.models import Goal, Match, PlayerTeamSeason, Team
    from football_api.ingestion.seeds import NameOverride, PlayerSeeds, load_competitions, load_teams
    from football_api.sync import run_sync

    competitions = [c for c in load_competitions(FIXTURES / "seeds" / "competitions.yaml") if c.wikidata == "Q19317"]
    teams = load_teams(FIXTURES / "seeds" / "teams.yaml")
    # A deliberately wrong override, to show it wins: Di María's goal in the final, credited to Messi.
    override = NameOverride(
        competition="Q19317", season="2022", team="Q79800", name="Angel Di Maria", entry="Lionel Messi", source="test"
    )
    report = await run_sync(competitions=competitions, teams=teams, players=PlayerSeeds(names=[override]), refresh_sources=False)
    assert not report.failed
    async with get_sessionmaker()() as session:
        argentina = await session.scalar(select(Team.id).where(Team.name == "Argentina"))
        messi = await session.scalar(
            select(PlayerTeamSeason.player_id).where(
                PlayerTeamSeason.team_id == argentina, PlayerTeamSeason.listed_name == "Lionel Messi"
            )
        )
        scorers = (await session.scalars(select(Goal.scorer_player_id).join(Match).where(Match.home_team_id == argentina, Goal.minute == 36))).all()
    assert messi is not None and messi in scorers

    bad = override.model_copy(update={"entry": "Nobody"})
    report = await run_sync(competitions=competitions, teams=teams, players=PlayerSeeds(names=[bad]), refresh_sources=False)
    [(_, _, error)] = report.failed
    assert "Nobody" in str(error)

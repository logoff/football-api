from datetime import date
from pathlib import Path

import pytest

from football_api.ingestion.openfootball.names import PersonName, fold, short_name_matches, split_capitalised
from football_api.ingestion.openfootball.squads import parse_more_squads, parse_per_team_squad

SOURCES = Path(__file__).parent / "fixtures" / "sources"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Lionel MESSI", PersonName("Lionel Messi", "Lionel", "Messi")),
        ("Mohamed Ali BEN ROMDHANE", PersonName("Mohamed Ali Ben Romdhane", "Mohamed Ali", "Ben Romdhane")),
        ("Kiernan DEWSBURY-HALL", PersonName("Kiernan Dewsbury-Hall", "Kiernan", "Dewsbury-Hall")),
        ("MARQUINHOS", PersonName("Marquinhos")),
        ("NUNO MENDES", PersonName("Nuno Mendes")),
    ],
)
def test_capitalised_surname_marks_the_split(raw: str, expected: PersonName) -> None:
    name = split_capitalised(raw)
    assert name == expected
    assert raw not in name.display or raw == name.display  # no stored capitals


def test_fold_ignores_case_and_accents() -> None:
    assert fold("Suárez") == fold("SUAREZ") == "suarez"


@pytest.mark.parametrize(
    ("short", "full", "expected"),
    [
        ("Koulibaly", "Kalidou Koulibaly", True),
        ("La. Martínez", "Lautaro Martínez", True),
        ("La. Martínez", "Lisandro Martínez", False),
        ("SUAREZ", "Luis Suárez", True),
        ("Di María", "Ángel Di María", True),
        ("Mendy", "Kalidou Koulibaly", False),
    ],
)
def test_short_name_matching(short: str, full: str, expected: bool) -> None:
    assert short_name_matches(short, full) is expected


def test_more_style_squads() -> None:
    players = parse_more_squads((SOURCES / "worldcup/more/2022_squads.txt").read_text(encoding="utf-8"))
    assert {p.team for p in players} == {
        "Argentina", "Croatia", "Ecuador", "France", "Morocco", "Netherlands", "Qatar", "Senegal",
    }
    messi = next(p for p in players if p.name.display == "Lionel Messi")
    assert (messi.team, messi.name.family, messi.position, messi.dob) == ("Argentina", "Messi", "FW", date(1987, 6, 24))


def test_per_team_squads_keep_names_unsplit() -> None:
    players = parse_per_team_squad((SOURCES / "euro/2024--germany/squads/spain.txt").read_text(encoding="utf-8"))
    assert {p.team for p in players} == {"Spain"}
    assert len(players) == 26
    raya = players[0]
    assert (raya.name, raya.shirt_number, raya.position, raya.birth_year) == (PersonName("David Raya"), 1, "GK", 1995)


def test_more_squads_without_shirt_numbers() -> None:
    """World Cup squads before 1954 list no shirt numbers."""
    text = "= World Cup 1930\n\n== USA     # 16 Players\n\n   Jimmy DOUGLAS,                 GK,  b. 1898/01/12\n"
    [player] = parse_more_squads(text)
    assert (player.team, player.name.display, player.shirt_number, player.position, player.birth_year) == ("USA", "Jimmy Douglas", None, "GK", 1898)


def test_more_squads_rows_without_birth_date_or_position() -> None:
    """A row without a birth date or with position `?` is a squad entry; a manager line before 1954 and a
    standby row without a shirt number are not (squad-file-rows D1–D3)."""
    text = (
        "= World Cup 1930\n\n== Peru     # 22 Players\n\n"
        "   Alberto DENEGRI,               MF,\n"
        "   Jose FLORES,                   ?,             \n"
        "   Francisco BRU (ESP),           MG,  b. 1885/04/12\n"
        "\n== Necaxa (MEX)\n\n"
        "       4, Ignacio AMBRIZ,                ?,   b. 1965/02/07\n"
        "        , Michael CARRICK,               MF,  b. 1981/07/28\n"
        "       -, Raul ARIAS (MEX),              MG,  b. 1957/10/29\n"
    )
    rows = [(p.team, p.name.display, p.shirt_number, p.position, p.birth_year, p.dob) for p in parse_more_squads(text)]
    assert rows == [
        ("Peru", "Alberto Denegri", None, "MF", None, None),
        ("Peru", "Jose Flores", None, None, None, None),
        ("Necaxa (MEX)", "Ignacio Ambriz", 4, None, 1965, date(1965, 2, 7)),
    ]


def test_names_that_differ_only_in_spacing_resolve_when_unique() -> None:
    import uuid
    from football_api.sync import resolve_player

    park, lee = uuid.uuid4(), uuid.uuid4()
    squad = [(park, "Park Ji Sung"), (lee, "Lee Young Pyo")]
    assert resolve_player("Park Jisung", squad) is park
    assert resolve_player("Lee Youngpyo", squad) is lee
    twins = [(uuid.uuid4(), "Kim Nam Il"), (uuid.uuid4(), "Kim Namil")]
    assert resolve_player("Kimnam Il", twins) is None  # two candidates: no guess

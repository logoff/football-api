"""Line-ups, substitutions and cards from German Wikipedia's match templates
(lineups-from-german-wikipedia, more-lineups-from-german-wikipedia): the parser, the pairing, the
seed and pinning tool, and a season synced with line-up pages."""

import json
import re
import uuid
from collections.abc import Iterable
from datetime import UTC, date, datetime
from html import escape
from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select

from football_api.api.app import create_app
from football_api.domain.enums import CardCoverage, CardKind, Coverage, LineupRole, MatchStatus, PlayersCoverage, Publisher, Side
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Card, LineupEntry, Match, PlayerTeamSeason, Season, Substitution, Team
from football_api.ingestion.lineup_templates import LineupTemplate, TemplatePlayer, linked_titles, parse_lineup_templates
from football_api.ingestion.seeds import CompetitionSeed, LineupPages, SeasonSource, TeamSeed, WikipediaPin
from football_api.ingestion.title_qids import TitleQids
from football_api.lineup_pages import insert, qualification
from football_api.sync import resolve_player, run_sync
from football_api.template_events import pair_templates


def template(**params: str) -> str:
    """A `{{Fußball Gruppenspiel}}` as Parsoid renders it: an element whose `data-mw` holds the parameters."""
    mw = {"parts": [{"template": {"target": {"wt": "Fußball Gruppenspiel\n<!-- Daten -->"}, "params": {k.replace("_", " "): {"wt": v} for k, v in params.items()}, "i": 0}}]}
    return f'<div about="#mwt1" typeof="mw:Transclusion" data-mw="{escape(json.dumps(mw))}">…</div>'


def eleven(prefix: str, extra: str = "") -> str:
    """Eleven linked starters in four lines, `extra` after the last one."""
    names = [f"[[{prefix} {i}]]" for i in range(1, 12)]
    return f"{names[0]} – {', '.join(names[1:5])} – {', '.join(names[5:9])} – {names[9]}, {names[10]}{extra}"


# --- the template (D2) ------------------------------------------------------------------------------

FRANCE = (
    "[[Hugo Lloris]] {{Kapitän}} – [[Bacary Sagna]], [[Adil Rami]], [[Laurent Koscielny]], [[Patrice Evra]] – "
    "[[Paul Pogba]] (77. [[Anthony Martial]]), [[N’Golo Kanté]], [[Blaise Matuidi]] – "
    "[[Antoine Griezmann]] (66. [[Kingsley Coman]]), [[Olivier Giroud]], [[Dimitri Payet]] (90.+4′ [[Moussa Sissoko]])"
)


def test_starters_lines_captain_and_substitutions() -> None:
    [t] = parse_lineup_templates(template(DATUM="10. Juni 2016 um 21:00 Uhr", HEIM_SPIELER=FRANCE, GAST_SPIELER=eleven("Rumäne")))
    assert t.day == date(2016, 6, 10)
    starters = t.home.starters
    assert [(s.player.name, s.line, s.captain) for s in starters[:2]] == [("Hugo Lloris", 1, True), ("Bacary Sagna", 2, False)]
    assert [s.line for s in starters].count(3) == 3 and starters[-1].player.name == "Dimitri Payet"
    assert [(s.minute, s.off.name, s.on.name) for s in t.home.substitutions] == [
        ((66, None), "Antoine Griezmann", "Kingsley Coman"),
        ((77, None), "Paul Pogba", "Anthony Martial"),
        ((90, 4), "Dimitri Payet", "Moussa Sissoko"),
    ]
    assert [p.name for p in t.home.came_on] == ["Kingsley Coman", "Anthony Martial", "Moussa Sissoko"]
    assert t.home.paired and t.away.substitutions == ()


def test_chain_each_item_replaces_the_one_before() -> None:
    chain = eleven("P", " (74. [[Roque Santa Cruz]], 81. [[Oswaldo Martínez]])")
    [t] = parse_lineup_templates(template(DATUM="1. Juli 2011", HEIM_SPIELER=chain, GAST_SPIELER=eleven("Q")))
    assert [(s.minute[0], s.off.name, s.on.name) for s in t.home.substitutions] == [
        (74, "P 11", "Roque Santa Cruz"), (81, "Roque Santa Cruz", "Oswaldo Martínez"),
    ]


def test_substitution_minute_written_as_a_template() -> None:
    """`({{Einwechslung|119}} Kepa)` after a starter is `(119. Kepa)`; also in a chain."""
    chain = eleven("P", " ({{Einwechslung|74}} [[Roque Santa Cruz]], {{Einwechslung|90+2}} [[Oswaldo Martínez]])")
    home = "[[Édouard Mendy]] ({{Einwechslung|119}} [[Kepa (Fußballspieler)|Kepa]]) – " + chain.split(" – ", 1)[1]
    [t] = parse_lineup_templates(template(DATUM="11. August 2021", HEIM_SPIELER=home, GAST_SPIELER=eleven("Q")))
    assert [(s.minute, s.off.name, s.on.name) for s in t.home.substitutions] == [
        ((74, None), "P 11", "Roque Santa Cruz"),
        ((90, 2), "Roque Santa Cruz", "Oswaldo Martínez"),
        ((119, None), "Édouard Mendy", "Kepa"),
    ]
    assert t.home.paired


def test_link_text_names_the_player_and_its_target_the_article() -> None:
    side = eleven("X").replace("[[X 2]]", "[[Marquinhos (Fußballspieler, 1994)|Marquinhos]]").replace("[[X 3]]", "[[Rodri (Fußballspieler)]]")
    [t] = parse_lineup_templates(template(DATUM="1. Juli 2019", HEIM_SPIELER=side, GAST_SPIELER=eleven("Y")))
    assert t.home.starters[1].player == TemplatePlayer("Marquinhos", "Marquinhos (Fußballspieler, 1994)")
    assert t.home.starters[2].player == TemplatePlayer("Rodri", "Rodri (Fußballspieler)")
    assert "Marquinhos (Fußballspieler, 1994)" in linked_titles([t])


def test_missing_comma_and_image_captain() -> None:
    """`[[A]] {{Kapitän}} [[B]]` are two players; `[[Datei:Captain sports.svg|…|Kapitän der Mannschaft]]` marks a captain."""
    side = eleven("X").replace("[[X 6]], [[X 7]]", "[[X 6]] [[Datei:Captain sports.svg|12px|Kapitän der Mannschaft]] [[X 7]]")
    [t] = parse_lineup_templates(template(DATUM="1. Juli 2008", HEIM_SPIELER=side, GAST_SPIELER=eleven("Y")))
    assert len(t.home.starters) == 11
    assert [s.player.name for s in t.home.starters if s.captain] == ["X 6"]


def test_minutes_only_pair_when_alone_at_their_minute() -> None:
    side = eleven("X").replace("[[X 9]]", "[[X 9]] {{Auswechslung|75}}").replace("[[X 10]]", "[[X 10]] {{Auswechslung|86}}")
    side += "\n'''Reserve'''<br />\n[[R 1]] {{Einwechslung|75}}, [[R 2]] {{Einwechslung|86}}, [[R 3]]"
    [t] = parse_lineup_templates(template(DATUM="1. Juli 1989", HEIM_SPIELER=side, GAST_SPIELER=eleven("Y")))
    assert t.home.paired
    assert [(s.minute[0], s.off.name, s.on.name) for s in t.home.substitutions] == [(75, "X 9", "R 1"), (86, "X 10", "R 2")]
    assert [p.name for p in t.home.came_on] == ["R 1", "R 2"]  # R 3 stayed on the bench


def test_two_changes_at_one_minute_store_no_substitutions() -> None:
    side = eleven("X").replace("[[X 9]]", "[[X 9]] {{Auswechslung|82}}").replace("[[X 10]]", "[[X 10]] {{Auswechslung|82}}")
    side += "\n'''Reserve'''<br />\n[[R 1]] {{Einwechslung|82}}, [[R 2]] {{Einwechslung|82}}"
    [t] = parse_lineup_templates(template(DATUM="29. Juni 1999", HEIM_SPIELER=side, GAST_SPIELER=eleven("Y")))
    assert not t.home.paired and t.home.substitutions == ()
    assert [p.name for p in t.home.came_on] == ["R 1", "R 2"]


def test_cards_second_yellow_and_without_minute() -> None:
    [t] = parse_lineup_templates(
        template(
            DATUM="1. Juli 2016", HEIM_SPIELER=eleven("X"), GAST_SPIELER=eleven("Y"),
            HEIM_GELBE_KARTEN="X 2 (12.), X 3, X 5 (20.)", HEIM_GELB_ROTE_KARTEN="X 5 (66.)", HEIM_ROTE_KARTEN="X 2 (70.), X 4 (90.+1)",
        )
    )
    assert [(c.name, c.kind, c.minute) for c in t.home.cards] == [
        ("X 2", CardKind.YELLOW, (12, None)), ("X 3", CardKind.YELLOW, None), ("X 5", CardKind.YELLOW, (20, None)),
        ("X 5", CardKind.SECOND_YELLOW, (66, None)),
        ("X 2", CardKind.SECOND_YELLOW, (70, None)), ("X 4", CardKind.RED, (90, 1)),
    ]


def test_dates_linked_or_without_a_year() -> None:
    linked = template(DATUM="Mittwoch, [[13. Juni]] [[1984]] um 20:30 Uhr", HEIM_SPIELER=eleven("X"), GAST_SPIELER=eleven("Y"))
    yearless = template(DATUM="11. Juni um 17:45 Uhr", HEIM_SPIELER=eleven("X"), GAST_SPIELER=eleven("Y"))
    assert [t.day for t in parse_lineup_templates(linked + yearless, 1980)] == [date(1984, 6, 13), date(1980, 6, 11)]


def test_side_without_eleven_starters_is_left_out() -> None:
    ten = eleven("X").replace(", [[X 11]]", "")
    assert parse_lineup_templates(template(DATUM="1. Juli 2015", HEIM_SPIELER=ten, GAST_SPIELER=eleven("Y"))) == []


def test_side_names_its_team_article() -> None:
    html = template(DATUM="1. Juni 2019", HEIM_NAME="[[Tottenham Hotspur]]", GAST_NAME="'''[[FC Liverpool]]'''", HEIM_SPIELER=eleven("X"), GAST_SPIELER=eleven("Y"))
    [t] = parse_lineup_templates(html)
    assert (t.home.team, t.away.team) == ("Tottenham Hotspur", "FC Liverpool")
    assert {"Tottenham Hotspur", "FC Liverpool"} <= linked_titles([t])
    [flag] = parse_lineup_templates(template(DATUM="1. Juli 2016", HEIM_NAME="{{FRA}}", HEIM_SPIELER=eleven("X"), GAST_SPIELER=eleven("Y")))
    assert flag.home.team is None and flag.away.team is None


# --- pairing (D3) -------------------------------------------------------------------------------------

HOME, AWAY, OTHER = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
DAY = date(2031, 6, 10)


def stored(home: uuid.UUID, away: uuid.UUID, day: date = DAY) -> Match:
    return Match(
        id=uuid.uuid4(), home_team_id=home, away_team_id=away, kickoff_utc=datetime(day.year, day.month, day.day, 19, tzinfo=UTC),
        status=MatchStatus.COMPLETED, home_score=1, away_score=0, awarded=False,
    )


def qids_of(prefix: str) -> dict[str, str]:
    return {f"{prefix} {i}": f"Q{prefix}{i}" for i in range(1, 12)}


SQUADS = {HOME: {f"QH{i}": uuid.uuid4() for i in range(1, 12)}, AWAY: {f"QA{i}": uuid.uuid4() for i in range(1, 12)}, OTHER: {}}
QIDS = qids_of("H") | qids_of("A")


def templates(home: str = "H", away: str = "A", day: str = "10. Juni 2031") -> list[tuple[LineupTemplate, dict[str, str]]]:
    return [(t, QIDS) for t in parse_lineup_templates(template(DATUM=day, HEIM_SPIELER=eleven(home), GAST_SPIELER=eleven(away)))]


def test_pairs_by_the_squads_of_its_starters() -> None:
    match, other = stored(HOME, AWAY), stored(OTHER, AWAY)
    events = pair_templates(templates(), [other, match], SQUADS, "t")
    assert list(events.by_match) == [match.id]
    home, _ = events.by_match[match.id]
    assert home.side.starters[0].player.name == "H 1"


def test_sides_swapped_at_a_neutral_venue() -> None:
    match = stored(AWAY, HOME)
    events = pair_templates(templates(), [match], SQUADS, "t")
    home, away = events.by_match[match.id]
    assert (home.side.starters[0].player.name, away.side.starters[0].player.name) == ("A 1", "H 1")


def test_starters_without_an_item_count_by_name() -> None:
    """Many Copa América players have no German article: their names find them in the squad."""
    no_items = {HOME: {}, AWAY: SQUADS[AWAY]}
    rosters = {HOME: [(uuid.uuid4(), f"H {i}") for i in range(1, 12)]}
    match = stored(HOME, AWAY)
    assert pair_templates(templates(), [match], no_items, "t").by_match == {}
    events = pair_templates(templates(), [match], no_items, "t", rosters, resolve_player)
    assert list(events.by_match) == [match.id]


def test_too_far_from_its_day_pairs_nothing() -> None:
    assert pair_templates(templates(day="20. Juni 2031"), [stored(HOME, AWAY)], SQUADS, "t").by_match == {}


def test_tie_pairs_nothing() -> None:
    twice = {**SQUADS, OTHER: SQUADS[HOME]}
    assert pair_templates(templates(), [stored(HOME, AWAY), stored(OTHER, AWAY)], twice, "t").by_match == {}


def test_a_match_takes_its_first_template() -> None:
    match = stored(HOME, AWAY)
    first, second = templates()[0], templates()[0]
    events = pair_templates([first, second], [match], SQUADS, "t")
    assert events.by_match[match.id][0].side is first[0].home


def test_too_few_squad_players_pair_nothing() -> None:
    few = {HOME: dict(list(SQUADS[HOME].items())[:5]), AWAY: SQUADS[AWAY]}
    assert pair_templates(templates(), [stored(HOME, AWAY)], few, "t").by_match == {}


def clubs(day: str = "10. Juni 2031", home: str = "Heimklub", away: str = "Gastklub") -> list[tuple[LineupTemplate, dict[str, str]]]:
    html = template(DATUM=day, HEIM_NAME=f"[[{home}]]", GAST_NAME=f"[[{away}]]", HEIM_SPIELER=eleven("X"), GAST_SPIELER=eleven("Y"))
    return [(t, {"Heimklub": "QHK", "Gastklub": "QGK", "Fremdklub": "QFK"}) for t in parse_lineup_templates(html)]


TEAMS = {"QHK": HOME, "QGK": AWAY, "QHK-OLD": HOME}


def test_pairs_by_its_clubs_without_squads() -> None:
    match = stored(HOME, AWAY)
    events = pair_templates(clubs(), [stored(OTHER, AWAY), match], {}, "t", teams=TEAMS)
    assert list(events.by_match) == [match.id] and events.by_match[match.id][0].side.team == "Heimklub"


def test_clubs_swapped() -> None:
    match = stored(AWAY, HOME)
    events = pair_templates(clubs(), [match], {}, "t", teams=TEAMS)
    assert events.by_match[match.id][0].side.team == "Gastklub"


def test_two_matches_of_its_clubs_pair_neither() -> None:
    replay = stored(HOME, AWAY, date(2031, 6, 11))
    assert pair_templates(clubs(), [stored(HOME, AWAY), replay], {}, "t", teams=TEAMS).by_match == {}


def test_a_template_of_another_season_is_not_worth_a_warning(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("DEBUG")
    pair_templates(clubs(day="10. Juni 2029") + clubs(day="11. Juni 2031", away="Fremdklub"), [stored(HOME, AWAY)], {}, "t", teams=TEAMS)
    assert [(r.levelname, "2029" in r.message) for r in caplog.records] == [("DEBUG", True), ("WARNING", False)]


def test_a_club_without_a_team_falls_back_to_squads() -> None:
    assert pair_templates(clubs(away="Fremdklub"), [stored(HOME, AWAY)], {}, "t", teams=TEAMS).by_match == {}


def test_cards_of_the_bench_and_of_a_coach() -> None:
    html = template(DATUM="10. Juni 2031", HEIM_SPIELER=eleven("H"), GAST_SPIELER=eleven("A"), HEIM_GELBE_KARTEN="Hans Bank (89.), Trainer Kurt Coach (90.), Ohne Bezug (91.), H 2")
    match = stored(HOME, AWAY)
    events = pair_templates([(t, QIDS) for t in parse_lineup_templates(html)], [match], SQUADS, "t")
    cards = events.cards(match.id, True, resolve_player, bench=["Hans Bank", "Otto Ersatz"], coaches=["Kurt Coach"])
    assert [(c.player.name, c.minute) for c in cards] == [("Hans Bank", 89)]
    assert events.cards_left_out == 2  # a name of nobody, and a card without a minute; the coach's is no player's


# --- seed and tool (D1, D7) ------------------------------------------------------------------------------


def test_seed_refuses_an_events_file_too() -> None:
    pages = LineupPages(pages=[WikipediaPin(title="X", revision=1, wiki="de")])
    with pytest.raises(ValidationError, match="excludes `events`"):
        SeasonSource(label="2024", start_year=2024, file="a.txt", tz="UTC", events="a-full.txt", lineups_wikipedia=pages)


def test_seed_refuses_a_page_twice() -> None:
    pin = WikipediaPin(title="X", revision=1, wiki="de")
    with pytest.raises(ValidationError, match="pinned twice"):
        LineupPages(pages=[pin, pin])


def test_qualification_sub_pages_are_left_out() -> None:
    assert qualification("Afrika-Cup 2022/Qualifikation/Erste Runde") and qualification("Afrika-Cup 2022/Qualifikation")
    assert not qualification("Afrika-Cup 2024/Gruppe A") and not qualification("Qualifikation zur Fußball-Weltmeisterschaft 2022")


def test_pins_go_after_the_seasons_start_year() -> None:
    text = '- name: X\n  wikidata: Q1\n  seasons:\n    - label: "2016"\n      start_year: 2016\n      file: a.txt\n- name: Y\n  wikidata: Q2\n'
    pins = [WikipediaPin(title="EM 2016/Gruppe A", revision=7, wiki="de")]
    assert insert(text, "Q1", "2016", pins) == (
        '- name: X\n  wikidata: Q1\n  seasons:\n    - label: "2016"\n      start_year: 2016\n'
        '      lineups_wikipedia:\n        pages:\n          - {title: "EM 2016/Gruppe A", revision: 7, wiki: de}\n'
        "      file: a.txt\n- name: Y\n  wikidata: Q2\n"
    )


# --- a season with line-up pages (D4–D6) ------------------------------------------------------------------

SPAIN = [
    "Unai Simón", "Dani Carvajal", "Robin Le Normand", "Aymeric Laporte", "Marc Cucurella", "Rodri", "Fabián Ruiz",
    "Lamine Yamal", "Dani Olmo", "Nico Williams", "Álvaro Morata", "Martín Zubimendi", "Mikel Oyarzabal",
]
ENGLAND = [
    "Jordan Pickford", "Kyle Walker", "John Stones", "Marc Guéhi", "Luke Shaw", "Kobbie Mainoo", "Declan Rice",
    "Bukayo Saka", "Jude Bellingham", "Phil Foden", "Harry Kane", "Ollie Watkins", "Cole Palmer",
]
PERSON_QIDS = {name: f"Q{9000 + i}" for i, name in enumerate(SPAIN + ENGLAND)}
SPAIN_LINE = (
    "[[Unai Simón]] – [[Dani Carvajal]], [[Robin Le Normand]], [[Aymeric Laporte]], [[Marc Cucurella]] – "
    "[[Rodri (Fußballspieler)|Rodri]] (46. [[Martín Zubimendi]]), [[Fabián Ruiz]] – [[Lamine Yamal]], [[Dani Olmo]], "
    "[[Nico Williams]] – [[Álvaro Morata]] {{Kapitän}} (68. [[Mikel Oyarzabal]])"
)
ENGLAND_LINE = (
    "[[Jordan Pickford]] – [[Kyle Walker]], [[John Stones]], [[Marc Guéhi]], [[Luke Shaw]] – [[Kobbie Mainoo]] (70. [[Cole Palmer]]), "
    "[[Declan Rice]] – [[Bukayo Saka]], [[Jude Bellingham]], [[Phil Foden]] – [[Harry Kane]] {{Kapitän}} (61. [[Ollie Watkins]])"
)
FINAL = template(
    DATUM="14. Juli 2024 um 21:00 Uhr",
    HEIM_SPIELER=SPAIN_LINE,
    GAST_SPIELER=ENGLAND_LINE,
    HEIM_GELBE_KARTEN="Olmo (31.)",
    GAST_GELBE_KARTEN="Kane (24.), Stones (73.), Nobody (80.)",
)
FIXTURES = Path(__file__).parent / "fixtures"
SQUADS_TITLE, LINEUPS_TITLE = "UEFA Euro 2024 squads", "Fußball-Europameisterschaft 2024/Finalrunde"


def squad_files() -> dict[str, str]:
    """Each fixture squad player's shirt number, which the squads article's rows must agree with."""
    shirts: dict[str, str] = {}
    for path in (FIXTURES / "sources" / "euro" / "2024--germany" / "squads").glob("*.txt"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if m := re.match(r"\s*(\d+),\s*([^,]+?),", line):
                shirts[m[2]] = m[1]
    return shirts


def squads_html() -> str:
    shirts = squad_files()

    def section(team: str, names: list[str]) -> str:
        rows = "".join(
            f'<tr><td>{shirts[n]}</td><td>MF</td><th scope="row"><a href="./{n.replace(" ", "_")}" title="{n}">{n}</a></th>'
            "<td></td><td>1</td><td>Club</td></tr>"
            for n in names
        )
        header = "<tr><th>No.</th><th>Pos.</th><th>Player</th><th>Date of birth (age)</th><th>Caps</th><th>Club</th></tr>"
        return f'<section><h3>{team}</h3><table class="wikitable">{header}{rows}</table></section>'

    return f"<html><body>{section('Spain', SPAIN)}{section('England', ENGLAND)}</body></html>"


class FakeWiki:
    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        return {(SQUADS_TITLE, "en"): squads_html(), (LINEUPS_TITLE, "de"): f"<html><body>{FINAL}</body></html>"}[(title, wiki)]

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        raise AssertionError(f"{sorted(titles)[:3]} should be in the title seed")


def title_seed(extra: dict[str, str] | None = None) -> TitleQids:
    german = {"[de] Rodri (Fußballspieler)" if n == "Rodri" else f"[de] {n}": q for n, q in PERSON_QIDS.items()}
    return TitleQids({**PERSON_QIDS, **german, **(extra or {})})


@pytest.mark.db
async def test_season_takes_its_events_from_its_lineup_pages(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    [euro] = [c for c in fixture_competitions if c.wikidata == "Q260858"]
    src = euro.seasons[0]
    assert src.squads is not None
    squads = src.squads.model_copy(update={"wikipedia": WikipediaPin(title=SQUADS_TITLE, revision=11)})
    pages = LineupPages(pages=[WikipediaPin(title=LINEUPS_TITLE, revision=22, wiki="de")])
    season_seed = src.model_copy(update={"squads": squads, "lineups_wikipedia": pages})
    competitions = [euro.model_copy(update={"seasons": [season_seed]})]

    report = await run_sync(
        competitions=competitions, teams=fixture_teams, refresh_sources=False, wikipedia=FakeWiki(), wikipedia_qids=title_seed()
    )
    assert not report.failed, report.failed

    async with get_sessionmaker()() as session:
        spain = select(Team.id).where(Team.name == "Spain").scalar_subquery()
        final = await session.scalar(select(Match).where(Match.home_team_id == spain))
        assert final is not None and final.events_source is Publisher.WIKIPEDIA
        entries = (await session.scalars(select(LineupEntry).where(LineupEntry.match_id == final.id).order_by(LineupEntry.side, LineupEntry.ordinal))).all()
        home = [e for e in entries if e.side is Side.HOME]
        assert [(e.player_name, e.role, e.line_index) for e in home[:2]] == [("Unai Simón", LineupRole.STARTER, 1), ("Dani Carvajal", LineupRole.STARTER, 2)]
        assert [e.player_name for e in home if e.role is LineupRole.SUBSTITUTE] == ["Martín Zubimendi", "Mikel Oyarzabal"]
        assert [e.player_name for e in home if e.is_captain] == ["Álvaro Morata"]
        assert all(e.player_id is not None for e in entries)  # linked by their articles' items
        subs = (await session.scalars(select(Substitution).where(Substitution.match_id == final.id).order_by(Substitution.side, Substitution.ordinal))).all()
        assert [(s.side, s.minute, s.player_off_name, s.player_on_name) for s in subs] == [
            (Side.HOME, 46, "Rodri", "Martín Zubimendi"), (Side.HOME, 68, "Álvaro Morata", "Mikel Oyarzabal"),
            (Side.AWAY, 61, "Harry Kane", "Ollie Watkins"), (Side.AWAY, 70, "Kobbie Mainoo", "Cole Palmer"),
        ]
        cards = (await session.scalars(select(Card).where(Card.match_id == final.id).order_by(Card.side, Card.ordinal))).all()
        assert [(c.side, c.player_name, c.minute, c.kind) for c in cards] == [
            (Side.HOME, "Dani Olmo", 31, CardKind.YELLOW), (Side.AWAY, "Harry Kane", 24, CardKind.YELLOW), (Side.AWAY, "John Stones", 73, CardKind.YELLOW),
        ]
        season = await session.scalar(select(Season))
        assert season is not None
        # The final is the fixture's one played match; `Nobody (80.)` names none of England's players.
        assert (season.lineups_coverage, season.substitutions_coverage, season.cards_coverage) == (Coverage.FULL, Coverage.FULL, CardCoverage.PARTIAL)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        match = (await client.get(f"/v1/matches/{final.id}?expand=lineups")).json()
        source = (await client.get(f"/v1/seasons/{season.id}")).json()["source"]
    assert match["license"] == "CC-BY-SA-4.0" and match["coverage"]["cards"] == "partial"
    assert match["lineups"]["home"]["formation"] == "4-2-3-1"
    assert source["also"][-1] == {
        "part": "lineups", "publisher": "Wikipedia", "license": "CC-BY-SA-4.0",
        "pages": [{"title": LINEUPS_TITLE, "url": "https://de.wikipedia.org/w/index.php?oldid=22"}],
    }


TEAM_TITLES = {"[de] Spanische Fußballnationalmannschaft": "Q42267", "[de] Englische Fußballnationalmannschaft": "Q47762"}
class FakeWikiWithoutSquads(FakeWiki):
    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        assert (title, wiki) == (LINEUPS_TITLE, "de")
        named = template(
            DATUM="14. Juli 2024", HEIM_NAME="[[Spanische Fußballnationalmannschaft|Spanien]]",
            GAST_NAME="'''[[Englische Fußballnationalmannschaft|England]]'''",
            HEIM_SPIELER=SPAIN_LINE, GAST_SPIELER=ENGLAND_LINE,
        )
        return f"<html><body>{named}</body></html>"


@pytest.mark.db
async def test_season_without_squads_takes_them_from_its_templates(
    fresh_db: Path, fixture_competitions: list[CompetitionSeed], fixture_teams: list[TeamSeed]
) -> None:
    """more-lineups-from-german-wikipedia D2, D3: the final pairs by its teams' articles, and its
    players become the squads, each with their article's item."""
    [euro] = [c for c in fixture_competitions if c.wikidata == "Q260858"]
    pages = LineupPages(pages=[WikipediaPin(title=LINEUPS_TITLE, revision=22, wiki="de")])
    season_seed = euro.seasons[0].model_copy(update={"squads": None, "lineups_wikipedia": pages})
    competitions = [euro.model_copy(update={"seasons": [season_seed]})]
    report = await run_sync(
        competitions=competitions, teams=fixture_teams, refresh_sources=False, wikipedia=FakeWikiWithoutSquads(),
        wikipedia_qids=title_seed(TEAM_TITLES),
    )
    assert not report.failed, report.failed

    async with get_sessionmaker()() as session:
        spain = await session.scalar(select(Team.id).where(Team.name == "Spain"))
        final = await session.scalar(select(Match).where(Match.home_team_id == spain))
        assert final is not None and final.events_source is Publisher.WIKIPEDIA
        entries = (await session.scalars(select(PlayerTeamSeason).where(PlayerTeamSeason.team_id == spain))).all()
        assert len(entries) == 13  # eleven starters and the two who came on
        rodri = next(e for e in entries if e.listed_name == "Rodri")
        assert (rodri.wikipedia_name, rodri.wikidata_id) == ("Rodri", PERSON_QIDS["Rodri"])
        lineup = (await session.scalars(select(LineupEntry).where(LineupEntry.match_id == final.id))).all()
        assert len(lineup) == 26 and all(e.player_id is not None for e in lineup)
        season = await session.scalar(select(Season))
        assert season is not None and season.players_coverage is PlayersCoverage.APPEARED
        assert season.lineups_coverage is Coverage.FULL

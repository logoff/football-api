"""Local-language Wikipedia pages: match lists, dates in them, club names without links, and results
grids with plain-name rows (ingestion spec: Match lists, Dates in match lists, Club names without
links; local-wikipedia-sources D3, D4)."""

from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest
from sqlalchemy import select

from football_api.domain.enums import Stage, TeamKind
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import Match, Season

from football_api.ingestion.seeds import AwardedSeeds, CompetitionSeed, SeasonSource, TeamSeed, WikipediaPin
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia import ListClub, page_links, parse_match_lists, parse_season_grids
from football_api.ingestion.wikipedia_season import (
    RevisionStore,
    WikipediaSourceError,
    list_day,
    list_round,
    list_time,
    read_grid_season,
    resolve_names,
)
from football_api.sync import run_sync

TITLE = "Campeonato 1931"


def link(title: str, text: str | None = None) -> str:
    return f'<a href="./{title.replace(" ", "_")}" title="{title}">{text or title}</a>'


def fecha(n: int, *rows: str, bye: str | None = None, timed: bool = False) -> str:
    """A matchday table as Spanish Wikipedia draws one: a caption row, a header, the matches."""
    width = 6 if timed else 5
    head = "<th>Local</th><th>Resultado</th><th>Visitante</th><th>Estadio</th><th>Fecha</th>" + ("<th>Hora</th>" if timed else "")
    tail = f'<tr><td colspan="{width}">Libre: {bye}</td></tr>' if bye else ""
    return f'<table><tr><th colspan="{width}">Fecha {n}</th></tr><tr>{head}</tr>{"".join(rows)}{tail}</table>'


def row(home: str, score: str, away: str, day: str = "", hour: str | None = None, *, day_rows: int = 1) -> str:
    """A match row; `day_rows` > 1 merges its date cell over the next rows, which then leave it out."""
    date_cell = "" if day_rows == 0 else f'<td rowspan="{day_rows}">{day}</td>'
    hour_cell = "" if hour is None else f"<td>{hour}</td>"
    return f"<tr><td>{home}</td><td>{score}</td><td>{away}</td><td>Estadio</td>{date_cell}{hour_cell}</tr>"


STANDINGS = (
    "<table><tr><th>Pos</th><th>Equipo</th></tr>"
    f"<tr><td>1</td><td>{link('Club Alpha', 'Alpha')}</td></tr><tr><td>2</td><td>{link('Club Beta', 'Beta')}</td></tr>"
    f"<tr><td>3</td><td>{link('Club Gamma', 'Gamma')}</td></tr></table>"
)
QIDS = {"[es] Club Alpha": "Q1", "[es] Club Beta": "Q2", "[es] Club Gamma": "Q3", "[es] Gamma": "Q30", "[es] Estadio Beta": "Q20"}


class FakeWikis:
    def __init__(self, pages: dict[tuple[str, int], str]) -> None:
        self.pages = pages

    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        return self.pages[(title, revision)]

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        return {}


def store_of(tmp_path: Path, html: str, qids: Mapping[str, str | None] = QIDS) -> RevisionStore:
    return RevisionStore(tmp_path, FakeWikis({(TITLE, 1): html}), TitleQids(qids))


def season(**extra: object) -> SeasonSource:
    return SeasonSource.model_validate(
        {"label": "1931", "start_year": 1931, "wikipedia_layout": "lists", "wikipedia_source": [{"title": TITLE, "revision": 1, "wiki": "es"}]}
        | extra
    )


PAGE = (
    STANDINGS
    + fecha(1, row("Alpha", "2 - 1", "Beta", "31 de mayo", day_rows=1), bye="Gamma")
    + fecha(2, row("Beta", "0 - 0", "Gamma", "7 de junio<sup>[1]</sup>", day_rows=2), row("Gamma", "1 - 3<sup>[n. 1]</sup>", "Alpha", day_rows=0))
)


def test_list_rows_take_caption_merged_date_and_drop_notes() -> None:
    matches = parse_match_lists(PAGE)
    assert [(m.caption, m.home.name, m.result, m.score, m.away.name, m.date) for m in matches] == [
        ("Fecha 1", "Alpha", "2 - 1", (2, 1), "Beta", "31 de mayo"),
        ("Fecha 2", "Beta", "0 - 0", (0, 0), "Gamma", "7 de junio"),
        ("Fecha 2", "Gamma", "1 - 3", (1, 3), "Alpha", "7 de junio"),
    ]


def test_list_club_takes_only_a_link_whose_text_is_its_name() -> None:
    flag = '<a href="./Rio_de_Janeiro_(estado)" title="Rio de Janeiro (estado)"><img alt=""/></a>'
    html = fecha(1, row(f"{flag}{link('Club Alpha', 'Alpha')}", "1 - 0", f"{flag} Beta", "1 de mayo"))
    m = parse_match_lists(html)[0]
    assert (m.home, m.away) == (ListClub("Alpha", "Club Alpha"), ListClub("Beta", None))


def test_tables_without_home_and_away_columns_are_not_lists() -> None:
    assert parse_match_lists(STANDINGS) == []


def test_page_links_map_text_to_titles() -> None:
    links = page_links(STANDINGS + link("Gamma") + link("Estadio Beta", "Beta"))
    assert links["Gamma"] == {"Club Gamma", "Gamma"}
    assert links["Beta"] == {"Club Beta", "Estadio Beta"}


@pytest.mark.parametrize(
    ("caption", "rounds", "label"),
    [("Fecha 7", None, "Matchday 7"), ("Rodada 12", None, "Matchday 12"), ("Desempate", {"desempate": "Play-off"}, "Play-off"), ("Desempate", None, None)],
)
def test_list_round(caption: str, rounds: dict[str, str] | None, label: str | None) -> None:
    assert list_round(caption, rounds) == label


@pytest.mark.parametrize(
    ("text", "two_years", "first", "day"),
    [
        ("31 de mayo", False, None, date(1931, 5, 31)),
        ("Domingo 3 de enero", False, 5, date(1931, 1, 3)),  # one calendar year: never the next
        ("4 de marzo", True, 8, date(1932, 3, 4)),  # before the first match's month: the next year
        ("26 de agosto", True, 8, date(1931, 8, 26)),
        ("22 de enero de 1983", False, 3, date(1983, 1, 22)),  # a year given wins
        ("1º de setiembre", False, None, date(1931, 9, 1)),
        ("9 de julho", False, None, date(1931, 7, 9)),
    ],
)
def test_list_day(text: str, two_years: bool, first: int | None, day: date) -> None:
    assert list_day(text, 1931, two_years, first) == day


@pytest.mark.parametrize("text", ["mayo 31", "31 de mayu", "31/05"])
def test_list_day_that_does_not_read_fails(text: str) -> None:
    with pytest.raises(ValueError, match="doesn't read"):
        list_day(text, 1931, False, None)


def test_list_time() -> None:
    assert list_time("19:15") == time(19, 15)
    assert list_time("21.30") == time(21, 30)
    with pytest.raises(ValueError, match="doesn't read"):
        list_time("25:00")


async def test_list_season_reads_matchdays_dates_and_clubs(tmp_path: Path) -> None:
    read = await read_grid_season(season(), store_of(tmp_path, PAGE), {})
    assert [(m.round_label, m.day, m.home, m.away, m.score and (m.score.home, m.score.away)) for m in read.matches] == [
        ("Matchday 1", date(1931, 5, 31), "Q1", "Q2", (2, 1)),
        ("Matchday 2", date(1931, 6, 7), "Q2", "Q3", (0, 0)),
        ("Matchday 2", date(1931, 6, 7), "Q3", "Q1", (1, 3)),  # the date merged over both rows
    ]
    assert read.clubs == {"Q1": "Alpha", "Q2": "Beta", "Q3": "Gamma"}


async def test_list_season_fails_on_a_date_that_does_not_read(tmp_path: Path) -> None:
    html = STANDINGS + fecha(1, row("Alpha", "2 - 1", "Beta", "31 mayo"))
    with pytest.raises(WikipediaSourceError, match=r"Matchday 1: Alpha v Beta: date '31 mayo' doesn't read"):
        await read_grid_season(season(), store_of(tmp_path, html), {})


async def test_list_season_takes_kickoffs_where_given(tmp_path: Path) -> None:
    html = STANDINGS + fecha(1, row("Alpha", "2 - 1", "Beta", "31 de mayo", "19:15"), timed=True)
    src = season(tz="America/Argentina/Buenos_Aires")
    [m] = (await read_grid_season(src, store_of(tmp_path, html), {})).matches
    assert (m.day, m.kickoff) == (date(1931, 5, 31), time(19, 15))


def test_colon_score_reads_only_in_a_list_with_a_time_column() -> None:
    """`2:3` is a score where the kickoff has a column of its own, never where it may be a kickoff
    (dates-for-older-top-flights D2)."""
    timed = fecha(1, row("Alpha", "2:3", "Beta", "10 de febrero", "—"), timed=True)
    untimed = fecha(1, row("Alpha", "20:45", "Beta", "10 de febrero"))
    assert [m.score for m in parse_match_lists(timed)] == [(2, 3)]
    assert [m.score for m in parse_match_lists(untimed)] == [None]


async def test_dash_in_the_time_column_is_no_kickoff(tmp_path: Path) -> None:
    html = STANDINGS + fecha(1, row("Alpha", "2:3", "Beta", "10 de febrero", "—"), row("Beta", "1:1", "Gamma", "10 de febrero", "16:45"), timed=True)
    read = await read_grid_season(season(tz="Europe/Madrid"), store_of(tmp_path, html), {})
    assert [(m.day, m.kickoff, m.score and (m.score.home, m.score.away)) for m in read.matches] == [
        (date(1931, 2, 10), None, (2, 3)),
        (date(1931, 2, 10), time(16, 45), (1, 1)),
    ]


async def test_unknown_caption_fails_unless_named_or_skipped(tmp_path: Path) -> None:
    html = STANDINGS + fecha(1, row("Alpha", "2 - 1", "Beta", "1 de mayo")) + fecha(1, row("Beta", "1 - 0", "Alpha", "8 de mayo")).replace(
        "Fecha 1", "Desempate"
    )
    with pytest.raises(WikipediaSourceError, match=r"caption 'Desempate' names no matchday"):
        await read_grid_season(season(), store_of(tmp_path, html), {})
    named = await read_grid_season(season(rounds={"Desempate": "Play-off"}), store_of(tmp_path, html), {})
    assert [m.round_label for m in named.matches] == ["Matchday 1", "Play-off"]
    skipped = await read_grid_season(season(wikipedia_skip=["Desempate"]), store_of(tmp_path, html), {})
    assert [m.round_label for m in skipped.matches] == ["Matchday 1"]


async def test_skip_that_matches_nothing_fails(tmp_path: Path) -> None:
    with pytest.raises(WikipediaSourceError, match=r"`wikipedia_skip` names 'liguilla', which no list has"):
        await read_grid_season(season(wikipedia_skip=["Liguilla"]), store_of(tmp_path, PAGE), {})


async def test_result_that_is_not_a_score_fails(tmp_path: Path) -> None:
    html = STANDINGS + fecha(1, row("Alpha", "G - P", "Beta", "1 de mayo"))
    with pytest.raises(WikipediaSourceError, match=r"Matchday 1: Alpha v Beta reads 'G - P', not a score"):
        await read_grid_season(season(), store_of(tmp_path, html), {})


async def test_name_the_page_never_links_fails_naming_it(tmp_path: Path) -> None:
    html = STANDINGS + fecha(1, row("Alpha", "2 - 1", "Delta (LP)", "1 de mayo"))
    with pytest.raises(WikipediaSourceError, match=r"es revision 1\): no link on the page names 'Delta \(LP\)'"):
        await read_grid_season(season(), store_of(tmp_path, html), {})
    read = await read_grid_season(season(wikipedia_row_qids={"Delta (LP)": "Q4"}), store_of(tmp_path, html), {})
    assert read.matches[0].away == "Q4"


async def test_name_linked_to_two_items_fails_unless_one_is_a_known_club(tmp_path: Path) -> None:
    html = STANDINGS + link("Estadio Beta", "Beta") + fecha(1, row("Alpha", "2 - 1", "Beta", "1 de mayo"))
    with pytest.raises(WikipediaSourceError, match=r"'Beta' links 'Club Beta' \(Q2\), 'Estadio Beta' \(Q20\)"):
        await read_grid_season(season(), store_of(tmp_path, html), {})
    read = await read_grid_season(season(), store_of(tmp_path, html), {"Q2": "Q2", "Q1": "Q1"})
    assert read.matches[0].away == "Q2"


async def test_cell_link_wins_over_other_links_on_the_page(tmp_path: Path) -> None:
    html = STANDINGS + link("Gamma") + fecha(1, row("Alpha", "2 - 1", link("Club Gamma", "Gamma"), "1 de mayo"))
    read = await read_grid_season(season(), store_of(tmp_path, html), {})
    assert read.matches[0].away == "Q3"


async def test_resolve_names_seed_first(tmp_path: Path) -> None:
    store = store_of(tmp_path, STANDINGS)
    pin = WikipediaPin(title=TITLE, revision=1, wiki="es")
    got = await resolve_names(pin, store, STANDINGS, [("Alpha", None), ("Beta", "Estadio Beta")], {"Alpha": "Q9"}, {})
    assert got == {"Alpha": "Q9", "Beta": "Q20"}


async def test_stale_row_qids_fail(tmp_path: Path) -> None:
    with pytest.raises(WikipediaSourceError, match=r"`wikipedia_row_qids` names 'Omega', which no list shows"):
        await read_grid_season(season(wikipedia_row_qids={"Omega": "Q9"}), store_of(tmp_path, PAGE), {})


def test_lists_and_kickoff_zone_seed_only_on_leagues() -> None:
    assert season(tz="America/Sao_Paulo").tz == "America/Sao_Paulo"
    with pytest.raises(ValueError, match="`wikipedia_source` excludes tz"):
        SeasonSource.model_validate({"label": "1931", "start_year": 1931, "tz": "UTC", "wikipedia_source": [{"title": TITLE, "revision": 1}]})
    with pytest.raises(ValueError, match="only for leagues"):
        CompetitionSeed.model_validate(
            {"name": "Cup", "team_kind": "CLUB", "scope": "DOMESTIC", "format": "CUP", "wikidata": "Q5", "seasons": [season().model_dump(by_alias=True, exclude_none=True)]}
        )


GRID = (
    STANDINGS
    + "<table><tr><th></th><th>ALP</th><th>BET</th><th>GAM</th></tr>"
    + "<tr><td>Alpha</td><td>-</td><td>2-1</td><td>0-0</td></tr>"
    + f"<tr><td>{link('Club Beta', 'Beta')}</td><td>1-1</td><td>-</td><td>3-0</td></tr>"
    + "<tr><td>Gamma</td><td>0-2</td><td>1-2</td><td></td></tr></table>"
)


def test_unlinked_grids_only_on_request() -> None:
    assert parse_season_grids(GRID) == []
    [grid] = parse_season_grids(GRID, unlinked=True)
    assert (grid.row_names, grid.rows, grid.columns) == (["Alpha", "Beta", "Gamma"], ["", "Club Beta", ""], ["", "", ""])


async def test_unlinked_grid_rows_resolve_by_name_and_columns_by_position(tmp_path: Path) -> None:
    src = season(wikipedia_layout="unlinked_grids")
    read = await read_grid_season(src, store_of(tmp_path, GRID), {})
    got = {(m.home, m.away): (m.score.home, m.score.away) for m in read.matches if m.score}
    assert got == {("Q1", "Q2"): (2, 1), ("Q1", "Q3"): (0, 0), ("Q2", "Q1"): (1, 1), ("Q2", "Q3"): (3, 0), ("Q3", "Q1"): (0, 2), ("Q3", "Q2"): (1, 2)}


# --- sync -----------------------------------------------------------------------------------------


@pytest.mark.db
async def test_list_season_syncs_matchdays_and_kickoffs(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    html = STANDINGS + fecha(1, row("Alpha", "2 - 1", "Beta", "31 de mayo", "19:15"), timed=True)
    src = season(tz="America/Argentina/Buenos_Aires")
    comp = CompetitionSeed.model_validate(
        {"name": "Primera", "country": "AR", "team_kind": "CLUB", "scope": "DOMESTIC", "format": "LEAGUE", "wikidata": "Q223170",
         "seasons": [src.model_dump(by_alias=True, exclude_unset=True)]}
    )
    clubs = [TeamSeed(name=n, kind=TeamKind.CLUB, country=None, wikidata=q) for n, q in (("Alpha", "Q1"), ("Beta", "Q2"), ("Gamma", "Q3"))]
    report = await run_sync(
        competitions=[comp], teams=fixture_teams + clubs, awarded=AwardedSeeds(), refresh_sources=False,
        wikipedia=FakeWikis({(TITLE, 1): html}), wikipedia_qids=TitleQids(QIDS),
    )
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        row_ = (await session.scalars(select(Season).where(Season.label == "1931"))).one()
        [match] = (await session.scalars(select(Match).where(Match.season_id == row_.id))).all()
    assert row_.source["pages"] == [{"title": TITLE, "url": "https://es.wikipedia.org/w/index.php?oldid=1"}]
    assert (match.stage, match.matchday) == (Stage.LEAGUE, 1)
    assert match.kickoff_utc == datetime(1931, 5, 31, 23, 15, tzinfo=UTC)  # 19:15 in Buenos Aires, then UTC-4

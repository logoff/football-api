"""Italian Wikipedia's paired matchday tables: both legs of a fixture in one row, the fixture split
by known names, Italian dates (ingestion spec: Paired lists, Fixture split;
serie-a-from-italian-wikipedia D1–D3)."""

from collections.abc import Iterable
from datetime import date
from pathlib import Path

import pytest

from football_api.ingestion.seeds import SeasonSource
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia import PairedRow, parse_paired_lists
from football_api.ingestion.wikipedia_season import RevisionStore, WikipediaSourceError, list_day, opening_month, read_grid_season, split_fixture

TITLE = "Serie A 1929-1930"


def link(title: str, text: str | None = None) -> str:
    return f'<a href="./{title.replace(" ", "_")}" title="{title}">{text or title}</a>'


def giornata(first: int, ret: int, *rows: str) -> str:
    """A pair of matchdays as Italian Wikipedia draws them: a header row, an empty header, the fixtures."""
    head = (
        f'<tr><td colspan="2"><b>andata ({first}ª)</b></td><td><b>Giornata {first}</b></td>'
        f'<td colspan="2"><b>ritorno ({ret}ª)</b></td></tr><tr><th></th><th></th><th></th><th></th><th></th></tr>'
    )
    return f"<table>{head}{''.join(rows)}</table>"


def fixture(first: str, pair: str, ret: str, first_day: str | None = "", ret_day: str | None = "", *, days_over: int = 1) -> str:
    """A fixture row; a day of None is merged from a row above, `days_over` > 1 merges this row's days down."""
    span = f' rowspan="{days_over}"' if days_over > 1 else ""
    left = "" if first_day is None else f"<td{span}>{first_day}</td>"
    right = "" if ret_day is None else f"<td{span}>{ret_day}</td>"
    return f"<tr>{left}<td>{first}</td><td>{pair}</td><td>{ret}</td>{right}</tr>"


CLUBS = f"<p>{link('Alessandria Calcio', 'Alessandria')} {link('AS Roma', 'Roma')} {link('Ambrosiana-Inter')} {link('Juventus FC', 'Juventus')}</p>"
QIDS = {"[it] Alessandria Calcio": "Q1", "[it] AS Roma": "Q2", "[it] Ambrosiana-Inter": "Q3", "[it] Juventus FC": "Q4"}
PAGE = CLUBS + giornata(
    1,
    18,
    fixture("3-1", "Alessandria-Roma", "1-1", "6 ott.", "23 feb.", days_over=3),
    '<tr class="mw-empty-elt"></tr>',  # Parsoid's empty row: it takes no merged day
    fixture("2-2", "Ambrosiana-Inter-Juventus", "0-1", None, None),
    '<tr><td colspan="3">Riposa: Nessuno</td></tr>',
)


class FakeWikis:
    def __init__(self, html: str) -> None:
        self.html = html

    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        return self.html

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        return {}


def store_of(tmp_path: Path, html: str) -> RevisionStore:
    return RevisionStore(tmp_path, FakeWikis(html), TitleQids(QIDS))


def season(**extra: object) -> SeasonSource:
    return SeasonSource.model_validate(
        {"label": "1929-30", "start_year": 1929, "wikipedia_layout": "paired_lists", "wikipedia_source": [{"title": TITLE, "revision": 1, "wiki": "it"}]}
        | extra
    )


def test_paired_rows_take_merged_days_over_empty_rows_and_skip_byes() -> None:
    assert [(r.first_matchday, r.return_matchday, r.first_date, r.fixture, r.return_date) for r in parse_paired_lists(PAGE)] == [
        (1, 18, "6 ott.", "Alessandria-Roma", "23 feb."),
        (1, 18, "6 ott.", "Ambrosiana-Inter-Juventus", "23 feb."),
    ]


def test_paired_row_without_a_return_day_is_read_undated() -> None:
    [r] = parse_paired_lists(giornata(1, 18, "<tr><td>6 ott.</td><td>2-0</td><td>Lazio-Legnano</td><td>1-1</td></tr>"))
    assert r == PairedRow((), 1, 18, "6 ott.", "2-0", "Lazio-Legnano", "1-1", "")


def test_template_the_wiki_lacks_is_dropped_from_the_fixture() -> None:
    red = '<a class="new" href="./Template:Egn?action=edit&amp;redlink=1" title="Template:Egn">Template:Egn</a>'
    [r] = parse_paired_lists(giornata(1, 18, fixture("1-1", f"Juventus-Bologna{red}", "1-1", "6 ott.", "7 mar.")))
    assert r.fixture == "Juventus-Bologna"


def test_tables_without_andata_and_ritorno_are_not_paired() -> None:
    assert parse_paired_lists("<table><tr><td>a</td><td>b</td><td>c</td><td>d</td><td>e</td></tr></table>") == []


def test_row_that_does_not_read_fails() -> None:
    with pytest.raises(ValueError, match="isn't date, score, fixture, score, date"):
        parse_paired_lists(giornata(1, 18, "<tr><td>6 ott.</td><td>Alessandria-Roma</td></tr>"))


@pytest.mark.parametrize(
    ("fixture_text", "pair"),
    [("Alessandria-Roma", ("Alessandria", "Roma")), ("Ambrosiana-Inter-Juventus", ("Ambrosiana-Inter", "Juventus")), ("Roma – Juventus", ("Roma", "Juventus"))],
)
def test_split_fixture_at_the_hyphen_between_two_names(fixture_text: str, pair: tuple[str, str]) -> None:
    assert split_fixture(fixture_text, {"Alessandria", "Roma", "Ambrosiana-Inter", "Juventus", "Inter"}) == pair


def test_split_fixture_fails_without_one_pair_of_names() -> None:
    with pytest.raises(ValueError, match="'Roma-Milan' splits into no pair"):
        split_fixture("Roma-Milan", {"Roma"})
    with pytest.raises(ValueError, match="more than one"):
        split_fixture("A-B-C", {"A", "B", "C", "A-B", "B-C"})


@pytest.mark.parametrize(
    ("text", "day"),
    [("6 ott.", date(1929, 10, 6)), ("23 feb.", date(1930, 2, 23)), ("1º giu.", date(1930, 6, 1)), ("15 settembre", date(1929, 9, 15))],
)
def test_italian_days(text: str, day: date) -> None:
    assert list_day(text, 1929, True, 9) == day


async def test_paired_season_reads_both_legs_with_the_return_turned_round(tmp_path: Path) -> None:
    read = await read_grid_season(season(), store_of(tmp_path, PAGE), {})
    assert [(m.round_label, m.day, m.home, m.away, m.score and (m.score.home, m.score.away)) for m in read.matches] == [
        ("Matchday 1", date(1929, 10, 6), "Q1", "Q2", (3, 1)),
        ("Matchday 1", date(1929, 10, 6), "Q3", "Q4", (2, 2)),
        ("Matchday 18", date(1930, 2, 23), "Q2", "Q1", (1, 1)),
        ("Matchday 18", date(1930, 2, 23), "Q4", "Q3", (1, 0)),  # `0-1` from Ambrosiana's side
    ]
    assert read.clubs == {"Q1": "Alessandria", "Q2": "Roma", "Q3": "Ambrosiana-Inter", "Q4": "Juventus"}


@pytest.mark.parametrize(
    ("days", "month"),
    [(["1 ago.", "31 lug.", "1 ago."], 7), (["6 ott.", "7 ott."], 10), (["9 ago.", "20 gen."], 8), (["4 gen.", "31 dic."], 12), ([], None)],
)
def test_opening_month_takes_a_first_round_day_the_month_before(days: list[str], month: int | None) -> None:
    assert opening_month(days) == month


async def test_season_opening_the_evening_before_stays_in_its_first_year(tmp_path: Path) -> None:
    html = CLUBS + giornata(
        1, 18, fixture("1-0", "Alessandria-Roma", "0-0", "1 ago.", "23 gen."), fixture("2-1", "Ambrosiana-Inter-Juventus", "1-1", "31 lug.", "24 gen.")
    )
    read = await read_grid_season(season(), store_of(tmp_path, html), {})
    assert sorted(m.day for m in read.matches if m.day) == [date(1929, 7, 31), date(1929, 8, 1), date(1930, 1, 23), date(1930, 1, 24)]


async def test_awarded_leg_has_no_day(tmp_path: Path) -> None:
    tav = '<a href="./Giudice_sportivo" title="Giudice sportivo">a tav.</a>'
    html = CLUBS + giornata(1, 18, fixture("2-1", "Juventus-Roma", "2-0", "6 ott.", tav))
    first, ret = (await read_grid_season(season(), store_of(tmp_path, html), {})).matches
    assert (first.day, first.awarded) == (date(1929, 10, 6), False)
    assert (ret.day, ret.awarded, ret.home, ret.away, ret.score and (ret.score.home, ret.score.away)) == (None, True, "Q2", "Q4", (0, 2))


async def test_seeded_name_splits_and_resolves_an_unlinked_club(tmp_path: Path) -> None:
    html = CLUBS + giornata(1, 18, fixture("1-0", "Ambrosiana-Roma", "0-0", "6 ott.", "23 feb."))
    read = await read_grid_season(season(wikipedia_row_qids={"Ambrosiana": "Q3"}), store_of(tmp_path, html), {})
    assert [(m.home, m.away) for m in read.matches] == [("Q3", "Q2"), ("Q2", "Q3")]


async def test_fixture_that_does_not_split_fails_the_season(tmp_path: Path) -> None:
    html = CLUBS + giornata(1, 18, fixture("1-0", "Roma-Milan", "0-0", "6 ott.", "23 feb."))
    with pytest.raises(WikipediaSourceError, match=r"Serie A 1929-1930 \(it revision 1\): fixture 'Roma-Milan'"):
        await read_grid_season(season(), store_of(tmp_path, html), {})


async def test_result_that_is_not_a_score_fails(tmp_path: Path) -> None:
    html = CLUBS + giornata(1, 18, fixture("rinv.", "Alessandria-Roma", "1-1", "6 ott.", "23 feb."))
    with pytest.raises(WikipediaSourceError, match=r"Matchday 1: Alessandria v Roma reads 'rinv\.', not a score"):
        await read_grid_season(season(), store_of(tmp_path, html), {})


async def test_stale_row_qids_fail(tmp_path: Path) -> None:
    with pytest.raises(WikipediaSourceError, match="names 'Milan', which no fixture shows"):
        await read_grid_season(season(wikipedia_row_qids={"Milan": "Q9"}), store_of(tmp_path, PAGE), {})

"""A league season read from results grids and dated by another page: each grid match takes the date,
kickoff and matchday that page gives the same fixture, and keeps the grid's score (ingestion spec:
Dates from another page; eredivisie-dates-from-other-wikis D1, D2)."""

import json
from collections.abc import Iterable
from datetime import date, time, timedelta
from html import escape
from pathlib import Path

import pytest

from football_api.ingestion.seeds import SeasonSource, WikipediaPin
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia_season import RevisionStore, WikipediaSourceError, read_grid_season
from football_api.season_check import season_pins

GRID_TITLE, BOX_TITLE = "1979–80 Eredivisie", "Eredivisie 1979/80/Wedstrijden"
CLUBS = ["Alpha CF", "Beta CF", "Gamma CF"]
QIDS = {"Alpha CF": "Q1", "Beta CF": "Q2", "Gamma CF": "Q3"} | {f"[nl] {c}": f"Q{i}" for i, c in enumerate(CLUBS, 1)}


def club(name: str) -> str:
    return f'<a href="./{name.replace(" ", "_")}" title="{name}">{name.split()[0]}</a>'


def grid(cells: list[list[str]]) -> str:
    head = "<tr><th>Home \\ Away</th>" + "".join(f"<th>{club(c)}</th>" for c in CLUBS) + "</tr>"
    body = "".join(
        f"<tr><th>{club(r)}</th>" + "".join(f"<td>{'—' if i == j else c}</td>" for j, c in enumerate(row)) + "</tr>"
        for i, (r, row) in enumerate(zip(CLUBS, cells, strict=True))
    )
    return f'<html><body><section><h2>Results</h2><table class="wikitable">{head}{body}</table></section></body></html>'


def box(day: str, home: str, score: str, away: str, hour: str = "") -> str:
    values = {"date": day, "time": hour, "team1": f"[[{home}]]", "score": score, "team2": f"[[{away}]]", "goals1": "", "goals2": ""}
    mw = {"parts": [{"template": {"target": {"wt": "Footballbox2\n", "href": "./Sjabloon:Footballbox2"}, "params": {k: {"wt": v} for k, v in values.items()}, "i": 0}}]}
    return f'<table about="#mwt1" typeof="mw:Transclusion" data-mw="{escape(json.dumps(mw))}"><tr><td>{escape(score)}</td></tr></table>'


def speelronde(n: int, *boxes: str) -> str:
    return f"<section><h2>Speelronde {n}</h2>{''.join(boxes)}</section>"


SCORES = [["", "2–1", "1–1"], ["0–0", "", "3–2"], ["1–0", "0–2", ""]]
BOXES = speelronde(1, box("4 augustus 1979", "Alpha CF", "3 – 1", "Beta CF", "20:00"), box("5 augustus 1979", "Gamma CF", "0 – 2", "Beta CF")) + speelronde(
    2, box("11 augustus 1979", "Beta CF", "0 – 0", "Alpha CF"), box("12 augustus 1979", "Beta CF", "3 – 2", "Gamma CF")
) + speelronde(3, box("18 augustus 1979", "Alpha CF", "1 – 1", "Gamma CF"), box("19 augustus 1979", "Gamma CF", "1 – 0", "Alpha CF"))


class FakeWikis:
    def __init__(self, pages: dict[str, str]) -> None:
        self.pages = pages

    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        return self.pages[title]

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        return {}


def store_of(tmp_path: Path, boxes: str = BOXES, scores: list[list[str]] = SCORES) -> RevisionStore:
    return RevisionStore(tmp_path, FakeWikis({GRID_TITLE: grid(scores), BOX_TITLE: f"<html><body>{boxes}</body></html>"}), TitleQids(QIDS))


def season(**extra: object) -> SeasonSource:
    return SeasonSource.model_validate(
        {
            "label": "1979-80", "start_year": 1979, "wikipedia_source": [{"title": GRID_TITLE, "revision": 1}],
            "wikipedia_dates": {"layout": "boxes", "tz": "Europe/Amsterdam", "source": [{"title": BOX_TITLE, "revision": 2, "wiki": "nl"}]},
        }
        | extra
    )


async def test_grid_matches_take_the_page_dates_and_keep_their_scores(tmp_path: Path) -> None:
    read = await read_grid_season(season(), store_of(tmp_path), {})
    got = {(m.home, m.away): m for m in read.matches}
    alpha_beta = got[("Q1", "Q2")]
    assert (alpha_beta.score and (alpha_beta.score.home, alpha_beta.score.away)) == (2, 1)  # the grid's, not the box's 3–1
    assert (alpha_beta.day, alpha_beta.kickoff, alpha_beta.utc_offset, alpha_beta.round_label) == (
        date(1979, 8, 4), time(20, 0), timedelta(hours=2), "Matchday 1",
    )  # fmt: skip
    assert [(m.home, m.away, m.day, m.round_label) for m in read.matches if m.kickoff is None][:1] == [
        ("Q1", "Q3", date(1979, 8, 18), "Matchday 3"),
    ]
    assert all(m.day for m in read.matches) and len(read.matches) == 6


async def test_a_fixture_the_page_lacks_fails_the_season(tmp_path: Path) -> None:
    boxes = BOXES.replace(box("19 augustus 1979", "Gamma CF", "1 – 0", "Alpha CF"), "")
    with pytest.raises(WikipediaSourceError, match=r"Eredivisie 1979/80/Wedstrijden \(nl revision 2\): no match for Gamma CF v Alpha CF, to date it"):
        await read_grid_season(season(), store_of(tmp_path, boxes), {})


async def test_a_fixture_the_grid_lacks_fails_the_season(tmp_path: Path) -> None:
    scores = [["", "2–1", "1–1"], ["0–0", "", "3–2"], ["", "0–2", ""]]  # Gamma v Alpha not played
    with pytest.raises(WikipediaSourceError, match=r"gives Gamma CF v Alpha CF, which the season's grid doesn't"):
        await read_grid_season(season(wikipedia_partial_grid=True), store_of(tmp_path, scores=scores), {})


def test_dates_are_only_for_seasons_read_from_grids() -> None:
    with pytest.raises(ValueError, match="`wikipedia_dates` dates a season read from results grids"):
        season(wikipedia_layout="boxes")


def test_the_dating_page_is_one_of_the_season_pins() -> None:
    assert season_pins(season()) == [WikipediaPin(title=GRID_TITLE, revision=1), WikipediaPin(title=BOX_TITLE, revision=2, wiki="nl")]


RU_TITLE = "Чемпионат Нидерландов по футболу 1979/1980"


def ru_grid(cells: list[list[str]]) -> str:
    """A grid with numbered columns, each cell's tooltip its matchday and date (la-liga-dates-from-russian-wikipedia D1)."""
    head = "<tr><th></th>" + "".join(f"<th>{i + 1}</th>" for i in range(len(CLUBS))) + "</tr>"
    body = "".join(
        f"<tr><td>{i + 1}. {club('[ru] ' + r)}</td>" + "".join("<td></td>" if i == j else f"<td>{c}</td>" for j, c in enumerate(row)) + "</tr>"
        for i, (r, row) in enumerate(zip(CLUBS, cells, strict=True))
    )
    return f"<html><body><table>{head}{body}</table></body></html>"


def tip(score: str, text: str) -> str:
    return f'<span title="{text}">{score}</span>'


RU = [
    ["", tip("2:1", "1-й тур, 2 сентября 1979"), tip("1:1", "3-й тур, 16 сентября 1979")],
    [tip("0:0", "2-й тур, 9 сентября 1979"), "", tip("2:3", "4-й тур, 23 сентября 1979")],  # the grid has 3–2
    [tip("1:0", "5-й тур, 30 сентября 1979"), "0:2", ""],  # no tooltip: no date
]


def ru_season() -> SeasonSource:
    titles = {f"[ru] {c}": c for c in CLUBS}
    return season(wikipedia_dates={"layout": "dated_grids", "tz": "Europe/Madrid", "qids": {t: QIDS[c] for t, c in titles.items()},
                                   "source": [{"title": RU_TITLE, "revision": 3, "wiki": "ru"}]})  # fmt: skip


async def test_a_dated_grid_dates_only_the_matches_whose_score_agrees(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    pages = {GRID_TITLE: grid(SCORES), RU_TITLE: ru_grid(RU)}
    read = await read_grid_season(ru_season(), RevisionStore(tmp_path, FakeWikis(pages), TitleQids(QIDS)), {})
    got = {(m.home, m.away): (m.day, m.round_label) for m in read.matches}
    assert got[("Q1", "Q2")] == (date(1979, 9, 2), "Matchday 1")
    assert got[("Q2", "Q3")][0] is None  # 2:3 there, 3–2 in the grid: left undated
    assert got[("Q3", "Q2")][0] is None  # the page gives it no date
    assert sum(1 for d, _ in got.values() if d) == 4
    assert "Beta CF v Gamma CF is 2–3 there but 3–2 in the grid; left undated" in caplog.text


def corrections(was: str, score: str = "1–2") -> dict[str, object]:
    return {"source": {"title": RU_TITLE, "revision": 3, "wiki": "ru"}, "evidence": "RSSSF, https://www.rsssf.org/x.html",
            "matches": [{"home": "Q1", "away": "Q2", "was": was, "score": score}]}  # fmt: skip


async def test_a_correction_replaces_the_grid_score(tmp_path: Path) -> None:
    read = await read_grid_season(season(wikipedia_dates=None, wikipedia_corrections=corrections("2–1")), store_of(tmp_path), {})
    got = {(m.home, m.away): m.score and (m.score.home, m.score.away) for m in read.matches}
    assert got[("Q1", "Q2")] == (1, 2) and got[("Q2", "Q1")] == (0, 0)


async def test_a_correction_whose_score_has_moved_fails(tmp_path: Path) -> None:
    with pytest.raises(WikipediaSourceError, match="Alpha CF v Beta CF is 2–1 on the season's pages, not 3–1"):
        await read_grid_season(season(wikipedia_dates=None, wikipedia_corrections=corrections("3–1")), store_of(tmp_path), {})


def test_the_corrections_page_is_one_of_the_season_pins() -> None:
    pins = season_pins(season(wikipedia_dates=None, wikipedia_corrections=corrections("2–1")))
    assert [(p.title, p.wiki) for p in pins] == [(GRID_TITLE, "en"), (RU_TITLE, "ru")]

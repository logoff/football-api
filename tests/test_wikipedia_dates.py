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

"""Checking a season against the final table on its own page (check-wikipedia-tables D1–D3)."""

from pathlib import Path

import pytest

from football_api.ingestion.seeds import CompetitionSeed, CrossCheck
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia_season import RevisionStore, WikipediaSourceError
from football_api.table_check import check_season, explanations, lines_of
from test_cross_check import RU_TITLE, season
from test_wikipedia_dates import CLUBS, GRID_TITLE, QIDS, SCORES, FakeWikis, club, grid, ru_grid

# The grid's results: Alpha 2–1 Beta, Alpha 1–1 Gamma, Beta 0–0 Alpha, Beta 3–2 Gamma, Gamma 1–0 Alpha, Gamma 0–2 Beta.
LINES = {"Alpha CF": (4, 1, 2, 1, 3, 3), "Beta CF": (4, 2, 1, 1, 6, 4), "Gamma CF": (4, 1, 1, 2, 4, 6)}


def table(lines: dict[str, tuple[int, int, int, int, int, int]]) -> str:
    head = "<tr><th>Pos</th><th>Team</th><th>Pld</th><th>W</th><th>D</th><th>L</th><th>GF</th><th>GA</th><th>Pts</th></tr>"
    body = "".join(
        f"<tr><td>{i}</td><td>{club(c)}</td>" + "".join(f"<td>{v}</td>" for v in line) + f"<td>{2 * line[1] + line[2]}</td></tr>"
        for i, (c, line) in enumerate(lines.items(), 1)
    )
    return f'<table class="wikitable">{head}{body}</table>'


def page(lines: dict[str, tuple[int, int, int, int, int, int]]) -> str:
    return grid(SCORES).replace("</body>", table(lines) + "</body>")


def comp() -> CompetitionSeed:
    return CompetitionSeed.model_validate(
        {"name": "Liga", "country": "NL", "team_kind": "CLUB", "scope": "DOMESTIC", "format": "LEAGUE", "wikidata": "Q1",
         "seasons": [season().model_dump(by_alias=True, exclude_unset=True)]}
    )


def store(tmp_path: Path, pages: dict[str, str]) -> RevisionStore:
    return RevisionStore(tmp_path, FakeWikis(pages), TitleQids(QIDS | {"Delta CF": "Q99"}))


def test_lines_count_each_result_for_both_clubs() -> None:
    assert lines_of([("A", "B", (2, 1)), ("B", "A", (0, 0))]) == {"A": (2, 1, 1, 0, 2, 1), "B": (2, 0, 1, 1, 1, 2)}


async def test_a_season_that_adds_up_has_no_differences(tmp_path: Path) -> None:
    r = await check_season(comp(), season(), store(tmp_path, {GRID_TITLE: page(LINES)}), {}, [])
    assert r.differing == [] and r.explained == []


async def test_a_cell_one_goal_out_is_pointed_at(tmp_path: Path) -> None:
    lines = LINES | {"Beta CF": (4, 2, 1, 1, 7, 4), "Gamma CF": (4, 1, 1, 2, 4, 7)}  # Beta v Gamma 4–2 in the table
    r = await check_season(comp(), season(), store(tmp_path, {GRID_TITLE: page(lines)}), {}, [])
    assert r.differing == ["Q2", "Q3"]
    assert (("Q2", "Q3"), (3, 2), (4, 2)) in r.explained


async def test_no_table_of_the_seasons_clubs_fails(tmp_path: Path) -> None:
    with pytest.raises(WikipediaSourceError, match="no table"):
        await check_season(comp(), season(), store(tmp_path, {GRID_TITLE: grid(SCORES)}), {}, [])


async def test_a_second_page_that_adds_up_is_said_so(tmp_path: Path) -> None:
    lines = LINES | {"Beta CF": (4, 1, 1, 2, 5, 5), "Gamma CF": (4, 2, 1, 1, 5, 5)}  # Beta v Gamma 2–3 in the table
    ru = [["", "2:1", "1:1"], ["0:0", "", "2:3"], ["1:0", "0:2", ""]]
    check = CrossCheck.model_validate(
        {"competition": "Q1", "wiki": "ru", "layout": "numbered_grids",
         "seasons": [{"label": "1979-80", "title": RU_TITLE, "revision": 3, "qids": {f"[ru] {c}": QIDS[c] for c in CLUBS}}]}
    )  # fmt: skip
    r = await check_season(comp(), season(), store(tmp_path, {GRID_TITLE: page(lines), RU_TITLE: ru_grid(ru)}), {}, [check])
    assert [(p.name, p.adds_up, p.otherwise) for p in r.second] == [("ru cross-check", True, [(("Q2", "Q3"), (3, 2), (2, 3))])]


def test_more_than_two_differing_clubs_are_not_explained() -> None:
    results = [("A", "B", (1, 0)), ("B", "C", (1, 0)), ("C", "A", (1, 0))]
    table = lines_of(results) | {c: (2, 0, 0, 2, 0, 9) for c in "ABC"}
    assert explanations(results, table) == []


async def test_one_club_linked_otherwise_is_the_seasons(tmp_path: Path) -> None:
    html = page(LINES).replace('title="Gamma CF">Gamma</a></td>', 'title="Delta CF">Delta</a></td>')  # today's club in the table only
    r = await check_season(comp(), season(), store(tmp_path, {GRID_TITLE: html}), {}, [])
    assert r.differing == []


def test_an_awarded_level_score_counts_as_the_winners() -> None:
    assert lines_of([("A", "B", (0, 0))], {("A", "B"): "B"}) == {"A": (1, 0, 0, 1, 0, 0), "B": (1, 1, 0, 0, 0, 0)}


async def test_a_seeded_award_makes_the_table_agree(tmp_path: Path) -> None:
    from football_api.ingestion.seeds import AwardedWinner

    lines = LINES | {"Alpha CF": (4, 1, 1, 2, 3, 3), "Beta CF": (4, 3, 0, 1, 6, 4)}  # Beta v Alpha 0–0 awarded to Beta
    award = AwardedWinner(competition="Q1", season="1979-80", home="Q2", away="Q1", winner="home", reason="x", source="x")
    r = await check_season(comp(), season(), store(tmp_path, {GRID_TITLE: page(lines)}), {}, [], [award])
    assert r.differing == []

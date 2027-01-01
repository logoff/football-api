"""Cross-checking a season against a second Wikipedia's grid (cross-check-wikipedia-seasons D1–D3)."""

from pathlib import Path

import pytest

from football_api.cross_check import check_titles, compare
from football_api.domain.enums import CompetitionFormat
from football_api.ingestion.seeds import CrossCheck, SeasonSource
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia_season import RevisionStore, WikipediaSourceError
from test_wikipedia_dates import CLUBS, GRID_TITLE, QIDS, SCORES, FakeWikis, grid, ru_grid, tip

RU_TITLE = "Чемпионат 1979/1980"
RU = [
    ["", tip("2:1", "x"), "1:1"],
    ["0:0", "", "2:3"],  # the grid has 3–2
    ["1:0", "0:2", ""],
]


def season() -> SeasonSource:
    return SeasonSource.model_validate({"label": "1979-80", "start_year": 1979, "wikipedia_source": [{"title": GRID_TITLE, "revision": 1}]})


def check(**extra: object) -> CrossCheck:
    qids = extra.pop("qids", None) or {f"[ru] {c}": QIDS[c] for c in CLUBS}
    return CrossCheck.model_validate(
        {"competition": "Q1", "wiki": "ru", "layout": "numbered_grids", "seasons": [{"label": "1979-80", "title": RU_TITLE, "revision": 3, "qids": qids} | extra]}
    )


def store(tmp_path: Path, ru: str) -> RevisionStore:
    return RevisionStore(tmp_path, FakeWikis({GRID_TITLE: grid(SCORES), RU_TITLE: ru}), TitleQids(QIDS))


async def test_a_differing_score_is_reported(tmp_path: Path) -> None:
    c = check()
    report = await compare(c, c.seasons[0], season(), CompetitionFormat.LEAGUE, store(tmp_path, ru_grid(RU)), {})
    assert report.paired == 6
    assert report.differ == ["Beta CF v Gamma CF: 3–2 stored, 2–3 on ru"]
    assert report.ours_only == report.theirs_only == []


async def test_a_fixture_without_a_score_there_is_only_stored(tmp_path: Path) -> None:
    ru = [row[:] for row in RU]
    ru[2][0] = "–"
    c = check()
    report = await compare(c, c.seasons[0], season(), CompetitionFormat.LEAGUE, store(tmp_path, ru_grid(ru)), {})
    assert report.ours_only == ["Gamma CF v Alpha CF"] and report.paired == 5


async def test_no_grid_of_the_seasons_size_fails(tmp_path: Path) -> None:
    c = check()
    with pytest.raises(WikipediaSourceError, match="no results grid of 3 different clubs"):
        await compare(c, c.seasons[0], season(), CompetitionFormat.LEAGUE, store(tmp_path, "<html><body></body></html>"), {})


def test_the_titles_of_a_numbered_grid() -> None:
    assert check_titles(ru_grid(RU), "numbered_grids") == sorted(f"[ru] {c}" for c in CLUBS)


def test_every_cross_check_names_a_seeded_wikipedia_season() -> None:
    from football_api.ingestion.seeds import load_competitions, load_cross_checks

    seasons = {c.wikidata: {s.label for s in c.seasons if s.wikipedia_source} for c in load_competitions()}
    for c in load_cross_checks():
        assert c.competition in seasons
        assert {s.label for s in c.seasons} <= seasons[c.competition]
        assert len({s.label for s in c.seasons}) == len(c.seasons)


async def test_one_club_linked_otherwise_pairs_as_the_seasons(tmp_path: Path) -> None:
    c = check(qids={"[ru] Alpha CF": "Q1", "[ru] Beta CF": "Q2", "[ru] Gamma CF": "Q99"})  # today's club, say
    report = await compare(c, c.seasons[0], season(), CompetitionFormat.LEAGUE, store(tmp_path, ru_grid(RU)), {})
    assert report.paired == 6 and report.notes == ["Q99 on ru is Gamma CF"]


def test_swapping_two_columns_exchanges_their_away_sides() -> None:
    from football_api.cross_check import swapped_columns

    scores = {("A", "B"): [(1, 0)], ("A", "C"): [(2, 2)], ("B", "C"): [(3, 1)], ("D", "B"): [(0, 1)]}
    assert swapped_columns(scores, "B", "C") == {("A", "C"): [(1, 0)], ("A", "B"): [(2, 2)], ("B", "C"): [(3, 1)], ("D", "C"): [(0, 1)]}


def test_renaming_two_clubs_exchanges_them_everywhere() -> None:
    from football_api.cross_check import swapped_names

    assert swapped_names({("A", "B"): [(1, 0)], ("C", "A"): [(2, 2)]}, "A", "C") == {("C", "B"): [(1, 0)], ("A", "C"): [(2, 2)]}

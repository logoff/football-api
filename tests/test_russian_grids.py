"""Russian Wikipedia's dated results grids (la-liga-dates-from-russian-wikipedia D1)."""

from datetime import date

import pytest

from football_api.ingestion.wikipedia import parse_dated_grids, russian_tip


def cell(score: str, tip: str | None) -> str:
    if tip is None:
        return f"<td>{score}</td>"
    return f'<td><span class="ts-comment-commentedText" title="{tip}">{score}</span></td>'


def grid(rows: list[tuple[str, list[str]]]) -> str:
    head = "<tr><th></th>" + "".join(f"<th>{i + 1}</th>" for i in range(len(rows))) + "</tr>"
    body = "".join(
        f'<tr><td><b>{i + 1}. <a rel="mw:WikiLink" href="./{t}" title="{t}">{t.split()[0]}</a></b></td>{"".join(cells)}</tr>'
        for i, (t, cells) in enumerate(rows)
    )
    return f"<table class='wikitable'>{head}{body}</table>"


def test_a_tooltip_reads_as_matchday_and_date() -> None:
    assert russian_tip("15-й тур, 17 декабря 1950") == (15, date(1950, 12, 17))
    assert russian_tip("2 мая 1999 года") == (None, date(1999, 5, 2))


def test_a_tooltip_without_a_date_fails() -> None:
    with pytest.raises(ValueError):
        russian_tip("перенесён")


def test_cells_pair_rows_and_numbered_columns() -> None:
    html = grid([
        ("Атлетико Мадрид", ["<td></td>", cell("2:1", "15-й тур, 17 декабря 1950"), cell("6:4", "2-й тур, 17 сентября 1950")]),
        ("Севилья (футбольный клуб)", [cell("0:0", "3-й тур, 24 сентября 1950"), "<td></td>", cell("1:2", None)]),
        ("Валенсия (футбольный клуб)", [cell("2:2", "9-й тур, 5 ноября 1950"), cell("–", None), "<td></td>"]),
    ])  # fmt: skip
    (g,) = parse_dated_grids(html)
    assert g.rows == ["Атлетико Мадрид", "Севилья (футбольный клуб)", "Валенсия (футбольный клуб)"]
    assert g.row_names[0] == "Атлетико"
    first = g.cells[0]
    assert (first.row, first.column, first.score, first.matchday, first.day) == (0, 1, (2, 1), 15, date(1950, 12, 17))
    undated = g.cells[3]
    assert (undated.row, undated.column, undated.score, undated.day) == (1, 2, (1, 2), None)
    assert g.cells[5].score is None


def test_a_grid_whose_columns_name_clubs_is_not_read() -> None:
    html = "<table><tr><th></th><th><a href='./A' title='A'>A</a></th><th>B</th></tr><tr><td>x</td><td></td><td>1:0</td></tr><tr><td>y</td><td>0:1</td><td></td></tr></table>"
    assert parse_dated_grids(html) == []


def test_a_table_of_positions_by_matchday_is_not_read() -> None:
    two = [("A", ["<td>1</td>", "<td>2</td>", "<td>1</td>"]), ("B", ["<td>2</td>", "<td>1</td>", "<td>2</td>"])]
    assert parse_dated_grids(grid(two).replace("<th>2</th>", "<th>2</th><th>3</th>")) == []


def test_a_square_grid_with_a_short_row_fails() -> None:
    two = [("A", ["<td></td>", cell("1:0", "1-й тур, 1 мая 1950")]), ("B", [cell("0:1", "2-й тур, 8 мая 1950")]), ("C", ["<td></td>"] * 3)]
    with pytest.raises(ValueError):
        parse_dated_grids(grid(two))


def test_columns_numbered_in_another_order_still_pair_by_position() -> None:
    rows = [("A", ["<td></td>", cell("1:0", "1-й тур, 1 мая 1950")]), ("B", [cell("0:2", "2-й тур, 8 мая 1950"), "<td></td>"])]
    html = grid(rows).replace("<th>1</th><th>2</th>", "<th>2</th><th>1</th>")
    (g,) = parse_dated_grids(html)
    assert [(c.row, c.column, c.score) for c in g.cells] == [(0, 1, (1, 0)), (1, 0, (0, 2))]


def test_a_result_on_the_diagonal_fails() -> None:
    rows = [("A", [cell("1:0", "1-й тур, 1 мая 1950"), "<td></td>"]), ("B", ["<td></td>", cell("0:2", "2-й тур, 8 мая 1950")])]
    with pytest.raises(ValueError, match="diagonal"):
        parse_dated_grids(grid(rows))

"""English line-up tables as templates (lineups-from-english-tables D1, D2)."""

from datetime import date

from football_api.domain.enums import CardKind
from football_api.ingestion.lineup_templates import TemplatePlayer, TemplateSubstitution
from football_api.ingestion.table_lineups import table_side, table_templates, table_titles
from football_api.ingestion.wikipedia import LineupRow, MatchBox


def starter(
    name: str,
    off: tuple[int, int | None] | None = None,
    captain: bool = False,
    cards: tuple[tuple[CardKind, tuple[int, int | None] | None], ...] = (),
) -> LineupRow:
    return LineupRow(name, None, True, None, off, cards, f"{name} (footballer)", captain)


def sub(name: str, on: tuple[int, int | None] | None) -> LineupRow:
    return LineupRow(name, None, False, on, None, article=None)


def test_changes_that_pair_one_to_one_are_substitutions() -> None:
    side = table_side(
        (
            starter("Sadio Mané", captain=True, cards=((CardKind.YELLOW, (30, None)),)),
            starter("Ismaïla Sarr", (70, None)),
            starter("Idrissa Gueye", (90, 2)),
            sub("Pathé Ciss", (90, 2)),
            sub("Iliman Ndiaye", (70, None)),
            sub("Unused Keeper", None),
        ),
        "Senegal national football team",
    )
    assert [s.player.name for s in side.starters] == ["Sadio Mané", "Ismaïla Sarr", "Idrissa Gueye"]
    assert [s.line for s in side.starters] == [None, None, None] and side.starters[0].captain
    assert [p.name for p in side.came_on] == ["Iliman Ndiaye", "Pathé Ciss"]  # by minute, the bench left out
    assert side.paired and side.substitutions == (
        TemplateSubstitution((70, None), TemplatePlayer("Ismaïla Sarr", "Ismaïla Sarr (footballer)"), TemplatePlayer("Iliman Ndiaye", None)),
        TemplateSubstitution((90, 2), TemplatePlayer("Idrissa Gueye", "Idrissa Gueye (footballer)"), TemplatePlayer("Pathé Ciss", None)),
    )
    assert [(c.name, c.kind, c.minute) for c in side.cards] == [("Sadio Mané", CardKind.YELLOW, (30, None))]
    assert side.team == "Senegal national football team"


def test_two_changes_in_one_minute_keep_the_line_up_without_substitutions() -> None:
    side = table_side((starter("A", (60, None)), starter("B", (60, None)), sub("C", (60, None)), sub("D", (60, None))), "X")
    assert not side.paired and side.substitutions == ()
    assert [p.name for p in side.came_on] == ["C", "D"]


def test_a_change_without_its_other_half_pairs_nothing() -> None:
    side = table_side((starter("A", (60, None)), sub("C", (61, None))), "X")
    assert not side.paired and side.substitutions == ()


def test_only_played_boxes_with_tables_become_templates() -> None:
    rows = ((starter("A"),), (starter("B"),))
    boxes = [
        MatchBox(date(2025, 12, 21), "Morocco national football team", "Comoros national football team", (2, 0), lineups=rows),
        MatchBox(date(2025, 12, 22), "Mali national football team", "Zambia national football team", (1, 1)),  # no table
        MatchBox(date(2025, 12, 23), "Egypt national football team", "Zimbabwe national football team", None, lineups=rows),
    ]
    [t] = table_templates(boxes)
    assert (t.day, t.home.team, t.away.team) == (date(2025, 12, 21), "Morocco national football team", "Comoros national football team")
    assert table_titles(boxes[:2]) == {"Morocco national football team", "Comoros national football team", "A (footballer)", "B (footballer)"}

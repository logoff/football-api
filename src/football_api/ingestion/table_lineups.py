"""Line-ups from English Wikipedia's line-up tables, as templates (lineups-from-english-tables D1, D2).

A season's German `{{Fußball Gruppenspiel}}` templates say who replaced whom; English tables give each
change's minute only. Where no template gives a match, its table does: the starters, the players who
came on, the cards, and the substitutions when every change of the side pairs one player off with one
on at the same minute. A side where a minute has two changes, or a change without its other half, keeps
its line-up and cards but no substitutions (`paired` false), as a template that doesn't pair does.
"""

from collections import defaultdict
from collections.abc import Iterable

from football_api.ingestion.lineup_templates import (
    LineupTemplate,
    TemplateCard,
    TemplatePlayer,
    TemplateSide,
    TemplateStarter,
    TemplateSubstitution,
)
from football_api.ingestion.wikipedia import LineupRow, MatchBox, Minute


def _player(row: LineupRow) -> TemplatePlayer:
    return TemplatePlayer(row.name, row.article)


def _order(minute: Minute) -> tuple[int, int]:
    return minute[0], minute[1] or 0


def _by_minute(rows: Iterable[LineupRow], minute_of: str) -> dict[Minute, list[LineupRow]]:
    out: dict[Minute, list[LineupRow]] = defaultdict(list)
    for row in rows:
        if (m := getattr(row, minute_of)) is not None:
            out[m].append(row)
    return out


def table_side(rows: tuple[LineupRow, ...], team: str) -> TemplateSide:
    """One side of a line-up table as a template side (D1): starters in table order, with no formation
    line; the substitutes who came on, by minute; substitutions only when every change pairs (D2)."""
    starters = tuple(TemplateStarter(_player(r), None, r.captain) for r in rows if r.starter)
    came_on_rows = sorted((r for r in rows if not r.starter and r.on is not None), key=lambda r: _order(r.on or (0, None)))
    offs, ons = _by_minute(rows, "off"), _by_minute(rows, "on")
    paired = offs.keys() == ons.keys() and all(len(offs[m]) == 1 and len(ons[m]) == 1 for m in offs)
    substitutions = (
        tuple(
            TemplateSubstitution(m, _player(offs[m][0]), _player(ons[m][0]))
            for m in sorted(offs, key=_order)
        )
        if paired
        else ()
    )
    cards = tuple(TemplateCard(r.name, kind, minute) for r in rows if r.played for kind, minute in r.cards)
    return TemplateSide(
        starters=starters,
        came_on=tuple(_player(r) for r in came_on_rows),
        substitutions=substitutions,
        paired=paired,
        cards=cards,
        captain_on=frozenset(r.name for r in came_on_rows if r.captain),
        team=team,
    )


def table_templates(boxes: Iterable[MatchBox]) -> list[LineupTemplate]:
    """A template for each played box with a line-up table, its sides naming the box's team articles."""
    return [
        LineupTemplate(box.day, table_side(box.lineups[0], box.home), table_side(box.lineups[1], box.away))
        for box in boxes
        if box.lineups is not None and box.score is not None
    ]


def table_titles(boxes: Iterable[MatchBox]) -> set[str]:
    """The articles the templates link: each box's teams and the players its table links."""
    titles: set[str] = set()
    for box in boxes:
        if box.lineups is None:
            continue
        titles |= {box.home, box.away}
        titles |= {r.article for side in box.lineups for r in side if r.article}
    return titles

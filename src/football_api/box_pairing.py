"""Pair a season's matches with Wikipedia match boxes, as the result check does (verify-results D2),
for the checks and for goals taken from boxes (fill-goals-from-match-boxes D3)."""

from collections.abc import Callable, Sequence
from datetime import date, timedelta
from typing import TypeVar

from football_api.ingestion.wikipedia import MatchBox

T = TypeVar("T")

TOLERANCE = timedelta(days=1)  # a kickoff stored after midnight UTC falls on the next day


def near(a: date | None, b: date | None) -> bool:
    return a is not None and b is not None and abs(a - b) <= TOLERANCE


def pair_by_day(items: Sequence[T], boxes: Sequence[MatchBox], day_of: Callable[[T], date | None]) -> list[tuple[T, MatchBox]]:
    """Pair the matches and boxes of one (home, away) pairing: alone, they pair; otherwise by date
    (within a day), then in date order."""
    if len(items) == 1 and len(boxes) == 1:
        return [(items[0], boxes[0])]
    pairs: list[tuple[T, MatchBox]] = []
    left_items = sorted(items, key=lambda m: day_of(m) or date.max)
    left_boxes = sorted(boxes, key=lambda b: b.day or date.max)
    for item in list(left_items):
        box = next((b for b in left_boxes if near(day_of(item), b.day)), None)
        if box is not None:
            pairs.append((item, box))
            left_items.remove(item)
            left_boxes.remove(box)
    pairs += list(zip(left_items, left_boxes, strict=False))
    return pairs

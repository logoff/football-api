"""Comparison of a match's stored goals with its Wikipedia match box's scorers (verify-match-goals).

Goals are paired within the side they count for: by the scorer's Wikidata item where both sources
know it, otherwise by name as the events check pairs players, then by minute (D2). Only differences
come out, as text for the log; nothing of the reference is kept.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from football_api.events_check import close
from football_api.ingestion.openfootball.names import PARTICLES, SIMILAR, short_name_matches, similarity, words
from football_api.ingestion.wikipedia import Minute


@dataclass(frozen=True)
class GoalItem:
    """One goal of one side, as either source records it."""

    name: str | None
    minute: Minute | None
    penalty: bool = False
    own_goal: bool = False
    qid: str | None = None


def _spellings(name: str) -> set[str]:
    return {"".join(words(name)), "".join(words(name, umlauts=True))}


def same_name(a: str, b: str) -> bool:
    """Names of one player as the events check would pair them: equal spellings, a shortened
    name, one name's words within the other's, or a close spelling."""
    if _spellings(a) & _spellings(b):
        return True
    if short_name_matches(a, b) or short_name_matches(b, a):
        return True
    if _within(a, b) or _within(b, a):
        return True
    return similarity(a, b) >= SIMILAR


def _within(short: str, full: str) -> bool:
    """Each full word of `short` is a word of `full`, and each initial starts one (`S. Al-Dawsari`,
    `Salem Al-Dawsari`)."""
    ws = [w for w in words(short) if w not in PARTICLES]
    wf = [w for w in words(full) if w not in PARTICLES]
    names = [w for w in ws if len(w) > 1]
    initials = [w for w in ws if len(w) == 1]
    return bool(names) and set(names) <= set(wf) and all(any(w.startswith(i) for w in wf) for i in initials)


def same_player(a: GoalItem, b: GoalItem) -> bool:
    """By Wikidata item when both have one (different items are different players), else by name."""
    if a.qid and b.qid:
        return a.qid == b.qid
    return a.name is not None and b.name is not None and same_name(a.name, b.name)


def _fmt_minute(m: Minute | None) -> str:
    return "?" if m is None else f"{m[0]}+{m[1]}'" if m[1] is not None else f"{m[0]}'"


def _fmt(goal: GoalItem) -> str:
    marks = "".join((" (pen.)" if goal.penalty else "", " (o.g.)" if goal.own_goal else ""))
    return f"{goal.name or '?'} {_fmt_minute(goal.minute)}{marks}"


def compare_side(stored: Sequence[GoalItem], boxed: Sequence[GoalItem], *, penalties: bool) -> list[str]:
    """The differences between one side's stored goals and its box scorers, one text each (D3).
    Without `penalties`, the penalty flag isn't compared."""
    left, right = list(stored), list(boxed)
    diffs: list[str] = []
    passes: tuple[Callable[[GoalItem, GoalItem], bool], ...] = (
        lambda s, b: same_player(s, b) and close(s.minute, b.minute),
        same_player,
        lambda s, b: s.minute is not None and b.minute is not None and close(s.minute, b.minute),
    )
    for test in passes:
        for s in list(left):
            b = next((b for b in right if test(s, b)), None)
            if b is None:
                continue
            left.remove(s)
            right.remove(b)
            if not same_player(s, b):
                diffs.append(f"{_fmt(s)} vs {_fmt(b)}")  # shows both goals' marks: no flag lines
                continue
            if not close(s.minute, b.minute):
                diffs.append(f"{s.name or '?'}: {_fmt_minute(s.minute)} vs {_fmt_minute(b.minute)}")
            if s.own_goal != b.own_goal:
                diffs.append(f"{s.name or '?'} {_fmt_minute(s.minute)}: {'own goal' if s.own_goal else 'not own goal'} vs {'own goal' if b.own_goal else 'not own goal'}")
            elif penalties and s.penalty != b.penalty:
                diffs.append(f"{s.name or '?'} {_fmt_minute(s.minute)}: {'penalty' if s.penalty else 'not penalty'} vs {'penalty' if b.penalty else 'not penalty'}")
    diffs += [f"{_fmt(s)}: only stored" for s in left]
    diffs += [f"{_fmt(b)}: only in wikipedia" for b in right]
    return diffs


def compare_match(
    stored: tuple[Sequence[GoalItem], Sequence[GoalItem]], boxed: tuple[Sequence[GoalItem], Sequence[GoalItem]], *, penalties: bool
) -> tuple[list[str], list[str]]:
    """Each side's differences, home first."""
    return (
        compare_side(stored[0], boxed[0], penalties=penalties),
        compare_side(stored[1], boxed[1], penalties=penalties),
    )

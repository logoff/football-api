"""Goals from openfootball's files converted from OpenLigaDB (`deutschland/openliga/…`), whose goal
lines each give the running score (league-goals-from-openliga):

```
         FC Augsburg              v Borussia Mönchengladbach   4-4 (3-3)
            (0-1  K. Itakura 13'
             …
             4-4  T. Cvancara 90+7' (p))
```
"""

import re
from dataclasses import dataclass
from pathlib import Path

from football_api.domain.enums import Side
from football_api.ingestion.openfootball.text_parser import ParsedGoal, ParsedMatch, parse_text

_LINE_RE = re.compile(r"^\s*(?P<open>\()?\s*(?P<home>\d+)-(?P<away>\d+)\s+(?P<body>.*?)\s*$")
_BODY_RE = re.compile(
    r"^(?P<name>.*?)\s*(?:(?P<min>\d+)(?:\+(?P<add>\d+))?')?\s*(?P<flags>(?:\(\s*(?:p|og)\s*\)\s*)*)$"
)
_UNKNOWN = {"N.N.", "N.N", ""}
# `1-1 aet (1-1, 0-0), 6-5 pen` → openfootball's `1-1 a.e.t. (1-1, 0-0), 6-5 pen.`
_AET_RE = re.compile(r"(?<=\d) aet \(")
_PEN_RE = re.compile(r"(?<=\d) pen\b(?!\.)")


@dataclass(frozen=True)
class GoalLine:
    line_no: int
    home: int  # the running score after this goal
    away: int
    text: str  # scorer, minute and flags: `T. Cvancara 90+7' (p)`


def goal_lines(lines: list[str], match_line: int) -> list[GoalLine] | None:
    """The goal lines under the match on 1-based line `match_line`; None when it has no list."""
    out: list[GoalLine] = []
    for line_no in range(match_line + 1, len(lines) + 1):
        m = _LINE_RE.match(lines[line_no - 1])
        if m is None or (not out and not m.group("open")):
            break
        body = m.group("body")
        closed = body.endswith(")") and body.count("(") < body.count(")")
        out.append(GoalLine(line_no, int(m.group("home")), int(m.group("away")), body[:-1].rstrip() if closed else body))
        if closed:
            break
    return out or None


def goal(line: GoalLine, side: Side) -> ParsedGoal:
    m = _BODY_RE.match(line.text)
    assert m is not None  # every part is optional
    name = m.group("name").strip()
    flags = m.group("flags").replace(" ", "")
    return ParsedGoal(
        side=side,
        name=None if name in _UNKNOWN else name,
        minute=int(m.group("min")) if m.group("min") else None,
        added_minute=int(m.group("add")) if m.group("add") else None,
        is_penalty="(p)" in flags,
        is_own_goal="(og)" in flags,
    )


def adding_up(lines: list[GoalLine], home: int, away: int) -> list[ParsedGoal] | None:
    """The goals of a list whose running score climbs one goal at a time to `home`-`away` (design D2).
    A line that leaves the score as it was is a goal disallowed after it was entered: skipped. Any
    other jump, or a list ending elsewhere, gives None."""
    goals: list[ParsedGoal] = []
    h = a = 0
    for line in lines:
        if (line.home, line.away) == (h, a):
            continue
        if (line.home, line.away) == (h + 1, a):
            side = Side.HOME
        elif (line.home, line.away) == (h, a + 1):
            side = Side.AWAY
        else:
            return None
        goals.append(goal(line, side))
        h, a = line.home, line.away
    return goals if (h, a) == (home, away) else None


def parse_openliga_file(path: Path, *, start_year: int, display_path: str) -> list[tuple[ParsedMatch, list[GoalLine] | None]]:
    """Each match of the file, by day and teams, with its goal lines (None: no list)."""
    text = _PEN_RE.sub(" pen.", _AET_RE.sub(" a.e.t. (", path.read_text(encoding="utf-8")))
    lines = text.splitlines()
    return [(m, goal_lines(lines, m.line_no)) for m in parse_text(text, start_year=start_year, path=display_path)]

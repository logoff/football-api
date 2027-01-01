"""English Wikipedia as a verification reference: the results grid of a league season article.

Reads the *rendered* article (REST `page/html`), because the grid's wikitext lives in
different places from season to season while the `sports results` module always renders
the same square table (design D1). Nothing read here is stored; callers only compare.
"""

import asyncio
import json
from collections import OrderedDict
import re
from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import date
from importlib.metadata import version
from typing import Any, cast
from urllib.parse import quote, unquote, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag
from bs4.element import NavigableString

from football_api.domain.enums import CardKind

USER_AGENT = f"football-api/{version('football-api')} (+https://github.com/logoff/football-api)"
TIMEOUT = 20.0
MAX_RETRY_AFTER = 30.0
TITLES_PER_QUERY = 50
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
PAGE_CACHE_SIZE = 16  # pages kept per client; a season reads at most about a dozen
_SCORE = re.compile(r"^(\d+)\s*[–−-]\s*(\d+)$")
_BOX_SCORE = re.compile(r"^(\d+)\s*[–−-]\s*(\d+)\b")
_BOX_PENS = re.compile(r"\(\s*(\d+)\s*[–−-]\s*(\d+)\s*p\s*\)")
_BOX_AWARDED = re.compile(r"\bawd\.|\bawarded\b", re.I)
_BOX_EXTRA_TIME = re.compile(r"\ba\.?\s?e\.?\s?t\b", re.I)
_HEADING = re.compile(r"^h[2-6]$")


class WikipediaUnavailable(Exception):
    pass


@dataclass(frozen=True)
class GridCell:
    home: str  # article title of the home club
    away: str
    score: tuple[int, int] | None  # None: not played yet, or a placeholder


@dataclass(frozen=True)
class ResultsGrid:
    teams: list[str]
    cells: list[GridCell]


def _link_title(cell: Tag) -> str | None:
    link = cell.find("a", href=True)
    return _title_of(link) if isinstance(link, Tag) else None


def _title_of(link: Tag) -> str | None:
    """The article an `<a>` links: its title, or its relative href."""
    title = link.get("title")
    if isinstance(title, str) and title:
        return title
    href = link.get("href")
    if isinstance(href, str) and href.startswith("./"):
        return unquote(href[2:].split("#", 1)[0]).replace("_", " ")
    return None


def _cells(row: Tag) -> list[Tag]:
    return list(row.find_all(["th", "td"], recursive=False))


def _score(cell: Tag) -> tuple[int, int] | None:
    for note in cell.find_all("sup"):
        note.decompose()
    m = _SCORE.match(cell.get_text(" ", strip=True))
    return (int(m[1]), int(m[2])) if m else None


def _grid(table: Tag) -> ResultsGrid | None:
    rows = list(table.find_all("tr"))
    if len(rows) < 3:
        return None
    columns = [_link_title(c) for c in _cells(rows[0])[1:]]
    if len(columns) < 2 or any(t is None for t in columns):
        return None
    away_titles = cast(list[str], columns)
    body = [(row, _cells(row)) for row in rows[1:]]
    body = [(row, cells) for row, cells in body if cells and _link_title(cells[0])]
    if len(body) != len(away_titles) or any(len(cells) != len(away_titles) + 1 for _, cells in body):
        return None
    grid: list[GridCell] = []
    for _, cells in body:
        home = cast(str, _link_title(cells[0]))
        for away, cell in zip(away_titles, cells[1:], strict=True):
            if away != home:
                grid.append(GridCell(home, away, _score(cell)))
    if not any(c.score for c in grid):
        return None
    return ResultsGrid(teams=away_titles, cells=grid)


Minute = tuple[int, int | None]  # minute, added minute


@dataclass(frozen=True)
class LineupRow:
    """One player of a line-up table (verify-match-events D1): compared, and stored where no German
    template gives the match (lineups-from-english-tables D1)."""

    name: str
    number: int | None  # the shirt number; tables before 1950 have none
    starter: bool
    on: Minute | None = None  # came on (`{{subon}}`); a substitute without it stayed on the bench
    off: Minute | None = None  # went off (`{{suboff}}`)
    cards: tuple[tuple[CardKind, Minute | None], ...] = ()
    article: str | None = None  # the player's article, when the row links it (events-check-by-item D1)
    captain: bool = False  # marked `(c)` (lineups-from-english-tables D1)

    @property
    def played(self) -> bool:
        return self.starter or self.on is not None


@dataclass(frozen=True)
class BoxGoal:
    """One goal of a box's scorer cells, listed under the side it counts for: an own goal under the
    side that benefits, as Wikipedia lists it (scorers-from-match-boxes D1)."""

    home: bool
    name: str | None  # as the box shows it; None for `?` or `Unknown`
    minute: int | None  # None when the box gives none, or only a half (`2T`)
    added_minute: int | None
    penalty: bool
    own_goal: bool
    article: str | None = None  # the scorer's article, when the box links it


@dataclass(frozen=True)
class MatchBox:
    """One match of a cup article: a "Football box collapsible" or a "Football box"."""

    day: date | None
    home: str  # article title of the home club
    away: str
    score: tuple[int, int] | None  # full time including extra time; None for w/o, void, bye, unplayed
    shootout: tuple[int, int] | None = None
    awarded: bool = False
    # The line-up table after the box, home side first; None when there is none.
    lineups: tuple[tuple[LineupRow, ...], tuple[LineupRow, ...]] | None = field(default=None, compare=False)
    extra_time: bool = field(default=False, compare=False)  # the score cell says `a.e.t.`
    # The headings of the sections the box sits in, outermost first: ("First round", "First leg").
    heading: tuple[str, ...] = field(default=(), compare=False)
    # The scorers, home first; None when the box lists none or not as many as the score.
    goals: tuple[BoxGoal, ...] | None = field(default=None, compare=False)


_MONTHS = {m: i for i, m in enumerate(
    ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"), 1
)}
_TEXT_DATE = re.compile(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})\b")
_US_TEXT_DATE = re.compile(r"\b([A-Za-z]+)\s+(\d{1,2}),\s+(\d{4})\b")  # `July 29, 2015`
_ISO_DATE = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")  # `2007-01-30`, written without {{Start date}}


def _box_day(node: Tag | None) -> date | None:
    """The box's date: the hidden ISO `dtstart` when the article uses {{Start date}}, else
    `14 November 2023`, `November 14, 2023` or `2023-11-14`."""
    if node is None:
        return None
    stamp = node.select_one(".dtstart")
    try:
        if stamp:
            return date.fromisoformat(stamp.get_text(strip=True)[:10])
        text = node.get_text(" ", strip=True)
        m = _TEXT_DATE.search(text)
        if m and m[2].lower() in _MONTHS:
            return date(int(m[3]), _MONTHS[m[2].lower()], int(m[1]))
        m = _US_TEXT_DATE.search(text)
        if m and m[1].lower() in _MONTHS:
            return date(int(m[3]), _MONTHS[m[1].lower()], int(m[2]))
        if m := _ISO_DATE.search(text):
            return date(int(m[1]), int(m[2]), int(m[3]))
    except ValueError:
        pass
    return None


def _box_result(cell_text: str, shootout_text: str | None = None) -> tuple[tuple[int, int] | None, tuple[int, int] | None, bool]:
    m = _BOX_SCORE.match(cell_text)
    if m is None:
        return None, None, False
    pens = _BOX_PENS.search(cell_text) or (_BOX_SCORE.match(shootout_text) if shootout_text else None)
    return (int(m[1]), int(m[2])), (int(pens[1]), int(pens[2])) if pens else None, bool(_BOX_AWARDED.search(cell_text))


def _cell_name(cell: Tag) -> str:
    """A team cell's visible name without a `(7)` tier note: `Arsenal`."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", cell.get_text(" ", strip=True)).strip()


def _cell_flag(cell: Tag) -> str | None:
    """The country or federation a cell's flag icon links to: it tells apart two clubs called `Nacional`."""
    link = cell.select_one(".flagicon a[href]")
    return _anchor_title(link) if link is not None else None


# (visible name, flag) → the articles cells showing them link to.
Linked = dict[tuple[str, str | None], set[str]]


def _team_title(cell: Tag, linked: Linked) -> str | None:
    """The club or team a box cell links to, skipping flag icons (a club's flag links to its
    federation, `Croatian Football Federation`). A cell without a link uses the article its visible
    name and flag link to elsewhere on the page, as Wikipedia links a club only on first mention;
    a name that links to more than one article is left unresolved."""
    for link in cell.find_all("a", href=True):
        if not link.get_text(strip=True) or link.find_parent(class_="flagicon"):
            continue
        return _anchor_title(link)
    name = _cell_name(cell)
    titles = linked.get((name, _cell_flag(cell))) or {t for (n, _), ts in linked.items() if n == name for t in ts}
    return next(iter(titles)) if len(titles) == 1 else None


def _anchor_title(link: Tag) -> str | None:
    title = link.get("title")
    if isinstance(title, str) and title:
        return title
    href = link.get("href")
    if isinstance(href, str) and href.startswith("./"):
        return unquote(href[2:].split("#", 1)[0]).replace("_", " ")
    return None


def _collapsible_box(table: Tag, linked: Linked) -> MatchBox | None:
    row = table.find("tr")
    cells: list[Tag] = list(row.find_all("td", recursive=False)) if isinstance(row, Tag) else []
    if len(cells) < 4:
        return None
    home, away = _team_title(cells[1], linked), _team_title(cells[3], linked)
    if home is None or away is None:
        return None
    text = cells[2].get_text(" ", strip=True)
    score, shootout, awarded = _box_result(text)
    return MatchBox(_box_day(cells[0]), home, away, score, shootout, awarded, extra_time=bool(_BOX_EXTRA_TIME.search(text)))


_GOAL_MINUTE = re.compile(r"^(\d+)(?:\s*\+\s*(\d+)?)?\s*['′]")
_PENALTY = re.compile(r"\bpen\b", re.I)
_OWN_GOAL = re.compile(r"\bo\.?\s?g\b", re.I)
_UNKNOWN_SCORER = re.compile(r"^(?:\?+|unknown)$", re.I)
_NAME_EDGE = " \t\n\u00a0,;:()'′+*•–-0123456789"


_GOLDEN = re.compile(r"^(?:golden|silver)(?: own)? goal$", re.I)


def _golden_icon(tag: Tag) -> bool:
    """A golden or silver goal's icon, `<span><span title="Golden goal">`: it isn't a `fb-goal`."""
    inner = [c for c in tag.children if isinstance(c, Tag)]
    for t in [tag, *inner[:1]] if len(inner) == 1 else [tag]:
        if _GOLDEN.match(str(t.get("title", ""))):
            return True
    return False


@dataclass
class _ScorerLine:
    texts: list[str] = field(default_factory=lambda: list[str]())
    link: Tag | None = None
    goals: list[str] = field(default_factory=lambda: list[str]())  # each goal icon's minutes: `25', 65'`
    after_icon: bool = False  # the text that follows a golden goal icon is its minute


def _scorer_lines(cell: Tag) -> list[_ScorerLine]:
    """A scorer cell's lines (`<br>`, list items): each a scorer's name and their goal icons, a
    golden or silver goal's icon followed by its minute. Card icons, with their minutes, are left
    out (scorers-from-match-boxes D1)."""
    lines = [_ScorerLine()]

    def text(value: str) -> None:
        line = lines[-1]
        if line.after_icon:
            line.goals[-1] += value
        else:
            line.texts.append(value)

    def walk(node: Tag) -> None:
        for child in node.children:
            if isinstance(child, NavigableString):
                text(str(child))
            elif isinstance(child, Tag):
                classes = child.get_attribute_list("class")
                if child.name == "br":
                    lines.append(_ScorerLine())
                elif "fb-goal" in classes:
                    lines[-1].goals.append(child.get_text("", strip=True))
                    lines[-1].after_icon = False
                elif _golden_icon(child):
                    lines[-1].goals.append("")
                    lines[-1].after_icon = True
                elif child.name == "img" or "flagicon" in classes:
                    continue
                elif child.select_one("a.mw-file-description") is not None and child.select_one(".fb-goal") is None:
                    continue  # a card or substitution
                elif child.name == "a":
                    lines[-1].link = lines[-1].link or child
                    text(child.get_text())
                else:
                    block = child.name in ("li", "p", "div", "ul", "ol")
                    if block:
                        lines.append(_ScorerLine())
                    walk(child)
                    if block:
                        lines.append(_ScorerLine())

    walk(cell)
    return [line for line in lines if line.goals]


def _scorer_goals(cell: Tag, home: bool) -> list[BoxGoal]:
    """The goals of one side's scorer cell: a goal icon followed by `25', 65'`, `45+2' (pen.)`,
    `17' (o.g.)`, `(2T)` or nothing at all, each comma-separated item one goal."""
    out: list[BoxGoal] = []
    for line in _scorer_lines(cell):
        shown = line.link.get_text() if line.link is not None else "".join(line.texts)
        name = " ".join(shown.strip(_NAME_EDGE).split()) or None
        article = _anchor_title(line.link) if line.link is not None else None
        if name is not None and _UNKNOWN_SCORER.match(name):
            name = None
        for minutes in line.goals:
            for item in minutes.strip(" ,").split(","):
                m = _GOAL_MINUTE.match(item.strip())
                out.append(BoxGoal(
                    home, name, int(m[1]) if m else None, int(m[2]) if m and m[2] else None,
                    bool(_PENALTY.search(item)), bool(_OWN_GOAL.search(item)), article,
                ))
    return out


def _box_goals(box: Tag, score: tuple[int, int] | None, awarded: bool) -> tuple[BoxGoal, ...] | None:
    """The box's goals when its scorer cells list as many for each side as the score; a goalless
    draw lists none. An awarded score isn't goals, so it has none (scorers-from-match-boxes D1)."""
    if score is None or awarded:
        return None
    if score == (0, 0):
        return ()
    home_cell, away_cell = box.select_one(".fhgoal"), box.select_one(".fagoal")
    if home_cell is None or away_cell is None:
        return None
    home, away = _scorer_goals(home_cell, True), _scorer_goals(away_cell, False)
    return tuple(home + away) if (len(home), len(away)) == score else None


def _football_box(box: Tag, linked: Linked) -> MatchBox | None:
    table = box.select_one("table.fevent")
    home_cell, score_cell, away_cell = (box.select_one(c) for c in (".fhome", ".fscore", ".faway"))
    if table is None or home_cell is None or score_cell is None or away_cell is None:
        return None
    home, away = _team_title(home_cell, linked), _team_title(away_cell, linked)
    if home is None or away is None:
        return None
    shootout_text = None
    rows = table.find_all("tr")
    for i, tr in enumerate(rows[:-1]):
        if tr.get_text(strip=True).lower().startswith("penalties"):
            middle = _cells(rows[i + 1])
            shootout_text = middle[1].get_text(" ", strip=True) if len(middle) == 3 else None
    text = score_cell.get_text(" ", strip=True)
    score, shootout, awarded = _box_result(text, shootout_text)
    return MatchBox(
        _box_day(box), home, away, score, shootout, awarded,
        extra_time=bool(_BOX_EXTRA_TIME.search(text)), goals=_box_goals(box, score, awarded),
    )


def _heading(node: Tag) -> tuple[str, ...]:
    """The headings of the `<section>`s enclosing `node`, outermost first. Parsoid opens each section
    with its heading, bare or inside a `div.mw-heading`."""
    out: list[str] = []
    for section in node.find_parents("section"):
        first = section.find(_HEADING, recursive=False)
        if first is None and isinstance(wrap := section.find("div", class_="mw-heading", recursive=False), Tag):
            first = wrap.find(_HEADING)
        if isinstance(first, Tag):
            out.append(first.get_text(" ", strip=True))
    return tuple(reversed(out))


_MINUTE = re.compile(r"^\s*(\d+)(?:\s*\+\s*(\d+))?")
_CAPTAIN = re.compile(r"\(\s*c\s*\)", re.I)
_CARD_TEMPLATES = {"yel", "sent off", "sentoff", "sent-off"}
_SUB_TEMPLATES = {"suboff", "subon"}


def _minute(wikitext: str | None) -> Minute | None:
    m = _MINUTE.match(wikitext or "")
    return (int(m[1]), int(m[2]) if m[2] else None) if m else None


def _obj(value: object) -> dict[str, Any]:
    return cast(dict[str, Any], value) if isinstance(value, dict) else {}


def _templates(row: Tag) -> list[tuple[str, dict[str, str], str | None]]:
    """The templates rendered in a row, from Parsoid's `data-mw`: (name, parameters, `about` id)."""
    return [t for el in row.select("[data-mw]") for t in _templates_of(el)]


def _row_cards(templates: list[tuple[str, dict[str, str], str | None]]) -> list[tuple[CardKind, Minute | None]]:
    """`{{yel|15}}` is a booking. `{{sent off|N|…}}` is a dismissal after N yellow cards, their
    minutes first and the dismissal's last: `{{sent off|0|80}}` a red card, `{{sent off|2|54|74}}`
    a second yellow at 74 after a booking at 54, `{{sent off|1|30|80}}` a booking and a red."""
    cards: list[tuple[CardKind, Minute | None]] = []
    for name, params, _ in templates:
        if name == "yel":
            cards.append((CardKind.YELLOW, _minute(params.get("1"))))
        elif name in _CARD_TEMPLATES:
            yellows = params.get("1", "0").strip()
            if yellows == "2":
                cards += [(CardKind.YELLOW, _minute(params.get("2"))), (CardKind.SECOND_YELLOW, _minute(params.get("3")))]
            elif yellows == "1":
                cards += [(CardKind.YELLOW, _minute(params.get("2"))), (CardKind.RED, _minute(params.get("3")))]
            else:
                cards.append((CardKind.RED, _minute(params.get("2"))))
    return cards


def _text_outside(cell: Tag, abouts: set[str]) -> str:
    """A cell's text without the output of the given templates (a booking's `15'`)."""
    parts: list[str] = []
    for text in cell.find_all(string=True):
        assert isinstance(text, NavigableString)
        if not any(isinstance(p.get("about"), str) and p.get("about") in abouts for p in text.parents if p is not cell):
            parts.append(str(text))
    return " ".join(" ".join(parts).split())


def lineup_articles(boxes: Iterable[MatchBox]) -> set[str]:
    """The player articles the boxes' line-up tables link (events-check-by-item D1)."""
    return {r.article for b in boxes for side in b.lineups or () for r in side if r.article}


def _player_article(cell: Tag, abouts: set[str]) -> str | None:
    """The article the player cell's name links, outside the cards' and substitutions' templates
    and the flag icons; None for a red link or a cell without one."""
    for link in cell.find_all("a"):
        if any(isinstance(p.get("about"), str) and p.get("about") in abouts for p in link.parents if p is not cell):
            continue
        if link.find("img") is not None:  # a flag icon links its country
            continue
        href = link.get("href")
        if isinstance(href, str) and "redlink=1" in href:
            return None
        if (title := _title_of(link)) is not None:
            return title
    return None


def _side_lineup(table: Tag) -> tuple[LineupRow, ...]:
    """A side table: `position | number | player | cards | substitution` rows (no number before
    1950), then a `Substitutions:` header and the substitutes, then `Manager:`."""
    rows: list[LineupRow] = []
    starters = True
    body = table.find("tbody", recursive=False)
    for tr in (body or table).find_all("tr", recursive=False):
        heading = tr.get_text(" ", strip=True).lower()
        if heading.startswith(("substitut", "subs")):
            starters = False
            continue
        if heading.startswith(("manager", "coach", "head coach")):
            break
        cells: list[Tag] = list(tr.find_all("td", recursive=False))
        if len(cells) < 2:
            continue
        templates = _templates(tr)
        abouts = {a for n, _, a in templates if a and (n in _CARD_TEMPLATES or n in _SUB_TEMPLATES)}
        number: int | None = None
        name = ""
        article: str | None = None
        captain = False
        for cell in cells[1:]:
            text = _text_outside(cell, abouts)
            if text.isdigit() and number is None and not name:
                number = int(text)
            elif text:
                captain = _CAPTAIN.search(text) is not None
                name = _CAPTAIN.sub("", text).strip()
                article = _player_article(cell, abouts)
                break
        if not re.search(r"[^\W\d_]", name):  # `—`: a card for someone not on the pitch
            continue
        subs = {n: _minute(p.get("1")) for n, p, _ in templates if n in _SUB_TEMPLATES}
        rows.append(
            LineupRow(name, number, starters, subs.get("subon"), subs.get("suboff"), tuple(_row_cards(templates)), article, captain)
        )
    return tuple(rows)


def _is_gk_row(cell: Tag) -> bool:
    return cell.get_text(strip=True) == "GK"


def _lineups_after(node: Tag, stop: Tag | None) -> tuple[tuple[LineupRow, ...], tuple[LineupRow, ...]] | None:
    """The line-up table that follows a match box, before the next box: the first table holding two
    side tables with a `GK` row."""
    table = node
    while (table := table.find_next("table")) is not None:
        if stop is not None and (table is stop or stop in table.parents):
            return None
        if node in table.parents:
            continue
        if table.find_parent(class_="footballbox") is not None:
            return None
        # The innermost tables holding a `GK` row: some pages wrap a side table in another one.
        sides = [t for t in table.find_all("table") if any(_is_gk_row(td) and td.find_parent("table") is t for td in t.find_all("td"))]
        if len(sides) >= 2:
            home, away = _side_lineup(sides[0]), _side_lineup(sides[1])
            return (home, away) if home and away else None
    return None


def parse_match_boxes(html: str) -> list[MatchBox]:
    """Every match box in a cup article, in page order, with the line-up table that follows it."""
    soup = BeautifulSoup(html, "html.parser")
    for note in soup.find_all("sup"):
        note.decompose()
    nodes = soup.select("table.tmpl-football-box-collapsible, div.footballbox")
    linked: Linked = {}  # from the cells that do link
    for node in nodes:
        cells = node.select(".fhome, .faway") if node.name == "div" else node.select("td.vcard")
        for cell in cells:
            title = _team_title(cell, {})
            if title:
                linked.setdefault((_cell_name(cell), _cell_flag(cell)), set()).add(title)
    boxes: list[MatchBox] = []
    for i, node in enumerate(nodes):
        box = _collapsible_box(node, linked) if node.name == "table" else _football_box(node, linked)
        if box is not None:
            if node.name == "div":
                box = replace(box, lineups=_lineups_after(node, nodes[i + 1] if i + 1 < len(nodes) else None))
            boxes.append(replace(box, heading=_heading(node)))
    return boxes


# Results table columns (domestic-cup-history-from-wikipedia D1): header text → role.
_TABLE_COLUMNS = {
    "home team": "home", "home": "home", "team 1": "home", "home club": "home",
    "away team": "away", "away": "away", "team 2": "away", "away club": "away",
    "score": "score", "result": "score",
    "1st leg": "leg1", "first leg": "leg1",
    "2nd leg": "leg2", "second leg": "leg2",
    "date": "date",
    "tie no": "tie", "tie": "tie", "no.": "tie", "match": "tie",
}


def _table_roles(header: list[Tag]) -> dict[str, int]:
    roles: dict[str, int] = {}
    for i, cell in enumerate(header):
        text = re.sub(r"\s+", " ", cell.get_text(" ", strip=True)).strip().lower()
        if (role := _TABLE_COLUMNS.get(text)) is not None:
            roles.setdefault(role, i)
    return roles


def _flipped(score: tuple[int, int] | None) -> tuple[int, int] | None:
    return (score[1], score[0]) if score else None


def parse_result_tables(html: str) -> list[MatchBox]:
    """The matches of a cup article's results tables, in page order (domestic-cup-history-from-wikipedia D1):
    `Home team | Score | Away team` rows (with `Replay` rows and a `Date` column), and `Team 1 | Agg. |
    Team 2 | 1st leg | 2nd leg` rows, two matches each, the first at `Team 1`'s ground. Rows without a
    linked club on both sides, or without a score, are left out."""
    soup = BeautifulSoup(html, "html.parser")
    for note in soup.find_all("sup"):
        note.decompose()
    out: list[MatchBox] = []
    for table in soup.select("table.wikitable"):
        rows: list[Tag] = list(table.find_all("tr"))
        if not rows:
            continue
        roles = _table_roles(list(rows[0].find_all(["th", "td"], recursive=False)))
        legs = "leg1" in roles and "leg2" in roles
        if "home" not in roles or "away" not in roles or not ("score" in roles or legs):
            continue
        heading = _heading(table)
        for tr in rows[1:]:
            cells: list[Tag] = list(tr.find_all(["td", "th"], recursive=False))
            if len(cells) <= max(roles.values()):
                continue
            home, away = _team_title(cells[roles["home"]], {}), _team_title(cells[roles["away"]], {})
            if home is None or away is None:
                continue
            if legs:
                for column, sides in (("leg1", (home, away)), ("leg2", (away, home))):
                    text = cells[roles[column]].get_text(" ", strip=True)
                    score, shootout, awarded = _box_result(text)
                    if score is None:
                        continue
                    if column == "leg2":  # written from Team 1's side
                        score, shootout = _flipped(score), _flipped(shootout)
                    extra = bool(_BOX_EXTRA_TIME.search(text))
                    out.append(MatchBox(None, *sides, score, shootout, awarded, extra_time=extra, heading=heading))
                continue
            text = cells[roles["score"]].get_text(" ", strip=True)
            score, shootout, awarded = _box_result(text)
            if score is None:
                continue
            day = _box_day(cells[roles["date"]]) if "date" in roles else None
            extra = bool(_BOX_EXTRA_TIME.search(text))
            out.append(MatchBox(day, home, away, score, shootout, awarded, extra_time=extra, heading=heading))
    return out


# Sub-articles a season article links that hold no reference matches for us (design D1). Qualifying
# sub-articles are read only for seasons that store qualifying matches (`… qualifying stages`);
# `UEFA Euro 2024 qualifying` or `2026 FIFA World Cup qualification` are other tournaments.
_QUALIFYING = re.compile(r"qualif", re.I)
_SKIP_SUBARTICLE = re.compile(
    r"qualification|squad|femenin|futsal|\bbids?\b|statistic|broadcast|official|controvers|seeding|ceremon|disciplin|record"
    # Another competition or sport whose title extends this one's: `1960–61 European Cup Winners' Cup`,
    # `1956–57 European Cup (handball)`.
    r"|winners'? cup|\(",
    re.I,
)


def page_title(html: str) -> str | None:
    title = BeautifulSoup(html, "html.parser").find("title")
    return title.get_text(strip=True) if isinstance(title, Tag) else None


def parse_subarticle_titles(html: str, title: str, *, qualifying: bool = False) -> list[str]:
    """Linked articles whose titles extend the season article's own (`… Group A`, `… knockout phase`),
    minus qualifying, squads, other editions and non-match topics; in link order, no duplicates."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[str] = []
    for link in soup.select("a[href]"):
        href = link.get("href")
        if not isinstance(href, str) or not href.startswith("./"):
            continue
        if "redlink=1" in href:  # an article that doesn't exist
            continue
        target = unquote(href[2:].split("#", 1)[0]).replace("_", " ")
        suffix = target[len(title) :]
        if not target.startswith(title + " ") or _SKIP_SUBARTICLE.search(suffix) or target in out:
            continue
        if qualifying or not _QUALIFYING.search(suffix):
            out.append(target)
    return out


@dataclass(frozen=True)
class StandingsLine:
    """One row of a Wikipedia standings table. Compared, never stored (verify-standings D2)."""

    position: int
    team: str  # the linked article's title
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    points: int


StandingsTable = list[StandingsLine]

# Header text → field; tables name columns slightly differently across eras.
_STANDINGS_COLUMNS = {
    "pos": "position", "team": "team", "pld": "played", "p": "played", "gp": "played", "mp": "played",
    "w": "won", "d": "drawn", "l": "lost", "gf": "goals_for", "f": "goals_for", "ga": "goals_against",
    "a": "goals_against", "pts": "points",
}  # fmt: skip
# The same for other Wikipedias' tables (check-wikipedia-tables D1): their letters mean other things
# (Italian `P` is lost and `G` played, Portuguese `D` lost), so each wiki has its own map.
_LOCAL_STANDINGS_COLUMNS = {
    "it": {
        "pos": "position", "squadra": "team", "pt": "points", "punti": "points", "g": "played", "v": "won", "n": "drawn",
        "p": "lost", "gf": "goals_for", "gs": "goals_against",
    },
    "pt": {
        "pos": "position", "equipa": "team", "equipe": "team", "clube": "team", "time": "team", "pts": "points", "pg": "points",
        "j": "played", "v": "won", "e": "drawn", "d": "lost", "gm": "goals_for", "gp": "goals_for", "gs": "goals_against",
        "gc": "goals_against",
    },
    "es": {
        "pos": "position", "equipo": "team", "club": "team", "pts": "points", "pj": "played", "pg": "won", "pe": "drawn",
        "pp": "lost", "gf": "goals_for", "gc": "goals_against",
    },
}  # fmt: skip
_INT = re.compile(r"^[−-]?\d+")


def _header_key(cell: Tag) -> str:
    # `Team v t e`: the navbox links after the header word don't count.
    words = cell.get_text(" ", strip=True).split()
    return words[0].lower().rstrip(".") if words else ""


def parse_standings(html: str, wiki: str = "en") -> list[StandingsTable]:
    """Every standings table in an article: tables whose header names `Team`, `Pld` and `Pts`, or
    their equivalents in another Wikipedia's language. Older tables have no `Pos` column; their row
    order is the position."""
    columns = _LOCAL_STANDINGS_COLUMNS.get(wiki, _STANDINGS_COLUMNS)
    soup = BeautifulSoup(html, "html.parser")
    for note in soup.find_all("sup"):
        note.decompose()
    tables: list[StandingsTable] = []
    for table in soup.select("table"):
        rows = [tr for tr in table.find_all("tr") if tr.find_parent("table") is table]
        if not rows:
            continue
        header = [columns.get(_header_key(c)) for c in _cells(rows[0])]
        if not {"team", "played", "points"} <= set(header):
            continue
        lines: StandingsTable = []
        for tr in rows[1:]:
            cells = _cells(tr)
            if len(cells) < len([h for h in header if h]):
                continue
            values: dict[str, object] = {}
            for field, cell in zip(header, cells, strict=False):
                if field == "team":
                    values["team"] = _team_title(cell, {})
                elif field:
                    m = _INT.match(cell.get_text(" ", strip=True).replace("−", "-"))
                    values[field] = int(m[0].replace("−", "-")) if m else None
            if "position" not in header:
                values["position"] = len(lines) + 1
            if values.get("team") is None or any(values.get(f) is None for f in ("position", "played", "points")):
                continue
            lines.append(
                StandingsLine(
                    position=cast(int, values["position"]),
                    team=cast(str, values["team"]),
                    played=cast(int, values["played"]),
                    won=cast(int, values.get("won") or 0),
                    drawn=cast(int, values.get("drawn") or 0),
                    lost=cast(int, values.get("lost") or 0),
                    goals_for=cast(int, values.get("goals_for") or 0),
                    goals_against=cast(int, values.get("goals_against") or 0),
                    points=cast(int, values["points"]),
                )
            )
        if lines:
            tables.append(lines)
    return tables


def merge_standings(groups: Iterable[list[StandingsTable]]) -> list[StandingsTable]:
    """Tables by set of teams, first seen first: a group table in the season article and in its
    group sub-article counts once."""
    seen: set[frozenset[str]] = set()
    out: list[StandingsTable] = []
    for tables in groups:
        for table in tables:
            key = frozenset(line.team for line in table)
            if key not in seen:
                seen.add(key)
                out.append(table)
    return out


def _detail(box: MatchBox) -> int:
    """How much a box's line-up table records: -1 without one, else its cards and substitutions."""
    if box.lineups is None:
        return -1
    return sum(len(r.cards) + (r.on is not None) + (r.off is not None) for side in box.lineups for r in side)


def merge_boxes(groups: Iterable[list[MatchBox]]) -> list[MatchBox]:
    """One box per (date, home, away): the season article first, then sub-articles (design D2).
    The line-ups come from the copy that records the most (verify-match-events D1): a knockout
    stage article can repeat the final's line-ups without its cards, which the final's own
    article has. The scorers come from the first copy that lists them (scorers-from-match-boxes D1):
    a season article's collapsible box has none."""
    seen: dict[tuple[date | None, str, str], int] = {}
    out: list[MatchBox] = []
    for boxes in groups:
        for box in boxes:
            key = (box.day, box.home, box.away)
            if key not in seen:
                seen[key] = len(out)
                out.append(box)
                continue
            if _detail(box) > _detail(out[seen[key]]):
                out[seen[key]] = replace(out[seen[key]], lineups=box.lineups)
            if out[seen[key]].goals is None and box.goals is not None and box.score == out[seen[key]].score:
                out[seen[key]] = replace(out[seen[key]], goals=box.goals)
    return out


@dataclass(frozen=True)
class SeasonGridCell:
    row: int  # 0-based; the row's club plays at home
    column: int  # 0-based; the column's club plays away
    text: str  # as written: a score, or empty for a match without a result
    score: tuple[int, int] | None


@dataclass(frozen=True)
class SeasonGrid:
    """A results grid read as a season's source (la-liga-history-from-wikipedia D4): rows and columns
    pair by position, since a row may link an older article name than its column."""

    heading: tuple[str, ...]
    rows: list[str]  # club article titles, in row order
    columns: list[str]
    row_names: list[str]  # the names the row headers show, such as `Fortuna '54` (eredivisie-and-primeira-liga D3)
    cells: list[SeasonGridCell]  # every cell off the diagonal, row by row


def _season_grid(table: Tag, unlinked: bool = False) -> SeasonGrid | None:
    rows = list(table.find_all("tr"))
    if len(rows) < 3:
        return None
    if unlinked:  # headers may be abbreviations and rows plain names (local-wikipedia-sources D4)
        columns: list[str | None] = [_named_link(c) or "" for c in _cells(rows[0])[1:]]
        body = [cells for cells in (_cells(row) for row in rows[1:]) if cells and _text(cells[0])]
    else:
        columns = [_link_title(c) for c in _cells(rows[0])[1:]]
        body = [cells for cells in (_cells(row) for row in rows[1:]) if cells and _link_title(cells[0])]
    if len(columns) < 2 or any(t is None for t in columns):
        return None
    if len(body) != len(columns) or any(len(cells) != len(columns) + 1 for cells in body):
        return None
    cells: list[SeasonGridCell] = []
    for i, row in enumerate(body):
        for j, cell in enumerate(row[1:]):
            if i != j:
                score = _score(cell)  # drops footnote markers first
                cells.append(SeasonGridCell(i, j, cell.get_text(" ", strip=True), score))
    if not any(c.score for c in cells):
        return None
    if unlinked:
        return SeasonGrid(_heading(table), [_named_link(r[0]) or "" for r in body], cast(list[str], columns), [_text(r[0]) for r in body], cells)
    titles = [cast(str, _link_title(r[0])) for r in body]
    return SeasonGrid(_heading(table), titles, cast(list[str], columns), [_row_name(r[0]) for r in body], cells)


def _row_name(cell: Tag) -> str:
    """The name a row header shows: its link's text."""
    link = cell.find("a", href=True)
    return (link if isinstance(link, Tag) else cell).get_text(" ", strip=True)


def parse_season_grids(html: str, unlinked: bool = False) -> list[SeasonGrid]:
    """Every square team-by-team results table in the page, in page order, with its headings.
    `unlinked` also reads grids whose rows show plain names and whose columns show abbreviations:
    a row's title is then a link in it whose text is the row's name, or empty (local-wikipedia-sources D4)."""
    soup = BeautifulSoup(html, "html.parser")
    return [g for g in (_season_grid(table, unlinked) for table in soup.find_all("table")) if g]


def _text(cell: Tag) -> str:
    """A cell's text without footnote markers, whitespace collapsed."""
    copy = BeautifulSoup(str(cell), "html.parser")
    for note in copy.find_all("sup"):
        note.decompose()
    return " ".join(copy.get_text(" ", strip=True).split())


def _named_link(cell: Tag) -> str | None:
    """The title of a link in `cell` whose text is the cell's text: the club the cell names, not a
    flag or a note beside it."""
    name = _text(cell)
    for link in cell.find_all("a", href=True):
        if " ".join(link.get_text(" ", strip=True).split()) == name:
            return _title_of(link)
    return None


@dataclass(frozen=True)
class ListClub:
    name: str  # as the cell shows it
    title: str | None  # a link in the cell whose text is the name


@dataclass(frozen=True)
class ListMatch:
    """A row of a match list (local-wikipedia-sources D3): one table per round, with home, result
    and away columns, and often a date and a time."""

    heading: tuple[str, ...]
    caption: str  # the full-width row above it, such as `Fecha 7`; empty if none
    home: ListClub
    away: ListClub
    result: str  # as written, notes dropped
    score: tuple[int, int] | None
    date: str | None  # None: the table has no date column
    time: str | None


LIST_HOME = {"local", "equipo local", "mandante", "time da casa"}
LIST_AWAY = {"visitante", "equipo visitante", "visitantes"}
LIST_DATE = {"fecha", "día", "dia", "data"}
LIST_TIME = {"hora", "horario", "horário"}
_BYE = re.compile(r"^(?:libre|folga)\b", re.I)  # a club without a match that round
# `2:3`, read as a score only in a list with a time column of its own, so a kickoff written in the
# result cell of a match not yet played is never taken for one (dates-for-older-top-flights D2).
_COLON_SCORE = re.compile(r"^(\d{1,2}):(\d{1,2})$")


def _expand(table: Tag) -> list[list[Tag]]:
    """The table's rows with merged cells repeated in every position they cover."""
    out: list[list[Tag]] = []
    pending: dict[int, tuple[Tag, int]] = {}  # column → (cell, rows it still covers)
    for tr in table.find_all("tr"):
        if tr.find_parent("table") is not table:
            continue
        cells = _cells(tr)
        if not cells:  # an empty row Parsoid leaves (`mw-empty-elt`) takes no merged cell
            continue
        row: list[Tag] = []
        i = col = 0
        while i < len(cells) or col in pending:
            if col in pending:
                cell, left = pending.pop(col)
                row.append(cell)
                if left > 1:
                    pending[col] = (cell, left - 1)
                col += 1
                continue
            cell = cells[i]
            i += 1
            span, down = _span(cell, "colspan"), _span(cell, "rowspan")
            for _ in range(span):
                row.append(cell)
                if down > 1:
                    pending[col] = (cell, down - 1)
                col += 1
        out.append(row)
    return out


def _span(cell: Tag, attr: str) -> int:
    value = cell.get(attr)
    digits = re.sub(r"\D", "", value) if isinstance(value, str) else ""
    return max(int(digits), 1) if digits else 1


def parse_match_lists(html: str) -> list[ListMatch]:
    """Every row of every match list in the page, in page order."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[ListMatch] = []
    for table in soup.find_all("table"):
        if table.find("table"):
            continue
        caption_tag = table.find("caption")
        caption = _text(caption_tag) if isinstance(caption_tag, Tag) else ""
        columns: dict[str, int] | None = None
        width = 0
        for row in _expand(table):
            if not row:
                continue
            if all(c is row[0] for c in row):  # a full-width row: the round, or a bye
                text = _text(row[0])
                if text and not _BYE.match(text):
                    caption = text
                continue
            heads = [_text(c).lower() for c in row]
            home = next((i for i, h in enumerate(heads) if h in LIST_HOME), None)
            away = next((i for i, h in enumerate(heads) if h in LIST_AWAY), None)
            if home is not None and away is not None and home < away:
                columns = {"home": home, "away": away}
                columns |= {k: i for k, names in (("date", LIST_DATE), ("time", LIST_TIME)) for i, h in enumerate(heads) if h in names}
                width = len(row)
                continue
            if columns is None or len(row) != width:
                continue
            h, a = row[columns["home"]], row[columns["away"]]
            between = row[columns["home"] + 1 : columns["away"]]
            if h is a or not between:
                continue
            result = _text(between[0])
            date_col, time_col = columns.get("date"), columns.get("time")
            score = _SCORE.match(result) or (_COLON_SCORE.match(result) if time_col is not None else None)
            out.append(
                ListMatch(
                    _heading(table), caption,
                    ListClub(_text(h), _named_link(h)), ListClub(_text(a), _named_link(a)),
                    result, (int(score[1]), int(score[2])) if score else None,
                    _text(row[date_col]) if date_col is not None else None,
                    _text(row[time_col]) if time_col is not None else None,
                )
            )
    return out


@dataclass(frozen=True)
class PairedRow:
    """A row of a paired matchday table (serie-a-from-italian-wikipedia D1): a fixture with both legs."""

    heading: tuple[str, ...]
    first_matchday: int
    return_matchday: int
    first_date: str
    first_result: str  # as written, notes dropped
    fixture: str  # `Home-Away`, unlinked
    return_result: str  # written from the fixture's first club's side
    return_date: str


_ANDATA = re.compile(r"^andata \((\d+)ª\)$", re.I)
_RITORNO = re.compile(r"^ritorno \((\d+)ª\)$", re.I)
_RIPOSA = re.compile(r"^riposa\b", re.I)  # a club without a match that matchday


def parse_paired_lists(html: str) -> list[PairedRow]:
    """Every row of every paired matchday table in the page, in page order."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[PairedRow] = []
    for table in soup.find_all("table"):
        if table.find("table"):
            continue
        rows = _expand(table)
        if not rows or len(rows[0]) != 5:
            continue
        first, ret = _ANDATA.match(_text(rows[0][0])), _RITORNO.match(_text(rows[0][3]))
        if not (first and ret):
            continue
        for link in table.select('a[title^="Template:"]'):  # a template the wiki lacks, shown as its name
            link.decompose()
        for row in rows[1:]:
            texts = [_text(c) for c in row]
            if all(c is row[0] for c in row) or not any(texts) or any(_RIPOSA.match(t) for t in texts):
                continue
            if len(texts) > 5 and not any(texts[5:]):  # a merged cell's empty tail
                texts = texts[:5]
            if len(texts) == 4 and _SCORE.match(texts[1]) and _SCORE.match(texts[3]):  # no return date
                texts.append("")
            if len(texts) != 5:
                raise ValueError(f"matchday {first[1]}: row {' | '.join(texts)!r} isn't date, score, fixture, score, date")
            out.append(PairedRow(_heading(table), int(first[1]), int(ret[1]), *texts))
    return out


def score_of(text: str) -> tuple[int, int] | None:
    m = _SCORE.match(text)
    return (int(m[1]), int(m[2])) if m else None


def page_links(html: str) -> dict[str, set[str]]:
    """Link text → the article titles links with that text point to, across the page: how a plain
    club name resolves (local-wikipedia-sources D4)."""
    soup = BeautifulSoup(html, "html.parser")
    out: dict[str, set[str]] = {}
    for link in soup.find_all("a", href=True):
        if text := " ".join(link.get_text(" ", strip=True).split()):
            if title := _title_of(link):
                out.setdefault(text, set()).add(title)
    return out


def parse_results_grid(html: str) -> ResultsGrid | None:
    """The first square team-by-team results table in the page, or None if there is none."""
    soup = BeautifulSoup(html, "html.parser")
    for table in soup.find_all("table"):
        if grid := _grid(table):
            return grid
    return None


class WikipediaClient:
    """Polite access: project User-Agent, short timeouts, one retry on 429/5xx (design D6)."""

    def __init__(
        self,
        *,
        rest: str,
        api: str,
        transport: httpx.AsyncBaseTransport | None = None,
        sleep: Callable[[float], Any] = asyncio.sleep,
    ) -> None:
        self._rest, self._api, self._sleep = rest.rstrip("/"), api, sleep
        # Recent pages only: a season's match boxes and standings read the same articles one after
        # the other. Keeping every page of a run (about a thousand) ran the nightly job out of memory.
        self._pages: OrderedDict[str, tuple[str, int | None]] = OrderedDict()  # title → (html, revision)
        self._recording: dict[str, int] | None = None
        self._client = httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, transport=transport, follow_redirects=True
        )

    async def __aenter__(self) -> "WikipediaClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._client.aclose()

    async def _get(self, url: str, params: dict[str, str] | None = None) -> httpx.Response:
        for attempt in (1, 2):
            try:
                resp = await self._client.get(url, params=params)
            except httpx.TransportError as exc:
                raise WikipediaUnavailable(f"{url}: {exc or type(exc).__name__}") from exc
            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt == 1:
                    try:
                        delay = float(resp.headers.get("Retry-After", "5"))
                    except ValueError:
                        delay = 5.0
                    await self._sleep(min(max(delay, 0.0), MAX_RETRY_AFTER))
                    continue
                raise WikipediaUnavailable(f"{url}: HTTP {resp.status_code}")
            return resp
        raise AssertionError("unreachable")

    @contextmanager
    def record_pages(self) -> Generator[dict[str, int]]:
        """Collect the title and revision ID of every page read inside the block, cached or not."""
        self._recording = {}
        try:
            yield self._recording
        finally:
            self._recording = None

    async def _page_html(self, title: str) -> str:
        if title in self._pages:
            self._pages.move_to_end(title)
            html, revision = self._pages[title]
        else:
            resp = await self._get(f"{self._rest}/page/html/{quote(title.replace(' ', '_'), safe='')}")
            if resp.status_code != 200:
                raise WikipediaUnavailable(f"{title}: HTTP {resp.status_code}")
            # The REST API names the revision it rendered, the action API's `lastrevid`.
            header = resp.headers.get("content-revision-id", "")
            html, revision = resp.text, int(header) if header.isdigit() else None
            self._pages[title] = (html, revision)
            while len(self._pages) > PAGE_CACHE_SIZE:
                self._pages.popitem(last=False)
        if self._recording is not None and revision is not None:
            self._recording[title] = revision
        return html

    async def revision_html(self, title: str, revision: int) -> str:
        """One revision of a page, rendered; never cached here (callers keep it, design D2)."""
        resp = await self._get(f"{self._rest}/page/html/{quote(title.replace(' ', '_'), safe='')}/{revision}")
        if resp.status_code != 200:
            raise WikipediaUnavailable(f"{title} revision {revision}: HTTP {resp.status_code}")
        return resp.text

    async def _season_pages(self, title: str, *, qualifying: bool = False) -> list[str]:
        """The season article, then the sub-articles it links (groups, knockout phase, qualifying
        stages when asked). Missing article → unavailable; a missing sub-article is skipped."""
        html = await self._page_html(title)
        pages = [html]
        for sub in parse_subarticle_titles(html, page_title(html) or title, qualifying=qualifying):
            try:
                pages.append(await self._page_html(sub))
            except WikipediaUnavailable:
                continue
        return pages

    async def season_titles(self, title: str) -> list[str]:
        """The season article's canonical title, then the sub-articles `match_boxes` reads (no qualifying)."""
        html = await self._page_html(title)
        main = page_title(html) or title
        return [main, *parse_subarticle_titles(html, main)]

    async def results_grid(self, title: str) -> ResultsGrid | None:
        """The article's results grid; None when the article has none. Missing article → unavailable."""
        return parse_results_grid(await self._page_html(title))

    async def match_boxes(self, title: str, *, qualifying: bool = False) -> list[MatchBox]:
        """The match boxes of a cup or tournament season: the article's own, then those of the
        sub-articles it links (groups, knockout phase, and qualifying stages when asked), each match once. Missing article → unavailable;
        a missing sub-article is skipped."""
        return merge_boxes(parse_match_boxes(page) for page in await self._season_pages(title, qualifying=qualifying))

    async def standings(self, title: str, *, qualifying: bool = False) -> list[StandingsTable]:
        """The standings tables of a season article and its sub-articles, each set of teams once."""
        return merge_standings(parse_standings(page) for page in await self._season_pages(title, qualifying=qualifying))

    async def _query(self, titles: Iterable[str], prop: dict[str, str]) -> list[tuple[str, dict[str, Any]]]:
        """Each requested title with the page it ends at after normalisation and redirects, in
        batches; titles with no page are left out."""
        wanted = sorted(set(titles))
        found: list[tuple[str, dict[str, Any]]] = []
        for i in range(0, len(wanted), TITLES_PER_QUERY):
            batch = wanted[i : i + TITLES_PER_QUERY]
            resp = await self._get(
                self._api,
                {"action": "query", "format": "json", "formatversion": "2", "redirects": "1", "titles": "|".join(batch), **prop},
            )
            if resp.status_code != 200:
                raise WikipediaUnavailable(f"{prop['prop']}: HTTP {resp.status_code}")
            query = cast(dict[str, Any], resp.json().get("query", {}))
            hops: dict[str, str] = {}
            for key in ("normalized", "redirects"):
                for hop in cast(list[dict[str, str]], query.get(key, [])):
                    hops[hop["from"]] = hop["to"]
            page_of = {
                cast(str, page["title"]): page
                for page in cast(list[dict[str, Any]], query.get("pages", []))
                if not page.get("missing") and not page.get("invalid")
            }
            for title in batch:
                final, seen = title, {title}
                while final in hops and hops[final] not in seen:
                    final = hops[final]
                    seen.add(final)
                if final in page_of:
                    found.append((title, page_of[final]))
        return found

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        """Map article titles to Wikidata QIDs, following normalisation and redirects."""
        return {
            title: cast(str, page["pageprops"]["wikibase_item"])
            for title, page in await self._query(titles, {"prop": "pageprops", "ppprop": "wikibase_item"})
            if "wikibase_item" in cast(dict[str, Any], page.get("pageprops", {}))
        }

    async def pages(self, titles: Iterable[str]) -> dict[str, tuple[str, int]]:
        """Each title that exists → the title it ends at after normalisation and redirects, and that
        page's current revision ID."""
        return {
            title: (cast(str, page["title"]), cast(int, page["lastrevid"]))
            for title, page in await self._query(titles, {"prop": "info"})
            if "lastrevid" in page
        }

    async def sitelinks(self, qids: Iterable[str]) -> dict[str, str]:
        """Each Wikidata item → its article's title on this client's wiki, for the items that have one."""
        wiki = urlsplit(self._api).hostname or ""
        site = wiki.split(".")[0] + "wiki"
        found: dict[str, str] = {}
        wanted = sorted(set(qids))
        for i in range(0, len(wanted), TITLES_PER_QUERY):
            resp = await self._get(
                WIKIDATA_API,
                {"action": "wbgetentities", "format": "json", "props": "sitelinks", "sitefilter": site, "ids": "|".join(wanted[i : i + TITLES_PER_QUERY])},
            )
            if resp.status_code != 200:
                raise WikipediaUnavailable(f"sitelinks: HTTP {resp.status_code}")
            for qid, entity in cast(dict[str, dict[str, Any]], resp.json().get("entities", {})).items():
                link = cast(dict[str, dict[str, str]], entity.get("sitelinks", {})).get(site)
                if link:
                    found[qid] = link["title"]
        return found

    async def subpages(self, title: str) -> list[str]:
        """The articles whose titles start with `<title>/`, in title order (lineups-from-german-wikipedia D7)."""
        found: list[str] = []
        params = {"action": "query", "format": "json", "formatversion": "2", "list": "allpages", "apprefix": f"{title}/", "aplimit": "500"}
        while True:
            resp = await self._get(self._api, params)
            if resp.status_code != 200:
                raise WikipediaUnavailable(f"allpages: HTTP {resp.status_code}")
            body = cast(dict[str, Any], resp.json())
            found += [cast(str, p["title"]) for p in cast(list[dict[str, Any]], body.get("query", {}).get("allpages", []))]
            more = cast(dict[str, str] | None, body.get("continue"))
            if not more:
                return found
            params = {**params, **more}

    async def revisions(self, titles: Iterable[str]) -> dict[str, int]:
        """The current revision ID of each title that exists, following normalisation and redirects."""
        return {
            title: cast(int, page["lastrevid"])
            for title, page in await self._query(titles, {"prop": "info"})
            if "lastrevid" in page
        }


@dataclass(frozen=True)
class BoxCard:
    home: bool
    name: str
    kind: CardKind
    minute: Minute


@dataclass(frozen=True)
class TemplateBox:
    """A `{{Footballbox2}}` of Dutch Wikipedia (eredivisie-from-dutch-wikipedia D1), read from the
    template's parameters in Parsoid's `data-mw`; values are as written, footnotes dropped."""

    heading: tuple[str, ...]
    date: str
    time: str
    home: str | None  # the article `team1` links
    away: str | None
    score: str  # links unwrapped: `3 – 2`, `Afgelast`, `Gest. 57' (0 – 0)`
    goals: tuple[BoxGoal, ...] | None  # as many for each side as the score, else None; () for 0–0
    attendance: int | None
    referee: str | None  # the referee's article, without a disambiguation, or the plain name
    # The article `stadium` links (eredivisie-venues-and-red-cards D1); "" when it names one without a link.
    stadium: str | None = None
    cards: tuple[BoxCard, ...] = ()  # `{{rode kaart}}` in the scorer lines (D3)


_FOOTBALLBOX = {"footballbox2"}
_REF = re.compile(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", re.S)
_WIKILINK = re.compile(r"\[\[([^]|]*)(?:\|([^]]*))?\]\]")
_WIKI_TEMPLATE = re.compile(r"\{\{([^{}|]*)((?:\|[^{}]*)?)\}\}")
_DISAMBIGUATION = re.compile(r"\s*\([^)]*\)$")
_ATTENDANCE = re.compile(r"^\d{1,3}(?:[.,]\d{3})*$")
_GOAL_NOTE_PENALTY = {"pen.", "pen", "pe", "p"}
_GOAL_NOTE_OWN = {"e.d.", "o.g."}


def _unwrap(wikitext: str, italics: bool = False) -> str:
    """Wikitext as read: footnotes, templates and bold dropped, links shown by their text; italics
    dropped too unless kept, as a score in italics is an abandoned match's."""
    text = _REF.sub("", wikitext)
    text = _WIKI_TEMPLATE.sub("", text)
    text = _WIKILINK.sub(lambda m: m[2] if m[2] is not None else m[1], text).replace("'''", "")
    return " ".join((text if italics else text.replace("''", "")).split())


def _link_target(target: str) -> str:
    """`sc_Heerenveen#Historie` → `Sc Heerenveen`: a wikilink's article as Wikipedia names it."""
    title = " ".join(target.split("#", 1)[0].replace("_", " ").split())
    return title[:1].upper() + title[1:]


def _first_link(wikitext: str) -> str | None:
    m = _WIKILINK.search(_REF.sub("", wikitext))
    return _link_target(m[1]) if m and m[1].strip() else None


def _person(wikitext: str) -> str | None:
    """The one person a cell names: the article it links, without a disambiguation, or its plain
    text. None when it links several (a referee and the one they stood in for) or names nobody."""
    text = _WIKI_TEMPLATE.sub("", _REF.sub("", wikitext))
    links = [m[1] for m in _WIKILINK.finditer(text) if m[1].strip()]
    if len(links) > 1:
        return None
    if links:
        return _DISAMBIGUATION.sub("", _link_target(links[0])) or None
    plain = _unwrap(text)
    return plain if plain and not re.search(r"\d", plain) else None


def _stadium(wikitext: str) -> str | None:
    """The article a `stadium` cell links, "" when it names a ground without a link, None when empty."""
    if (link := _first_link(wikitext)) is not None:
        return link
    return "" if _unwrap(wikitext) else None


def _attendance(wikitext: str) -> int | None:
    text = _unwrap(wikitext)
    return int(re.sub(r"\D", "", text)) if _ATTENDANCE.match(text) else None


def _line_player(line: str) -> tuple[str | None, str | None]:
    """A scorer line's player: by the article it links, without a disambiguation, or by its plain
    text without its templates and brackets; and that article."""
    link = next((m for m in _WIKILINK.finditer(line) if m[1].strip()), None)
    article = _link_target(link[1]) if link else None
    if article is not None:
        return _DISAMBIGUATION.sub("", article), article
    return _unwrap(re.sub(r"\([^)]*\)", "", line)).strip(_NAME_EDGE) or None, None


def _template_cards(wikitext: str, home: bool) -> list[BoxCard]:
    """One side's `{{rode kaart|N|…}}`, read as `{{sent off}}` (eredivisie-venues-and-red-cards D3):
    N bookings' minutes, then the dismissal's. A template giving a single minute gives only the
    dismissal: a red card, or a second yellow when N is 2. A card without a minute is left out."""
    out: list[BoxCard] = []
    for line in re.split(r"<br\s*/?>|\n", _REF.sub("", wikitext)):
        templates = [m for m in _WIKI_TEMPLATE.finditer(line) if m[1].strip().lower() == "rode kaart"]
        if not templates:
            continue
        name, _ = _line_player(line)
        if name is None or _UNKNOWN_SCORER.match(name):
            continue
        for template in templates:
            args = [a.strip() for a in template[2].split("|")[1:]]
            minutes = [m for m in map(_minute, args[1:]) if m is not None]
            if len(minutes) == 1:
                kind = CardKind.SECOND_YELLOW if args[0] == "2" else CardKind.RED
                cards = [(kind, minutes[0])]
            else:
                params = {str(i): a for i, a in enumerate(args, 1)}
                cards = [(k, m) for k, m in _row_cards([("sent off", params, None)]) if m is not None]
            out += [BoxCard(home, name, kind, minute) for kind, minute in cards]
    return out


def _template_goals(wikitext: str, home: bool) -> list[BoxGoal]:
    """One side's `goals1`/`goals2`: a line per scorer (`<br>`), their name (a link or plain text)
    and `{{goal|22|pen.|90+6}}`, minutes each optionally followed by a note: `pen.` a penalty,
    `e.d.` an own goal. `{{goal|}}` is a goal without a minute; a line naming no scorer is left out."""
    out: list[BoxGoal] = []
    for line in re.split(r"<br\s*/?>|\n", _REF.sub("", wikitext)):
        templates = [m for m in _WIKI_TEMPLATE.finditer(line) if m[1].strip().lower() == "goal"]
        if not templates:
            continue
        name, article = _line_player(line)
        if name is None or _UNKNOWN_SCORER.match(name):
            continue  # a goal icon without its scorer lists nobody: the side's goals fall short of its score
        for template in templates:
            args = [a.strip() for a in template[2].split("|")[1:]] or [""]
            for minute, note in zip(args[::2], [*args[1::2], ""], strict=False):  # minute, note, minute, note…
                m = _MINUTE.match(minute)
                out.append(BoxGoal(
                    home, name, int(m[1]) if m else None, int(m[2]) if m and m[2] else None,
                    note.lower() in _GOAL_NOTE_PENALTY, note.lower() in _GOAL_NOTE_OWN, article,
                ))
    return out


def _counted_goals(params: dict[str, str], score: str) -> tuple[BoxGoal, ...] | None:
    """The box's goals when each side lists as many as the score gives it (scorers-from-match-boxes D1)."""
    m = _SCORE.match(score)
    if m is None:
        return None
    goals = (int(m[1]), int(m[2]))
    if goals == (0, 0):
        return ()
    home, away = _template_goals(params.get("goals1", ""), True), _template_goals(params.get("goals2", ""), False)
    return tuple(home + away) if (len(home), len(away)) == goals else None


def parse_template_boxes(html: str) -> list[TemplateBox]:
    """Every `{{Footballbox2}}` in the page, in page order."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[TemplateBox] = []
    for node in soup.select('[typeof~="mw:Transclusion"][data-mw]'):
        for name, params, _ in _templates_of(node):
            if name not in _FOOTBALLBOX:
                continue
            score = _unwrap(params.get("score", ""), italics=True)
            out.append(
                TemplateBox(
                    _heading(node), _unwrap(params.get("date", "")), _unwrap(params.get("time", "")),
                    _first_link(params.get("team1", "")), _first_link(params.get("team2", "")),
                    score, _counted_goals(params, score),
                    _attendance(params.get("attendance", "")), _person(params.get("referee", "")),
                    _stadium(params.get("stadium", "")),
                    tuple(_template_cards(params.get("goals1", ""), True) + _template_cards(params.get("goals2", ""), False)),
                )
            )
    return out


def _templates_of(el: Tag) -> list[tuple[str, dict[str, str], str | None]]:
    """The templates one element's `data-mw` holds: (name, parameters, `about` id)."""
    try:
        mw = _obj(json.loads(str(el["data-mw"])))
    except ValueError:
        return []
    parts = cast(list[object], mw.get("parts")) if isinstance(mw.get("parts"), list) else []
    out: list[tuple[str, dict[str, str], str | None]] = []
    for part in parts:
        template = _obj(_obj(part).get("template"))
        if not template:
            continue
        name = str(_obj(template.get("target")).get("wt", "")).strip().lower()
        params = {key: str(_obj(value).get("wt", "")) for key, value in _obj(template.get("params")).items()}
        about = el.get("about")
        out.append((name, params, about if isinstance(about, str) else None))
    return out


def templates_of(el: Tag) -> list[tuple[str, dict[str, str], str | None]]:
    """The templates one element's `data-mw` holds: (lowercased name, parameters as wikitext, `about` id)."""
    return _templates_of(el)


# Italian Wikipedia's cup match boxes, `{{Incontro di club}}`, read from the template's parameters in
# Parsoid's `data-mw` and the links it renders (coppa-italia-from-italian-wikipedia D1).

_INCONTRO = "incontro di club"
_IT_MONTHS = {
    m: i
    for i, m in enumerate(
        ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"), 1
    )
}
_IT_DAY = re.compile(r"^(\d{1,2})(?:º|°)?\s+([^\W\d]+)(?:\s+(\d{4}))?$")
_IT_YEAR = re.compile(r"^(\d{4})\b")  # `Anno`, sometimes followed by a time zone's link
_IT_NUMBER = re.compile(r"^\d+$")
_IT_PENALTY = {"rig", "rig."}
_IT_OWN_GOAL = {"aut", "aut."}
_IT_EXTRA_TIME = {"x", "sì", "si"}
_IT_AWARDED = re.compile(r"\{\{\s*tavolino\s*\}\}|\ba tavolino\b", re.I)  # awarded by the league's judge
_IT_TURN_LEG = re.compile(r"\s*[-–]\s*(?:andata|ritorno|ripetizione|spareggio)$", re.I)

# Section headings → English round labels (D2). A heading that only wraps the boxes reads as nothing.
_IT_WRAPPERS = re.compile(
    r"^(?:risultati|tabellini|calendario|incontri|partite|fase finale|fase a eliminazione.*|tabellone.*|"
    r"preliminari|turni preliminari|fase a gironi|fase eliminatoria|eliminatorie)$",
    re.I,
)
# A tie's legs and replays keep the tie's round, as English legs do.
_IT_LEGS = {"andata", "ritorno", "ripetizione", "spareggio", "gara di spareggio"}
_IT_ROUNDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(?:girone|gruppo) finale$", re.I), "Group stage, last round"),
    (re.compile(r"^(?:girone|gruppo)\s+([\w-]+)$", re.I), r"Group \1"),
    (re.compile(r"^sedicesimi di finale$", re.I), "Round of 32"),
    (re.compile(r"^ottavi di finale$", re.I), "Round of 16"),
    (re.compile(r"^quarti di finale$", re.I), "Quarter-finals"),
    (re.compile(r"^semifinali?$", re.I), "Semi-finals"),
    (re.compile(r"^(?:finale|finali|finale 1º posto)$", re.I), "Final"),
    (re.compile(r"^(?:finale per il terzo posto|finale 3º posto)$", re.I), "Third place"),
    (re.compile(r"^qualificazion[ei]\b.*$", re.I), "Qualifying"),
    (re.compile(r"^spareggio per l'accesso in coppa uefa$", re.I), "Play-off for the UEFA Cup"),
]
_IT_TURNS = {"primo": 1, "secondo": 2, "terzo": 3, "quarto": 4, "quinto": 5, "sesto": 6}
_IT_TURN = re.compile(r"^(" + "|".join(_IT_TURNS) + r")\s+turno$", re.I)


@dataclass(frozen=True)
class CupBox:
    """One `{{Incontro di club}}`: the match it gives, and the headings it sits under as written."""

    box: MatchBox | None  # None when it names no date, a club it doesn't link, or no score
    written: tuple[str, ...]  # the headings, outermost first, as the page writes them
    names: tuple[str, str]  # the clubs as the box shows them
    reason: str = ""  # why `box` is None
    turn: str = ""  # `Turno`, the round the box names itself: `Quarti di finale - Andata`
    # The names of the clubs the box doesn't link, which are its sides as shown, for `wikipedia_qids` to give.
    unlinked: tuple[str, ...] = ()


def italian_turn_label(turn: str) -> str | None:
    """The English round label of a box's own `Turno`, without its leg: `Quarti di finale - Andata` →
    `Quarter-finals`; None when it names none, such as a group's `1ª giornata`."""
    turn = _IT_TURN_LEG.sub("", turn).strip()
    return italian_round_label((turn,)) if turn else None


def italian_round_label(headings: tuple[str, ...]) -> str | None:
    """The English round label of a box's headings (D2): `Primo turno / Girone 7` → `Round 1 / Group 7`,
    `Ottavi di finale / Andata` → `Round of 16 / 1st leg`. None when a heading doesn't translate."""
    parts: list[str] = []
    for h in headings:
        h = " ".join(h.split())
        if _IT_WRAPPERS.match(h):
            continue
        if h.lower() in _IT_LEGS:
            continue
        if m := _IT_TURN.match(h):
            parts.append(f"Round {_IT_TURNS[m[1].lower()]}")
            continue
        for pattern, label in _IT_ROUNDS:
            if pattern.match(h):
                parts.append(pattern.sub(label, h))
                break
        else:
            return None
    return " / ".join(parts) if parts else None


def _it_day(params: dict[str, str], start_year: int) -> date | None:
    """`Giornomese` and `Anno`; the year may also close `Giornomese` (`17 agosto 2000`). A box without its
    year is in the season's first year from July, else the next (coppa-italia-from-italian-wikipedia D1)."""
    m = _IT_DAY.match(_unwrap(params.get("Giornomese", "")))
    if not m or m[2].lower() not in _IT_MONTHS:
        return None
    month, anno = _IT_MONTHS[m[2].lower()], _unwrap(params.get("Anno", ""))
    written = _IT_YEAR.match(anno)
    if anno and not written:
        return None
    years = {int(y) for y in (m[3], written and written[1]) if y}
    if len(years) > 1:  # `Giornomese` with a year `Anno` contradicts
        return None
    return date(years.pop() if years else start_year + (month < 7), month, int(m[1]))


def _it_goals(wikitext: str, home: bool) -> list[BoxGoal]:
    """One side's `Marcatori`: a line per scorer (`<br>`), their name and `{{Goal|69|rig.}}`, minutes each
    optionally followed by a note: `rig.` a penalty, `aut.` an own goal, listed under the side it counts for."""
    out: list[BoxGoal] = []
    for line in re.split(r"<br\s*/?>|\n", _REF.sub("", wikitext)):
        templates = [m for m in _WIKI_TEMPLATE.finditer(line) if m[1].strip().lower() == "goal"]
        if not templates:
            continue
        name, article = _line_player(line)
        if name is None or _UNKNOWN_SCORER.match(name):
            continue
        for template in templates:
            args = [a.strip() for a in template[2].split("|")[1:]] or [""]
            for minute, note in zip(args[::2], [*args[1::2], ""], strict=False):
                m = _MINUTE.match(minute)
                out.append(BoxGoal(
                    home, name, int(m[1]) if m else None, int(m[2]) if m and m[2] else None,
                    note.lower() in _IT_PENALTY, note.lower() in _IT_OWN_GOAL, article,
                ))
    return out


def _it_sides(rendered: list[Tag]) -> tuple[tuple[str | None, str], tuple[str | None, str]] | None:
    """The clubs of the box's top row, home in its second cell and away in its fourth: each the article
    it links (None when it links none) and the name it shows, the club's name that season (`Genova 1893`)."""
    tables = [el for el in rendered if el.name == "table" and "idc-maintable" in el.get_attribute_list("class")]
    tables += [t for el in rendered for t in el.find_all("table", class_="idc-maintable")]
    row = tables[0].find("tr") if tables else None
    cells = list(row.find_all("td", recursive=False)) if isinstance(row, Tag) else []
    if len(cells) < 4:
        return None
    out: list[tuple[str | None, str]] = []
    for cell in (cells[1], cells[3]):
        # A red link names an article that doesn't exist: the club is as shown.
        link = next((a for a in cell.find_all("a", rel="mw:WikiLink") if str(a.get("href", "")).startswith("./") and "redlink=1" not in str(a.get("href", ""))), None)
        title = _link_target(unquote(str(link["href"])[2:])) if link else None
        out.append((title, " ".join(cell.get_text(" ", strip=True).split())))
    return out[0], out[1]


def parse_italian_boxes(html: str, start_year: int) -> list[CupBox]:
    """Every `{{Incontro di club}}` in the page, in page order."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[CupBox] = []
    for node in soup.select('[typeof~="mw:Transclusion"][data-mw]'):
        for name, params, about in _templates_of(node):
            if name != _INCONTRO:
                continue
            rendered = [node] + ([e for e in node.find_next_siblings() if e.get("about") == about] if about else [])
            names = (_unwrap(params.get("Squadra 1", "")), _unwrap(params.get("Squadra 2", "")))
            written = _heading(node)
            day = _it_day(params, start_year)
            sides = _it_sides(rendered)
            scores = [_unwrap(params.get(f"Punteggio {i}", "")) for i in (1, 2)]
            if day is None and _unwrap(params.get("Giornomese", "")):
                out.append(CupBox(None, written, names, f"date {params.get('Giornomese', '')!r} {params.get('Anno', '')!r}"))
                continue
            if sides is None or not all(shown for _, shown in sides):
                out.append(CupBox(None, written, names, "a side without a club"))
                continue
            names = (sides[0][1], sides[1][1])
            # A club the box doesn't link is the name it shows, for `wikipedia_qids` to give.
            home, away = (title or shown for title, shown in sides)
            unlinked = tuple(shown for title, shown in sides if title is None)
            if not all(_IT_NUMBER.match(s) for s in scores):
                out.append(CupBox(None, written, names, f"score {scores[0]!r}–{scores[1]!r}"))
                continue
            score = (int(scores[0]), int(scores[1]))
            shootout = None
            if _unwrap(params.get("TiriExtra", "")).lower().startswith("rig"):
                pens = [_unwrap(params.get(f"PuntiTiriExtra {i}", "")) for i in (1, 2)]
                if all(_IT_NUMBER.match(p) for p in pens):
                    shootout = (int(pens[0]), int(pens[1]))
            goals: tuple[BoxGoal, ...] | None = ()
            if score != (0, 0):
                h, a = _it_goals(params.get("Marcatori 1", ""), True), _it_goals(params.get("Marcatori 2", ""), False)
                goals = tuple(h + a) if (len(h), len(a)) == score else None
            box = MatchBox(
                day, home, away, score, shootout, awarded=bool(_IT_AWARDED.search(params.get("Note", ""))),
                extra_time=_unwrap(params.get("Supplementari", "")).lower() in _IT_EXTRA_TIME or shootout is not None,
                heading=written, goals=goals,
            )
            out.append(CupBox(box, written, names, turn=_unwrap(params.get("Turno", "")), unlinked=unlinked))
    return out


# Spanish Wikipedia's cup match boxes, `{{Partidos}}`, read from the template's parameters in Parsoid's
# `data-mw`: the clubs are links in `local` and `visita` (copa-del-rey-from-spanish-wikipedia D1).

_PARTIDOS = {"partidos", "partido"}
_ES_MONTHS = {
    m: i
    for i, m in enumerate(
        ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"), 1
    )
}
_ES_FECHA = re.compile(r"\{\{\s*fecha\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})\s*\|\s*(\d{4})\s*[|}]", re.I)
_ES_TEXT_DATE = re.compile(r"\b(\d{1,2})\s+de\s+([^\W\d]+)(?:\s+(?:de|del)\s+(\d{4}))?\b", re.I)
_ES_SCORE = re.compile(r"^\s*(\d+)\s*[:\-–]\s*(\d+)\b")
_ES_SHOOTOUT = re.compile(r"(\d+)\s*[:\-–]\s*(\d+)")
_ES_YES = {"sí", "si", "yes", "x"}
_ES_GOL = re.compile(r"\{\{\s*(?:gol|goal)\s*\|(?:[^{}\[\]]|\[\[[^\]]*\]\])*\}\}", re.I)
_ES_PENALTY = re.compile(r"^(?:pen\.?|penal|penalti|p\.)$", re.I)
_ES_OWN_GOAL = re.compile(r"^(?:a\.\s*g\.?|autogol|o\.\s*g\.?|p\.\s*p\.?|pp)$", re.I)
_ES_LEGS = {"ida", "vuelta", "desempate", "partido único", "partido de ida", "partido de vuelta", "repetición", "partido de desempate"}
_ES_WRAPPERS = re.compile(
    r"^(?:partidos|cuadro|cuadro final|resultados|fase final|eliminatorias|fase eliminatoria|desarrollo|"
    r"tabla|calendario|encuentros|cruces|eliminatoria|equipos clasificados)$",
    re.I,
)
_ES_ORDINALS = {
    "primera": 1, "segunda": 2, "tercera": 3, "cuarta": 4, "quinta": 5, "sexta": 6, "séptima": 7, "octava": 8, "novena": 9,
}
_ES_ROUNDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(?:ronda|eliminatoria|fase)\s+(?:previa|preliminar)$", re.I), "Preliminary round"),
    (re.compile(r"^(?:fase de )?grupos?\s+([\w-]+)$", re.I), r"Group \1"),
    (re.compile(r"^dieciseisavos de final$", re.I), "Round of 32"),
    (re.compile(r"^octavos de final$", re.I), "Round of 16"),
    (re.compile(r"^cuartos de final$", re.I), "Quarter-finals"),
    (re.compile(r"^semifinal(?:es)?$", re.I), "Semi-finals"),
    (re.compile(r"^(?:la )?final$", re.I), "Final"),
    (re.compile(r"^(?:tercer puesto|tercer lugar|partido por el tercer puesto)$", re.I), "Third place"),
]
_ES_NUMBERED = re.compile(
    r"^(?:(" + "|".join(_ES_ORDINALS) + r")|(\d+)\s*\.?\s*[ªº]?)\s+(?:ronda|eliminatoria)$", re.I
)


def spanish_round_label(headings: tuple[str, ...]) -> str | None:
    """The English round label of a Spanish box's headings, innermost first; legs, wrappers and a tie's
    own heading (`Valencia - Sevilla`) say nothing; None when no heading names a round."""
    for heading in reversed(headings):
        text = heading.strip()
        if text.lower() in _ES_LEGS or _ES_WRAPPERS.match(text) or re.search(r"\s[-–]\s", text):
            continue
        if m := _ES_NUMBERED.match(text):
            return f"Round {_ES_ORDINALS[m[1].lower()] if m[1] else int(m[2])}"
        for pattern, label in _ES_ROUNDS:
            if m := pattern.match(text):
                return m.expand(label)
        return None
    return None


def _es_day(value: str, years: tuple[int, int]) -> date | None:
    """`fecha`: `{{fecha|07|10|1969}}` or `5 de septiembre de 1990`, perhaps with a weekday, a time or a
    matchday around it. Without its year, the season's first from July, else its last; None when absent."""
    if m := _ES_FECHA.search(value):
        return date(int(m[3]), int(m[2]), int(m[1]))
    for m in _ES_TEXT_DATE.finditer(_unwrap(value)):
        month = _ES_MONTHS.get(m[2].lower())
        if month:
            year = int(m[3]) if m[3] else (years[0] if month >= 7 else years[1])
            return date(year, month, int(m[1]))
    return None


def _es_side(wikitext: str) -> tuple[str | None, str]:
    """A side's club: the article `local` or `visita` links, None when it links none, and the name it shows."""
    text = _REF.sub("", wikitext)
    for m in _WIKILINK.finditer(text):
        target = m[1].strip()
        if target and not re.match(r"^(?:archivo|file|imagen|image|categoría|category)\s*:", target, re.I):
            return target.replace("_", " "), _unwrap(m[0]).strip()
    return None, _unwrap(text).strip()


def _es_goals(wikitext: str, home: bool) -> list[BoxGoal]:
    """One side's `goleslocal` or `golesvisita`: a line per scorer (`<br>`), their name and `{{gol|14}}`,
    each minute optionally followed by a note: `pen.` a penalty, `a.g.` or `p. p.` an own goal, listed
    under the side it counts for; `1T` and `2T` give only the half."""
    out: list[BoxGoal] = []
    # A note linked inside the template (`{{gol|55|[[Autogol|a.g.]]}}`) reads as its text.
    text = _ES_GOL.sub(lambda t: _WIKILINK.sub(lambda m: m[2] or m[1], t[0]), _REF.sub("", wikitext))
    for line in re.split(r"<br\s*/?>|\n", text):
        templates = [m for m in _WIKI_TEMPLATE.finditer(line) if m[1].strip().lower() in ("gol", "goal")]
        if not templates:
            continue
        name, article = _line_player(line)
        if name is None or _UNKNOWN_SCORER.match(name):
            continue
        for template in templates:
            args = [_unwrap(a).strip() for a in template[2].split("|")[1:]] or [""]
            minutes = [a for a in args if not (_ES_PENALTY.match(a) or _ES_OWN_GOAL.match(a) or a.lower() in ("pro.", "pró", "pro", ""))]
            notes = [a for a in args if _ES_PENALTY.match(a) or _ES_OWN_GOAL.match(a)]
            for minute in minutes or [""]:
                m = None if re.match(r"^\d+\s*T$", minute) else _MINUTE.match(minute.replace("'", ""))
                out.append(BoxGoal(
                    home, name, int(m[1]) if m else None, int(m[2]) if m and m[2] else None,
                    any(_ES_PENALTY.match(n) for n in notes), any(_ES_OWN_GOAL.match(n) for n in notes), article,
                ))
    return out


def parse_spanish_boxes(html: str, years: tuple[int, int]) -> list[CupBox]:
    """Every `{{Partidos}}` in the page, in page order; `years` the season's first and last."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[CupBox] = []
    for node in soup.select('[typeof~="mw:Transclusion"][data-mw]'):
        for name, params, _ in _templates_of(node):
            if name not in _PARTIDOS:
                continue
            if re.search(r"exenci[oó]n|\bbye\b", params.get("resultado", ""), re.I):  # a bye isn't a match
                continue
            written = _heading(node)
            sides = (_es_side(params.get("local", "")), _es_side(params.get("visita", "")))
            names = (sides[0][1], sides[1][1])
            turn = _unwrap(params.get("competición", ""))
            fecha = params.get("fecha", "") or (turn_raw if _ES_FECHA.search(turn_raw := params.get("competición", "")) else "")
            day = _es_day(fecha, years)
            if day is None and _unwrap(fecha).strip().lower() not in ("", "sin fecha", "desconocida", "?"):
                out.append(CupBox(None, written, names, f"date {fecha!r}", turn=turn))
                continue
            if not all(shown for _, shown in sides):
                out.append(CupBox(None, written, names, "a side without a club", turn=turn))
                continue
            home, away = (title or shown for title, shown in sides)
            unlinked = tuple(shown for title, shown in sides if title is None)
            result = _unwrap(params.get("resultado", ""))
            m = _ES_SCORE.match(result)
            if not m:
                out.append(CupBox(None, written, names, f"result {result!r}", turn=turn))
                continue
            score = (int(m[1]), int(m[2]))
            prorroga = _unwrap(params.get("prórroga", "")).lower()
            pens = _ES_SHOOTOUT.search(_unwrap(params.get("resultado penalti", "") or params.get("penalesresultado", "")))
            shootout = (int(pens[1]), int(pens[2])) if pens else None
            goals: tuple[BoxGoal, ...] | None = ()
            if score != (0, 0):
                h, a = _es_goals(params.get("goleslocal", ""), True), _es_goals(params.get("golesvisita", ""), False)
                goals = tuple(h + a) if (len(h), len(a)) == score else None
            box = MatchBox(
                day, home, away, score, shootout,
                extra_time=prorroga in _ES_YES or shootout is not None, heading=written, goals=goals,
            )
            out.append(CupBox(box, written, names, turn=turn, unlinked=unlinked))
    return out


# French Wikipedia's cup match boxes, `{{Feuille de match}}`, read from the template's parameters in
# Parsoid's `data-mw`: the club is the first link in `équipe 1` and `équipe 2`, after which a cell may
# link the club's division (coupe-de-france-from-french-wikipedia D1).

_FEUILLE = {"feuille de match", "feuille de match/début", "fdm"}
_FR_MONTHS = {
    m: i
    for i, m in enumerate(
        ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"), 1
    )
}
_FR_DATE_SLASH = re.compile(r"\{\{\s*date\s*\|\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*[|}]", re.I)
_FR_DATE_NUMBERS = re.compile(r"\{\{\s*date\s*\|\s*(\d{1,2})(?:er)?\s*\|\s*(\d{1,2})\s*\|\s*(\d{4})\s*[|}]", re.I)
_FR_DATE_PARTS = re.compile(r"\{\{\s*date\s*\|\s*(\d{1,2})(?:er)?\s*\|\s*([^\W\d]+)\s*(?:\|\s*(\d{4}))?\s*[|}]", re.I)
_FR_TEXT_DATE = re.compile(r"\b(\d{1,2})\s*(?:er|re)?\s+([^\W\d]+)(?:\s+(\d{4}))?\b", re.I)
_FR_SCORE = re.compile(r"^\s*(\d+)\s*[-–]\s*(\d+)")
_FR_SHOOTOUT = re.compile(r"(\d+)\s*[-–]\s*(\d+)\s*(?:t\.?\s*a\.?\s*b\.?|tab|aux tirs au but)", re.I)
_FR_EXTRA_TIME = re.compile(r"\{\{\s*a\.?p\.?(?:\s*\(football\))?\s*\}\}|\ba\.\s*p\.?|\(a\.p\.\)|prolongation", re.I)
_FR_AWARDED = re.compile(r"forfait|tapis vert|disqualifi", re.I)
_FR_NO_MATCH = re.compile(r"^\s*(?:annulé|non joué|exempt)", re.I)
# A box without a result: the page doesn't know it (`?`, blank) or gives none (`Match nul`, `Arrêté`).
_FR_NO_RESULT = re.compile(r"^\s*(?:\?+|x|match nul|arrêté|inconnu|n\.?c\.?)?\s*$", re.I)
_FR_PENALTY = re.compile(r"^(?:pen|pén|p|sp|s\.p\.?|péno|penalty)$", re.I)
_FR_OWN_GOAL = re.compile(r"^(?:csc|c\.s\.c\.?|contre son camp)$", re.I)
_FR_DIVISION = re.compile(r"\s*\((?:[^()]|\([^()]*\))*\)\s*$")
_FR_LEGS = {"aller", "retour", "match aller", "match retour", "match d'appui", "match rejoué", "rejoué", "replay", "matchs", "rencontres"}
_FR_WRAPPERS = re.compile(
    r"^(?:résultats?|compétition|phase finale|phase préliminaire|tours préliminaires|tours régionaux|tableau|"
    r"déroulement|matchs|rencontres|participants|tirages?|tirage principal|tirage des clubs de l'outre-mer|"
    r"zone (?:nord|sud|interdite|occupée|libre)|métropole|outre-mer|clubs? (?:de l'outre-mer|ultramarins?|métropolitains?)|"
    r"tirage du club de l'outre-mer|finales régionales ultramarines|rencontres des clubs (?:ultramarins|métropolitains)|feuille de match)$",
    re.I,
)
_FR_ORDINALS = {
    "premier": 1, "deuxième": 2, "second": 2, "troisième": 3, "quatrième": 4, "cinquième": 5, "sixième": 6,
    "septième": 7, "huitième": 8, "neuvième": 9, "dixième": 10,
}
_FR_NUMBERED = re.compile(r"^(?:(" + "|".join(_FR_ORDINALS) + r")|(\d+)\s*(?:er|re|e|ème|è)?)\s+tour\b", re.I)
_FR_ROUNDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(?:tour|phase)\s+(?:préliminaire|préalable)s?$", re.I), "Preliminary round"),
    (re.compile(r"^(?:\d+\s*e\s+tour\s*)?\(?\s*soixante-quatrièmes? de finale\s*\)?$", re.I), "Round of 128"),
    (re.compile(r"^trente-deuxièmes? de finale$", re.I), "Round of 64"),
    (re.compile(r"^seizièmes? de finale$", re.I), "Round of 32"),
    (re.compile(r"^huitièmes? de finale$", re.I), "Round of 16"),
    (re.compile(r"^quarts? de finale$", re.I), "Quarter-finals"),
    (re.compile(r"^demi-finales?$", re.I), "Semi-finals"),
    (re.compile(r"^(?:la )?finale$", re.I), "Final"),
]


def french_round_label(headings: tuple[str, ...]) -> str | None:
    """The English round label of a French box's headings, innermost first: `Septième tour` is `Round 7`,
    `Trente-deuxièmes de finale` the `Round of 64`; a round named both ways (`6e tour (seizièmes de finale)`)
    takes its name. Legs, replays and wrappers say nothing; None when no heading names a round."""
    for heading in reversed(headings):
        text = " ".join(re.sub(r"\[.*?\]", "", heading).split()).strip(" :")
        if text.lower() in _FR_LEGS or _FR_WRAPPERS.match(text):
            continue
        named = re.search(r"\(([^()]*)\)", text)
        for part in ([named[1].strip()] if named else []) + [_FR_DIVISION.sub("", text).strip()]:
            part = re.sub(r"\s*\((?:rejoué|à rejouer|match d'appui)\)\s*$", "", part, flags=re.I)
            for pattern, label in _FR_ROUNDS:
                if pattern.match(part):
                    return label
            if m := _FR_NUMBERED.match(part):
                return f"Round {_FR_ORDINALS[m[1].lower()] if m[1] else int(m[2])}"
        return None
    return None


def french_turn_label(title: str) -> str | None:
    """A French box's own `titre`, when it names its round: `1er tour (rejoué)` → `Round 1`."""
    text = _unwrap(re.sub(r"\{\{\s*(\d+)\s*(er|re|e)\s*\}\}", r"\1\2", title, flags=re.I))
    text = re.sub(r"<br\s*/?>.*$", "", text).strip()
    return french_round_label((text,)) if text else None


def _fr_text(wikitext: str) -> str:
    """Wikitext as read, a template shown by its first argument (`{{date|3 mars}}`, `{{Rouge|Annulé}}`)
    and struck text (`<s>0 - 0</s>`) dropped."""
    text = re.sub(r"<s>.*?</s>|<del>.*?</del>", "", wikitext, flags=re.S)
    text = re.sub(r"\{\{\s*(\d+)\s*(?:er|re)\s*\}\}|\{\{\s*er\s*\}\}", lambda t: (t[1] or "") + " ", text, flags=re.I)
    for _ in range(3):
        text = re.sub(r"\{\{\s*(?:date|rouge|vert|gris|nobr|nowrap|small|petit|abréviation|abbr)\s*\|([^{}|]*)(?:\|[^{}]*)?\}\}", r"\1", text, flags=re.I)
    return _unwrap(text)


def _fr_day(value: str, years: tuple[int, int]) -> date | None:
    """`date`: `Dimanche 18 septembre 1921`, `{{date|3|janvier|2020}}`, `{{Date|03/01/2020}}` or a day and
    month alone, whose year is the season's first from July, else its last; None when absent."""
    if m := _FR_DATE_SLASH.search(value) or _FR_DATE_NUMBERS.search(value):
        return date(int(m[3]), int(m[2]), int(m[1]))
    text = re.sub(r"\{\{\s*(\d+)\s*(?:er|re)\s*\}\}|\{\{\s*er\s*\}\}", lambda t: t[1] or "", value, flags=re.I)
    candidates: list[tuple[int, str, str | None]] = []
    if m := _FR_DATE_PARTS.search(text):
        candidates.append((int(m[1]), m[2], m[3]))
    candidates += [(int(m[1]), m[2], m[3]) for m in _FR_TEXT_DATE.finditer(_fr_text(value))]
    for day, month_name, year in candidates:
        month = _FR_MONTHS.get(month_name.lower())
        if month:
            return date(int(year) if year else (years[0] if month >= 7 else years[1]), month, day)
    return None


def _fr_side(wikitext: str) -> tuple[str | None, str]:
    """A side's club: the first article `équipe 1` or `équipe 2` links, None when it links none, and the
    name it shows, without the division in brackets after it."""
    text = _REF.sub("", wikitext)
    text = re.sub(r"</?small>", "", re.sub(r"<small>.*?</small>", "", text, flags=re.S))
    text = re.sub(r"\([^()]*\[\[[^\]]*\]\][^()]*\)", "", text)  # a division in brackets, before or after the club
    for m in _WIKILINK.finditer(text):
        target = m[1].strip()
        if target and not re.match(r"^(?:fichier|file|image|catégorie|category)\s*:", target, re.I):
            return target.replace("_", " "), _FR_DIVISION.sub("", _unwrap(m[0])).strip()
    return None, _FR_DIVISION.sub("", _unwrap(text)).strip()


def _fr_goals(wikitext: str, home: bool) -> list[BoxGoal]:
    """One side's `buts 1` or `buts 2`: a line per scorer, their name and `{{but|53}}`, several minutes
    as `{{but|12||40}}`, each optionally noted `pen`/`sp` (a penalty) or `csc` (an own goal, listed under
    the side it counts for). A bare `{{but}}` is a goal without its minute."""
    out: list[BoxGoal] = []
    for line in re.split(r"<br\s*/?>|\n", _REF.sub("", wikitext)):
        templates = [m for m in _WIKI_TEMPLATE.finditer(line) if m[1].strip().lower() in ("but", "goal")]
        if not templates:
            continue
        name, article = _line_player(line)
        if name is None or _UNKNOWN_SCORER.match(name):
            continue
        for template in templates:
            args = [_unwrap(a).strip() for a in template[2].split("|")[1:]]
            # `{{but|12||40}}`: minutes separated by empty arguments; a note follows the minute it qualifies.
            goals: list[tuple[str, list[str]]] = []
            for a in args:
                if _FR_PENALTY.match(a) or _FR_OWN_GOAL.match(a):
                    if goals:
                        goals[-1][1].append(a)
                    else:
                        goals.append(("", [a]))
                elif a and a != "?":
                    goals.append((a, []))
                elif a == "?":
                    goals.append(("", []))
            for minute, notes in goals or [("", [])]:
                m = _MINUTE.match(minute.replace("'", ""))
                out.append(BoxGoal(
                    home, name, int(m[1]) if m else None, int(m[2]) if m and m[2] else None,
                    any(_FR_PENALTY.match(n) for n in notes), any(_FR_OWN_GOAL.match(n) for n in notes), article,
                ))
    return out


def parse_french_boxes(html: str, years: tuple[int, int]) -> list[CupBox]:
    """Every `{{Feuille de match}}` in the page, in page order; `years` the season's first and last."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[CupBox] = []
    for node in soup.select('[typeof~="mw:Transclusion"][data-mw]'):
        for name, params, _ in _templates_of(node):
            if name not in _FEUILLE:
                continue
            raw_score = params.get("score", "")
            if not params.get("équipe 1", "").strip() and not raw_score.strip():
                continue  # an empty box: a title or a gallery
            written = _heading(node)
            sides = (_fr_side(params.get("équipe 1", "")), _fr_side(params.get("équipe 2", "")))
            names = (sides[0][1], sides[1][1])
            turn = params.get("titre", "")
            if re.search(r"\bannulée?s?\b", _fr_text(turn), re.I) or _FR_NO_MATCH.match(_fr_text(raw_score)) or (raw_score.strip() and not _fr_text(raw_score)):
                continue  # called off: no match was played
            day = _fr_day(params.get("date", ""), years)
            if day is None and _fr_text(params.get("date", "")).strip() not in ("", "?"):
                out.append(CupBox(None, written, names, f"date {params.get('date', '')!r}", turn=turn))
                continue
            if not all(shown for _, shown in sides):
                out.append(CupBox(None, written, names, "a side without a club", turn=turn))
                continue
            home, away = (title or shown for title, shown in sides)
            unlinked = tuple(shown for title, shown in sides if title is None)
            score_text = re.sub(r"&nbsp;|\u00a0", " ", re.sub(r"<s>.*?</s>|<del>.*?</del>", "", raw_score, flags=re.S))
            awarded = bool(_FR_AWARDED.search(score_text))
            # `Tapis vert (2 - 1)`: the score on the pitch, before the result was awarded.
            m = _FR_SCORE.match(_unwrap(re.sub(r"^[^(\d]*\(", "", score_text) if awarded else score_text))
            if not m:
                if awarded:
                    continue  # a walkover without a score: no match was played
                if _FR_NO_RESULT.match(_fr_text(score_text)):
                    out.append(CupBox(None, written, names, "no result", turn=turn, unlinked=unlinked))
                    continue
                out.append(CupBox(None, written, names, f"score {raw_score!r}", turn=turn))
                continue
            score = (int(m[1]), int(m[2]))
            pens = _FR_SHOOTOUT.search(_unwrap(score_text)) or _FR_SCORE.match(_unwrap(params.get("score tab", "")))
            shootout = (int(pens[1]), int(pens[2])) if pens else None
            goals: tuple[BoxGoal, ...] | None = ()
            if score != (0, 0):
                h, a = _fr_goals(params.get("buts 1", ""), True), _fr_goals(params.get("buts 2", ""), False)
                goals = tuple(h + a) if (len(h), len(a)) == score else None
            box = MatchBox(
                day, home, away, score, shootout, awarded=awarded,
                extra_time=bool(_FR_EXTRA_TIME.search(score_text)) or shootout is not None, heading=written, goals=goals,
            )
            out.append(CupBox(box, written, names, turn=turn, unlinked=unlinked))
    return out


# Portuguese Wikipedia's cup match boxes, `{{Footballbox collapsible}}` with English parameters and
# `{{Footballbox}}` with Portuguese ones, read from Parsoid's `data-mw`: the club is the first link in
# `team1`/`time1` and `team2`/`time2`, beside its division in brackets (taca-de-portugal-from-portuguese-wikipedia D1).

_PT_BOXES = {"footballbox collapsible", "footballbox", "futebolbox", "footballbox2"}
_PT_MONTHS = {
    m: i
    for i, m in enumerate(
        ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"), 1
    )
} | {
    m: i
    for i, m in enumerate(
        ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"), 1
    )
}
_PT_START_DATE = re.compile(r"\{\{\s*start date\s*\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*(\d{1,2})\s*[|}]", re.I)
_PT_DAY_BEFORE_START_DATE = re.compile(r"(\d{1,2})\s*\{\{\s*start date\s*\|\s*(\d{4})\s*\|\s*(\d{1,2})\s*\|\s*[|}]", re.I)
_PT_TEXT_DATE = re.compile(r"\b(\d{1,2})\s*(?:º|ª)?\s+(?:de\s+)?([^\W\d]+)(?:\s+(?:de\s+)?(\d{4}))?\b", re.I)
_PT_SCORE = re.compile(r"^\s*(\d+)\s*[-–]\s*(\d+)")
_PT_PENS = re.compile(r"\(\s*(\d+)\s*[-–]\s*(\d+)\s*(?:\[\[[^\]]*\]\]|g\.p\.|pen|a\.?\s*p|nos pen)", re.I)
_PT_EXTRA_TIME = re.compile(r"prorroga|a\.\s*p\.|\bapós prolongamento|\bprol\.", re.I)
_PT_WALKOVER = re.compile(r"walkover|\bw\s*/\s*o\b|falta de comparência", re.I)
_PT_YES = {"y", "yes", "sim", "s", "x"}
_PT_PENALTY = re.compile(r"^(?:pen\.?|p\.?|pênalti|penálti|g\.p\.)$", re.I)
_PT_OWN_GOAL = re.compile(r"^(?:o\.?\s*g\.?|a\.?\s*g\.?|g\.c\.|gc|p\.b\.)$", re.I)
_PT_LEGS = {"1.ª mão", "2.ª mão", "1ª mão", "2ª mão", "primeira mão", "segunda mão", "jogos", "resultados", "partidas", "jogo de repetição", "repetição"}
_PT_WRAPPERS = re.compile(r"^(?:resultados|jogos|partidas|calendário|fase final|competição|eliminatórias|série [a-z0-9]+|grupo [a-z0-9]+)$", re.I)
_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8}
_PT_ORDINALS = {"primeira": 1, "segunda": 2, "terceira": 3, "quarta": 4, "quinta": 5, "sexta": 6, "sétima": 7}
_PT_NUMBERED = re.compile(
    r"^(?:(\d+)\s*\.?\s*[ªº]?|(" + "|".join(_ROMAN) + r")|(" + "|".join(_PT_ORDINALS) + r"))\s+eliminatória$", re.I
)
_PT_ROUNDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(?:eliminatória|fase)\s+(?:preliminar|prévia)$", re.I), "Preliminary round"),
    (re.compile(r"^dezasseis-avos[- ]de[- ]final$", re.I), "Round of 32"),
    (re.compile(r"^oitavos[- ]de[- ]final$", re.I), "Round of 16"),
    (re.compile(r"^quartos[- ]de[- ]final$", re.I), "Quarter-finals"),
    (re.compile(r"^meias?[- ]finais$|^meia[- ]final$", re.I), "Semi-finals"),
    (re.compile(r"^(?:a )?final$", re.I), "Final"),
]


def portuguese_round_label(headings: tuple[str, ...]) -> str | None:
    """The English round label of a Portuguese box's headings, innermost first: `3.ª Eliminatória` and
    `III Eliminatória` are `Round 3`, `Oitavos-de-Final` the `Round of 16`. Legs and wrappers say nothing;
    None when no heading names a round."""
    for heading in reversed(headings):
        text = " ".join(re.sub(r"\[.*?\]", "", heading).split()).strip(" :")
        if not text or text.lower() in _PT_LEGS or _PT_WRAPPERS.match(text):
            continue
        if m := _PT_NUMBERED.match(text):
            return f"Round {int(m[1]) if m[1] else _ROMAN[m[2].lower()] if m[2] else _PT_ORDINALS[m[3].lower()]}"
        for pattern, label in _PT_ROUNDS:
            if pattern.match(text):
                return label
        return None
    return None


def portuguese_turn_label(turn: str) -> str | None:
    """A Portuguese box's own `round`, when it names one: `Final` → `Final`; a series (`Serie A`) names none."""
    text = _unwrap(turn).strip()
    return portuguese_round_label((text,)) if text else None


def _pt_day(value: str, years: tuple[int, int]) -> date | None:
    """`date`/`data`: `{{Start date|2019|09|08}}`, `8 de setembro de 2019`, `8 Setembro 2019`, a day and month
    alone (the season's first year from July, else its last); None when absent."""
    if m := _PT_START_DATE.search(value):
        return date(int(m[1]), int(m[2]), int(m[3]))
    if m := _PT_DAY_BEFORE_START_DATE.search(value):  # `10 {{Start date|2021|2||df=y}}`: the day written before it
        return date(int(m[2]), int(m[3]), int(m[1]))
    for m in _PT_TEXT_DATE.finditer(_unwrap(value)):
        month = _PT_MONTHS.get(m[2].lower())
        if month:
            return date(int(m[3]) if m[3] else (years[0] if month >= 7 else years[1]), month, int(m[1]))
    return None


def _pt_goals(wikitext: str, home: bool) -> list[BoxGoal]:
    """One side's `goals1`/`gols1`: a line per scorer and `{{goal|53}}` (or `{{gol}}`), several minutes as
    `{{goal|12||40}}`, each optionally noted `pen.` (a penalty) or `o.g.` (an own goal, under the side it counts for)."""
    out: list[BoxGoal] = []
    for line in re.split(r"<br\s*/?>|\n", _REF.sub("", wikitext)):
        templates = [m for m in _WIKI_TEMPLATE.finditer(line) if m[1].strip().lower() in ("goal", "gol")]
        if not templates:
            continue
        name, article = _line_player(line)
        if name is None or _UNKNOWN_SCORER.match(name):
            continue
        for template in templates:
            goals: list[tuple[str, list[str]]] = []
            for a in (_unwrap(a).strip() for a in template[2].split("|")[1:]):
                if _PT_PENALTY.match(a) or _PT_OWN_GOAL.match(a):
                    if not goals:
                        goals.append(("", []))
                    goals[-1][1].append(a)
                elif a:
                    goals.append((a, []))
            for minute, notes in goals or [("", [])]:
                m = _MINUTE.match(minute.replace("'", ""))
                out.append(BoxGoal(
                    home, name, int(m[1]) if m else None, int(m[2]) if m and m[2] else None,
                    any(_PT_PENALTY.match(n) for n in notes), any(_PT_OWN_GOAL.match(n) for n in notes), article,
                ))
    return out


_PT_ILL = re.compile(r"\{\{\s*ill\s*\|([^{}]*)\}\}", re.I)
_PT_DIVISION_FIRST = re.compile(r"^\s*\([^()]{1,4}\)\s*")


def _pt_side(wikitext: str) -> tuple[str | None, str]:
    """A side's (linked article, shown name). An interlanguage link (`{{ill|en|Title|…|Shown}}`) names an article of
    another Wikipedia, so the club is shown without a link here, by its last name; a division before the name, as
    in `(D) Penedo Gordo`, is dropped."""
    if m := _PT_ILL.search(wikitext):
        args = [a.strip() for a in m[1].split("|") if a.strip() and "=" not in a]
        return None, _unwrap(args[-1]).strip(" '") if len(args) > 1 else ""
    title, shown = _fr_side(wikitext)
    return title, _PT_DIVISION_FIRST.sub("", shown).strip()


def parse_portuguese_boxes(html: str, years: tuple[int, int]) -> list[CupBox]:
    """Every `{{Footballbox collapsible}}` and `{{Footballbox}}` in the page, in page order; `years` the season's
    first and last."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[CupBox] = []
    for node in soup.select('[typeof~="mw:Transclusion"][data-mw]'):
        for name, params, _ in _templates_of(node):
            if name not in _PT_BOXES:
                continue
            def get(*keys: str, params: dict[str, str] = params) -> str:
                return next((params[k] for k in keys if params.get(k, "").strip()), "")

            written = _heading(node)
            sides = (_pt_side(get("team1", "time1", "equipa1")), _pt_side(get("team2", "time2", "equipa2")))
            names = (sides[0][1], sides[1][1])
            turn = get("round", "rodada", "fase")
            raw_score = re.sub(r"&ndash;|&nbsp;|\u00a0", lambda m: "–" if "ndash" in m[0] else " ", get("score", "placar", "resultado"))
            if _PT_WALKOVER.search(raw_score):
                continue  # a walkover isn't a match
            day = _pt_day(get("date", "data"), years)
            if day is None and _unwrap(get("date", "data")).strip() not in ("", "?"):
                out.append(CupBox(None, written, names, f"date {get('date', 'data')!r}", turn=turn))
                continue
            if not any(shown for _, shown in sides) and not _unwrap(raw_score).strip():
                continue  # an empty box, a placeholder
            if not all(shown for _, shown in sides):
                out.append(CupBox(None, written, names, "a side without a club", turn=turn))
                continue
            home, away = (title or shown for title, shown in sides)
            unlinked = tuple(shown for title, shown in sides if title is None)
            m = _PT_SCORE.match(_unwrap(raw_score))
            if not m:
                reason = "no result" if not _unwrap(raw_score).strip(" ?") else f"score {raw_score!r}"
                out.append(CupBox(None, written, names, reason, turn=turn, unlinked=unlinked))
                continue
            score = (int(m[1]), int(m[2]))
            pens = _PT_SCORE.match(_unwrap(get("penaltyscore", "penaltis", "pênaltis", "penáltis"))) or _PT_PENS.search(raw_score)
            shootout = (int(pens[1]), int(pens[2])) if pens else None
            extra = _unwrap(get("aet", "prorrogação", "prolongamento")).lower() in _PT_YES or bool(_PT_EXTRA_TIME.search(raw_score))
            goals: tuple[BoxGoal, ...] | None = ()
            if score != (0, 0):
                h, a = _pt_goals(get("goals1", "gols1"), True), _pt_goals(get("goals2", "gols2"), False)
                goals = tuple(h + a) if (len(h), len(a)) == score else None
            box = MatchBox(day, home, away, score, shootout, extra_time=extra or shootout is not None, heading=written, goals=goals)
            out.append(CupBox(box, written, names, turn=turn, unlinked=unlinked))
    return out


# Dutch Wikipedia's cup seasons: results tables (`Datum | Wedstrijd | Uitslag | Scoreverloop`), a row per match
# with the clubs as `Home – Away` and each goal with its running score, and `{{Footballbox2}}` in later seasons
# (knvb-cup-from-dutch-wikipedia D1).

_NL_MONTHS = {
    m: i
    for i, m in enumerate(
        ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december"), 1
    )
}
_NL_DATE = re.compile(r"\b(\d{1,2})\s+([^\W\d]+)\s+(\d{4})\b")
_NL_TABLE = ["datum", "wedstrijd", "uitslag", "scoreverloop"]
_NL_SCORE = re.compile(r"^\(?\s*(\d+)\s*[–−-]\s*(\d+)")
_NL_EXTRA_TIME = re.compile(r"\bn\.?\s*v\.?(?:\W|$)|\bn\.s\.d\.|\bnv\b|verlenging|golden goal|sudden death", re.I)
_NL_SHOOTOUT = re.compile(r"\(\s*(\d+)\s*[–−-]\s*(\d+)\s*(?:pen\.?|n\.?s\.?|strafschoppen)\s*\)", re.I)
_NL_NO_MATCH = re.compile(r"vrijgeloot|trekt zich terug|teruggetrokken|afgelast|niet gespeeld|verboden|geannuleerd|gestaakt|walk[- ]?over|w\.o\.", re.I)
_NL_AWARDED = re.compile(r"reglementair|toegewezen|groene tafel", re.I)
_NL_GOAL = re.compile(r"(\d+)(?:\s*\+\s*(\d+))?\s*'\s*(.*?)\s+(\d+)\s*[–−-]\s*(\d+)(?=\s*(?:,|$|\(|\n))")
_NL_PENALTY = re.compile(r"\((?:\x01[^\x02]*\x02)?\s*(?:pen\.?|p|strafschop)\s*(?:\x03)?\)", re.I)
_NL_OWN_GOAL = re.compile(r"\((?:\x01[^\x02]*\x02)?\s*(?:e\.\s*d\.?|eigen doelpunt)\s*(?:\x03)?\)", re.I)
_NL_LEGS = {"replay", "replays", "beslissingswedstrijd", "heenwedstrijd", "terugwedstrijd", "wedstrijden", "wedstrijd", "uitslagen"}
_NL_WRAPPERS = re.compile(
    r"^(?:wedstrijden|uitslagen|hoofdtoernooi|voorrondes|kwalificatierondes|programma|district .*|knock-?out ?fase|groepsfase|toernooi|eindtoernooi|finales)$",
    re.I,
)
_NL_BOXES = _FOOTBALLBOX | {"footballbox", "footballbox collapsible"}
_NL_ORDINALS = {"eerste": 1, "tweede": 2, "derde": 3, "vierde": 4, "vijfde": 5, "zesde": 6, "zevende": 7}
_NL_ROUND = re.compile(r"^(?:(\d+)\s*e|(" + "|".join(_NL_ORDINALS) + r"))\s+ronde$", re.I)
_NL_QUALIFYING = re.compile(r"^(?:(\d+)\s*e|(" + "|".join(_NL_ORDINALS) + r"))\s+(kwalificatieronde|voorronde)$", re.I)
_NL_ROUNDS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^voorronde$", re.I), "Preliminary round"),
    (re.compile(r"^kwalificatieronde$", re.I), "Qualifying"),
    (re.compile(r"^groep\s+([\w-]+)$", re.I), r"Group \1"),
    (re.compile(r"^(?:achtste finales?|1/8 finales?)$", re.I), "Round of 16"),
    (re.compile(r"^kwartfinales?$", re.I), "Quarter-finals"),
    (re.compile(r"^halve finales?$", re.I), "Semi-finals"),
    (re.compile(r"^finale$", re.I), "Final"),
    (re.compile(r"^(?:verliezersfinale|troostfinale|wedstrijd om de derde plaats)$", re.I), "Third place"),
]


def dutch_round_label(headings: tuple[str, ...]) -> str | None:
    """The English round label of a Dutch table's or box's headings, outermost first: `Eerste ronde / Groep 13` →
    `Round 1 / Group 13`, `Tweede kwalificatieronde` → `Qualifying round 2`, `Kwartfinales / Replay` →
    `Quarter-finals`. None when a heading doesn't translate."""
    parts: list[str] = []
    for h in headings:
        h = " ".join(re.sub(r"\[.*?\]", "", h).split()).strip(" :")
        if not h or h.lower() in _NL_LEGS or _NL_WRAPPERS.match(h):
            continue
        if m := _NL_ROUND.match(h):
            parts.append(f"Round {int(m[1]) if m[1] else _NL_ORDINALS[m[2].lower()]}")
            continue
        if m := _NL_QUALIFYING.match(h):
            n = int(m[1]) if m[1] else _NL_ORDINALS[m[2].lower()]
            parts.append(f"Qualifying round {n}" if m[3].lower() == "kwalificatieronde" else f"Preliminary round {n}")
            continue
        for pattern, label in _NL_ROUNDS:
            if pattern.match(h):
                parts.append(pattern.sub(label, h))
                break
        else:
            return None
    return " / ".join(parts) or None


def _nl_day(text: str) -> date | None:
    """`9 oktober 1985`, with or without a weekday; None when absent or not a Dutch date."""
    m = _NL_DATE.search(text)
    month = _NL_MONTHS.get(m[2].lower()) if m else None
    return date(int(m[3]), month, int(m[1])) if m and month else None


def _nl_marked(cell: Tag) -> str:
    """A cell's text with each link marked `\x01title\x02shown\x03`, files and categories dropped."""
    out: list[str] = []
    for el in cell.descendants:
        if isinstance(el, Tag) and el.name == "a":
            title = str(el.get("title") or "")
            if title and not re.match(r"^(?:Bestand|File|Categorie):", title):
                out.append(f"\x01{title}\x02{el.get_text(' ', strip=True)}\x03")
        elif isinstance(el, NavigableString) and el.find_parent("a") is None:
            out.append(str(el))
    return " ".join("".join(out).split())


def _nl_sides(cell: Tag) -> tuple[tuple[str | None, str], tuple[str | None, str]] | None:
    """The match cell's (linked article, shown name) for each side of `Home – Away`; None when it doesn't split."""
    text = _nl_marked(cell)
    # A dash between the sides, `Ajax – Sparta` or one beside a link (`Roda JC- sc Heerenveen`), never one inside a link.
    parts = re.split(r"\s*[–−]\s*(?![^\x01]*\x03)", text, maxsplit=1)
    if len(parts) != 2:
        parts = re.split(r"\s+-\s+(?![^\x01]*\x03)|(?<=\x03)\s*-\s*|\s*-\s*(?=\x01)", text, maxsplit=1)
    if len(parts) != 2:
        return None

    def side(part: str) -> tuple[str | None, str]:
        part = re.sub(r"\s*\((?:[^()\x01]|\x01[^\x03]*\x03)*\)\s*$", "", part.strip())  # a division or note after it
        link = re.search(r"\x01([^\x02]*)\x02([^\x03]*)\x03", part)
        shown = re.sub(r"\x01[^\x02]*\x02([^\x03]*)\x03", r"\1", part).strip(" '*")
        return (link[1] if link else None), shown

    return side(parts[0]), side(parts[1])


def _nl_goals(cell: Tag, score: tuple[int, int]) -> tuple[BoxGoal, ...] | None:
    """`54' Gerald Vanenburg 1-0, 74' Marco van Basten (pen) 2-0`: each goal goes to the side whose count its running
    score raises, so an own goal (`e.d.`) counts for the side it benefits. None unless the running scores step one goal
    at a time up to the score."""
    if score == (0, 0):
        return ()
    text = _nl_marked(cell)
    goals: list[BoxGoal] = []
    count = (0, 0)
    for m in _NL_GOAL.finditer(text):
        after = (int(m[4]), int(m[5]))
        if after == (count[0] + 1, count[1]):
            home = True
        elif after == (count[0], count[1] + 1):
            home = False
        else:
            return None
        who = m[3]
        link = re.search(r"\x01([^\x02]*)\x02([^\x03]*)\x03", who)
        shown = re.sub(r"\x01[^\x02]*\x02([^\x03]*)\x03", r"\1", re.sub(r"\([^()]*\)", "", who)).strip(" ,")
        article = link[1] if link and not re.match(r"^(?:Strafschop|Eigen doelpunt)$", link[1]) else None
        name = article or shown
        if not name:
            return None
        goals.append(BoxGoal(home, _DISAMBIGUATION.sub("", name), int(m[1]), int(m[2]) if m[2] else None,
                             bool(_NL_PENALTY.search(who)), bool(_NL_OWN_GOAL.search(who)), article))
        count = after
    return tuple(goals) if count == score else None


def _nl_box(written: tuple[str, ...], sides: tuple[tuple[str | None, str], tuple[str | None, str]], day: date | None,
            score_text: str, notes: str, goals: Callable[[tuple[int, int]], tuple[BoxGoal, ...] | None]) -> CupBox | None:
    """A `CupBox` of one Dutch row or box; None when it is no match (a bye, a withdrawal, called off)."""
    names = (sides[0][1], sides[1][1])
    if _NL_NO_MATCH.search(score_text) or (not _NL_SCORE.match(score_text) and _NL_NO_MATCH.search(notes)):
        return None
    if not all(shown for _, shown in sides):
        return CupBox(None, written, names, "a side without a club")
    m = _NL_SCORE.match(score_text)
    unlinked = tuple(shown for title, shown in sides if title is None)
    if not m:
        return CupBox(None, written, names, "no result" if not score_text.strip(" ?-–") else f"score {score_text!r}", unlinked=unlinked)
    score = (int(m[1]), int(m[2]))
    pens = _NL_SHOOTOUT.search(score_text) or _NL_SHOOTOUT.search(notes)
    shootout = (int(pens[1]), int(pens[2])) if pens and score[0] == score[1] else None
    extra = bool(_NL_EXTRA_TIME.search(score_text)) or shootout is not None or "strafschoppen" in notes.lower()
    home, away = (title or shown for title, shown in sides)
    awarded = bool(_NL_AWARDED.search(notes))
    box = MatchBox(day, home, away, score, shootout, awarded=awarded, extra_time=extra, heading=written,
                   goals=None if awarded else goals(score))
    return CupBox(box, written, names, unlinked=unlinked)


def parse_dutch_cup(html: str) -> list[CupBox]:
    """Every match of a Dutch cup page, in page order: the rows of its `Datum | Wedstrijd | Uitslag | Scoreverloop`
    tables and its `{{Footballbox2}}` boxes."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[CupBox] = []
    for node in soup.find_all(["table", "div"]):
        if node.name == "table" and "mw:Transclusion" not in str(node.get("typeof") or ""):
            head = [th.get_text(" ", strip=True).lower() for th in node.find_all("th")][:4]
            if head != _NL_TABLE:
                continue
            written = _heading(node)
            for tr in node.find_all("tr"):
                tds: list[Tag] = list(tr.find_all("td", recursive=False))
                if len(tds) != 4:
                    continue
                sides = _nl_sides(tds[1])
                if sides is None:
                    continue
                score_text = tds[2].get_text(" ", strip=True)
                notes = tds[3].get_text(" ", strip=True)
                cell = tds[3]
                box = _nl_box(written, sides, _nl_day(tds[0].get_text(" ", strip=True)), score_text, notes,
                              lambda score, cell=cell: _nl_goals(cell, score))
                if box is not None:
                    out.append(box)
        if "mw:Transclusion" in str(node.get("typeof") or "") and node.get("data-mw"):
            for name, params, _ in _templates_of(node):
                if name not in _NL_BOXES:
                    continue
                written = _heading(node)
                sides = ((_first_link(params.get("team1", "")), _unwrap(params.get("team1", "")).strip()),
                         (_first_link(params.get("team2", "")), _unwrap(params.get("team2", "")).strip()))
                score_text = " ".join(BeautifulSoup(_unwrap(params.get("score", ""), italics=True), "html.parser").get_text(" ").split())
                score_text = score_text.replace("\u00a0", " ")
                box = _nl_box(written, sides,
                              _nl_day(_unwrap(params.get("date", ""))), score_text, "",
                              lambda score, params=params: _counted_goals(params, f"{score[0]} – {score[1]}"))
                if box is not None:
                    out.append(box)
    return out


# Russian Wikipedia's results grids (la-liga-dates-from-russian-wikipedia D1): rows link the clubs in
# table order, columns are numbered in the same order, and each cell's `{{comment}}` tooltip gives the
# match's matchday and date, `15-й тур, 17 декабря 1950`.
_RU_MONTHS = {
    m: i + 1
    for i, m in enumerate("января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split())
}
_RU_TIP = re.compile(r"^(?:(\d+)-й\s+тур\s*,\s*)?(\d{1,2})\s+([а-я]+)\s+(\d{4})(?:\s+года?)?$")
_RU_SCORE = re.compile(r"^(\d+)\s*[:–−-]\s*(\d+)$")


@dataclass(frozen=True)
class DatedGridCell:
    row: int
    column: int
    score: tuple[int, int] | None
    matchday: int | None
    day: date | None
    text: str


@dataclass(frozen=True)
class DatedGrid:
    rows: list[str]  # club article titles, in row order; the Nth column is the Nth row's club
    row_names: list[str]
    cells: list[DatedGridCell]  # every cell off the diagonal, row by row


def russian_tip(tip: str) -> tuple[int | None, date]:
    """A cell's tooltip read as its matchday and date: `15-й тур, 17 декабря 1950` → (15, 1950-12-17)."""
    m = _RU_TIP.match(" ".join(tip.split()).lower())
    if not m or m[3] not in _RU_MONTHS:
        raise ValueError(f"tooltip {tip!r} doesn't read as a matchday and date")
    return (int(m[1]) if m[1] else None), date(int(m[4]), _RU_MONTHS[m[3]], int(m[2]))


def parse_dated_grids(html: str, dates: bool = True) -> list[DatedGrid]:
    """Every square results grid whose columns are numbered 1 to N, in any order, and whose rows link
    their club, in page order. The Nth column is the Nth row's club. Without `dates`, tooltips are
    left unread, for a cross-check that compares scores only (cross-check-wikipedia-seasons D2)."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[DatedGrid] = []
    for table in soup.find_all("table"):
        rows = list(table.find_all("tr"))
        if len(rows) < 3:
            continue
        head = [_text(c) for c in _cells(rows[0])[1:]]
        if len(head) < 2 or sorted(head, key=lambda h: int(h) if h.isdigit() else 0) != [str(i + 1) for i in range(len(head))]:
            continue
        body = [cells for cells in (_cells(r) for r in rows[1:]) if cells]
        if len(body) != len(head):  # not square: a table of positions by matchday, numbered 1 to the last
            continue
        if any(len(cells) != len(head) + 1 for cells in body):
            raise ValueError(f"a grid numbered 1 to {len(head)} has rows of another length")
        titles = [_link_title(r[0]) for r in body]
        if any(t is None for t in titles):
            raise ValueError("a row of a numbered grid links no club")
        # Columns pair with rows by position, whatever their numbers say: some grids number them by
        # another order, yet their cells are the row clubs' in table order, as the diagonal shows.
        if any(_text(row[i + 1]) for i, row in enumerate(body)):
            raise ValueError("a numbered grid has a result on its diagonal")
        cells: list[DatedGridCell] = []
        for i, row in enumerate(body):
            for j, cell in enumerate(row[1:]):
                if i == j:
                    continue
                tip = cell.find("span", title=True)
                text = " ".join((tip if isinstance(tip, Tag) else cell).get_text(" ").split())
                m = _RU_SCORE.match(text)
                score = (int(m[1]), int(m[2])) if m else None
                matchday, day = russian_tip(str(tip["title"])) if dates and isinstance(tip, Tag) else (None, None)
                cells.append(DatedGridCell(i, j, score, matchday, day, text))
        out.append(DatedGrid(cast(list[str], titles), [_row_name(r[0]) for r in body], cells))
    return out

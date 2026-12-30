"""Wikipedia "<edition> squads" articles: team sections, their rows and coach lines, and how they
annotate the squad entries the squad files create (change wikipedia-squads-and-coaches, D2–D3).

Pure functions over rendered HTML (REST `page/html`) and plain values; the sync stores the result.
"""

import re
from collections import defaultdict
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from urllib.parse import unquote

from bs4 import BeautifulSoup, Tag

from football_api.domain.enums import CoachRole
from football_api.ingestion.openfootball.names import fold

# The paragraph above a squad table naming its coaches: `Head coach: …`, `Head coaches: … and …`,
# `Coach: …`, `Manager: …`, `Caretaker manager: …`.
_COACH_LINE = re.compile(r"^\s*(?P<label>(?:caretaker\s+)?(?:head\s+)?(?:coach|coaches|manager|managers))\s*:\s*(?P<names>.+)$", re.I)
_NAME_SEPARATORS = re.compile(r"(?:\s+and\s+|\s*[,&/]\s*)(?![^(]*\))")  # not inside a note in parentheses
_NOTES = re.compile(r"\(([^)]*)\)")
# A coach line that names nobody: `n/i` (no information), `n/a`, `unknown`, `none`, a dash or `?`; and a
# committee, which isn't a person (euro-and-copa-america-squads D4).
_NO_COACH = re.compile(r"^(?:n\s*/\s*[ai]|unknown|none|\?|[-–—])$", re.I)
_COMMITTEE = re.compile(r"\bcommittee\b", re.I)
_INTERIM = re.compile(r"^\s*(?:interim|caretaker)\s*$", re.I)
# `Cha Bum-kun (fired after two matches, replaced by Kim Pyung-seok for the final match)`
_REPLACED_BY = re.compile(r"\breplaced by\s+(?P<name>.+?)(?:\s+for\b.*)?$", re.I)
_PARENS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_HEADING = re.compile(r"^h[2-4]$")


@dataclass(frozen=True)
class SquadRow:
    shirt: int | None
    position: str | None
    name: str  # as the article writes it: the link text, or the cell text without notes
    title: str | None  # the linked article, None for an unlinked name or a red link
    dob: date | None
    nation: str | None  # the `Nation` column of club squads (a FIFA code)


@dataclass(frozen=True)
class Coach:
    name: str
    title: str | None
    role: CoachRole


@dataclass(frozen=True)
class SquadSection:
    heading: str
    rows: tuple[SquadRow, ...]
    coaches: tuple[Coach, ...]


def _article(link: Tag) -> str | None:
    """The article a link points at; None for a red link, an external link or a fragment."""
    href = link.get("href")
    if not isinstance(href, str) or not href.startswith("./") or "redlink=1" in href:
        return None
    if "new" in (link.get("class") or []):
        return None
    title = link.get("title")
    if isinstance(title, str) and title:
        return title
    return unquote(href[2:].split("#", 1)[0]).replace("_", " ") or None


def _links(node: Tag) -> list[Tag]:
    """Links outside flag icons (a foreign coach's line starts with their country's flag)."""
    return [a for a in node.find_all("a", href=True) if not a.find_parent(class_="flagicon")]


def _text(node: Tag) -> str:
    for sup in node.find_all("sup"):
        sup.decompose()
    return " ".join(node.get_text(" ", strip=True).split())


def _header(table: Tag) -> list[str] | None:
    rows = table.find_all("tr")
    if not rows:
        return None
    cells = rows[0].find_all(["th", "td"], recursive=False)
    names = [_text(c) for c in cells]
    return names if "Player" in names and "Pos." in names else None


def _row(cells: dict[str, Tag]) -> SquadRow | None:
    player = cells.get("Player")
    if player is None:
        return None
    links = _links(player)
    name = links[0].get_text(" ", strip=True) if links else _PARENS.sub("", _text(player)).strip()
    if not name:
        return None
    shirt_cell, pos_cell, nation_cell = cells.get("No."), cells.get("Pos."), cells.get("Nation")
    shirt = _text(shirt_cell) if shirt_cell else ""
    bday = player.find_parent("tr").select_one(".bday") if player.find_parent("tr") else None  # type: ignore[union-attr]
    dob: date | None = None
    if bday is not None:
        try:
            dob = date.fromisoformat(bday.get_text(strip=True))
        except ValueError:
            dob = None
    position = re.sub(r"^\d+\s*", "", _text(pos_cell)) if pos_cell else None
    return SquadRow(
        shirt=int(shirt) if shirt.isdigit() else None,
        position=position or None,
        name=name,
        title=_article(links[0]) if links else None,
        dob=dob,
        nation=_nation(nation_cell) if nation_cell else None,
    )


def _nation(cell: Tag) -> str | None:
    for flag in cell.select(".flagicon"):
        flag.decompose()
    return _text(cell) or None


def _coaches(heading: Tag, table: Tag) -> tuple[Coach, ...]:
    """The first coach line between the section's heading and its first table."""
    for node in heading.find_all_next():
        if node is table:
            return ()
        if node.name not in ("p", "dl", "dd", "div", "li"):
            continue
        if node.find("table") is not None:  # a wrapper around the table itself
            continue
        line = _COACH_LINE.match(_text(_copy(node)))
        if line is None:
            continue
        role = CoachRole.CARETAKER if line["label"].lower().startswith("caretaker") else CoachRole.HEAD_COACH
        links = [(a.get_text(" ", strip=True), _article(a)) for a in _links(node)]

        def coach(name: str, role: CoachRole) -> Coach:
            title = next((t for text, t in links if text and fold(text) == fold(name)), None)
            if title is None:
                title = next((t for text, t in links if text and fold(text) in fold(name)), None)
            return Coach(name=name, title=title, role=role)

        coaches: list[Coach] = []
        if _NO_COACH.match(_PARENS.sub("", line["names"]).strip(" .;")):
            return ()
        for raw in _NAME_SEPARATORS.split(line["names"]):
            notes = _NOTES.findall(raw)
            name = _PARENS.sub("", raw).strip(" .;")
            if not name or _COMMITTEE.search(name):
                continue
            interim = any(_INTERIM.match(n) for n in notes)
            coaches.append(coach(name, CoachRole.CARETAKER if interim else role))
            # A coach replaced during the tournament: the replacement is a caretaker (replacement-coaches D1).
            coaches += [coach(m["name"].strip(" .;"), CoachRole.CARETAKER) for n in notes if (m := _REPLACED_BY.search(n))]
        return tuple(coaches)
    return ()


def _copy(node: Tag) -> Tag:
    return BeautifulSoup(str(node), "html.parser")  # type: ignore[return-value]


def shared_qids(sections: list[SquadSection], qids: Mapping[str, str]) -> set[str]:
    """QIDs that rows of more than one section link, or rows of one section under different titles:
    no player plays for two teams of one tournament, and two articles of one item are no player's
    own (the 2000 Africa Cup of Nations article links four players' redirects back to the squads
    article itself; the 2019 Club World Cup's links Hienghène's Geordy Gony and Brice Dahité, whose
    articles are one item), so its rows count as unlinked (afcon-squads D2, people-from-scorer-names
    D5). One title twice in a squad stays: the identity pass gives its QID to one person."""
    sections_of: dict[str, set[int]] = defaultdict(set)
    titles_of: dict[tuple[str, int], set[str]] = defaultdict(set)
    for i, section in enumerate(sections):
        for row in section.rows:
            if row.title and (qid := qids.get(row.title)):
                sections_of[qid].add(i)
                titles_of[(qid, i)].add(row.title)
    return {q for q, found in sections_of.items() if len(found) > 1} | {q for (q, _), t in titles_of.items() if len(t) > 1}


def row_item_names(
    qids: Mapping[str, str], shared: set[str], names: Mapping[str, Sequence[str]]
) -> dict[str, Sequence[str]]:
    """Article title → the seeded names of its item, for titles whose item is a player's own (not
    in `shared`) and has names (pair-squad-rows-by-wikidata-names D1, D2)."""
    return {t: found for t, q in qids.items() if q not in shared and (found := names.get(q))}


def squad_titles(sections: list[SquadSection]) -> set[str]:
    """The articles a squads article's rows and coach lines link."""
    return {r.title for s in sections for r in s.rows if r.title} | {c.title for s in sections for c in s.coaches if c.title}


def parse_squad_sections(html: str) -> list[SquadSection]:
    """One section per heading that has squad tables (`No.`, `Pos.`, `Player` columns), in article
    order; two tables under one heading (a club squad split in columns) are one section."""
    soup = BeautifulSoup(html, "html.parser")
    order: list[int] = []
    found: dict[int, tuple[Tag, Tag, list[SquadRow]]] = {}  # heading id → heading, first table, rows
    for table in soup.find_all("table"):
        header = _header(table)
        if header is None:
            continue
        heading = table.find_previous(_HEADING)
        if heading is None:
            continue
        key = id(heading)
        if key not in found:
            found[key] = (heading, table, [])
            order.append(key)
        rows = found[key][2]
        for tr in table.find_all("tr")[1:]:
            cells = tr.find_all(["th", "td"], recursive=False)
            if len(cells) != len(header):
                continue
            row = _row(dict(zip(header, cells, strict=True)))
            if row is not None:
                rows.append(row)
    sections: list[SquadSection] = []
    for key in order:
        heading, table, rows = found[key]
        sections.append(SquadSection(_text(_copy(heading)), tuple(rows), _coaches(heading, table)))
    return sections


# --- matching ------------------------------------------------------------------------


@dataclass(frozen=True)
class EntryFacts:
    """What a squad entry says, for matching: its listed name, shirt number and date of birth."""

    name: str
    shirt: int | None
    dob: date | None


def _words(name: str) -> set[str]:
    return set(fold(name).split())


def match_strength(row: SquadRow, entry: EntryFacts, item_names: Sequence[str] = ()) -> int:
    """How strongly a row names an entry (design D3): 3 equal names, 2 equal dates of birth,
    1 equal shirt numbers, each with a second fact that agrees; 0 for no match. The second fact for
    a shirt number may be a name word shared with `item_names`, the seeded names of the row's
    Wikidata item (pair-squad-rows-by-wikidata-names D1)."""
    shirts_known = row.shirt is not None and entry.shirt is not None
    same_shirt = shirts_known and row.shirt == entry.shirt
    same_dob = row.dob is not None and row.dob == entry.dob
    entry_words = _words(entry.name)
    shared_word = bool(_words(row.name) & entry_words)
    if fold(row.name) == fold(entry.name) and (same_shirt or same_dob or not shirts_known):
        return 3
    if same_dob and (same_shirt or shared_word):
        return 2
    if same_shirt and (shared_word or any(_words(name) & entry_words for name in item_names)):
        return 1
    return 0


def match_rows[K: Hashable](
    rows: Sequence[SquadRow],
    entries: Sequence[tuple[K, EntryFacts]],
    item_names: Mapping[str, Sequence[str]] | None = None,
) -> dict[K, SquadRow]:
    """Each row annotates the entry it matches most strongly, if that entry is unique; rows go in
    article order and an entry is taken once. `item_names` gives the seeded names of the item a
    row's article title links, if any."""
    free = dict(entries)
    names = item_names or {}
    out: dict[K, SquadRow] = {}
    for row in rows:
        known = names.get(row.title, ()) if row.title else ()
        scored = sorted(((match_strength(row, facts, known), key) for key, facts in free.items()), key=lambda s: -s[0])
        if not scored or scored[0][0] == 0 or (len(scored) > 1 and scored[1][0] == scored[0][0]):
            continue
        key = scored[0][1]
        out[key] = row
        del free[key]
    return out


def section_team[T: Hashable](
    section: SquadSection, teams: Mapping[T, Sequence[EntryFacts]], taken: set[T]
) -> T | None:
    """The team whose entries match most of the section's rows, if unique, covering at least half
    of them, and not taken by an earlier section (design D3)."""
    def matched(facts: Sequence[EntryFacts]) -> int:
        return sum(1 for row in section.rows if any(match_strength(row, f) for f in facts))

    scores = sorted(((matched(f), t) for t, f in teams.items() if t not in taken), key=lambda s: -s[0])
    if not scores or scores[0][0] * 2 < len(section.rows) or scores[0][0] == 0:
        return None
    if len(scores) > 1 and scores[1][0] == scores[0][0]:
        return None
    return scores[0][1]


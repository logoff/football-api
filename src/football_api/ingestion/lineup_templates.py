"""German Wikipedia's `{{Fußball Gruppenspiel}}`: a match's line-ups, substitutions and cards
(lineups-from-german-wikipedia D2), read from the template's parameters in Parsoid's `data-mw`.

`HEIM SPIELER` lists the starters by formation line (` – `), commas within a line, `{{Kapitän}}`
for the captain and, in brackets after a starter, who replaced them: `Pogba (77. Martial)`, a
chain `Valdez (74. Santa Cruz, 81. Martínez)`; the minute is also written `({{Einwechslung|74}} Santa Cruz)`. Some pages give minutes only instead:
`{{Auswechslung|82}}` on the starter, `{{Einwechslung|82}}` on a player below `'''Reserve'''`.
"""

import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import date

from bs4 import BeautifulSoup

from football_api.domain.enums import CardKind
from football_api.ingestion.wikipedia import Minute, templates_of

TEMPLATE = "fußball gruppenspiel"
STARTERS = 11

_MONTHS = {
    m: i for i, m in enumerate(
        ("januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"), 1
    )
} | {"jänner": 1}
_DATE = re.compile(r"(\d{1,2})\.\s*([A-Za-zÄäÖöÜü]+)(?:\s+(\d{4}))?")
# `[[Datei:Captain sports.svg|12px|Kapitän der Mannschaft]]`: an image, the captain's mark on some pages.
_FILE = re.compile(r"\[\[\s*(?:Datei|Bild|File|Image)\s*:[^\]]*\]\]", re.I)
_REF = re.compile(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", re.S | re.I)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_BR = re.compile(r"<br\s*/?>", re.I)
_RESERVE = re.compile(r"'''\s*Reserve\s*'''", re.I)
_LINK = re.compile(r"\[\[([^\]|]*)(?:\|([^\]]*))?\]\]")
_TEMPLATE = re.compile(r"\{\{([^{}|]*)((?:\|[^{}]*)?)\}\}")
# `77.`, `90.+4′`, `90+4`, `120.`: a minute and its added time.
_MINUTE = re.compile(r"^\s*(\d+)\s*\.?\s*(?:\+\s*(\d+)\s*\.?)?\s*[′']?\s*")
_DISAMBIGUATION = re.compile(r"\s*\([^)]*\)$")
_ON_IN_BRACKET = re.compile(r"\{\{\s*einwechslung\s*\|\s*([^{}|]*?)\s*\}\}\s*", re.I)  # `(\{\{Einwechslung|119\}\} Kepa)` is `(119. Kepa)`


@dataclass(frozen=True)
class TemplatePlayer:
    name: str  # as the template shows it: a link's text, or plain text
    article: str | None  # the German article its link names


@dataclass(frozen=True)
class TemplateStarter:
    player: TemplatePlayer
    line: int | None  # 1-based formation line; None from an English line-up table (lineups-from-english-tables D1)
    captain: bool


@dataclass(frozen=True)
class TemplateSubstitution:
    minute: Minute
    off: TemplatePlayer
    on: TemplatePlayer


@dataclass(frozen=True)
class TemplateCard:
    name: str  # as the card field writes it, often the surname alone
    kind: CardKind
    minute: Minute | None


@dataclass(frozen=True)
class TemplateSide:
    starters: tuple[TemplateStarter, ...]
    came_on: tuple[TemplatePlayer, ...]  # every player who came on, in order of coming on
    substitutions: tuple[TemplateSubstitution, ...]
    paired: bool  # every change says who replaced whom (D4); else `substitutions` is empty
    cards: tuple[TemplateCard, ...] = ()
    captain_on: frozenset[str] = field(default_factory=frozenset[str])  # names of substitutes marked captain
    team: str | None = None  # the article `NAME` links: the club or country (more-lineups-from-german-wikipedia D2)


@dataclass(frozen=True)
class LineupTemplate:
    day: date | None
    home: TemplateSide
    away: TemplateSide


def _day(text: str, year: int | None) -> date | None:
    """`10. Juni 2016 um 21:00 Uhr`, `Mittwoch, [[13. Juni]] [[1984]]`: the day, links unwrapped;
    `11. Juni um 17:45 Uhr` in `year`."""
    m = next((m for m in _DATE.finditer(_LINK.sub(lambda link: link[2] or link[1], text)) if m[2].lower() in _MONTHS), None)
    if m is None or (m[3] is None and year is None):
        return None
    try:
        return date(int(m[3]) if m[3] else year or 0, _MONTHS[m[2].lower()], int(m[1]))
    except ValueError:
        return None


def _split(text: str, separators: tuple[str, ...]) -> list[str]:
    """`text` cut at each separator outside links, templates and brackets."""
    parts: list[str] = []
    depth = {"[[": 0, "{{": 0, "(": 0}
    start = i = 0
    while i < len(text):
        if text.startswith(("[[", "{{"), i):
            depth[text[i : i + 2]] += 1
            i += 2
            continue
        if text.startswith("]]", i) and depth["[["]:
            depth["[["] -= 1
            i += 2
            continue
        if text.startswith("}}", i) and depth["{{"]:
            depth["{{"] -= 1
            i += 2
            continue
        if not depth["[["] and not depth["{{"]:
            if text[i] == "(":
                depth["("] += 1
            elif text[i] == ")" and depth["("]:
                depth["("] -= 1
            elif not depth["("]:
                sep = next((s for s in separators if text.startswith(s, i)), None)
                if sep is not None:
                    parts.append(text[start:i])
                    i += len(sep)
                    start = i
                    continue
        i += 1
    parts.append(text[start:])
    return [p.strip() for p in parts if p.strip()]


def _players(chunk: str) -> list[str]:
    """A comma-separated chunk cut before each link after its first, outside brackets: some pages
    leave out the comma between two players (`[[Ceulemans]] {{Kapitän}} [[Vandereycken]]`)."""
    parts: list[str] = []
    depth = 0
    start = i = 0
    linked = False
    while i < len(chunk):
        if chunk.startswith("{{", i):
            end = chunk.find("}}", i)
            i = len(chunk) if end < 0 else end + 2
            continue
        if chunk.startswith("[[", i):
            if not depth:
                if linked:
                    parts.append(chunk[start:i])
                    start = i
                linked = True
            end = chunk.find("]]", i)
            i = len(chunk) if end < 0 else end + 2
            continue
        depth += {"(": 1, ")": -1 if depth else 0}.get(chunk[i], 0)
        i += 1
    parts.append(chunk[start:])
    return [p.strip() for p in parts if p.strip()]


def _brackets(text: str) -> tuple[str, list[str]]:
    """A chunk's text outside top-level brackets, and each bracket's content, links and templates kept whole."""
    outside: list[str] = []
    inside: list[str] = []
    depth = 0
    current: list[str] = []
    i = 0
    while i < len(text):
        for opener, closer in (("[[", "]]"), ("{{", "}}")):
            if text.startswith(opener, i):
                end = text.find(closer, i)
                end = len(text) if end < 0 else end + len(closer)
                (current if depth else outside).append(text[i:end])
                i = end
                break
        else:
            ch = text[i]
            if ch == "(":
                if depth:
                    current.append(ch)
                depth += 1
            elif ch == ")" and depth:
                depth -= 1
                if depth:
                    current.append(ch)
                else:
                    inside.append("".join(current))
                    current = []
            else:
                (current if depth else outside).append(ch)
            i += 1
    return "".join(outside), inside


def _templates(text: str) -> Iterator[tuple[str, list[str]]]:
    for m in _TEMPLATE.finditer(text):
        yield m[1].strip().lower(), [a.strip() for a in m[2].split("|")[1:]]


def _minute(text: str) -> Minute | None:
    m = _MINUTE.match(text)
    return (int(m[1]), int(m[2]) if m[2] else None) if m and m[1] else None


def _player(text: str) -> TemplatePlayer | None:
    """The player a chunk names: its first link's text and article, or its plain text."""
    link = next((m for m in _LINK.finditer(text) if m[1].strip()), None)
    if link is not None:
        article = " ".join(link[1].split("#", 1)[0].replace("_", " ").split())
        article = article[:1].upper() + article[1:]
        shown = link[2] if link[2] is not None else _DISAMBIGUATION.sub("", article)
        name = " ".join(_TEMPLATE.sub("", shown).replace("'''", "").replace("''", "").split())
        return TemplatePlayer(name or article, article)
    plain = " ".join(_LINK.sub(lambda m: m[2] or m[1], _TEMPLATE.sub("", text)).replace("'''", "").replace("''", "").split())
    plain = plain.strip(" ,;:–-")
    return TemplatePlayer(plain, None) if re.search(r"[^\W\d_]", plain) else None


@dataclass
class _Side:
    starters: list[TemplateStarter] = field(default_factory=lambda: list[TemplateStarter]())
    on: list[tuple[Minute, TemplatePlayer]] = field(default_factory=lambda: list[tuple[Minute, TemplatePlayer]]())
    subs: list[TemplateSubstitution] = field(default_factory=lambda: list[TemplateSubstitution]())
    off_only: list[tuple[Minute, TemplatePlayer]] = field(default_factory=lambda: list[tuple[Minute, TemplatePlayer]]())
    on_only: list[tuple[Minute, TemplatePlayer]] = field(default_factory=lambda: list[tuple[Minute, TemplatePlayer]]())
    captains: set[str] = field(default_factory=lambda: set[str]())
    broken: bool = False  # a bracket item the reader couldn't make out


def _marks(text: str, side: _Side, player: TemplatePlayer) -> None:
    """`{{Auswechslung|m}}` and `{{Einwechslung|m}}` on a player: minutes without a pairing."""
    for name, args in _templates(text):
        if name in ("auswechslung", "einwechslung"):
            minute = _minute(args[0]) if args else None
            if minute is None:
                side.broken = True
            elif name == "auswechslung":
                side.off_only.append((minute, player))
            else:
                side.on_only.append((minute, player))
                side.on.append((minute, player))


def _chain(content: str, off: TemplatePlayer, side: _Side) -> None:
    """A bracket's `minute. player` items: each replaced the player before it, the first `off`."""
    for item in _split(_ON_IN_BRACKET.sub(r"\1. ", content), (",", ";")):
        m = _MINUTE.match(item)
        minute = _minute(item)
        rest, nested = _brackets(item[m.end() :] if m and minute else item)
        player = _player(rest)
        if minute is None or player is None:
            side.broken = True
            continue
        side.subs.append(TemplateSubstitution(minute, off, player))
        side.on.append((minute, player))
        if any(n == "kapitän" for n, _ in _templates(rest)):
            side.captains.add(player.name)
        for inner in nested:
            _chain(inner, player, side)
        off = player


def _side(wikitext: str) -> _Side:
    text = _COMMENT.sub("", _REF.sub("", wikitext))
    text = _FILE.sub(lambda m: "{{Kapitän}}" if "kapitän" in m[0].lower() else "", text)
    parts = _RESERVE.split(text, maxsplit=1)
    side = _Side()
    for line_no, line in enumerate(_split(_BR.sub(" ", parts[0]), (" – ", " — ", "–")), 1):
        for chunk in (p for c in _split(line, (",",)) for p in _players(c)):
            outside, brackets = _brackets(chunk)
            player = _player(outside)
            if player is None:
                continue
            captain = any(n == "kapitän" for n, _ in _templates(outside))
            side.starters.append(TemplateStarter(player, line_no, captain))
            _marks(outside, side, player)
            for content in brackets:
                content = _ON_IN_BRACKET.sub(r"\1. ", content)
                if _MINUTE.match(content) and _minute(content):
                    _chain(content, player, side)
    if len(parts) > 1:
        for chunk in _split(_BR.sub(",", parts[1]), (",",)):
            outside, _ = _brackets(chunk)
            player = _player(outside)
            if player is not None:
                _marks(outside, side, player)
    return side


def _pair_minutes(side: _Side) -> bool:
    """Minutes-only changes, each off with the one on at its minute (D4); False when one can't pair."""
    offs = Counter(m for m, _ in side.off_only)
    ons = Counter(m for m, _ in side.on_only)
    if offs != ons or any(n > 1 for n in offs.values()):
        return False
    on_at = {m: p for m, p in side.on_only}
    side.subs += [TemplateSubstitution(m, p, on_at[m]) for m, p in side.off_only]
    return True


def _order(minute: Minute) -> tuple[int, int]:
    return minute[0], minute[1] or 0


def _cards(yellow: str, second: str, red: str) -> tuple[TemplateCard, ...]:
    """`name (minute.)` items: yellow cards, yellow-red cards (second yellows) and red cards, where
    a red card for a player booked in the match is a second yellow too."""

    def items(text: str) -> list[tuple[str, Minute | None]]:
        out: list[tuple[str, Minute | None]] = []
        for item in _split(_BR.sub(",", _COMMENT.sub("", _REF.sub("", text))), (",", ";")):
            outside, brackets = _brackets(item)
            player = _player(outside)
            if player is None:
                continue
            minute = next((m for b in brackets if (m := _minute(b)) is not None), None)
            out.append((player.name, minute))
        return out

    booked = items(yellow)
    cards = [TemplateCard(name, CardKind.YELLOW, minute) for name, minute in booked]
    cards += [TemplateCard(name, CardKind.SECOND_YELLOW, minute) for name, minute in items(second)]
    cards += [
        TemplateCard(name, CardKind.SECOND_YELLOW if name in {n for n, _ in booked} else CardKind.RED, minute)
        for name, minute in items(red)
    ]
    return tuple(cards)


def _template_side(params: dict[str, str], prefix: str) -> TemplateSide:
    side = _side(params.get(f"{prefix} SPIELER", ""))
    paired = not side.broken and _pair_minutes(side)
    subs = sorted(side.subs, key=lambda s: _order(s.minute)) if paired else []
    came_on = [p for _, p in sorted(side.on, key=lambda x: _order(x[0]))]
    cards = _cards(*(params.get(f"{prefix} {kind} KARTEN", "") for kind in ("GELBE", "GELB ROTE", "ROTE")))
    team = _player(params.get(f"{prefix} NAME", ""))
    return TemplateSide(
        tuple(side.starters), tuple(dict.fromkeys(came_on)), tuple(subs), paired, cards, frozenset(side.captains),
        team.article if team else None,
    )


def parse_lineup_templates(html: str, year: int | None = None) -> list[LineupTemplate]:
    """Every `{{Fußball Gruppenspiel}}` of a German page, in page order, that lists eleven starters a
    side; `year` dates a template whose date gives none."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[LineupTemplate] = []
    for node in soup.select('[typeof~="mw:Transclusion"][data-mw]'):
        for name, raw, _ in templates_of(node):
            if " ".join(_COMMENT.sub("", name).split()) != TEMPLATE:  # `Fußball Gruppenspiel <!-- … -->`
                continue
            params = {" ".join(k.split()).upper(): v for k, v in raw.items()}
            home, away = _template_side(params, "HEIM"), _template_side(params, "GAST")
            # A side without eleven starters is a slip of the page: its match takes none of it.
            if len(home.starters) == len(away.starters) == STARTERS:
                out.append(LineupTemplate(_day(params.get("DATUM", ""), year), home, away))
    return out


def linked_titles(templates: list[LineupTemplate]) -> set[str]:
    """The player and team articles the templates link: the titles the title map must know."""
    titles: set[str] = set()
    for t in templates:
        for side in (t.home, t.away):
            titles |= {side.team} if side.team else set()
            titles |= {s.player.article for s in side.starters if s.player.article}
            titles |= {p.article for p in side.came_on if p.article}
    return titles

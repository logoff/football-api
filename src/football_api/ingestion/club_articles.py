"""Club season articles: the players they link in their squad and statistics sections
(club-squads-from-lineups D3).

The sections' tables differ by club (`Extended football squad player`, `Fs player`, plain
wikitables), so rather than reading each format, every article link of those sections is a
candidate. Match boxes, transfers and staff sections are left out, which keeps opponents and
players who never played for the club out of the candidates.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from bs4 import BeautifulSoup, Tag

from football_api.ingestion.openfootball.names import fold, short_name_matches, words
from football_api.ingestion.wikipedia import _title_of  # pyright: ignore[reportPrivateUsage]

_HEADING = re.compile(r"^h[2-6]$")
KEEP = re.compile(r"squad|players|statistic|appearance|goalscor", re.I)
SKIP = re.compile(r"transfer|loan|staff|kit|award|disciplin|management|coach", re.I)
_QUALIFIER = re.compile(r"\s*\([^)]*\)$")


@dataclass(frozen=True)
class Candidate:
    """An article link of a squad or statistics section: the article's title and the link's text."""

    title: str
    text: str


def _kept(heading: Tag, cache: dict[int, bool]) -> bool:
    """Whether a heading's section gives candidates: its own text decides when it names one of
    `KEEP` or `SKIP` (skip first); otherwise the enclosing heading's section decides."""
    key = id(heading)
    if key in cache:
        return cache[key]
    text = heading.get_text(" ", strip=True)
    if SKIP.search(text):
        kept = False
    elif KEEP.search(text):
        kept = True
    else:
        level = int(heading.name[1])
        parent = heading.find_previous(lambda t: bool(_HEADING.match(t.name)) and int(t.name[1]) < level)
        kept = _kept(parent, cache) if isinstance(parent, Tag) else False
    cache[key] = kept
    return kept


def candidates(html: str) -> list[Candidate]:
    """The article links of the sections that list the club's players, in article order, once each."""
    soup = BeautifulSoup(html, "html.parser")
    cache: dict[int, bool] = {}
    seen: set[str] = set()
    out: list[Candidate] = []
    for link in soup.find_all("a", href=True):
        title = _title_of(link)
        if title is None or ":" in title or title in seen:
            continue
        heading = link.find_previous(_HEADING)
        if not isinstance(heading, Tag) or not _kept(heading, cache):
            continue
        seen.add(title)
        out.append(Candidate(title, " ".join(link.get_text(" ", strip=True).split())))
    return out


def plain_title(title: str) -> str:
    """A title without its parenthesised qualifier: `Alex Scott (footballer, born 2003)` → `Alex Scott`."""
    return _QUALIFIER.sub("", title)


def _keys(name: str) -> set[str]:
    return {fold(name), "".join(words(name)), "".join(words(name, umlauts=True))}


def match_candidate(name: str, found: Sequence[Candidate]) -> Candidate | None:
    """The one candidate whose title (without qualifier) or text spells `name`, by folding or with
    umlauts written out; failing that, the one a short-name match gives. Several → None (D3)."""
    keys = _keys(name)
    hits = {c.title: c for c in found if keys & (_keys(plain_title(c.title)) | _keys(c.text))}
    if not hits:
        hits = {
            c.title: c
            for c in found
            if short_name_matches(name, plain_title(c.title)) or (c.text and short_name_matches(name, c.text))
        }
    return next(iter(hits.values())) if len(hits) == 1 else None

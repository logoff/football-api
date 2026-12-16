"""The Wikidata QID of every article title a pinned Wikipedia revision links, frozen in
`seeds/wikipedia_qids.yaml` (pinned-wikipedia-qids D1, D2).

A pinned revision fixes a season's text but not what its links mean: an article moved after the pin
would send the same title to another item. So the sync never looks a pinned title up. It reads the
seed, and a title the seed lacks fails the season until `just wikipedia-qids` adds it.

The file is YAML with one entry per line, `"Title": Q123` or `"Title": null` (an article without an
item), sorted by title. Each title is a JSON string, which YAML reads as the same double-quoted
scalar, so it loads line by line without a YAML parser: the sync reads ~17,000 entries every run.
"""

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Protocol

from football_api.infra.settings import get_settings

FILE = "wikipedia_qids.yaml"
HEADER = (
    "# Wikidata QID of each article title a pinned Wikipedia revision links (pinned-wikipedia-qids).\n"
    "# null: the article has no item. Add titles with `just wikipedia-qids`; fix an entry by hand.\n"
)
_QID = re.compile(r"Q[1-9]\d*")
_LINE = re.compile(r'^(?P<title>"(?:[^"\\]|\\.)*"): (?P<qid>Q[1-9]\d*|null)$')


class MissingTitlesError(Exception):
    pass


class QidLookup(Protocol):
    async def qids(self, titles: Iterable[str]) -> dict[str, str]: ...


class TitleQids:
    """Title → QID (None: no item). With a `lookup`, a title it lacks is looked up live and added
    (the tools that write the seed); without one, it fails the read (the sync)."""

    def __init__(self, entries: Mapping[str, str | None], lookup: QidLookup | None = None) -> None:
        for title, qid in entries.items():
            if qid is not None and not _QID.fullmatch(qid):
                raise ValueError(f"{FILE}: {title!r} has a malformed QID {qid!r}")
        self._entries = dict(entries)
        self._lookup = lookup
        self.added: dict[str, str | None] = {}

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, title: str) -> bool:
        return title in self._entries

    def qids_of(self, titles: Iterable[str]) -> dict[str, str | None]:
        """What the map says for each title, None for a title it lacks: a season's fingerprint (D3)."""
        return {t: self._entries.get(t) for t in titles}

    async def resolve(self, where: str, titles: Iterable[str]) -> dict[str, str]:
        """Title → QID for the titles that have one. A title not in the map fails, naming `where`,
        unless there is a lookup."""
        wanted = set(titles)
        if missing := sorted(wanted - self._entries.keys()):
            if self._lookup is None:
                shown = ", ".join(map(repr, missing[:5])) + (f" and {len(missing) - 5} more" if len(missing) > 5 else "")
                raise MissingTitlesError(f"{where}: {len(missing)} linked title(s) not in seeds/{FILE}: {shown}; run `just wikipedia-qids`")
            found = await self._lookup.qids(missing)
            new = {t: found.get(t) for t in missing}
            self._entries |= new
            self.added |= new
        return {t: qid for t in wanted if (qid := self._entries.get(t)) is not None}

    def dump(self) -> str:
        lines = [f"{json.dumps(t, ensure_ascii=False)}: {q or 'null'}" for t, q in sorted(self._entries.items())]
        return HEADER + "\n".join(lines) + "\n"


def parse_title_qids(text: str) -> dict[str, str | None]:
    entries: dict[str, str | None] = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        m = _LINE.match(line)
        if m is None:
            raise ValueError(f"{FILE}:{n}: not a `\"Title\": Q123` line: {line!r}")
        title: str = json.loads(m["title"])
        if title in entries:
            raise ValueError(f"{FILE}:{n}: {title!r} is listed twice")
        entries[title] = None if m["qid"] == "null" else m["qid"]
    return entries


def seed_path() -> Path:
    return get_settings().seeds_dir / FILE


def load_title_qids(path: Path | None = None, lookup: QidLookup | None = None) -> TitleQids:
    path = path or seed_path()
    return TitleQids(parse_title_qids(path.read_text(encoding="utf-8")) if path.exists() else {}, lookup)


def write_title_qids(qids: TitleQids, path: Path | None = None) -> None:
    path = path or seed_path()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(qids.dump(), encoding="utf-8")
    tmp.replace(path)

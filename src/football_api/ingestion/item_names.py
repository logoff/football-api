"""The labels and aliases of the Wikidata items squad rows link, frozen in `seeds/wikidata_names.yaml`
(pair-squad-rows-by-wikidata-names D2).

A row whose only agreeing fact is the shirt number matches an entry when one of its item's names
shares a word with the entry's (D1). The sync reads the names from the seed and never asks Wikidata;
an item the seed lacks has no names. `just wikidata-names` adds items (D4).

One line per item, `Q123: ["Name", "Other name"]`, sorted by QID; the list is JSON, which YAML reads
the same, so the file loads line by line without a YAML parser.
"""

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import cast

from football_api.infra.settings import get_settings
from football_api.ingestion.openfootball.names import fold

FILE = "wikidata_names.yaml"
HEADER = (
    "# Labels and aliases of the Wikidata items squad rows link (pair-squad-rows-by-wikidata-names).\n"
    "# Names in Latin letters, one per folded spelling. Add items with `just wikidata-names`; fix an entry by hand.\n"
)
_LINE = re.compile(r"^(?P<qid>Q[1-9]\d*): (?P<names>\[.*\])$")


def latin_names(names: Iterable[str]) -> list[str]:
    """The names a squad file's name could share a word with: those with a Latin letter or digit,
    one per folded spelling (the first in sorted order), sorted."""
    kept: dict[str, str] = {}
    for name in sorted(set(names)):
        if (key := fold(name)) and key not in kept:
            kept[key] = name
    return sorted(kept.values())


def parse_item_names(text: str) -> dict[str, tuple[str, ...]]:
    entries: dict[str, tuple[str, ...]] = {}
    for n, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        m = _LINE.match(line)
        if m is None:
            raise ValueError(f'{FILE}:{n}: not a `Q123: ["Name"]` line: {line!r}')
        names: object = json.loads(m["names"])
        if not isinstance(names, list):
            raise ValueError(f"{FILE}:{n}: {m['qid']}'s names are not a list")
        listed = [x for x in cast(list[object], names) if isinstance(x, str)]
        if len(listed) != len(cast(list[object], names)):
            raise ValueError(f"{FILE}:{n}: {m['qid']}'s names are not all strings")
        if m["qid"] in entries:
            raise ValueError(f"{FILE}:{n}: {m['qid']} is listed twice")
        entries[m["qid"]] = tuple(listed)
    return entries


def dump_item_names(entries: Mapping[str, Iterable[str]]) -> str:
    def key(qid: str) -> int:
        return int(qid[1:])

    lines = [f"{qid}: {json.dumps(list(entries[qid]), ensure_ascii=False)}" for qid in sorted(entries, key=key)]
    return HEADER + "\n".join(lines) + ("\n" if lines else "")


def seed_path() -> Path:
    return get_settings().seeds_dir / FILE


def load_item_names(path: Path | None = None) -> dict[str, tuple[str, ...]]:
    path = path or seed_path()
    return parse_item_names(path.read_text(encoding="utf-8")) if path.exists() else {}


def write_item_names(entries: Mapping[str, Iterable[str]], path: Path | None = None) -> None:
    path = path or seed_path()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(dump_item_names(entries), encoding="utf-8")
    tmp.replace(path)

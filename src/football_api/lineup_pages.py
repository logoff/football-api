"""Pin the German Wikipedia pages whose match templates give a season's line-ups, substitutions and
cards (lineups-from-german-wikipedia D7).

    just lineup-pages Q260858            # every Euro season without line-up pages
    just lineup-pages Q260858 2016       # one season
    just lineup-pages Q260858 --write    # also add each block to seeds/competitions.yaml

A season's German article is the German sitelink of its English article's item: its `wikipedia`
article, or the first page it is read from. Its pages are that article's sub-pages (`<title>/…`) and
the article itself, those that hold a `{{Fußball Gruppenspiel}}`. A season whose pages hold none is
skipped. Run `just wikipedia-qids` afterwards for the player articles the new revisions link.
"""

import argparse
import asyncio
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import cast

import yaml

from football_api.infra.settings import get_settings
from football_api.ingestion.lineup_templates import parse_lineup_templates
from football_api.ingestion.seeds import CompetitionSeed, SeasonSource, WikipediaPin, load_competitions
from football_api.ingestion.title_qids import load_title_qids
from football_api.ingestion.wikipedia import WikipediaUnavailable
from football_api.ingestion.wikipedia_season import RevisionStore
from football_api.ingestion.wikis import Wikis

SEED = Path("seeds/competitions.yaml")
WIKI = "de"


def english_title(src: SeasonSource) -> str | None:
    if src.wikipedia:
        return src.wikipedia
    first = next((p for p in src.wikipedia_source or () if p.wiki == "en"), None)
    return first.title if first else None


def block(pins: list[WikipediaPin], indent: str) -> list[str]:
    return [f"{indent}lineups_wikipedia:", f"{indent}  pages:"] + [
        f'{indent}    - {{title: "{p.title}", revision: {p.revision}, wiki: {p.wiki}}}' for p in pins
    ]


def insert(text: str, qid: str, label: str, pins: list[WikipediaPin]) -> str:
    """The seed with `pins` after the `start_year:` line of the season `label` in the competition `qid`."""
    lines = text.split("\n")
    start = next(i for i, line in enumerate(lines) if line == f"  wikidata: {qid}")
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("- name:")), len(lines))

    def label_of(line: str) -> object:
        return cast(dict[str, object], yaml.safe_load(line.strip()[2:])).get("label")

    at = [i for i in range(start, end) if lines[i].strip().startswith("- label:") and str(label_of(lines[i])) == label]
    if len(at) != 1:
        raise ValueError(f"{qid}: {len(at)} seasons labelled {label!r}")
    year = next(i for i in range(at[0] + 1, end) if lines[i].strip().startswith("start_year:"))
    indent = lines[year][: len(lines[year]) - len(lines[year].lstrip())]
    return "\n".join(lines[: year + 1] + block(pins, indent) + lines[year + 1 :])


async def pins_of(wikis: Wikis, store: RevisionStore, src: SeasonSource) -> list[WikipediaPin]:
    """The season's German pages holding a template, sub-pages first, each at its current revision."""
    title = english_title(src)
    if title is None:
        return []
    item = (await (await wikis.client()).qids([title])).get(title)
    german = (await (await wikis.client(WIKI)).sitelinks([item])).get(item) if item else None
    if german is None:
        return []
    client = await wikis.client(WIKI)
    # A qualification sub-page holds qualifiers, which the season doesn't hold (more-lineups-from-german-wikipedia D4).
    subpages = [t for t in await client.subpages(german) if not qualification(t)]
    pages = await client.pages([*subpages, german])
    pins: list[WikipediaPin] = []
    seen: set[int] = set()  # a redirect is the page it points to
    for page, revision in pages.values():
        if revision in seen:
            continue
        seen.add(revision)
        pin = WikipediaPin(title=page, revision=revision, wiki=WIKI)
        if parse_lineup_templates(await store.html(pin), src.start_year):
            pins.append(pin)
    main = [p for p in pins if p.title == german]
    return sorted((p for p in pins if p.title != german), key=lambda p: p.title) + main


def qualification(title: str) -> bool:
    """A page under a `/Qualifikation` segment: `Afrika-Cup 2022/Qualifikation/Erste Runde`."""
    return any(part.strip().startswith("Qualifikation") for part in title.split("/")[1:])


def wanted(comp: CompetitionSeed, src: SeasonSource) -> bool:
    return src.lineups_wikipedia is None and src.events is None


async def run(qid: str, label: str | None, write: bool) -> int:
    settings = get_settings()
    text = SEED.read_text(encoding="utf-8") if write else ""
    failed = 0
    async with AsyncExitStack() as stack:
        wikis = Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api)
        store = RevisionStore(settings.sources_dir / "wikipedia", wikis, load_title_qids())
        for comp in load_competitions():
            for src in comp.seasons:
                if comp.wikidata != qid or (label and src.label != label) or not wanted(comp, src):
                    continue
                try:
                    pins = await pins_of(wikis, store, src)
                except WikipediaUnavailable as exc:
                    failed += 1
                    print(f"# {comp.name} {src.label}: {exc}", file=sys.stderr)
                    continue
                if not pins:
                    print(f"# {comp.name} {src.label}: no line-up templates, skipped", file=sys.stderr)
                    continue
                print(f"# {comp.name} {src.label}")
                print("\n".join(block(pins, "")))
                if write:
                    try:
                        text = insert(text, comp.wikidata, src.label, pins)
                        SEED.write_text(text, encoding="utf-8")  # each season as it's pinned
                    except ValueError as exc:
                        failed += 1
                        print(f"# {comp.name} {src.label}: {exc}", file=sys.stderr)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m football_api.lineup_pages", description=__doc__)
    parser.add_argument("qid", help="competition QID")
    parser.add_argument("label", nargs="?", help="season label")
    parser.add_argument("--write", action="store_true", help="add the blocks to seeds/competitions.yaml")
    args = parser.parse_args(argv)
    sys.exit(asyncio.run(run(args.qid, args.label, args.write)))


if __name__ == "__main__":
    main()

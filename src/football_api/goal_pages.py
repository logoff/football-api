"""Pin the Wikipedia pages whose match boxes give the scorers of an openfootball season
(fill-goals-from-match-boxes D7): the pages the result check reads for it, at their current revisions.

    just goal-pages                     # every cup or tournament season with a `wikipedia` article and no goal pages
    just goal-pages Q18756 2015-16      # one season
    just goal-pages --write             # also add each block to seeds/competitions.yaml

Qualifying pages are read only for a season whose synced matches include qualifying rounds, as the
result check reads them. A season whose pages list no scorers is skipped. Run `just wikipedia-qids`
afterwards for the titles the new revisions link.
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import cast

import yaml

from football_api.domain.enums import CompetitionFormat
from football_api.infra.settings import get_settings
from football_api.ingestion.seeds import CompetitionSeed, SeasonSource, WikipediaPin, load_competitions
from football_api.ingestion.wikipedia import WikipediaClient, WikipediaUnavailable
from football_api.verification import _stores_qualifying  # pyright: ignore[reportPrivateUsage]

SEED = Path("seeds/competitions.yaml")
CUPS = (CompetitionFormat.CUP, CompetitionFormat.LEAGUE_CUP, CompetitionFormat.TOURNAMENT)


def wanted(comp: CompetitionSeed, src: SeasonSource) -> bool:
    return comp.format in CUPS and src.file is not None and src.wikipedia is not None and src.goals_wikipedia is None


def block(pins: list[WikipediaPin], indent: str = "      ") -> list[str]:
    return [f"{indent}goals_wikipedia:"] + [f'{indent}  - {{title: "{p.title}", revision: {p.revision}}}' for p in pins]


def _scalar(line: str) -> object:
    return cast(dict[str, object], yaml.safe_load(line.strip()))["wikipedia"]


def insert(text: str, qid: str, title: str, pins: list[WikipediaPin]) -> str:
    """The seed with `pins` after the `wikipedia:` line naming `title` in the competition `qid`."""
    lines = text.split("\n")
    start = next(i for i, line in enumerate(lines) if line == f"  wikidata: {qid}")
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("- name:")), len(lines))
    at = [i for i in range(start, end) if lines[i].strip().startswith("wikipedia: ") and _scalar(lines[i]) == title]
    if len(at) != 1:
        raise ValueError(f"{qid}: {len(at)} seasons name the article {title!r}")
    indent = lines[at[0]][: len(lines[at[0]]) - len(lines[at[0]].lstrip())]
    return "\n".join(lines[: at[0] + 1] + block(pins, indent) + lines[at[0] + 1 :])


async def pins_of(client: WikipediaClient, comp: CompetitionSeed, src: SeasonSource) -> list[WikipediaPin] | None:
    """The pages the result check reads for the season, pinned; None when they list no scorers."""
    assert src.wikipedia is not None
    with client.record_pages() as pages:
        boxes = await client.match_boxes(src.wikipedia, qualifying=await _stores_qualifying(comp, src))
    if not any(b.goals for b in boxes):
        return None
    seen: set[int] = set()  # a redirect reads the page it points to again
    return [WikipediaPin(title=t, revision=r) for t, r in pages.items() if not (r in seen or seen.add(r))]


async def run(qid: str | None, label: str | None, write: bool) -> int:
    settings = get_settings()
    text = SEED.read_text(encoding="utf-8") if write else ""
    failed = 0
    async with WikipediaClient(rest=settings.wikipedia_rest, api=settings.wikipedia_api) as client:
        for comp in load_competitions():
            for src in comp.seasons:
                if (qid and comp.wikidata != qid) or (label and src.label != label) or not wanted(comp, src):
                    continue
                try:
                    pins = await pins_of(client, comp, src)
                except WikipediaUnavailable as exc:
                    failed += 1
                    print(f"# {comp.name} {src.label}: {exc}", file=sys.stderr)
                    continue
                if pins is None:
                    print(f"# {comp.name} {src.label}: no scorers in the boxes, skipped", file=sys.stderr)
                    continue
                print(f"# {comp.name} {src.label}")
                print("\n".join(block(pins, "")))
                if write:
                    assert src.wikipedia is not None
                    try:
                        text = insert(text, comp.wikidata, src.wikipedia, pins)
                        SEED.write_text(text, encoding="utf-8")  # each season as it's pinned
                    except ValueError as exc:
                        failed += 1
                        print(f"# {comp.name} {src.label}: {exc}", file=sys.stderr)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m football_api.goal_pages", description=__doc__)
    parser.add_argument("qid", nargs="?", help="competition QID")
    parser.add_argument("label", nargs="?", help="season label")
    parser.add_argument("--write", action="store_true", help="add the blocks to seeds/competitions.yaml")
    args = parser.parse_args(argv)
    sys.exit(asyncio.run(run(args.qid, args.label, args.write)))


if __name__ == "__main__":
    main()

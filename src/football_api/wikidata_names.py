"""Add to `seeds/wikidata_names.yaml` the labels and aliases of the items that only their names could
match to a squad entry (pair-squad-rows-by-wikidata-names D4). Entries already there are never changed.

Reads every pinned squads article from the revision cache or Wikipedia, and its season's squad
entries from the database a local sync wrote. A row is a candidate when it links an article and has
the shirt number of an entry today's rules leave unmatched; its item is asked for when the seed
lacks it. An item Wikidata no longer has is written with no names, so it isn't asked for again.
"""

import argparse
import asyncio
import sys
import uuid
from collections import defaultdict
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from contextlib import AsyncExitStack
from typing import Any

import httpx
from sqlalchemy import select

from football_api.infra.db import get_sessionmaker
from football_api.infra.models import PlayerTeamSeason
from football_api.infra.settings import get_settings
from football_api.ingestion.item_names import latin_names, load_item_names, write_item_names
from football_api.ingestion.seeds import load_competitions
from football_api.ingestion.title_qids import load_title_qids
from football_api.ingestion.wikidata import USER_AGENT
from football_api.ingestion.wikipedia_season import RevisionStore
from football_api.ingestion.wikipedia_squads import (
    EntryFacts,
    SquadSection,
    match_rows,
    parse_squad_sections,
    section_team,
    shared_qids,
    squad_titles,
)
from football_api.ingestion.wikis import Wikis
from football_api.season_check import season_id

BATCH = 50  # ids per wbgetentities request
PAUSE = 1.0  # seconds between requests
MAX_RETRY_AFTER = 60.0


def candidate_items[T](
    sections: Sequence[SquadSection], entries: Mapping[T, Sequence[EntryFacts]], qids: Mapping[str, str]
) -> set[str]:
    """The items of rows that link an article, aren't matched today, and have the shirt number of an
    entry of their team that isn't matched either (D4). A QID several sections link is no player's."""
    shared = shared_qids(list(sections), qids)
    found: set[str] = set()
    taken: set[T] = set()
    for section in sections:
        team = section_team(section, entries, taken)
        if team is None:
            continue
        taken.add(team)
        keyed = list(enumerate(entries[team]))
        matched = match_rows(section.rows, keyed)
        left_shirts = {facts.shirt for i, facts in keyed if i not in matched and facts.shirt is not None}
        rows_matched = {id(row) for row in matched.values()}
        for row in section.rows:
            if id(row) in rows_matched or row.title is None or row.shirt not in left_shirts:
                continue
            if (qid := qids.get(row.title)) and qid not in shared:
                found.add(qid)
    return found


Get = Callable[[str, dict[str, str]], Awaitable[httpx.Response]]


async def fetch_names(
    qids: Iterable[str], get: Get, endpoint: str, sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep
) -> dict[str, list[str]]:
    """QID → its labels and aliases in Latin letters (`latin_names`), from Wikidata's `wbgetentities`;
    an item Wikidata doesn't have gets no names."""
    wanted = sorted(set(qids), key=lambda q: int(q[1:]))
    out: dict[str, list[str]] = {}
    for i in range(0, len(wanted), BATCH):
        if i:
            await sleep(PAUSE)
        params = {"action": "wbgetentities", "ids": "|".join(wanted[i : i + BATCH]), "props": "labels|aliases", "format": "json"}
        resp = await get(endpoint, params)
        if resp.status_code == 429 or resp.status_code >= 500:  # one polite retry
            await sleep(min(float(resp.headers.get("Retry-After", "5") or 5), MAX_RETRY_AFTER))
            resp = await get(endpoint, params)
        resp.raise_for_status()
        for qid, entity in resp.json().get("entities", {}).items():
            names = [label["value"] for label in entity.get("labels", {}).values()]
            names += [alias["value"] for aliases in entity.get("aliases", {}).values() for alias in aliases]
            out[qid] = latin_names(names)
    for qid in wanted:
        out.setdefault(qid, [])
    return out


async def season_entries(season: uuid.UUID) -> dict[uuid.UUID, list[EntryFacts]]:
    async with get_sessionmaker()() as session:
        rows = await session.execute(
            select(PlayerTeamSeason.team_id, PlayerTeamSeason.listed_name, PlayerTeamSeason.shirt_number, PlayerTeamSeason.dob).where(
                PlayerTeamSeason.season_id == season
            )
        )
        by_team: dict[uuid.UUID, list[EntryFacts]] = defaultdict(list)
        for team, name, shirt, dob in rows:
            by_team[team].append(EntryFacts(name, shirt, dob))
        return by_team


async def run() -> int:
    settings = get_settings()
    names = load_item_names()
    wanted: set[str] = set()
    unsynced = 0
    async with AsyncExitStack() as stack:
        wiki = Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api)
        store = RevisionStore(settings.sources_dir / "wikipedia", wiki, load_title_qids())
        for comp in load_competitions():
            for src in comp.seasons:
                if not (src.squads and (pin := src.squads.wikipedia)):
                    continue
                async with get_sessionmaker()() as session:
                    season = await season_id(session, comp, src)
                if season is None:
                    unsynced += 1
                    continue
                sections = parse_squad_sections(await store.html(pin))
                qids = await store.qids(pin, squad_titles(sections))
                wanted |= candidate_items(sections, await season_entries(season), qids)
        missing = wanted - names.keys()
        if missing:
            client = await stack.enter_async_context(httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=30.0))

            async def get(url: str, params: dict[str, str]) -> httpx.Response:
                return await client.get(url, params=params)

            write_item_names({**names, **await fetch_names(missing, get, settings.wikidata_api)})
    print(f"# {len(missing)} item(s) added, {len(wanted)} candidate(s), {unsynced} season(s) not synced locally", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(prog="python -m football_api.wikidata_names", description=__doc__).parse_args(argv)
    sys.exit(asyncio.run(run()))


if __name__ == "__main__":
    main()

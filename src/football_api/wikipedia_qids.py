"""Add to `seeds/wikipedia_qids.yaml` the titles the pinned revisions link and the seed lacks, each
with its current QID (pinned-wikipedia-qids D2). Entries already there are never changed.

Reads every pinned season, squads article and club article, from the revision cache or Wikipedia, as the sync would.
A season that fails to read for another reason is reported: its titles are added once it reads.
"""

import argparse
import asyncio
import sys
from contextlib import AsyncExitStack

from football_api.infra.settings import get_settings
from football_api.ingestion.club_articles import candidates
from football_api.ingestion.seeds import load_competitions, load_cross_checks, load_teams
from football_api.ingestion.title_qids import load_title_qids, write_title_qids
from football_api.ingestion.wikis import Wikis
from football_api.ingestion.wikipedia_season import RevisionStore, seeded_qids, team_keys
from football_api.ingestion.wikipedia_squads import parse_squad_sections, squad_titles
from football_api.ingestion.lineup_templates import linked_titles, parse_lineup_templates
from football_api.domain.enums import CompetitionFormat
from football_api.ingestion.wikipedia import lineup_articles, parse_match_boxes, parse_standings
from football_api.box_goals import box_titles
from football_api.wikipedia_pins import read
from football_api.cross_check import check_titles


async def run() -> int:
    settings = get_settings()
    competitions, teams = load_competitions(), load_teams()
    seeded = seeded_qids(teams)
    async with AsyncExitStack() as stack:
        wiki = Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api)
        titles = load_title_qids(lookup=wiki)
        store = RevisionStore(settings.sources_dir / "wikipedia", wiki, titles, team_keys(teams))
        failed = 0
        for comp in competitions:
            for src in comp.seasons:
                try:
                    if src.wikipedia_source:
                        await read(src, store, comp.format, seeded)
                        if comp.format is CompetitionFormat.LEAGUE:  # the table check's tables (check-wikipedia-tables D1)
                            for pin in src.wikipedia_source:
                                await store.qids(pin, {line.team for t in parse_standings(await store.html(pin), pin.wiki) for line in t})
                        if src.lineups_wikipedia:  # the events check pairs their players by item (events-check-by-item D3)
                            for pin in src.wikipedia_source:
                                await store.qids(pin, lineup_articles(parse_match_boxes(await store.html(pin))))
                    if src.squads and (pin := src.squads.wikipedia):
                        await store.qids(pin, squad_titles(parse_squad_sections(await store.html(pin))))
                    for club_pin in src.squads.clubs.values() if src.squads else ():  # club-squads-from-lineups D3
                        await store.qids(club_pin, {c.title for c in candidates(await store.html(club_pin))})
                    for goal_pin in src.goals_wikipedia or ():  # fill-goals-from-match-boxes D7
                        await store.qids(goal_pin, box_titles(parse_match_boxes(await store.html(goal_pin))))
                    for lineup_pin in src.lineups_wikipedia.pages if src.lineups_wikipedia else ():  # lineups-from-german-wikipedia D7
                        await store.qids(lineup_pin, linked_titles(parse_lineup_templates(await store.html(lineup_pin), src.start_year)))
                except Exception as exc:  # noqa: BLE001 — report every season that can't be read
                    failed += 1
                    print(f"# {comp.name} {src.label}: {exc}", file=sys.stderr)
        by_qid = {c.wikidata: c for c in competitions}
        for check in load_cross_checks():  # cross-check-wikipedia-seasons D3: their grids' clubs too
            comp = by_qid[check.competition]
            for season in check.seasons:
                try:
                    await store.qids(check.pin(season), set(check_titles(await store.html(check.pin(season)), check.layout)))
                except Exception as exc:  # noqa: BLE001
                    failed += 1
                    print(f"# cross-check {comp.name} {season.label}: {exc}", file=sys.stderr)
    if titles.added:
        write_title_qids(titles)
    without = sum(1 for q in titles.added.values() if q is None)
    print(f"# {len(titles.added)} title(s) added ({without} without an item), {len(titles)} in all", file=sys.stderr)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(prog="python -m football_api.wikipedia_qids", description=__doc__).parse_args(argv)
    sys.exit(asyncio.run(run()))


if __name__ == "__main__":
    main()

"""Pins of a season's club articles (club-squads-from-lineups D2).

`python -m football_api.club_season_pins Q9448 2025-26` reads the season's events file for its clubs,
finds each club's English Wikipedia article through its Wikidata QID, and prints the `squads` block
pinning `<label> <article> season` at its current revision. Clubs without such an article are listed
on stderr; nothing is written.
"""

import argparse
import asyncio
import sys
from contextlib import AsyncExitStack

from football_api.infra.settings import get_settings
from football_api.ingestion.openfootball.events import parse_events_file
from football_api.ingestion.seeds import ScopedSpelling, TeamSeed, load_competitions, load_teams
from football_api.ingestion.wikis import Wikis


def season_title(label: str, article: str) -> str:
    """`2025-26` and `AFC Bournemouth` → `2025–26 AFC Bournemouth season`."""
    return f"{label.replace('-', '–')} {article} season"


def team_of(spelling: str, year: int, teams: list[TeamSeed]) -> TeamSeed | None:
    """The team an openfootball spelling names in a season starting in `year`."""
    for team in teams:
        for s in team.openfootball:
            if isinstance(s, ScopedSpelling):
                if s.name == spelling and (s.start is None or s.start <= year) and (s.until is None or year <= s.until):
                    return team
            elif s == spelling:
                return team
    return None


async def run(qid: str, label: str) -> int:
    comp = next((c for c in load_competitions() if c.wikidata == qid), None)
    src = next((s for s in comp.seasons if s.label == label), None) if comp else None
    if src is None or src.events is None:
        print(f"# no seeded season {qid} {label} with an events file", file=sys.stderr)
        return 1
    settings = get_settings()
    path = settings.sources_dir / src.events
    clubs = sorted({t for pm, _ in parse_events_file(path, start_year=src.start_year, display_path=src.events) for t in (pm.home, pm.away)})
    teams = load_teams()
    seeds = {club: team_of(club, src.start_year, teams) for club in clubs}
    async with AsyncExitStack() as stack:
        wiki = await Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api).client()
        articles = await wiki.sitelinks(t.wikidata for t in seeds.values() if t and t.wikidata)
        wanted = {
            club: season_title(label, articles[t.wikidata])
            for club, t in seeds.items()
            if t and t.wikidata and t.wikidata in articles
        }
        pages = await wiki.pages(wanted.values())
    print("squads:\n  style: lineups\n  clubs:")
    for club in clubs:
        page = pages.get(wanted.get(club, ""))
        if page is None:
            print(f"# {club}: no article {wanted.get(club, '(no English article for the club)')!r}", file=sys.stderr)
            continue
        title, revision = page
        print(f'    "{club}": {{title: "{title}", revision: {revision}}}')
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m football_api.club_season_pins", description="Pin a season's club articles to their current revisions."
    )
    parser.add_argument("competition", help="competition QID, e.g. Q9448")
    parser.add_argument("season", help="season label, e.g. 2025-26")
    args = parser.parse_args(argv)
    sys.exit(asyncio.run(run(args.competition, args.season)))


if __name__ == "__main__":
    main()

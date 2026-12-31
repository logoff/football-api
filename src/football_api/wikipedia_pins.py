"""Pin a season to the current revisions of its Wikipedia pages, and show what moving the pins
changes (source-older-seasons-from-wikipedia, design D6): box by box, or for a league cell by cell
(la-liga-history-from-wikipedia).

    just wikipedia-pins "1960–61 European Cup"
    just wikipedia-pins "1960–61 European Cup" Q18756 1960-61   # also diff against the seeded pins

    just wikipedia-pins "2018 FIFA World Cup squads" --squads Q19317 2018   # a squads article

It prints the `wikipedia_source:` block (or with `--squads`, the `squads.wikipedia` line) to paste
into seeds/competitions.yaml; it never edits the seed.
"""

import argparse
import asyncio
import sys
from contextlib import AsyncExitStack
from collections.abc import Sequence

from football_api.infra.settings import get_settings
from football_api.ingestion.openfootball.text_parser import ParsedMatch
from football_api.domain.enums import CompetitionFormat
from football_api.ingestion.seeds import SeasonSource, WikipediaPin, load_competitions, load_teams
from football_api.ingestion.wikis import Wikis
from football_api.ingestion.title_qids import TitleQids, load_title_qids
from football_api.ingestion.wikipedia_squads import parse_squad_sections, squad_titles
from football_api.ingestion.wikipedia_season import RevisionStore, WikipediaSeason, read_grid_season, read_season, team_keys

Row = tuple[str, str, str, str, str]  # stage label, date, home, away, result


def pins_yaml(pins: Sequence[WikipediaPin]) -> str:
    lines = ["wikipedia_source:"]
    lines += [f'  - {{title: "{p.title}", revision: {p.revision}{"" if p.wiki == "en" else f", wiki: {p.wiki}"}}}' for p in pins]
    return "\n".join(lines)


def _result(m: ParsedMatch) -> str:
    if m.score is None:
        return "no result"
    return f"{m.score.home}–{m.score.away} {m.score.decided_by.value}" + (" awarded" if m.awarded else "")


def rows(read: WikipediaSeason) -> set[Row]:
    return {
        (m.round_label, m.day.isoformat() if m.day else "no date", read.clubs.get(m.home, m.home), read.clubs.get(m.away, m.away), _result(m))
        for m in read.matches
    }


def box_diff(old: set[Row], new: set[Row]) -> list[str]:
    """`- ` for rows only the old pins have, `+ ` for rows only the new ones have, in match order."""
    changed = [("-", r) for r in old - new] + [("+", r) for r in new - old]
    return [f"{sign} {' | '.join(r)}" for sign, r in sorted(changed, key=lambda c: (c[1][1], c[1][2], c[0] == "+"))]


def seeded_season(qid: str, label: str) -> tuple[SeasonSource, CompetitionFormat] | None:
    """The seeded season and its competition's format: a league is read from results grids."""
    comp = next((c for c in load_competitions() if c.wikidata == qid), None)
    src = next((s for s in comp.seasons if s.label == label), None) if comp else None
    return (src, comp.format) if comp and src else None


async def read(
    src: SeasonSource, store: RevisionStore, fmt: CompetitionFormat, seeded: dict[str, str] | None = None
) -> WikipediaSeason:
    if fmt is CompetitionFormat.LEAGUE:
        return await read_grid_season(src, store, seeded or {})
    return await read_season(src, store, seeded or {}, super_cup=fmt is CompetitionFormat.SUPER_CUP)


async def run(title: str, qid: str | None, label: str | None, wiki_code: str = "en") -> int:
    settings = get_settings()
    async with AsyncExitStack() as stack:
        wikis = Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api)
        wiki = await wikis.client(wiki_code)
        titles = await wiki.season_titles(title)
        revisions = await wiki.revisions(titles)
        pins = [WikipediaPin(title=t, revision=revisions[t], wiki=wiki_code) for t in titles if t in revisions]
        print(pins_yaml(pins))
        if qid is None or label is None:
            return 0
        seeded = seeded_season(qid, label)
        if seeded is None or not seeded[0].wikipedia_source:
            print(f"\n# {qid} {label} has no seeded pins to compare with", file=sys.stderr)
            return 0
        old, fmt = seeded
        store = RevisionStore(settings.sources_dir / "wikipedia", wikis, load_title_qids(lookup=wikis), team_keys(load_teams()))
        new = old.model_copy(update={"wikipedia_source": pins})
        diff = box_diff(rows(await read(old, store, fmt)), rows(await read(new, store, fmt)))
        grids = fmt is CompetitionFormat.LEAGUE
        print(f"\n# {len(diff)} {'grid cell' if grids else 'box'} change(s) from the seeded pins", file=sys.stderr)
        for line in diff:
            print(f"# {line}", file=sys.stderr)
        new_titles(store.titles)
    return 0


def new_titles(titles: TitleQids) -> None:
    """Remind that the titles a new pin links must be in the seed before the sync can read it."""
    if titles.added:
        print(f"\n# {len(titles.added)} linked title(s) not in seeds/wikipedia_qids.yaml: run `just wikipedia-qids` after pinning", file=sys.stderr)


def squad_rows(html: str) -> set[Row]:
    """Each row and coach of a squads article: section, shirt or role, name, date, linked article."""
    out: set[Row] = set()
    for section in parse_squad_sections(html):
        for r in section.rows:
            out.add((section.heading, str(r.shirt or "-"), r.name, r.dob.isoformat() if r.dob else "-", r.title or "-"))
        for c in section.coaches:
            out.add((section.heading, c.role.value, c.name, "-", c.title or "-"))
    return out


def squads_diff(old: set[Row], new: set[Row]) -> list[str]:
    changed = [("-", r) for r in old - new] + [("+", r) for r in new - old]
    return [f"{sign} {' | '.join(r)}" for sign, r in sorted(changed, key=lambda c: (c[1][0], c[1][1], c[0] == "+"))]


async def run_squads(title: str, qid: str | None, label: str | None, wiki_code: str = "en") -> int:
    """The `squads.wikipedia` pin for a squads article, and what moving the seeded pin changes."""
    settings = get_settings()
    async with AsyncExitStack() as stack:
        wikis = Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api)
        wiki = await wikis.client(wiki_code)
        revision = (await wiki.revisions([title])).get(title)
        if revision is None:
            print(f"# no article {title!r}", file=sys.stderr)
            return 1
        pin = WikipediaPin(title=title, revision=revision, wiki=wiki_code)
        print(f'wikipedia: {{title: "{pin.title}", revision: {pin.revision}}}')
        titles = load_title_qids()
        store = RevisionStore(settings.sources_dir / "wikipedia", wikis, titles)
        new_html = await store.html(pin)
        sections = parse_squad_sections(new_html)
        if missing := [t for t in squad_titles(sections) if t not in titles]:
            print(f"# {len(missing)} linked title(s) not in seeds/wikipedia_qids.yaml: run `just wikipedia-qids` after pinning", file=sys.stderr)
        print(
            f"# {len(sections)} sections, {sum(len(s.rows) for s in sections)} rows, "
            f"{sum(len(s.coaches) for s in sections)} coaches",
            file=sys.stderr,
        )
        if qid is None or label is None:
            return 0
        seeded = seeded_season(qid, label)
        old_pin = seeded[0].squads.wikipedia if seeded and seeded[0].squads else None
        if old_pin is None:
            print(f"\n# {qid} {label} has no seeded squads pin to compare with", file=sys.stderr)
            return 0
        diff = squads_diff(squad_rows(await store.html(old_pin)), squad_rows(new_html))
        print(f"\n# {len(diff)} row change(s) from the seeded pin", file=sys.stderr)
        for line in diff:
            print(f"# {line}", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m football_api.wikipedia_pins", description="Pin a season to the current revisions of its Wikipedia pages.")
    parser.add_argument("title", help="the season article, e.g. `1960–61 European Cup`")
    parser.add_argument("competition", nargs="?", help="competition QID, to diff against the seeded pins")
    parser.add_argument("season", nargs="?", help="season label, to diff against the seeded pins")
    parser.add_argument("--squads", action="store_true", help="the title is a squads article: print its `squads.wikipedia` pin")
    parser.add_argument("--wiki", default="en", help="the wiki's language code, e.g. `es` (local-wikipedia-sources D1)")
    args = parser.parse_args(argv)
    runner = run_squads if args.squads else run
    sys.exit(asyncio.run(runner(args.title, args.competition, args.season, args.wiki)))


if __name__ == "__main__":
    main()

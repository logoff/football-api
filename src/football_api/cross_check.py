"""Compare league seasons read from Wikipedia with a second Wikipedia's results grids
(cross-check-wikipedia-seasons D1–D3). Report only: nothing is stored or changed.

Each season in `seeds/cross_checks.yaml` is read twice: as the sync reads it, and from the other
Wikipedia's grid with as many clubs as the season. Matches pair by home and away club; a fixture
either side gives more than once isn't compared.
"""

import argparse
import asyncio
import sys
from collections import defaultdict
from pathlib import Path
from contextlib import AsyncExitStack
from dataclasses import dataclass, field

from football_api.domain.enums import CompetitionFormat, MatchStatus
from football_api.infra.settings import get_settings
from football_api.ingestion.seeds import CrossCheck, CrossCheckSeason, SeasonSource, load_competitions, load_cross_checks, load_teams
from football_api.ingestion.title_qids import load_title_qids
from football_api.ingestion.wikipedia import parse_dated_grids, parse_season_grids
from football_api.ingestion.wikipedia_season import RevisionStore, WikipediaSourceError, seeded_qids, team_keys
from football_api.ingestion.wikis import Wikis
from football_api.wikipedia_pins import read

Fixture = tuple[str, str]  # home, away team identities
Score = tuple[int, int]


@dataclass
class Report:
    label: str
    paired: int = 0
    differ: list[str] = field(default_factory=list[str])
    ours_only: list[str] = field(default_factory=list[str])
    theirs_only: list[str] = field(default_factory=list[str])
    notes: list[str] = field(default_factory=list[str])


def check_titles(html: str, layout: str) -> list[str]:
    """Every club title a cross-check page's grids link in their rows (D3), for the title seed."""
    try:
        grids = [g.rows for g in parse_dated_grids(html, dates=False)] if layout == "numbered_grids" else [g.rows for g in parse_season_grids(html)]
    except ValueError:
        return []
    return sorted({t for rows in grids for t in rows})


async def alternate(
    check: CrossCheck, season: CrossCheckSeason, store: RevisionStore, seeded: dict[str, str], ours: set[str]
) -> tuple[dict[Fixture, list[Score]], tuple[str, str] | None]:
    """The other Wikipedia's scores by fixture, from its results grid with as many clubs as the season,
    and the club it links otherwise, as (its title or QID, the season's club) (D2, D4). Of several such grids, the one sharing most clubs with the
    season; a club whose title has no item keeps its title, so it can pair as the season's one leftover."""
    pin = check.pin(season)
    where = f"{pin.title} ({pin.wiki} revision {pin.revision})"
    html = await store.html(pin)
    try:
        found = [(g.rows, [(c.row, c.column, c.score) for c in g.cells]) for g in parse_dated_grids(html, dates=False)]
    except ValueError:
        found = []
    found += [(g.rows, [(c.row, c.column, c.score) for c in g.cells]) for g in parse_season_grids(html)]
    given = season.qids or {}
    candidates: list[tuple[list[str], list[tuple[int, int, tuple[int, int] | None]]]] = []
    for rows, cells in found:
        if len(rows) != len(ours):
            continue
        qid_of = dict(given) | await store.clubs(pin, set(rows) - given.keys())
        sides = [seeded.get(qid_of[t], qid_of[t]) if t in qid_of else f"title:{t}" for t in rows]
        if len(set(sides)) == len(sides):
            candidates.append((sides, cells))
    if not candidates:
        raise WikipediaSourceError(f"{where}: no results grid of {len(ours)} different clubs")
    sides, cells = max(candidates, key=lambda c: len(set(c[0]) & ours))
    renamed: tuple[str, str] | None = None
    theirs_only, ours_only = set(sides) - ours, ours - set(sides)
    if len(theirs_only) == 1 and len(ours_only) == 1:  # one club each: the same club, linked otherwise there (D4)
        (other,), (mine,) = theirs_only, ours_only
        renamed = (other.removeprefix("title:"), mine)
        sides = [mine if s == other else s for s in sides]
    out: dict[Fixture, list[Score]] = defaultdict(list)
    for row, column, score in cells:
        if score is not None:
            out[(sides[row], sides[column])].append(score)
    return out, renamed


def swapped_columns(scores: dict[Fixture, list[Score]], x: str, y: str) -> dict[Fixture, list[Score]]:
    """The scores with the columns of clubs `x` and `y` exchanged: each away side x becomes y and back.
    A row's own diagonal moves with it, so the two clubs' matches against each other stay as they are."""
    out: dict[Fixture, list[Score]] = {}
    for (home, away), v in scores.items():
        if home not in (x, y):
            away = y if away == x else x if away == y else away
        out[(home, away)] = v
    return out


def swapped_names(scores: dict[Fixture, list[Score]], x: str, y: str) -> dict[Fixture, list[Score]]:
    """The scores with clubs `x` and `y` exchanged everywhere: a page that put each one's name on the other's row and column."""
    def other(c: str) -> str:
        return y if c == x else x if c == y else c

    return {(other(h), other(a)): v for (h, a), v in scores.items()}


async def compare(check: CrossCheck, season: CrossCheckSeason, src: SeasonSource, fmt: CompetitionFormat, store: RevisionStore, seeded: dict[str, str]) -> Report:
    ours_read = await read(src, store, fmt, seeded)
    names = ours_read.clubs
    ours: dict[Fixture, list[Score]] = defaultdict(list)
    for m in ours_read.matches:
        if m.score is not None and m.status is not MatchStatus.CANCELLED:
            ours[(m.home, m.away)].append((m.score.home, m.score.away))
    theirs, renamed = await alternate(check, season, store, seeded, {side for f in ours for side in f})
    report = Report(season.label)
    if renamed:
        report.notes.append(f"{renamed[0]} on {check.wiki} is {names.get(renamed[1], renamed[1])}")

    def fixture(f: Fixture) -> str:
        return f"{names.get(f[0], f[0])} v {names.get(f[1], f[1])}"

    def differing(t: dict[Fixture, list[Score]]) -> int:
        return sum(1 for f, a in ours.items() if len(a) == 1 and len(t.get(f, [])) == 1 and t[f][0] != a[0])

    before = differing(theirs)
    if before > 5:  # two columns swapped on the page shows as many differences (D5)
        clubs = sorted({side for f in theirs for side in f})
        tries = [(differing(swap(theirs, x, y)), what, x, y) for what, swap in (("columns", swapped_columns), ("names", swapped_names))
                 for i, x in enumerate(clubs) for y in clubs[i + 1 :]]  # fmt: skip
        best = min(tries, default=None)
        if best and best[0] * 2 < before:
            _, what, x, y = best
            theirs = (swapped_columns if what == "columns" else swapped_names)(theirs, x, y)
            report.notes.append(f"the {what} of {names.get(x, x)} and {names.get(y, y)} are swapped on {check.wiki}")
    for f in sorted(ours.keys() | theirs.keys(), key=fixture):
        a, b = ours.get(f, []), theirs.get(f, [])
        if not b:
            report.ours_only.append(fixture(f))
        elif not a:
            report.theirs_only.append(fixture(f))
        elif len(a) == 1 and len(b) == 1:
            report.paired += 1
            if a[0] != b[0]:
                report.differ.append(f"{fixture(f)}: {a[0][0]}–{a[0][1]} stored, {b[0][0]}–{b[0][1]} on {check.wiki}")
    return report


async def run(qids: list[str], report_path: Path | None = None) -> int:
    settings = get_settings()
    competitions = {c.wikidata: c for c in load_competitions()}
    teams = load_teams()
    seeded = seeded_qids(teams)
    failed = differ = 0
    doc: list[str] = [_HEADER]
    async with AsyncExitStack() as stack:
        wikis = Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api)
        store = RevisionStore(settings.sources_dir / "wikipedia", wikis, load_title_qids(), team_keys(teams))
        for check in load_cross_checks():
            if qids and check.competition not in qids:
                continue
            comp = competitions[check.competition]
            by_label = {s.label: s for s in comp.seasons}
            paired = 0
            rows: list[str] = []
            notes: list[str] = []
            for season in check.seasons:
                try:
                    r = await compare(check, season, by_label[season.label], comp.format, store, seeded)
                except (WikipediaSourceError, KeyError) as exc:
                    failed += 1
                    print(f"# {comp.name} {season.label}: {exc}", file=sys.stderr)
                    notes.append(f"- {season.label}: not compared ({exc})")
                    continue
                paired += r.paired
                differ += len(r.differ)
                for line in r.differ:
                    print(f"{comp.name} {r.label}: {line}")
                    fixture, scores = line.split(": ", 1)
                    rows.append(f"| {r.label} | {fixture} | {scores.replace(f' on {check.wiki}', '').replace(', ', ' | ').replace(' stored', '')} |")
                for note in r.notes:
                    print(f"# {comp.name} {r.label}: {note}", file=sys.stderr)
                    notes.append(f"- {r.label}: {note}")
                if r.ours_only or r.theirs_only:
                    print(f"# {comp.name} {r.label}: {len(r.ours_only)} fixture(s) only stored, {len(r.theirs_only)} only on {check.wiki}: "
                          + "; ".join(r.ours_only[:3] + r.theirs_only[:3]), file=sys.stderr)
            summary = f"{len(check.seasons)} seasons against {_WIKIS.get(check.wiki, check.wiki)} Wikipedia, {paired:,} matches paired, {len(rows)} scores differ"
            print(f"# {comp.name}: {summary}", file=sys.stderr)
            doc += [f"## {comp.name}", "", summary + ".", ""]
            if rows:
                doc += ["| Season | Fixture | Stored | There |", "| --- | --- | --- | --- |", *rows, ""]
            if notes:
                doc += [*notes, ""]
    print(f"# {differ} score(s) differ; {failed} season(s) not compared", file=sys.stderr)
    if report_path:
        report_path.write_text("\n".join(doc).rstrip("\n") + "\n", encoding="utf-8")
    return 1 if failed else 0


_WIKIS = {"en": "English", "ru": "Russian", "uk": "Ukrainian", "fr": "French", "it": "Italian", "de": "German", "es": "Spanish", "pt": "Portuguese", "nl": "Dutch"}
_HEADER = """# Cross-check against a second Wikipedia

Written by `just cross-check --report docs/cross-check.md`, then formatted with mdformat (cross-check-wikipedia-seasons). Each league season read
from one Wikipedia is compared with the results grid of another, pinned in `seeds/cross_checks.yaml`. A score here is
one the two pages give differently; which is right isn't known without a third source, and the stored score is the
one served. Fixtures only one page gives aren't listed.
"""


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m football_api.cross_check", description=__doc__)
    parser.add_argument("qids", nargs="*", help="Competitions to check, by Wikidata QID; all when none")
    parser.add_argument("--report", type=Path, help="Also write the differences as a Markdown document here")
    args = parser.parse_args(argv)
    sys.exit(asyncio.run(run(args.qids, args.report)))


if __name__ == "__main__":
    main()

"""Compare Wikipedia league seasons with the final table on their own pages (check-wikipedia-tables
D1–D3). Report only: nothing is stored or changed.

Each season is read as the sync reads it; each club's played, won, drawn, lost, goals for and against
from those results are compared with its row in the page's table of the same clubs. For a season that
differs, the report lists the single score changes that would make it agree, and whether a second page
the seeds pin for it adds up to the table.
"""

import argparse
import asyncio
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from contextlib import AsyncExitStack
from dataclasses import dataclass, field
from pathlib import Path

from football_api.cross_check import alternate
from football_api.domain.enums import CompetitionFormat, MatchStatus
from football_api.infra.settings import get_settings
from football_api.ingestion.seeds import AwardedWinner, CompetitionSeed, CrossCheck, SeasonSource, WikipediaPin, load_competitions, load_cross_checks, load_standings, load_teams
from football_api.ingestion.title_qids import MissingTitlesError, load_title_qids
from football_api.ingestion.wikipedia import parse_standings
from football_api.ingestion.wikipedia_season import RevisionStore, WikipediaSourceError, read_dated_grids, seeded_qids, team_keys
from football_api.ingestion.wikis import Wikis
from football_api.wikipedia_pins import read

Fixture = tuple[str, str]  # home, away team identities
Score = tuple[int, int]
Result = tuple[str, str, Score]
Line = tuple[int, int, int, int, int, int]  # played, won, drawn, lost, goals for, goals against

MAX_GOALS = 12  # the most goals a side is tried with when looking for the score that explains a difference


def lines_of(results: Iterable[Result], winners: Mapping[Fixture, str] | None = None) -> dict[str, Line]:
    """Each club's line from its results; a level score in `winners` counts as a win for the club it
    names, as the standings count an awarded match (`awards` in seeds/standings.yaml)."""
    t: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    for home, away, (h, a) in results:
        winner = (winners or {}).get((home, away)) if h == a else None
        for club, scored, conceded in ((home, h, a), (away, a, h)):
            row = t[club]
            row[0] += 1
            if winner is not None:
                row[1 if winner == club else 3] += 1
            else:
                row[1 if scored > conceded else 2 if scored == conceded else 3] += 1
            row[4] += scored
            row[5] += conceded
    return {club: (r[0], r[1], r[2], r[3], r[4], r[5]) for club, r in t.items()}


def explanations(results: list[Result], table: dict[str, Line], winners: Mapping[Fixture, str] | None = None) -> list[tuple[Fixture, Score, Score]]:
    """Every single score change, in a match between two clubs whose lines differ, that makes every
    differing club's line agree with the table (D2): (fixture, stored score, score)."""
    ours = lines_of(results, winners)
    bad = {club for club, line in table.items() if ours.get(club) != line}
    if not 1 <= len(bad) <= 2:
        return []
    out: list[tuple[Fixture, Score, Score]] = []
    for i, (home, away, score) in enumerate(results):
        if not bad <= {home, away}:
            continue
        rest = results[:i] + results[i + 1 :]
        for h in range(MAX_GOALS + 1):
            for a in range(MAX_GOALS + 1):
                if (h, a) != score:
                    changed = lines_of([*rest, (home, away, (h, a))], winners)
                    if all(changed[c] == table[c] for c in bad):
                        out.append(((home, away), score, (h, a)))
    return out


@dataclass
class SecondPage:
    name: str  # e.g. "uk cross-check"
    adds_up: bool
    otherwise: list[tuple[Fixture, Score, Score]]  # fixture, stored, there


@dataclass
class Report:
    label: str
    ours: dict[str, Line]
    table: dict[str, Line]
    names: dict[str, str]
    explained: list[tuple[Fixture, Score, Score]] = field(default_factory=list[tuple[Fixture, Score, Score]])
    second: list[SecondPage] = field(default_factory=list[SecondPage])

    @property
    def differing(self) -> list[str]:
        return sorted((c for c, line in self.table.items() if self.ours.get(c) != line), key=self.name)

    def name(self, club: str) -> str:
        return self.names.get(club, club)

    def fixture(self, f: Fixture) -> str:
        return f"{self.name(f[0])} v {self.name(f[1])}"


def season_pins(comp: CompetitionSeed, src: SeasonSource, checks: list[CrossCheck]) -> list[WikipediaPin]:
    """The pages pinned for the season, its own first: an Italian page's table isn't read, so Serie A and
    the Bundesliga take the English one their cross-check or corrections pin (D1)."""
    pins = list(src.wikipedia_source or [])
    pins += [c.pin(s) for c in checks if c.competition == comp.wikidata for s in c.seasons if s.label == src.label]
    if src.wikipedia_corrections is not None:
        pins.append(src.wikipedia_corrections.source)
    return list(dict.fromkeys(pins))


async def page_table(pins: list[WikipediaPin], store: RevisionStore, seeded: dict[str, str], clubs: set[str]) -> dict[str, Line] | None:
    """The lines of the first table on the pages whose clubs are the season's (D1); one club each side
    that isn't the other's is taken as the same club, linked otherwise there, as in the cross-check."""
    for pin in pins:
        for table in parse_standings(await store.html(pin), pin.wiki):
            try:
                qid_of = await store.clubs(pin, {line.team for line in table})
            except (WikipediaSourceError, MissingTitlesError):  # a table linking titles the seed lacks isn't the season's
                continue
            lines = {seeded.get(qid_of[line.team], qid_of[line.team]): line for line in table if line.team in qid_of}
            if len(lines) != len(table):
                continue
            theirs_only, ours_only = set(lines) - clubs, clubs - set(lines)
            if len(theirs_only) == 1 and len(ours_only) == 1:  # one club each: the same club, linked otherwise there
                (other,), (mine,) = theirs_only, ours_only
                lines[mine] = lines.pop(other)
            if set(lines) == clubs:
                return {c: (x.played, x.won, x.drawn, x.lost, x.goals_for, x.goals_against) for c, x in lines.items()}
    return None


async def second_pages(
    comp: CompetitionSeed, src: SeasonSource, store: RevisionStore, seeded: dict[str, str], checks: list[CrossCheck], clubs: set[str]
) -> list[tuple[str, dict[Fixture, Score]]]:
    """The scores of each second page the seeds pin for the season, by fixture (D3)."""
    out: list[tuple[str, dict[Fixture, Score]]] = []
    for check in checks:
        if check.competition != comp.wikidata:
            continue
        for season in check.seasons:
            if season.label == src.label:
                scores, _ = await alternate(check, season, store, seeded, clubs)
                out.append((f"{check.wiki} cross-check", {f: v[0] for f, v in scores.items() if len(v) == 1}))
    d = src.wikipedia_dates
    if d is not None and d.layout == "dated_grids":  # a dating page with scores of its own
        other = src.model_copy(update={
            "wikipedia_source": d.source, "wikipedia_layout": d.layout, "wikipedia_qids": d.qids, "wikipedia_row_qids": d.row_qids,
            "wikipedia_grids": None, "wikipedia_partial_grid": None, "wikipedia_dates": None, "wikipedia_abandoned": None,
            "wikipedia_corrections": None, "rounds": None, "tz": d.tz,
        })  # fmt: skip
        dated = await read_dated_grids(other, store, seeded)
        out.append((f"{d.source[0].wiki} dating page", {(m.home, m.away): (m.score.home, m.score.away) for m in dated.matches if m.score}))
    return out


async def check_season(
    comp: CompetitionSeed,
    src: SeasonSource,
    store: RevisionStore,
    seeded: dict[str, str],
    checks: list[CrossCheck],
    awards: Sequence[AwardedWinner] = (),
) -> Report:
    """The season's lines against its page's table; raises WikipediaSourceError when it has none."""
    season = await read(src, store, comp.format, seeded)
    results: list[Result] = [
        (m.home, m.away, (m.score.home, m.score.away)) for m in season.matches if m.score is not None and m.status is not MatchStatus.CANCELLED
    ]
    def club(qid: str) -> str:
        return seeded.get(qid, qid)

    winners = {(club(w.home), club(w.away)): club(w.home if w.winner == "home" else w.away)
               for w in awards if w.competition == comp.wikidata and w.season == src.label}  # fmt: skip
    ours = lines_of(results, winners)
    clubs = {m.home for m in season.matches} | {m.away for m in season.matches}
    table = await page_table(season_pins(comp, src, checks), store, seeded, clubs)
    if table is None:
        raise WikipediaSourceError("no table of the season's clubs on its pages")
    report = Report(src.label, ours, table, season.clubs)
    if not report.differing:
        return report
    report.explained = explanations(results, table, winners)
    bad = set(report.differing)
    try:
        pages = await second_pages(comp, src, store, seeded, checks, clubs)
    except (WikipediaSourceError, MissingTitlesError) as exc:  # a second page that can't be read leaves the comparison as it is
        print(f"# {src.label}: second page not read ({exc})", file=sys.stderr)
        pages = []
    for name, scores in pages:
        alt = [(h, a, scores.get((h, a), s)) for h, a, s in results]
        lines = lines_of(alt, winners)
        otherwise = [((h, a), s, scores[(h, a)]) for h, a, s in results if (h, a) in scores and scores[(h, a)] != s and {h, a} & bad]
        report.second.append(SecondPage(name, all(lines.get(c) == line for c, line in table.items()), otherwise))
    return report


def _score(s: Score) -> str:
    return f"{s[0]}–{s[1]}"


def _line(line: Line | None) -> str:
    if line is None:
        return "none"
    p, w, d, lost, gf, ga = line
    return f"P{p} W{w} D{d} L{lost} {gf}–{ga}"


def describe(r: Report) -> list[str]:
    """The report's Markdown lines for one season that differs."""
    out = [f"### {r.label}", "", "| Club | Stored | Table |", "| --- | --- | --- |"]
    out += [f"| {r.name(c)} | {_line(r.ours.get(c))} | {_line(r.table[c])} |" for c in r.differing]
    out.append("")
    if r.explained:
        changes = "; ".join(f"{r.fixture(f)} {_score(a)} → {_score(b)}" for f, a, b in r.explained)
        out.append(f"- One score explains it: {changes}.")
    for page in r.second:
        there = "; ".join(f"{r.fixture(f)} {_score(a)}, there {_score(b)}" for f, a, b in page.otherwise) or "no other score for these clubs"
        out.append(f"- The {page.name} {'adds up to the table' if page.adds_up else 'does not add up'}: {there}.")
    return [*out, ""]


async def run(qids: list[str], report_path: Path | None = None) -> int:
    settings = get_settings()
    teams = load_teams()
    seeded = seeded_qids(teams)
    checks = load_cross_checks()
    awards = load_standings().awards
    failed = 0
    doc: list[str] = [_HEADER]
    async with AsyncExitStack() as stack:
        wikis = Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api)
        store = RevisionStore(settings.sources_dir / "wikipedia", wikis, load_title_qids(), team_keys(teams))
        for comp in load_competitions():
            if comp.format is not CompetitionFormat.LEAGUE or (qids and comp.wikidata not in qids):
                continue
            seasons = [s for s in comp.seasons if s.wikipedia_source]
            if not seasons:
                continue
            agree = 0
            section: list[str] = []
            missing: list[str] = []
            for src in seasons:
                try:
                    r = await check_season(comp, src, store, seeded, checks, awards)
                except WikipediaSourceError as exc:
                    failed += 1
                    print(f"# {comp.name} {src.label}: not compared ({exc})", file=sys.stderr)
                    missing.append(src.label)
                    continue
                if not r.differing:
                    agree += 1
                    continue
                print(f"{comp.name} {r.label}: " + "; ".join(f"{r.name(c)} stored {_line(r.ours.get(c))}, table {_line(r.table[c])}" for c in r.differing))
                section += describe(r)
            compared = len(seasons) - len(missing)
            summary = f"{compared} of {len(seasons)} seasons compared with their pages' tables, {agree} agree"
            print(f"# {comp.name}: {summary}", file=sys.stderr)
            doc += [f"## {comp.name}", "", summary + ".", ""]
            if missing:
                doc += [f"Not compared, no table of the season's clubs: {', '.join(missing)}.", ""]
            doc += section
    print(f"# {failed} season(s) not compared", file=sys.stderr)
    if report_path:
        report_path.write_text("\n".join(doc).rstrip("\n") + "\n", encoding="utf-8")
    return 0


_HEADER = """# Check against the seasons' own tables

Written by `just table-check --report docs/table-check.md`, then formatted with mdformat (check-wikipedia-tables). Each
league season read from Wikipedia is compared, club by club, with the final table on its own pages: played, won,
drawn, lost, goals for and against. A season listed here has results that don't add up to its table. The stored
results are the ones served; where a single score change would explain the difference it is given, and so is what a
second page the seeds pin for the season says.
"""


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m football_api.table_check", description=__doc__)
    parser.add_argument("qids", nargs="*", help="Competitions to check, by Wikidata QID; all when none")
    parser.add_argument("--report", type=Path, help="Also write the differences as a Markdown document here")
    args = parser.parse_args(argv)
    sys.exit(asyncio.run(run(args.qids, args.report)))


if __name__ == "__main__":
    main()

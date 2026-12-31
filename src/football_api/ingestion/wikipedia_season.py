"""English Wikipedia as a season's source: the match boxes of pinned page revisions
(source-older-seasons-from-wikipedia, design D1–D5), or for a league their results grids
(la-liga-history-from-wikipedia D4).

Unlike `wikipedia.py`'s verification reads, what is read here is stored and served, under
CC BY-SA 4.0 (season-sources). Each revision is fetched once and kept under the sources directory, and
the QIDs of the titles it links come from a seed, so a season whose pins haven't moved needs no network.
"""

import logging
import re
from collections.abc import Container, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time
from pathlib import Path
from typing import Any, Protocol
from zoneinfo import ZoneInfo

from football_api.domain.enums import DecidedBy, License, MatchStatus, Publisher, Side, Stage
from football_api.ingestion.openfootball.text_parser import ParsedBoxCard, ParsedGoal, ParsedMatch, ParsedScore, normalize_stage

from football_api.ingestion.seeds import Corrections, SeasonSource, TeamSeed, WikipediaPin
from football_api.ingestion.wikis import revision_url, title_key
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia import (
    ListMatch,
    MatchBox,
    SeasonGrid,
    parse_dated_grids,
    TemplateBox,
    italian_round_label,
    italian_turn_label,
    merge_boxes,
    page_links,
    parse_paired_lists,
    score_of,
    spanish_round_label,
    parse_match_boxes,
    parse_match_lists,
    parse_result_tables,
    parse_season_grids,
    parse_italian_boxes,
    parse_spanish_boxes,
    parse_dutch_cup,
    dutch_round_label,
    parse_french_boxes,
    parse_portuguese_boxes,
    portuguese_round_label,
    portuguese_turn_label,
    french_round_label,
    french_turn_label,
    parse_template_boxes,
)

WIKIPEDIA = "wikipedia"  # external_ref source of the seasons and matches read here

# Headings that hold matches without naming their stage: legs, replays and section wrappers. The
# stage comes from the heading above them (`Quarter-finals / Play-off` is a quarter-final).
_NOT_A_STAGE = {
    "first leg", "second leg", "matches", "groups", "play-off", "play-offs", "replay", "replays",
    "tie-breaker", "tie-breakers", "knockout phase", "knockout stage", "summary",
    # Wrappers of rounds, never a round: `Final phase / Third round` is a third round, not a final
    # (cup-winners-cup-and-uefa-cup-from-wikipedia D2), and `Final stages / Knockout round play-offs` is a
    # play-off (afcon-and-copa-sudamericana D2).
    "final phase", "final stages", "tournament phase", "qualifying phase",
}
# A heading naming one tie of its round, as CONMEBOL numbers them: `Match A`, `Match G1`, `Match S4`
# (libertadores-history-from-wikipedia D3).
_TIE = re.compile(r"^match [a-z]{1,2}\d{0,2}$", re.I)

log = logging.getLogger(__name__)


class WikipediaSourceError(Exception):
    pass


class RevisionClient(Protocol):
    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str: ...


class RevisionStore:
    """Pinned revisions, fetched once and kept under `cache` (D2, D5), and the QIDs of the titles
    they link, from `seeds/wikipedia_qids.yaml` (pinned-wikipedia-qids D1). `linked` keeps the titles
    each revision was asked for in this run, for the seasons' fingerprints (pinned-wikipedia-qids D3)."""

    def __init__(self, cache: Path, client: RevisionClient, titles: TitleQids, named: Mapping[str, str] | None = None) -> None:
        self._cache, self._client, self.titles = cache, client, titles
        self.named = dict(named or {})  # title-map key → team identity, for clubs without an item (team_keys)
        self.linked: dict[tuple[str, int], set[str]] = {}

    async def html(self, pin: WikipediaPin) -> str:
        # Revision IDs are per wiki: English keeps the cache's top level, other wikis a folder each.
        path = (self._cache if pin.wiki == "en" else self._cache / pin.wiki) / f"{pin.revision}.html"
        if path.is_file():
            return path.read_text(encoding="utf-8")
        html = await self._client.revision_html(pin.title, pin.revision, pin.wiki)
        self._write(path, html)
        return html

    async def qids(self, pin: WikipediaPin, titles: set[str]) -> dict[str, str]:
        """Title → QID for the titles a revision links that have an item, from the map's entries for
        the pin's wiki (local-wikipedia-sources D2). A title missing from the seed fails the read,
        naming the revision."""
        keys = {title_key(pin.wiki, t): t for t in titles}
        self.linked.setdefault((pin.wiki, pin.revision), set()).update(keys)
        where = f"{pin.title} ({'' if pin.wiki == 'en' else pin.wiki + ' '}revision {pin.revision})"
        found = await self.titles.resolve(where, keys)
        return {keys[k]: qid for k, qid in found.items()}

    async def clubs(self, pin: WikipediaPin, titles: set[str]) -> dict[str, str]:
        """Club title → team identity: the QID of its item, else the title key a team entry lists
        for an article without one (copa-del-rey-from-spanish-wikipedia D2)."""
        found = await self.qids(pin, titles)
        keys = {t: title_key(pin.wiki, t) for t in titles - found.keys()}
        return found | {t: self.named[k] for t, k in keys.items() if k in self.named}

    def linked_titles(self, pins: Iterable[WikipediaPin]) -> list[str]:
        """Every title-map key these revisions were asked for in this run, sorted."""
        titles: set[str] = set()
        for pin in pins:
            titles |= self.linked.get((pin.wiki, pin.revision), set())
        return sorted(titles)

    def _write(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)  # a run killed mid-write leaves no truncated file behind


@dataclass(frozen=True)
class WikipediaSeason:
    matches: list[ParsedMatch]  # home and away are Wikidata QIDs
    path: str  # the season article: where errors and match references point
    clubs: dict[str, str]  # QID → the club article that linked it, for error messages


def source_of(src: SeasonSource) -> dict[str, Any]:
    """The season's `source` (season-sources): Wikipedia, CC BY-SA, and each pinned revision."""
    pins = src.wikipedia_source or []
    pages = [{"title": p.title, "url": revision_url(p.wiki, p.revision)} for p in pins]
    return {"publisher": Publisher.WIKIPEDIA.value, "license": License.CC_BY_SA.value, "pages": pages}


def _pages(pins: Iterable[WikipediaPin]) -> list[dict[str, str]]:
    return [{"title": p.title, "url": revision_url(p.wiki, p.revision)} for p in pins]


def also_sources(src: SeasonSource, *, scorers: bool, file_scorers: bool = False) -> list[dict[str, Any]]:
    """The other sources parts of the season come from (fill-goals-from-match-boxes D5): the goal
    pages when `scorers` (a match took its goals from them), a Wikipedia season's openfootball goals
    file when `file_scorers` (goals-files-for-wikipedia-seasons D3), and the Wikipedia pages players'
    names come from."""
    also: list[dict[str, Any]] = []
    wiki = {"publisher": Publisher.WIKIPEDIA.value, "license": License.CC_BY_SA.value}
    if scorers and src.goals_wikipedia:
        also.append({"part": "scorers", **wiki, "pages": _pages(src.goals_wikipedia)})
    if file_scorers and src.goals and src.wikipedia_source:
        repo, rest = src.goals.split("/", 1)
        page = {"title": src.goals, "url": f"https://github.com/openfootball/{repo}/blob/master/{rest}"}
        also.append({"part": "scorers", "publisher": Publisher.OPENFOOTBALL.value, "license": License.CC0.value, "pages": [page]})
    players = ([src.squads.wikipedia] if src.squads and src.squads.wikipedia else []) + (
        [src.squads.clubs[t] for t in sorted(src.squads.clubs)] if src.squads else []
    )
    if players:
        also.append({"part": "players", **wiki, "pages": _pages(players)})
    return also


def lineups_also(pins: Iterable[WikipediaPin]) -> dict[str, Any]:
    """The `also` entry of the German pages a season's line-ups came from (lineups-from-german-wikipedia D5)."""
    return {"part": "lineups", "publisher": Publisher.WIKIPEDIA.value, "license": License.CC_BY_SA.value, "pages": _pages(pins)}


def round_label(page_suffix: str, heading: tuple[str, ...]) -> str:
    """`first group stage` + ("Groups", "Group A") → `First group stage / Group A`;
    `` + ("Quarter-finals", "Play-off") → `Quarter-finals`."""
    parts = [page_suffix] if page_suffix else []
    parts += [h for h in heading if h.lower() not in _NOT_A_STAGE and not _TIE.match(h)]
    parts = [p for p in parts if p.lower() not in _NOT_A_STAGE]
    return " / ".join(p[:1].upper() + p[1:] for p in parts)


# Headings a super cup article puts above its final's box, which name no stage
# (european-super-cups-from-wikipedia D2).
_SUPER_CUP_DETAILS = {"match", "match details", "details"}


def super_cup_label(label: str) -> str:
    """A super cup box's round label without the details headings; `Final` when nothing is left:
    `Match / Details` → `Final`, `Semi-finals` stays."""
    parts = [p for p in label.split(" / ") if p and p.lower() not in _SUPER_CUP_DETAILS]
    return " / ".join(parts) or "Final"


# Headings of cup articles that only wrap rounds, and ordinals past `fifth`, read in table seasons only
# (domestic-cup-history-from-wikipedia D5).
_CUP_WRAPPERS = {
    "results", "ties", "matches", "final rounds", "match details", "details", "match",
    "bracket", "first stage", "final stage", "elimination rounds",
    # The KNVB Cup's rounds after its qualifying (knvb-cup-and-taca-de-portugal).
    "main tournament",
}
_CUP_ORDINALS = {"sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10}
_CUP_ORDINAL = re.compile(r"^(" + "|".join(_CUP_ORDINALS) + r") round$", re.I)
_PROPER = re.compile(r"\s+proper$", re.I)
# A tie's later replays and a round's regional halves keep the round's stage: `2nd Replays`, `Northern section`.
_CUP_NOT_A_ROUND = re.compile(
    r"^(?:(?:1st|2nd|3rd|first|second|third|fourth)\s+)?replays?$"
    r"|^(?:northern|southern|eastern|western|central|north|south|east|west)(?:[- ](?:east|west))?(?:\s+(?:section|region|area|zone))?$"
    r"|^(?:section|zone|district|s[ée]rie) (?:\d+|[a-z]|north|south|east|west)$"
    # The Taça de Portugal's and early KNVB Cup's regional halves: `Azores Zone`, `Southern District`.
    r"|^[\w'-]+ (?:zone|district)$"
    # The Coupe de France's ties with overseas clubs, part of their round: `Round 7 / Overseas region`.
    r"|.*\b(?:overseas|mainland)\b.*",
    re.I,
)
_LAST = re.compile(r"^last (\d+)$", re.I)


def cup_label(label: str) -> str:
    """A cup table season's round label: `Results / First round proper` → `First round`,
    `Sixth round` → `Round 6`, `Third round / 2nd Replay` → `Third round`, `Last 32` → `Round of 32`."""
    parts = [_PROPER.sub("", p) for p in label.split(" / ") if p and p.lower() not in _CUP_WRAPPERS and not _CUP_NOT_A_ROUND.match(p)]
    parts = [f"Round {_CUP_ORDINALS[m[1].lower()]}" if (m := _CUP_ORDINAL.match(p)) else p for p in parts]
    parts = [f"Round of {m[1]}" if (m := _LAST.match(p)) else p for p in parts]
    return " / ".join(parts)


# Knockout stages in the order a cup plays them (domestic-cup-history-from-wikipedia D4).
_STAGE_ORDER = [Stage.QUALIFYING, Stage.PRELIMINARY, Stage.ROUND, Stage.GROUP, Stage.PLAYOFF, Stage.R32, Stage.R16, Stage.QF, Stage.SF, Stage.THIRD_PLACE, Stage.FINAL]


def round_key(label: str) -> tuple[int, int]:
    """A round's place in a cup: its stage, then its number (`Round 3` after `Round 2`)."""
    stage, number = normalize_stage(label)
    return (_STAGE_ORDER.index(stage) if stage in _STAGE_ORDER else len(_STAGE_ORDER), number or 0)


def check_bracket(matches: list[ParsedMatch], where: str) -> None:
    """Each round's ties (distinct pairs) must each leave exactly one club in the next round, up to the
    final; a third-place match is left out (domestic-cup-history-from-wikipedia D4)."""
    third = _STAGE_ORDER.index(Stage.THIRD_PLACE)
    rounds: dict[tuple[int, int], tuple[str, set[frozenset[str]], set[str]]] = {}
    for m in matches:
        key = round_key(m.round_label)
        if key[0] == third:
            continue
        label, ties, clubs = rounds.setdefault(key, (m.round_label, set(), set()))
        ties.add(frozenset((m.home, m.away)))
        clubs |= {m.home, m.away}
    keys = sorted(rounds)
    for this, after in zip(keys, keys[1:]):
        label, ties, clubs = rounds[this]
        on = len(clubs & rounds[after][2])
        if on != len(ties):
            raise WikipediaSourceError(f"{where}: {label} has {len(ties)} ties but {on} of its clubs play {rounds[after][0]}")


def check_ties(
    matches: list[ParsedMatch], where: str, clubs: Mapping[str, str], readmitted: Mapping[str, str] | None = None,
    eliminated: Mapping[str, str] | None = None,
) -> None:
    """After each knockout tie's last match, exactly one of its clubs plays again (coppa-italia-from-italian-wikipedia
    D3): clubs may join a cup in any round, and a qualifier or play-off may sit between rounds, so the
    check goes by date, not round. The final's and the third-place match's clubs don't play again, and
    a group's or a play-off's pairs aren't ties, though their matches count as playing again. A tie
    with an undated match isn't checked, and an undated match of a later round counts as playing again; a third-place match or a play-off, such as one for a European
    place, isn't playing again. A club two items name fails here: its next match isn't the winner's. A club
    the seed lists as readmitted after losing doesn't count as playing again, and each must be one of a
    tie's two clubs that play again (more-coppa-italia-seasons-from-italian-wikipedia D1). A club the seed lists as
    thrown out after winning plays again in no later match: its tie passes when neither club plays again
    (coupe-de-france-from-french-wikipedia D2)."""
    readmitted, eliminated = readmitted or {}, eliminated or {}
    used: set[str] = set()
    stages = {m.round_label: normalize_stage(m.round_label)[0] for m in matches}
    ties: dict[tuple[str, frozenset[str]], list[ParsedMatch]] = {}
    for m in matches:
        if stages[m.round_label] not in _NOT_TIES:
            ties.setdefault((m.round_label, frozenset((m.home, m.away))), []).append(m)
    for (label, pair), legs in ties.items():
        if any(m.day is None for m in legs):
            continue
        last = max(m.day for m in legs if m.day is not None)
        # An undated match plays again when its round comes later, as a results table without dates gives it
        # (copa-del-rey-from-spanish-wikipedia D3).
        again = {
            c
            for m in matches
            if (m.day > last if m.day is not None else round_key(m.round_label) > round_key(label)) and stages[m.round_label] not in _NOT_AGAIN
            for c in (m.home, m.away)
        }
        playing = pair & again
        if len(playing) == 2 and len(playing & readmitted.keys()) == 1:
            used |= playing & readmitted.keys()
            playing -= readmitted.keys()
        if not playing and len(pair & eliminated.keys()) == 1:
            used |= pair & eliminated.keys()
            continue
        if len(playing) != 1:
            named = " v ".join(f"{clubs.get(c, c)} ({c})" for c in sorted(pair))
            raise WikipediaSourceError(f"{where}: {label}: {len(playing)} of {named} play again after {last}")
    if stale := sorted(readmitted.keys() - used):
        raise WikipediaSourceError(f"{where}: `wikipedia_readmitted` lists {', '.join(stale)}, which lost no tie and played on")
    if stale := sorted(eliminated.keys() - used):
        raise WikipediaSourceError(f"{where}: `wikipedia_eliminated` lists {', '.join(stale)}, which won no tie it played on from")


# A scorer's article → (QID, title-map key), for the articles that have an item (link-box-scorers-by-qid D1).
type ScorerRefs = dict[str, tuple[str, str]]


async def scorer_refs(store: "RevisionStore", pin: WikipediaPin, articles: set[str]) -> ScorerRefs:
    """The QID and title-map key of each scorer article that has an item; one the map lacks fails the read."""
    if not articles:
        return {}
    return {title: (qid, title_key(pin.wiki, title)) for title, qid in (await store.qids(pin, articles)).items()}


def _parsed(box: MatchBox, line_no: int, label: str, home: str, away: str, scorers: ScorerRefs) -> ParsedMatch:
    if box.score is None:  # a walkover or withdrawal: no match result (design D4)
        return ParsedMatch(line_no, label, box.day, None, None, home, away, None, status=MatchStatus.CANCELLED)
    if box.shootout is not None:
        score = ParsedScore(*box.score, DecidedBy.PENALTIES, *box.shootout)
    else:
        score = ParsedScore(*box.score, DecidedBy.EXTRA_TIME if box.extra_time else DecidedBy.REGULAR)
    return ParsedMatch(
        line_no, label, box.day, None, None, home, away, score, awarded=box.awarded,
        goals=box_goals(box, scorers), goals_listed=box.goals is not None,
    )


def box_goals(box: MatchBox | TemplateBox, scorers: ScorerRefs, swapped: bool = False) -> list[ParsedGoal]:
    """The box's goals, each with its scorer's QID and article from `scorers`; `swapped` when the
    match is kept with the box's sides the other way round."""
    out: list[ParsedGoal] = []
    for g in box.goals or ():
        qid, article = scorers.get(g.article, (None, None)) if g.article else (None, None)
        side = Side.HOME if g.home != swapped else Side.AWAY
        out.append(ParsedGoal(side, g.name, g.minute, g.added_minute, g.penalty, g.own_goal, qid, article))
    return out


def keep_scorers_if_complete(matches: list[ParsedMatch]) -> int:
    """A season keeps its box scorers only when every match played lists them, as many as its score,
    since scorer coverage is the season's: otherwise no match keeps them (scorers-from-match-boxes D2).
    Its boxes' sendings-off go with them (eredivisie-venues-and-red-cards D4). An awarded or unplayed
    match has none to list. Returns the number of matches without scorers."""
    played = [m for m in matches if m.score is not None and not m.awarded]
    missing = sum(not m.goals_listed for m in played)
    for m in matches:
        if missing or m.awarded or m.score is None:
            m.goals, m.goals_listed = [], False
        if missing:
            m.cards = None
        elif m.cards is not None and (m.awarded or m.score is None):
            m.cards = []
    return missing


def team_keys(teams: list[TeamSeed]) -> dict[str, str]:
    """Every title-map key a team entry lists → the team's identity: its QID, else its first key."""
    return {key: t.identity for t in teams for key in t.wikipedia}


def seeded_qids(teams: list[TeamSeed]) -> dict[str, str]:
    """Every QID a box may link → the seeded team's QID: its own, or one of its `reference_wikidata`."""
    out = {ref: t.wikidata for t in teams if t.wikidata for ref in t.reference_wikidata}
    return out | {t.wikidata: t.wikidata for t in teams if t.wikidata} | {t.identity: t.identity for t in teams if not t.wikidata and t.wikipedia}



_LEG = re.compile(r"\s*/\s*(?:1st|2nd|first|second)\s+(?:leg|match)$", re.I)


def _tie(label: str) -> str:
    """A round label without its leg sub-heading: a box under `Finals / 1st leg` is the table's `Finals` row
    (fairs-cup-and-mitropa-cup-from-wikipedia D3)."""
    return _LEG.sub("", label)

def _round_of(label: str) -> tuple[int, int] | str:
    """A round's place, to tell one page's rounds from another's: `Third round` is `Round 3`."""
    try:
        return round_key(cup_label(label))
    except ValueError:
        return label


def _no_turn(turn: str) -> str | None:
    """Dutch rows and boxes name no round of their own."""
    return None


def _before(label: str, last: tuple[int, int]) -> bool:
    """Whether a round comes no later than `last`; a label that isn't a round doesn't."""
    key = _round_of(label)
    return not isinstance(key, str) and key <= last


def _spanish_turn(turn: str) -> str | None:
    """A Spanish box's own `competición`, when it names its round: `1ª Semifinal (Ida)` → `Semi-finals`."""
    text = re.sub(r"\(.*?\)|\d+\s*\.?\s*[ªº]|\{\{.*?\}\}|,.*$", "", turn).strip()
    if re.match(r"^(?:cuarto de final|cuartos de final)$", text, re.I):
        return "Quarter-finals"
    return spanish_round_label((text,)) if text else None


async def _italian_boxes(
    src: SeasonSource, store: RevisionStore, pin: WikipediaPin, html: str,
    skip: set[str], skipped: set[str], rounds: dict[str, str], renamed: set[str], unknown: set[str] | None = None,
) -> list[MatchBox]:
    """A cup season's `{{Incontro di club}}` boxes of one Italian page, each labelled with its round in
    English (coppa-italia-from-italian-wikipedia D1, D2). A heading in `rounds` gives the label instead.
    A box that doesn't link both clubs has the names it shows as its sides, each of which
    `wikipedia_qids` must give, else, when `unknown` collects them, its round goes in `unknown` and the box is
    left out (coupe-de-france-from-french-wikipedia D2). A box without a date or a score fails the season, but
    one the page gives no result for is left out."""
    where = f"{pin.title} ({pin.wiki} revision {pin.revision})"
    given = src.wikipedia_qids or {}
    redate: dict[tuple[date | None, tuple[str, str]], date] = {(r.given, (r.home, r.away)): r.day for r in src.wikipedia_redated or []}
    out: list[MatchBox] = []
    end = int(src.label[:4]) + 1 if "-" in src.label else src.start_year
    if pin.wiki == "es":  # Spanish Wikipedia's `{{Partidos}}` (copa-del-rey-from-spanish-wikipedia D1)
        found, label_of, turn_of = parse_spanish_boxes(html, (src.start_year, end)), spanish_round_label, _spanish_turn
    elif pin.wiki == "pt":  # Portuguese Wikipedia's footballboxes (taca-de-portugal-from-portuguese-wikipedia D1)
        found, label_of, turn_of = parse_portuguese_boxes(html, (src.start_year, end)), portuguese_round_label, portuguese_turn_label
    elif pin.wiki == "nl":  # Dutch Wikipedia's results tables and footballboxes (knvb-cup-from-dutch-wikipedia D1)
        found, label_of, turn_of = parse_dutch_cup(html), dutch_round_label, _no_turn
    elif pin.wiki == "fr":  # French Wikipedia's `{{Feuille de match}}` (coupe-de-france-from-french-wikipedia D1)
        found, label_of, turn_of = parse_french_boxes(html, (src.start_year, end)), french_round_label, french_turn_label
    else:
        found, label_of, turn_of = parse_italian_boxes(html, src.start_year), italian_round_label, italian_turn_label
    for it in found:
        if hit := skip & {h.lower() for h in it.written}:
            skipped |= hit
            continue
        named = [rounds[h.lower()] for h in it.written if h.lower() in rounds]
        renamed |= rounds.keys() & {h.lower() for h in it.written}
        # The headings' round, else the one the box names itself, as under a bare `Tabellini`.
        label = named[-1] if named else label_of(it.written) or turn_of(it.turn)
        fixture = f"{it.names[0]} v {it.names[1]}"
        if label is None:
            raise WikipediaSourceError(f"{where}: {fixture}: heading {' / '.join(it.written)!r} names no round; name it in `rounds`")
        if it.box is None and it.reason == "no result" and unknown is not None:
            log.warning("%s: %s (%s) has no result; left out", where, fixture, label)
            continue
        if it.box is None:
            raise WikipediaSourceError(f"{where}: {fixture} ({label}): {it.reason}")
        if (missing := [n for n in it.unlinked if n not in given]) and unknown is not None:
            unknown.add(label)
            continue
        if missing:
            raise WikipediaSourceError(f"{where}: {fixture} ({label}) doesn't link {', '.join(map(repr, missing))}; give its QID in `wikipedia_qids`")
        box = it.box
        if fix := redate.pop((box.day, it.names), None):  # a date the page gets wrong (D1)
            box = replace(box, day=fix)
        out.append(replace(box, heading=(label,)))
    if redate:
        listed = ", ".join(f"{h} v {a} on {d}" for d, (h, a) in sorted(redate))
        raise WikipediaSourceError(f"{where}: `wikipedia_redated` lists {listed}, which no box gives")
    return out


async def read_season(
    src: SeasonSource, store: RevisionStore, seeded: dict[str, str], *, super_cup: bool = False
) -> WikipediaSeason:
    """The season's matches from its pinned revisions, each box once, in page order (D3).

    Fails on a box without a date, a heading that names no stage, or a club article without a QID.
    A QID no team is seeded with is left to sync, which fails the season naming the club. In a
    `super_cup`, a box whose headings name no stage is the final (european-super-cups-from-wikipedia D2).
    """
    pins = src.wikipedia_source
    assert pins, f"{src.label} has no Wikipedia pins"
    main = pins[0].title
    skip = {h.lower() for h in src.wikipedia_skip or []}
    skipped: set[str] = set()
    # Headings read as another round label, such as a round robin's `Results` (euro-and-copa-america-from-wikipedia D3).
    rounds = {h.lower(): label for h, label in (src.rounds or {}).items()}
    renamed: set[str] = set()
    labelled: list[list[tuple[MatchBox, WikipediaPin]]] = []
    unknown: set[str] = set()  # local rounds with a club shown without a link (coupe-de-france-from-french-wikipedia D2)
    rows: list[tuple[MatchBox, WikipediaPin]] = []  # results table rows (domestic-cup-history-from-wikipedia D1)
    for pin in pins:
        base = next(p.title for p in pins if p.wiki == pin.wiki)  # a sub-article's suffix is after its own wiki's page
        suffix = pin.title[len(base) :].strip() if pin.title.startswith(base + " ") else ""
        if suffix.lower() in rounds:  # a sub-article named after its round, such as `… first stage`
            renamed.add(suffix.lower())
            suffix = rounds[suffix.lower()]
        html = await store.html(pin)
        # Italian Wikipedia's `{{Incontro di club}}` (coppa-italia-from-italian-wikipedia), Spanish Wikipedia's
        # `{{Partidos}}` (copa-del-rey-from-spanish-wikipedia); an English page only fills the rounds they lack.
        if src.wikipedia_layout == "boxes" and pin.wiki != "en":
            found = await _italian_boxes(src, store, pin, html, skip, skipped, rounds, renamed, unknown if pin.wiki in ("fr", "pt", "nl") else None)
            labelled.append([(b, pin) for b in found])
            continue
        tables = parse_result_tables(html) if src.wikipedia_tables else []
        kept: list[list[MatchBox]] = [[], []]  # boxes, then table rows
        for found, out in ((parse_match_boxes(html), kept[0]), (tables, kept[1])):
            for b in found:
                if hit := skip & {h.lower() for h in b.heading}:  # a section the season leaves out (D3)
                    skipped |= hit
                    continue
                renamed |= rounds.keys() & {h.lower() for h in b.heading}
                heading = tuple(rounds.get(h.lower(), h) for h in b.heading)
                out.append(replace(b, heading=(round_label(suffix, heading),)))
        labelled.append([(b, pin) for b in kept[0]])
        rows += [(r, pin) for r in kept[1]]
    if unknown:  # a round some club of can't be told: it and the rounds before it are left out (D2)
        keys = [k for k in map(_round_of, unknown) if not isinstance(k, str)]
        if not keys:
            raise WikipediaSourceError(f"{main}: a club without a link in {', '.join(sorted(unknown))}, which aren't knockout rounds")
        last = max(keys)
        dropped = sorted({b.heading[0] for page in labelled for b, pin in page if pin.wiki != "en" and _before(b.heading[0], last)} | unknown)
        log.info("%s %s: local rounds %s left out (a club without a link)", src.label, main, ", ".join(dropped))
        labelled = [[(b, pin) for b, pin in page if pin.wiki == "en" or not _before(b.heading[0], last)] for page in labelled]
    if src.wikipedia_layout == "boxes":  # English boxes only for the rounds the local pages lack (copa-del-rey-from-spanish-wikipedia D3)
        local = {_round_of(b.heading[0]) for page in labelled for b, pin in page if pin.wiki != "en"}
        labelled = [[(b, pin) for b, pin in page if pin.wiki != "en" or _round_of(b.heading[0]) not in local] for page in labelled]
        rows = [(r, pin) for r, pin in rows if _round_of(r.heading[0]) not in local]  # and its results tables
    if missing := sorted(h for h in src.wikipedia_skip or [] if h.lower() not in skipped):
        raise WikipediaSourceError(f"{main}: no boxes under the skipped section(s) {', '.join(map(repr, missing))}")
    if missing := sorted(h for h in src.rounds or {} if h.lower() not in renamed):
        raise WikipediaSourceError(f"{main}: no boxes under the renamed section(s) {', '.join(map(repr, missing))}")
    # The page each kept box came from: its first copy, as `merge_boxes` keeps the first.
    pin_of = {(b.day, b.home, b.away): pin for page in reversed(labelled) for b, pin in reversed(page)}
    boxes = merge_boxes([b for b, _ in page] for page in labelled)

    titles: dict[str, set[str]] = {}
    for box in boxes:
        titles.setdefault(pin_of[(box.day, box.home, box.away)].title, set()).update((box.home, box.away))
    for row, pin in rows:
        titles.setdefault(pin.title, set()).update((row.home, row.away))
    # Clubs a box links to an article that doesn't exist take their QID from the seed (D4).
    given = src.wikipedia_qids or {}
    if stale := sorted(set(given) - {t for ts in titles.values() for t in ts}):
        raise WikipediaSourceError(f"{main}: `wikipedia_qids` names {', '.join(map(repr, stale))}, which no box links")
    qid_of: dict[str, str] = dict(given)
    for pin in pins:
        if lookup := titles.get(pin.title, set()) - given.keys():
            qid_of |= await store.clubs(pin, lookup)

    # Each scorer's article gives their QID: a season with squads finds their entry by it
    # (scorers-from-match-boxes D3), and any season their person (link-box-scorers-by-qid D1). The
    # titles are in the title seed like the clubs'.
    scorers = await scorer_refs(store, pins[0], {g.article for b in boxes for g in b.goals or () if g.article})

    # Abandoned and replayed: no result, the replay is the result (euro-and-copa-america-from-wikipedia D4).
    abandoned = {(a.day, a.home, a.away) for a in src.wikipedia_abandoned or []}
    matches: list[ParsedMatch] = []
    clubs: dict[str, str] = {}
    from_boxes: dict[tuple[str, str, str], list[int]] = {}  # (label, home, away) → the boxes' indexes in `matches`
    seen_rows: set[tuple[object, ...]] = set()
    # A match two pages box with different titles for a club (a redirect, or the sides swapped at a
    # neutral venue) is the same match: the same day, clubs and goals. Read once, as the first page gives
    # it (libertadores-history-from-wikipedia D4). A replay the source misdates keeps its other score.
    # When the first lists no scorers and another does, the match takes that one's (scorers-from-match-boxes D1).
    seen_boxes: dict[tuple[object, frozenset[tuple[str, int | None]]], int] = {}
    local_matches: set[tuple[date | None, frozenset[str]]] = set()  # a box season's local matches: day and clubs (D3)
    first = round_key(cup_label(src.wikipedia_from)) if src.wikipedia_from is not None else None
    items = [(box, pin_of[(box.day, box.home, box.away)], False) for box in boxes] + [(r, pin, True) for r, pin in rows]
    for line_no, (box, pin, row) in enumerate(items, 1):
        where = f"{pin.title} (revision {pin.revision})"
        # A table may have no date column; outside table seasons a box always has a date.
        if box.day is None and not src.wikipedia_tables and src.wikipedia_layout != "boxes":
            raise WikipediaSourceError(f"{where}: {box.home} v {box.away} has no date")
        label = super_cup_label(box.heading[0]) if super_cup else box.heading[0]
        label = cup_label(label) if src.wikipedia_tables else label
        try:
            normalize_stage(label)
        except ValueError:
            raise WikipediaSourceError(f"{where}: heading {label!r} names no stage ({box.home} v {box.away})") from None
        # A round the season doesn't keep: its clubs don't matter. In a box season the local pages are
        # complete, so the cutoff only bounds the English ones (copa-del-rey-from-spanish-wikipedia D3).
        english = src.wikipedia_layout == "boxes" and pin.wiki == "en"
        if first is not None and round_key(label) < first and (english or src.wikipedia_layout != "boxes"):
            continue
        sides: list[str] = []
        for title in (box.home, box.away):
            if title not in qid_of:
                raise WikipediaSourceError(f"{where}: club article {title!r} has no Wikidata QID")
            qid = seeded.get(qid_of[title], qid_of[title])
            clubs.setdefault(qid, title)
            sides.append(qid)
        home, away = sides
        pair = frozenset(sides)
        if english and ((box.day, pair) in local_matches or (box.day is None and pair in {p for _, p in local_matches})):
            continue  # a match a local page gives under another round's name (D3)
        if src.wikipedia_layout == "boxes" and not english:
            local_matches.add((box.day, pair))
        if row:  # the same match as a box of the round: the box is kept (domestic-cup-history-from-wikipedia D3)
            same = [matches[i] for i in from_boxes.get((_tie(label), home, away), [])]
            if twin := next((m for m in same if box.day is None or m.day in (None, box.day)), None):
                twin.day = twin.day or box.day  # a box whose date didn't parse takes the table's
                continue
            if (copy := (label, home, away, box.day, box.score)) in seen_rows:  # a round both a page and a sub-article list
                continue
            seen_rows.add(copy)
        else:
            goals = box.score or (None, None)
            same = (box.day, frozenset(zip(sides, goals)))
            if box.day is not None and same in seen_boxes:
                first_box = matches[seen_boxes[same]]
                if not first_box.goals_listed and box.goals is not None and not box.awarded:
                    first_box.goals, first_box.goals_listed = box_goals(box, scorers, swapped=first_box.home != home), True
                continue
            seen_boxes[same] = len(matches)
            from_boxes.setdefault((_tie(label), home, away), []).append(len(matches))
        if (box.day, home, away) in abandoned:
            abandoned.discard((box.day, home, away))
            matches.append(ParsedMatch(line_no, label, box.day, None, None, home, away, None, status=MatchStatus.CANCELLED))
            continue
        matches.append(_parsed(box, line_no, label, *sides, scorers=scorers))
    if abandoned:
        listed = ", ".join(f"{home} v {away} on {day}" for day, home, away in sorted(abandoned))
        raise WikipediaSourceError(f"{main}: `wikipedia_abandoned` lists {listed}, which no box holds")
    # The rounds kept, and their bracket (domestic-cup-history-from-wikipedia D4); a box season's ties are
    # checked by date instead, its cutoff only bounding the English pages (copa-del-rey-from-spanish-wikipedia D3).
    if src.wikipedia_from is not None and src.wikipedia_layout != "boxes":
        if not matches:
            raise WikipediaSourceError(f"{main}: no matches from {src.wikipedia_from!r} on")
        check_bracket(matches, main)
    elif src.wikipedia_layout == "boxes":  # the knockout rounds (coppa-italia-from-italian-wikipedia D3)
        check_ties(matches, main, clubs, src.wikipedia_readmitted, src.wikipedia_eliminated)
    return WikipediaSeason(matches, main, clubs)


# Rounds whose pairs aren't ties, though their matches count as playing again (check_ties).
_NOT_TIES = {Stage.QUALIFYING, Stage.GROUP, Stage.PLAYOFF, Stage.FINAL, Stage.THIRD_PLACE}
# Matches that aren't playing on in the cup: a third-place match, a play-off for a European place.
_NOT_AGAIN = {Stage.THIRD_PLACE, Stage.PLAYOFF}


# Headings that only wrap a league's grid; any other heading must name a group.
_LEAGUE_HEADINGS = {
    "results", "results table", "result table", "fixtures and results", "regular season", "league", "season", "first phase", "first stage",
    "confrontos",  # Portuguese Wikipedia (local-wikipedia-sources)
    "resultados", "calendário", "tabela de resultados",  # Portuguese Wikipedia (primeira-liga-from-portuguese-wikipedia)
}
_NAMED_GROUP = re.compile(r"^[A-Z][\w-]* group$|^Group [A-Z0-9]+$")
_NO_RESULT = {"", "—", "–", "-"}
_CANCELLED = {"C"}  # a cancelled match, marked as such (Série A 2016: Chapecoense v Atlético Mineiro)


def grid_label(heading: tuple[str, ...], sections: list[str] | None = None) -> str | None:
    """`Results` or `Regular season / Results` → `League`; `Championship group / Results` →
    `Championship group`, `Results / Group A` → `Group A`; None for a heading that names neither.
    A top-level section the season selects (`wikipedia_grids`) that names no group only wraps its
    grid: with `First Division` selected, `First Division / Results` → `League`."""
    selected = {s.lower() for s in sections or []}
    wrapper = heading[0] if heading and heading[0].lower() in selected and not _NAMED_GROUP.match(heading[0]) else None
    # Under a wrapper, `First Division results` is its results heading.
    wrapped = {f"{wrapper.lower()} results"} if wrapper else set[str]()
    parts = [
        h for i, h in enumerate(heading) if h.lower() not in _LEAGUE_HEADINGS | wrapped and not (i == 0 and h == wrapper)
    ]
    if not parts:
        return "League"
    return parts[-1] if len(parts) == 1 and _NAMED_GROUP.match(parts[-1]) else None


def _selected(grids: list[tuple[SeasonGrid, WikipediaPin]], sections: list[str] | None) -> list[tuple[SeasonGrid, WikipediaPin]]:
    """The grids a season reads: its only one, or those whose top-level section is one of the seeded
    ones (spec `Grid sections`). Only the top level counts: in 1950-51 the relegation group's grid
    sits under `Relegation group / Results`, which isn't the league's `Results`."""
    if sections is None:
        if len(grids) != 1:
            found = "; ".join(f"{pin.title} (revision {pin.revision}): {' / '.join(g.heading) or 'no heading'}" for g, pin in grids)
            raise WikipediaSourceError(f"{len(grids)} results grids and no `wikipedia_grids` to choose from: {found or 'none'}")
        return grids
    wanted = {s.lower() for s in sections}
    chosen = [(g, pin) for g, pin in grids if g.heading and g.heading[0].lower() in wanted]
    for section in sections:
        if not any(g.heading[0].lower() == section.lower() for g, _ in chosen):
            raise WikipediaSourceError(f"no results grid under the section {section!r}")
    return chosen


async def read_grid_season(src: SeasonSource, store: RevisionStore, seeded: dict[str, str]) -> WikipediaSeason:
    """A league season from its pinned revisions, by its layout, dated by `wikipedia_dates` if it names
    another page (eredivisie-dates-from-other-wikis D1)."""
    read = await _read_league(src, store, seeded)
    if src.wikipedia_corrections is not None:  # first, so a corrected score agrees with a dating page that gives it
        read = corrected(read, src.wikipedia_corrections, seeded)
    if src.wikipedia_dates is not None:
        read = await dated_by_fixture(read, src, store, seeded)
    return read


def corrected(read: WikipediaSeason, corrections: Corrections, seeded: dict[str, str]) -> WikipediaSeason:
    """The season with each correction's score in place of the one its pages give (settle-wikipedia-differences
    D1). A correction must find exactly one match of its clubs, scored as it says the pages score it."""
    pin = corrections.source
    where = f"corrections from {pin.title} ({pin.wiki} revision {pin.revision})"
    by_fixture: dict[tuple[str, str], list[int]] = {}
    for i, m in enumerate(read.matches):
        by_fixture.setdefault((m.home, m.away), []).append(i)
    matches = list(read.matches)
    for c in corrections.matches:
        home, away = seeded.get(c.home, c.home), seeded.get(c.away, c.away)
        found = by_fixture.get((home, away), [])
        fixture = f"{read.clubs.get(home, home)} v {read.clubs.get(away, away)}"
        if len(found) != 1:
            raise WikipediaSourceError(f"{where}: {len(found) or 'no'} match{'es' if found else ''} for {fixture}")
        m = matches[found[0]]
        given = (m.score.home, m.score.away) if m.score else None
        if given != c.goals(c.was):
            raise WikipediaSourceError(f"{where}: {fixture} is {_score_text(m.score)} on the season's pages, not {c.was}")
        assert m.score is not None
        matches[found[0]] = replace(m, score=replace(m.score, home=c.goals(c.score)[0], away=c.goals(c.score)[1]))
    return WikipediaSeason(matches, read.path, read.clubs)


async def dated_by_fixture(read: WikipediaSeason, src: SeasonSource, store: RevisionStore, seeded: dict[str, str]) -> WikipediaSeason:
    """The season's matches with the date, kickoff and matchday its `wikipedia_dates` page gives each, matched
    by home and away club (eredivisie-dates-from-other-wikis D1, D2). The scores stay the grid's. Every match
    must have exactly one there, and the page none the season lacks: a season is dated whole or not at all."""
    d = src.wikipedia_dates
    assert d is not None
    other = src.model_copy(update={
        "wikipedia_source": d.source, "wikipedia_layout": d.layout, "wikipedia_qids": d.qids, "wikipedia_row_qids": d.row_qids,
        "wikipedia_grids": None, "wikipedia_partial_grid": None, "wikipedia_dates": None, "wikipedia_abandoned": None,
        "rounds": None, "tz": d.tz,
    })  # fmt: skip
    agreeing = d.layout == "dated_grids"  # a page that gives scores of its own: they must agree (la-liga-dates-from-russian-wikipedia D2)
    dated = await read_dated_grids(other, store, seeded) if agreeing else await _read_league(other, store, seeded)
    pin = d.source[0]
    where = f"{pin.title} ({'' if pin.wiki == 'en' else pin.wiki + ' '}revision {pin.revision})"
    by_fixture: dict[tuple[str, str], list[ParsedMatch]] = {}
    for m in dated.matches:
        if m.status is not MatchStatus.CANCELLED:  # an abandoned match's box: the replay dates the fixture
            by_fixture.setdefault((m.home, m.away), []).append(m)
    zone = ZoneInfo(d.tz)
    matches: list[ParsedMatch] = []
    for m in read.matches:
        found = by_fixture.pop((m.home, m.away), [])
        if len(found) != 1:
            fixture = f"{read.clubs.get(m.home, m.home)} v {read.clubs.get(m.away, m.away)}"
            raise WikipediaSourceError(f"{where}: {len(found) or 'no'} match{'es' if found else ''} for {fixture}, to date it")
        f = found[0]
        if agreeing and (f.day is None or f.score is None or m.score is None or (f.score.home, f.score.away) != (m.score.home, m.score.away)):
            if f.day is not None:  # the page dates it but scores it otherwise: which is right isn't known, so it stays undated
                log.warning("%s: %s v %s is %s there but %s in the grid; left undated", where, read.clubs.get(m.home, m.home),
                            read.clubs.get(m.away, m.away), _score_text(f.score), _score_text(m.score))
            matches.append(m)
            continue
        offset = zone.utcoffset(datetime.combine(f.day, f.kickoff)) if f.day and f.kickoff else None
        matches.append(replace(m, day=f.day, kickoff=f.kickoff, utc_offset=offset, round_label=f.round_label or m.round_label))
    if by_fixture:
        extra = ", ".join(f"{dated.clubs.get(h, h)} v {dated.clubs.get(a, a)}" for h, a in sorted(by_fixture))
        raise WikipediaSourceError(f"{where}: gives {extra}, which the season's grid doesn't")
    return WikipediaSeason(matches, read.path, read.clubs)


def _score_text(score: ParsedScore | None) -> str:
    return "no score" if score is None else f"{score.home}–{score.away}"


async def read_dated_grids(src: SeasonSource, store: RevisionStore, seeded: dict[str, str]) -> WikipediaSeason:
    """A league season from results grids whose columns are numbered and whose cells' tooltips give
    each match's matchday and date (la-liga-dates-from-russian-wikipedia D1). Column N is row N's club."""
    pins = src.wikipedia_source
    assert pins, f"{src.label} has no Wikipedia pins"
    given = src.wikipedia_qids or {}
    matches: list[ParsedMatch] = []
    clubs: dict[str, str] = {}
    linked: set[str] = set()
    for pin in pins:
        where = f"{pin.title} ({'' if pin.wiki == 'en' else pin.wiki + ' '}revision {pin.revision})"
        try:
            grids = parse_dated_grids(await store.html(pin))
        except ValueError as exc:
            raise WikipediaSourceError(f"{where}: {exc}") from exc
        if len(grids) != 1:
            raise WikipediaSourceError(f"{where}: {len(grids)} numbered results grids, not one")
        (grid,) = grids
        linked |= set(grid.rows)
        qid_of = dict(given) | await store.clubs(pin, set(grid.rows) - given.keys())
        sides: list[str] = []
        for title, name in zip(grid.rows, grid.row_names, strict=True):
            if title not in qid_of:
                raise WikipediaSourceError(f"{where}: club article {title!r} has no Wikidata QID")
            side = seeded.get(qid_of[title], qid_of[title])
            if side in sides:
                raise WikipediaSourceError(f"{where}: two rows are {side} ({title!r})")
            sides.append(side)
            clubs.setdefault(side, name)
        for c in grid.cells:
            score = ParsedScore(*c.score, DecidedBy.REGULAR) if c.score else None
            label = f"Matchday {c.matchday}" if c.matchday else ""  # no matchday: the grid's round stays
            matches.append(ParsedMatch(len(matches) + 1, label, c.day, None, None, sides[c.row], sides[c.column], score))
    if stale := sorted(set(given) - linked):
        raise WikipediaSourceError(f"{pins[0].title}: `qids` names {', '.join(map(repr, stale))}, which no grid row links")
    return WikipediaSeason(matches, pins[0].title, clubs)


async def _read_league(src: SeasonSource, store: RevisionStore, seeded: dict[str, str]) -> WikipediaSeason:
    """A league season from the results grids of its pinned revisions (D4): one match per cell, the
    row's club at home. Rows and columns pair by position, and must resolve to the same club."""
    if src.wikipedia_layout == "lists":
        return await read_list_season(src, store, seeded)
    if src.wikipedia_layout == "paired_lists":
        return await read_paired_season(src, store, seeded)
    if src.wikipedia_layout == "boxes":
        return await read_box_league_season(src, store, seeded)
    pins = src.wikipedia_source
    assert pins, f"{src.label} has no Wikipedia pins"
    if src.rounds:
        raise WikipediaSourceError(f"{pins[0].title}: `rounds` renames headings above match boxes; a league's grids have none")
    unlinked = src.wikipedia_layout == "unlinked_grids"
    found = [(g, pin) for pin in pins for g in parse_season_grids(await store.html(pin), unlinked)]
    matches: list[ParsedMatch] = []
    clubs: dict[str, str] = {}
    # Clubs a grid links to an article that doesn't exist take their QID from the seed, as in box seasons.
    given = src.wikipedia_qids or {}
    by_name = src.wikipedia_row_qids or {}
    selected = _selected(found, src.wikipedia_grids)
    if stale := sorted(set(given) - {t for g, _ in selected for t in g.rows + g.columns}):
        raise WikipediaSourceError(f"{pins[0].title}: `wikipedia_qids` names {', '.join(map(repr, stale))}, which no grid links")
    if stale := sorted(set(by_name) - {n for g, _ in selected for n in g.row_names}):
        raise WikipediaSourceError(f"{pins[0].title}: `wikipedia_row_qids` names {', '.join(map(repr, stale))}, which no grid row shows")
    for grid, pin in selected:
        where = f"{pin.title} ({'' if pin.wiki == 'en' else pin.wiki + ' '}revision {pin.revision})"
        label = grid_label(grid.heading, src.wikipedia_grids)
        if label is None:
            raise WikipediaSourceError(f"{where}: heading {' / '.join(grid.heading)!r} names no league or group")
        # A row named in `wikipedia_row_qids` takes that QID, and so does its column (D3), so neither title is looked up.
        named = {i: by_name[n] for i, n in enumerate(grid.row_names) if n in by_name}
        if unlinked:  # every row by its name, and its column with it (local-wikipedia-sources D4)
            shown = [(n, t or None) for n, t in zip(grid.row_names, grid.rows, strict=True)]
            by_row = await resolve_names(pin, store, await store.html(pin), shown, by_name, seeded)
            named = {i: by_row[n] for i, n in enumerate(grid.row_names)}
        linked = {t for i, t in enumerate(grid.rows) if i not in named} | {t for i, t in enumerate(grid.columns) if i not in named}
        qid_of = dict(given) | await store.clubs(pin, linked - given.keys())
        for title in sorted(linked):
            if title not in qid_of:
                raise WikipediaSourceError(f"{where}: club article {title!r} has no Wikidata QID")
        sides: list[str] = []
        for i, (row, column) in enumerate(zip(grid.rows, grid.columns, strict=True)):
            home_qid, away_qid = (named[i], named[i]) if i in named else (qid_of[row], qid_of[column])
            home, away = seeded.get(home_qid, home_qid), seeded.get(away_qid, away_qid)
            if home != away:
                raise WikipediaSourceError(f"{where}: row {i + 1} is {row!r} ({home}) but column {i + 1} is {column!r} ({away})")
            if home in sides:  # two rows, one club: a redirect, or two clubs linking one article (D2)
                first = sides.index(home)
                raise WikipediaSourceError(
                    f"{where}: rows {first + 1} ({grid.row_names[first]!r}, {grid.rows[first]!r}) and {i + 1} "
                    f"({grid.row_names[i]!r}, {row!r}) are both {home}"
                )
            clubs.setdefault(home, grid.row_names[i] if i in named else row)
            sides.append(home)
        for cell in grid.cells:
            home, away = sides[cell.row], sides[cell.column]
            line_no = len(matches) + 1
            if cell.score is not None:
                score = ParsedScore(*cell.score, DecidedBy.REGULAR)
                matches.append(ParsedMatch(line_no, label, None, None, None, home, away, score))
            elif cell.text in _CANCELLED:
                matches.append(ParsedMatch(line_no, label, None, None, None, home, away, None, status=MatchStatus.CANCELLED))
            elif cell.text in _NO_RESULT and src.wikipedia_partial_grid:  # a pair that didn't meet this way round (D2)
                continue
            elif cell.text in _NO_RESULT:  # a match without a result, such as one annulled
                matches.append(ParsedMatch(line_no, label, None, None, None, home, away, None, status=MatchStatus.CANCELLED))
            else:
                raise WikipediaSourceError(f"{where}: {clubs[home]} v {clubs[away]} reads {cell.text!r}, not a score")
    matches += await _grid_season_boxes(src, store, seeded, clubs, len(matches))
    return WikipediaSeason(matches, pins[0].title, clubs)


_MONTHS = {
    m: i + 1
    for names in (
        ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"),
        ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"),
    )
    for i, m in enumerate(names)
} | {"setiembre": 9}
_LIST_DATE = re.compile(r"^(?:[^\W\d]+,?\s+)?(\d{1,2})(?:º|°)?\s+de\s+([^\W\d]+)(?:\s+de\s+(\d{4}))?$", re.I)
_IT_MONTHS = {
    m: i + 1
    for i, m in enumerate(
        ("gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre")
    )
} | {m: i + 1 for i, m in enumerate(("gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"))}
_NL_MONTHS = {
    m: i + 1
    for i, m in enumerate(
        ("januari", "februari", "maart", "april", "mei", "juni", "juli", "augustus", "september", "oktober", "november", "december")
    )
}
_IT_DATE = re.compile(r"^(\d{1,2})(?:º|°)?\s+([^\W\d]+)\.?(?:\s+(\d{4}))?$", re.I)  # `6 ott.`, `1º giu. 1930`
_AWARDED = re.compile(r"^a tav(?:\.|olino)", re.I)  # `a tavolino`: awarded by the league's judge
_LIST_TIME = re.compile(r"^(\d{1,2})\s*[:.h]\s*(\d{2})$")
_NO_TIME = re.compile(r"^[—–-]?$")  # `—`: the list gives no kickoff (dates-for-older-top-flights D2)
_LIST_MATCHDAY = re.compile(r"^(?:fecha|rodada|jornada)\s+(\d+)$", re.I)
_TWO_YEARS = re.compile(r"^\d{4}-\d{2}$")


def list_round(caption: str, rounds: dict[str, str] | None) -> str | None:
    """`Fecha 7` → `Matchday 7`; a caption the season's `rounds` names → its label; else None."""
    if m := _LIST_MATCHDAY.match(caption):
        return f"Matchday {int(m[1])}"
    return next((label for part, label in (rounds or {}).items() if part.lower() == caption.lower()), None)


def opening_month(first_matchday: list[str]) -> int | None:
    """The month a season opens in, from its first matchday's days: the first day's month, or the month
    before when another day of that matchday falls in it, as the Bundesliga's 1987-88 opened on 31 July
    with the rest of the round on 1 August (bundesliga-and-eredivisie-from-italian-wikipedia D3)."""
    months: list[int] = []
    for text in first_matchday:
        try:
            months.append(list_day(text, 2000, False, None).month)
        except ValueError:
            continue
    if not months:
        return None
    before = 12 if months[0] == 1 else months[0] - 1
    return before if before in months else months[0]


def list_day(text: str, start_year: int, two_years: bool, first_month: int | None) -> date:
    """`31 de mayo` → that day in the season's start year, or in the next when the season spans two
    years and the month comes before its first match's (local-wikipedia-sources D3)."""
    m = _LIST_DATE.match(text)
    if m and m[2].lower() in _MONTHS:
        month = _MONTHS[m[2].lower()]
    elif (m := _IT_DATE.match(text)) and m[2].lower() in _IT_MONTHS:  # serie-a-from-italian-wikipedia D3
        month = _IT_MONTHS[m[2].lower()]
    elif (m := _IT_DATE.match(text)) and m[2].lower() in _NL_MONTHS:  # `1 december 2012` (eredivisie-from-dutch-wikipedia)
        month = _NL_MONTHS[m[2].lower()]
    else:
        raise ValueError(f"date {text!r} doesn't read")
    year = int(m[3]) if m[3] else start_year + (1 if two_years and first_month is not None and month < first_month else 0)
    return date(year, month, int(m[1]))


def list_time(text: str) -> time:
    m = _LIST_TIME.match(text)
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise ValueError(f"time {text!r} doesn't read")
    return time(int(m[1]), int(m[2]))


async def resolve_names(
    pin: WikipediaPin,
    store: RevisionStore,
    html: str,
    shown: Iterable[tuple[str, str | None]],
    given: dict[str, str],
    known: Mapping[str, str],
) -> dict[str, str]:
    """Name → QID for clubs shown as plain names (local-wikipedia-sources D4): the seed's
    `wikipedia_row_qids` first, then the links in the name's own cells, then links elsewhere on the
    page whose text is the name. Of several items, the one club `known` to the seed wins (a page
    links `Banfield` to the town and to the club). A name that resolves to no club, or to two, fails."""
    where = f"{pin.title} ({'' if pin.wiki == 'en' else pin.wiki + ' '}revision {pin.revision})"
    own: dict[str, set[str]] = {}
    for name, title in shown:
        own.setdefault(name, set()).update([title] if title else [])
    links = page_links(html)
    candidates = {n: titles or links.get(n, set()) for n, titles in own.items() if n not in given}
    if unlinked := sorted(n for n, titles in candidates.items() if not titles):
        raise WikipediaSourceError(f"{where}: no link on the page names {', '.join(map(repr, unlinked))}; add them to `wikipedia_row_qids`")
    qid_of = await store.clubs(pin, {t for titles in candidates.values() for t in titles})
    out = {n: q for n, q in given.items() if n in own}
    for name, titles in sorted(candidates.items()):
        qids = {qid_of[t] for t in titles if t in qid_of}
        if len(qids) > 1 and len(clubs := {known[q] for q in qids if q in known}) == 1:
            qids = clubs
        if len(qids) != 1:
            found = ", ".join(f"{t!r} ({qid_of.get(t, 'no QID')})" for t in sorted(titles))
            raise WikipediaSourceError(f"{where}: {name!r} links {found}; name its club in `wikipedia_row_qids`")
        out[name] = qids.pop()
    return out


async def read_list_season(src: SeasonSource, store: RevisionStore, seeded: dict[str, str]) -> WikipediaSeason:
    """A league season from the match lists of its pinned revisions (local-wikipedia-sources D3):
    one match per row, its round from the table's caption, its date and kickoff where given."""
    pins = src.wikipedia_source
    assert pins, f"{src.label} has no Wikipedia pins"
    given = src.wikipedia_row_qids or {}
    skip = {h.lower() for h in src.wikipedia_skip or []}
    two_years = bool(_TWO_YEARS.match(src.label))
    matches: list[ParsedMatch] = []
    clubs: dict[str, str] = {}
    seen_names: set[str] = set()
    skipped: set[str] = set()
    first_month: int | None = None
    for pin in pins:
        where = f"{pin.title} ({'' if pin.wiki == 'en' else pin.wiki + ' '}revision {pin.revision})"
        html = await store.html(pin)
        rows: list[ListMatch] = []
        for r in parse_match_lists(html):
            keys = {r.caption.lower(), re.sub(r"\s*\d+$", "", r.caption).lower(), *(h.lower() for h in r.heading)}
            if hit := keys & skip:
                skipped |= hit
                continue
            rows.append(r)
        qid_of = await resolve_names(pin, store, html, [(c.name, c.title) for r in rows for c in (r.home, r.away)], given, seeded)
        seen_names |= {c.name for r in rows for c in (r.home, r.away)}
        for r in rows:
            label = list_round(r.caption, src.rounds)
            if label is None:
                raise WikipediaSourceError(f"{where}: caption {r.caption!r} names no matchday; name its round in `rounds` or skip it")
            home, away = (seeded.get(q, q) for q in (qid_of[r.home.name], qid_of[r.away.name]))
            clubs.setdefault(home, r.home.name)
            clubs.setdefault(away, r.away.name)
            if home == away:
                raise WikipediaSourceError(f"{where}: {label}: {r.home.name} v {r.away.name} is one club twice")
            if r.score is None:
                raise WikipediaSourceError(f"{where}: {label}: {r.home.name} v {r.away.name} reads {r.result!r}, not a score")
            try:
                day = list_day(r.date, src.start_year, two_years, first_month) if r.date else None
                kickoff = list_time(r.time) if r.time and not _NO_TIME.match(r.time) and day else None
            except ValueError as exc:
                raise WikipediaSourceError(f"{where}: {label}: {r.home.name} v {r.away.name}: {exc}") from exc
            if day and first_month is None:
                first_month = day.month
            score = ParsedScore(*r.score, DecidedBy.REGULAR)
            matches.append(ParsedMatch(len(matches) + 1, label, day, kickoff, None, home, away, score))
    if missing := sorted(skip - skipped):
        raise WikipediaSourceError(f"{pins[0].title}: `wikipedia_skip` names {', '.join(map(repr, missing))}, which no list has")
    if stale := sorted(set(given) - seen_names):
        raise WikipediaSourceError(f"{pins[0].title}: `wikipedia_row_qids` names {', '.join(map(repr, stale))}, which no list shows")
    if not matches:
        raise WikipediaSourceError(f"{pins[0].title}: no match lists")
    return WikipediaSeason(matches, pins[0].title, clubs)


def split_fixture(fixture: str, names: Container[str]) -> tuple[str, str]:
    """`Ambrosiana-Inter-Juventus` → (`Ambrosiana-Inter`, `Juventus`): the one hyphen whose sides are
    both known names (serie-a-from-italian-wikipedia D2)."""
    cuts = [(fixture[: m.start()].strip(), fixture[m.end() :].strip()) for m in re.finditer(r"\s*[-–]\s*", fixture)]
    found = [c for c in cuts if c[0] in names and c[1] in names]
    if len(found) != 1:
        raise ValueError(f"fixture {fixture!r} splits into {'no' if not found else 'more than one'} pair of named clubs")
    return found[0]


async def read_paired_season(src: SeasonSource, store: RevisionStore, seeded: dict[str, str]) -> WikipediaSeason:
    """A league season from paired matchday tables (serie-a-from-italian-wikipedia D1): each row's
    fixture on its first-leg matchday, and the return leg, its score turned round, on the other."""
    pins = src.wikipedia_source
    assert pins, f"{src.label} has no Wikipedia pins"
    given = src.wikipedia_row_qids or {}
    two_years = bool(_TWO_YEARS.match(src.label))
    matches: list[ParsedMatch] = []
    clubs: dict[str, str] = {}
    seen: set[str] = set()
    first_month: int | None = None
    for pin in pins:
        where = f"{pin.title} ({'' if pin.wiki == 'en' else pin.wiki + ' '}revision {pin.revision})"
        html = await store.html(pin)
        try:
            rows = parse_paired_lists(html)
            names = set(page_links(html)) | set(given)
            pairs = [(r, split_fixture(r.fixture, names)) for r in rows]
        except ValueError as exc:
            raise WikipediaSourceError(f"{where}: {exc}") from exc
        shown = {n for _, pair in pairs for n in pair}
        seen |= shown
        qid_of = await resolve_names(pin, store, html, [(n, None) for n in sorted(shown)], given, seeded)
        legs: list[tuple[int, str, str, str, str, bool]] = []  # matchday, date, home name, away name, result, turned
        for r, (h, a) in pairs:
            legs.append((r.first_matchday, r.first_date, h, a, r.first_result, False))
            legs.append((r.return_matchday, r.return_date, a, h, r.return_result, True))
        legs.sort(key=lambda leg: leg[0])  # matchday order, so the first match's month comes first
        if first_month is None and legs:
            first_month = opening_month([leg[1] for leg in legs if leg[0] == legs[0][0] and leg[1] and not _AWARDED.match(leg[1])])
        for matchday, day_text, h, a, result, turned in legs:
            label = f"Matchday {matchday}"
            score = score_of(result)
            if score is None:
                raise WikipediaSourceError(f"{where}: {label}: {h} v {a} reads {result!r}, not a score")
            awarded = bool(_AWARDED.match(day_text))  # `a tav.`: settled by the league, not on the pitch
            try:
                day = list_day(day_text, src.start_year, two_years, first_month) if day_text and not awarded else None
            except ValueError as exc:
                raise WikipediaSourceError(f"{where}: {label}: {h} v {a}: {exc}") from exc
            if day and first_month is None:
                first_month = day.month
            home, away = (seeded.get(q, q) for q in (qid_of[h], qid_of[a]))
            clubs.setdefault(home, h)
            clubs.setdefault(away, a)
            goals = (score[1], score[0]) if turned else score  # the return leg is written from the away club's side
            matches.append(
                ParsedMatch(len(matches) + 1, label, day, None, None, home, away, ParsedScore(*goals, DecidedBy.REGULAR), awarded=awarded)
            )
    if stale := sorted(set(given) - seen):
        raise WikipediaSourceError(f"{pins[0].title}: `wikipedia_row_qids` names {', '.join(map(repr, stale))}, which no fixture shows")
    if not matches:
        raise WikipediaSourceError(f"{pins[0].title}: no paired matchday tables")
    return WikipediaSeason(matches, pins[0].title, clubs)


_BOX_ROUND = re.compile(r"^(?:speelronde|inhaalronde)\s+(\d+)$", re.I)  # `Speelronde 7`, its replays' `Inhaalronde 7`
_CALLED_OFF = re.compile(r"^(?:afgelast|uitgesteld)\b", re.I)  # called off or postponed: played later
_BOX_ABANDONED = re.compile(r"^gest(?:aakt\b|\.)", re.I)  # `Gest. 57' (0 – 0)`: abandoned, replayed later
_BOX_TIME = re.compile(r"^(\d{1,2})\s*[:;.]\s*(\d{2})\b")  # `20:45`, `20:45 uur`, `14;30`


def box_time(text: str) -> time | None:
    """The kickoff a box gives: `20:45 uur` → 20:45; None when it gives none."""
    m = _BOX_TIME.match(text)
    if not m:
        return None
    if int(m[1]) > 23 or int(m[2]) > 59:
        raise ValueError(f"time {text!r} doesn't read")
    return time(int(m[1]), int(m[2]))


def _box_labels(boxes: list[TemplateBox], rounds: dict[str, str] | None, where: str) -> list[str]:
    """Each box's round label, from its heading: `Speelronde 7` and its replays' `Inhaalronde 7` are
    `Matchday 7`; a heading the season's `rounds` names takes the label given, such as a bare
    `Inhaalronde` holding replays from several rounds (eredivisie-from-dutch-wikipedia D3)."""
    named = {h.lower(): label for h, label in (rounds or {}).items()}
    out: list[str] = []
    for b in boxes:
        heading = b.heading[-1] if b.heading else ""
        if heading.lower() in named:
            out.append(named[heading.lower()])
        elif m := _BOX_ROUND.match(heading):
            out.append(f"Matchday {int(m[1])}")
        else:
            raise WikipediaSourceError(
                f"{where}: {b.home} v {b.away}: heading {heading or 'none'!r} names no matchday; name its round in `rounds`"
            )
    return out


async def read_box_league_season(src: SeasonSource, store: RevisionStore, seeded: dict[str, str]) -> WikipediaSeason:
    """A league season from one match box per match under its matchday's heading
    (eredivisie-from-dutch-wikipedia D1–D4): the date, kickoff, score, scorers, attendance and
    referee each box gives. A box called off or postponed isn't a match: the box under its
    `Inhaalronde` is, and one must follow. An abandoned match is kept, cancelled, before its replay."""
    pins = src.wikipedia_source
    assert pins, f"{src.label} has no Wikipedia pins"
    given = src.wikipedia_qids or {}
    two_years = bool(_TWO_YEARS.match(src.label))
    abandoned = {(a.day, a.home, a.away) for a in src.wikipedia_abandoned or []}
    matches: list[ParsedMatch] = []
    clubs: dict[str, str] = {}
    linked: set[str] = set()
    used: set[str] = set()  # the `rounds` headings some box sits under
    first_month: int | None = None
    for pin in pins:
        where = f"{pin.title} ({'' if pin.wiki == 'en' else pin.wiki + ' '}revision {pin.revision})"
        boxes = parse_template_boxes(await store.html(pin))
        if missing := [b for b in boxes if b.home is None or b.away is None]:
            raise WikipediaSourceError(f"{where}: a box doesn't link its clubs (date {missing[0].date!r})")
        titles = {t for b in boxes for t in (b.home, b.away) if t}
        linked |= titles
        qid_of = {t: q for t, q in given.items() if t in titles} | await store.clubs(pin, titles - given.keys())
        for title in sorted(titles):
            if title not in qid_of:
                raise WikipediaSourceError(f"{where}: club article {title!r} has no Wikidata QID")
        # A box's ground is its stadium's item (eredivisie-venues-and-red-cards D1).
        if unlinked := next((b for b in boxes if b.stadium == ""), None):
            raise WikipediaSourceError(f"{where}: {unlinked.home} v {unlinked.away} names its stadium without a link")
        scorers = await scorer_refs(store, pin, {g.article for b in boxes for g in b.goals or () if g.article})
        grounds = {b.stadium for b in boxes if b.stadium}
        ground_qid = await store.qids(pin, grounds)
        if missing_grounds := sorted(grounds - ground_qid.keys()):
            raise WikipediaSourceError(f"{where}: stadium article {missing_grounds[0]!r} has no Wikidata QID")
        labels = _box_labels(boxes, src.rounds, where)
        used |= {b.heading[-1].lower() for b in boxes if b.heading} & {h.lower() for h in src.rounds or {}}
        if first_month is None:
            first_month = opening_month([b.date for b, label in zip(boxes, labels, strict=True) if label == "Matchday 1" and b.date])
        pending: dict[tuple[str, str], str] = {}  # clubs → the label of a match called off, not yet played
        for box, label in zip(boxes, labels, strict=True):
            assert box.home is not None and box.away is not None
            home, away = (seeded.get(qid_of[t], qid_of[t]) for t in (box.home, box.away))
            clubs.setdefault(home, box.home)
            clubs.setdefault(away, box.away)
            if home == away:
                raise WikipediaSourceError(f"{where}: {label}: {box.home} v {box.away} is one club twice")
            try:
                day = list_day(box.date, src.start_year, two_years, first_month) if box.date else None
                kickoff = box_time(box.time) if day else None
            except ValueError as exc:
                raise WikipediaSourceError(f"{where}: {label}: {box.home} v {box.away}: {exc}") from exc
            if _CALLED_OFF.match(box.score):
                pending[(home, away)] = label
                continue
            pending.pop((home, away), None)
            if _BOX_ABANDONED.match(box.score) or (day, home, away) in abandoned:
                abandoned.discard((day, home, away))
                venue = ground_qid[box.stadium] if box.stadium else None
                matches.append(
                    ParsedMatch(len(matches) + 1, label, day, kickoff, None, home, away, None, status=MatchStatus.CANCELLED, venue_name=box.stadium or None, venue_qid=venue)
                )
                continue
            goals = score_of(box.score)
            if goals is None:
                raise WikipediaSourceError(f"{where}: {label}: {box.home} v {box.away} reads {box.score!r}, not a score")
            matches.append(
                ParsedMatch(
                    len(matches) + 1, label, day, kickoff, None, home, away, ParsedScore(*goals, DecidedBy.REGULAR),
                    goals=box_goals(box, scorers),
                    goals_listed=box.goals is not None, attendance=box.attendance, referee=box.referee,
                    venue_name=box.stadium or None, venue_qid=ground_qid[box.stadium] if box.stadium else None,
                    cards=[
                        ParsedBoxCard(Side.HOME if c.home else Side.AWAY, c.name, c.minute[0], c.minute[1], c.kind)
                        for c in box.cards
                    ],
                )
            )
        if pending:
            listed = ", ".join(f"{clubs[h]} v {clubs[a]} ({label})" for (h, a), label in pending.items())
            raise WikipediaSourceError(f"{where}: called off and never played: {listed}")
    if abandoned:
        listed = ", ".join(f"{home} v {away} on {day}" for day, home, away in sorted(abandoned))
        raise WikipediaSourceError(f"{pins[0].title}: `wikipedia_abandoned` lists {listed}, which no box holds")
    if stale := sorted(set(given) - linked):
        raise WikipediaSourceError(f"{pins[0].title}: `wikipedia_qids` names {', '.join(map(repr, stale))}, which no box links")
    if missing := sorted(h for h in src.rounds or {} if h.lower() not in used):
        raise WikipediaSourceError(f"{pins[0].title}: no boxes under the renamed heading(s) {', '.join(map(repr, missing))}")
    if not matches:
        raise WikipediaSourceError(f"{pins[0].title}: no match boxes")
    return WikipediaSeason(matches, pins[0].title, clubs)


async def _grid_season_boxes(
    src: SeasonSource, store: RevisionStore, seeded: dict[str, str], clubs: dict[str, str], first_line: int
) -> list[ParsedMatch]:
    """The match boxes under the sections a grid season lists in `wikipedia_boxes`, each at its
    heading's stage (historic-top-flights-from-wikipedia D3). Adds their clubs to `clubs`."""
    wanted = {s.lower() for s in src.wikipedia_boxes or []}
    if not wanted:
        return []
    matches: list[ParsedMatch] = []
    found: set[str] = set()
    for pin in src.wikipedia_source or []:
        where = f"{pin.title} (revision {pin.revision})"
        boxes = [b for b in parse_match_boxes(await store.html(pin)) if b.heading and b.heading[0].lower() in wanted]
        qid_of = await store.clubs(pin, {t for b in boxes for t in (b.home, b.away)}) if boxes else {}
        for box in boxes:
            found.add(box.heading[0].lower())
            label = round_label("", box.heading)
            try:
                normalize_stage(label)
            except ValueError:
                raise WikipediaSourceError(f"{where}: heading {label!r} names no stage ({box.home} v {box.away})") from None
            if box.day is None:
                raise WikipediaSourceError(f"{where}: {box.home} v {box.away} has no date")
            sides: list[str] = []
            for title in (box.home, box.away):
                if title not in qid_of:
                    raise WikipediaSourceError(f"{where}: club article {title!r} has no Wikidata QID")
                qid = seeded.get(qid_of[title], qid_of[title])
                clubs.setdefault(qid, title)
                sides.append(qid)
            matches.append(_parsed(box, first_line + len(matches) + 1, label, *sides, scorers={}))
    if missing := sorted(s for s in src.wikipedia_boxes or [] if s.lower() not in found):
        raise WikipediaSourceError(f"{src.label}: no match boxes under the section(s) {', '.join(map(repr, missing))}")
    return matches


@dataclass(frozen=True)
class WikipediaSeasons:
    """What sync needs to read Wikipedia seasons: the revision store, the seeded QIDs and the seeded
    names of items (pair-squad-rows-by-wikidata-names D2)."""

    store: RevisionStore
    seeded: dict[str, str]
    item_names: Mapping[str, Sequence[str]] = field(default_factory=lambda: dict[str, Sequence[str]]())

    async def read(self, src: SeasonSource, *, grids: bool = False, super_cup: bool = False) -> WikipediaSeason:
        """The season from its match boxes, or with `grids` (a league) from its results grids."""
        if grids:
            return await read_grid_season(src, self.store, self.seeded)
        return await read_season(src, self.store, self.seeded, super_cup=super_cup)

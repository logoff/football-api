"""Goals from a season's pinned Wikipedia match boxes, for the matches its openfootball file lists
without them (fill-goals-from-match-boxes)."""

import logging
import uuid
from collections.abc import Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from football_api.box_pairing import near, pair_by_day
from football_api.domain.enums import EntityType
from football_api.infra.models import ExternalRef
from football_api.ingestion.openfootball.text_parser import ParsedMatch
from football_api.ingestion.wikipedia import MatchBox, merge_boxes, parse_match_boxes
from football_api.ingestion.wikipedia_season import RevisionStore, ScorerRefs, box_goals, scorer_refs
from football_api.ingestion.seeds import WikipediaPin

log = logging.getLogger(__name__)

Pairing = tuple[uuid.UUID, uuid.UUID]
TeamOf = Callable[[ParsedMatch], Awaitable[Pairing]]


def adds_up(m: ParsedMatch) -> bool:
    """A played match's goals add up when it lists as many as its score, a goalless one with none
    listed (honest-scorer-coverage D1)."""
    assert m.score is not None
    total = m.score.home + m.score.away
    return len(m.goals) == total and (m.goals_listed or total == 0)


def box_titles(boxes: list[MatchBox]) -> set[str]:
    """The club and scorer articles the boxes link: the titles the title map must know."""
    return {t for b in boxes for t in (b.home, b.away)} | {g.article for b in boxes for g in b.goals or () if g.article}


async def _boxes(store: RevisionStore, pins: list[WikipediaPin]) -> tuple[list[MatchBox], dict[str, str], ScorerRefs]:
    """Every box of the pages, each match once (the first page first), the QID of each club title
    that has one, and the scorers' QIDs and articles."""
    groups: list[list[MatchBox]] = []
    clubs: dict[str, str] = {}
    scorers: ScorerRefs = {}
    for pin in pins:
        boxes = parse_match_boxes(await store.html(pin))
        groups.append(boxes)
        clubs |= await store.qids(pin, {t for b in boxes for t in (b.home, b.away)})
        scorers |= await scorer_refs(store, pin, {g.article for b in boxes for g in b.goals or () if g.article})
    return merge_boxes(groups), clubs, scorers


async def _teams_by_qid(session: AsyncSession, qids: set[str]) -> dict[str, uuid.UUID]:
    rows = await session.execute(
        select(ExternalRef.source_id, ExternalRef.entity_id).where(
            ExternalRef.entity_type == EntityType.TEAM, ExternalRef.source == "wikidata", ExternalRef.source_id.in_(qids)
        )
    )
    return {qid: team_id for qid, team_id in rows}


def _fill(m: ParsedMatch, box: MatchBox, scorers: ScorerRefs, swapped: bool) -> bool:
    """D2: a played match whose goals don't add up takes the box's when they add up to its score."""
    if m.score is None or m.awarded or box.awarded or box.score is None or adds_up(m):
        return False
    score = (box.score[1], box.score[0]) if swapped else box.score
    if score != (m.score.home, m.score.away) or box.goals is None:
        return False
    m.goals, m.goals_listed, m.goals_from_boxes = box_goals(box, scorers, swapped=swapped), True, True
    return True


async def fill_from_boxes(
    session: AsyncSession, store: RevisionStore, pins: list[WikipediaPin], matches: list[ParsedMatch], team_of: TeamOf
) -> int:
    """Fill the matches whose goals don't add up from the boxes they pair with (D2, D3); returns how many."""
    boxes, clubs, scorers = await _boxes(store, pins)
    team_of_qid = await _teams_by_qid(session, set(clubs.values()))
    team_of_title = {title: team_of_qid[qid] for title, qid in clubs.items() if qid in team_of_qid}
    by_pairing: dict[Pairing, list[MatchBox]] = {}
    for box in boxes:
        if box.home in team_of_title and box.away in team_of_title:  # D3: an unknown club pairs with nothing
            by_pairing.setdefault((team_of_title[box.home], team_of_title[box.away]), []).append(box)
    stored: dict[Pairing, list[ParsedMatch]] = {}
    for m in matches:
        if m.score is not None:
            stored.setdefault(await team_of(m), []).append(m)
    return fill(stored, by_pairing, scorers)


def fill(stored: dict[Pairing, list[ParsedMatch]], by_pairing: dict[Pairing, list[MatchBox]], scorers: ScorerRefs) -> int:
    """Pair each (home, away) pairing's matches with its boxes and fill those whose goals don't add
    up (D2, D3); returns how many were filled."""
    filled, used, left = 0, set[int](), list[tuple[ParsedMatch, Pairing]]()
    for key, ms in stored.items():
        pairs = pair_by_day(ms, by_pairing.get(key, []), lambda m: m.day)
        for m, box in pairs:
            used.add(id(box))
            filled += _fill(m, box, scorers, swapped=False)
        done = {id(m) for m, _ in pairs}
        left += [(m, key) for m in ms if id(m) not in done]
    # At neutral venues the sources may name the teams the other way round.
    for m, (home, away) in left:
        reverse = [b for b in by_pairing.get((away, home), []) if id(b) not in used and near(m.day, b.day)]
        if len(reverse) == 1:
            used.add(id(reverse[0]))
            filled += _fill(m, reverse[0], scorers, swapped=True)
    return filled

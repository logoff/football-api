"""Line-ups, substitutions and cards from German Wikipedia's match templates, for a season that
pins them (lineups-from-german-wikipedia D3, D4)."""

import logging
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from football_api.domain.enums import CardKind, MatchStatus
from football_api.infra.models import Match
from football_api.ingestion.lineup_templates import (
    LineupTemplate,
    TemplatePlayer,
    TemplateSide,
    linked_titles,
    parse_lineup_templates,
)
from football_api.ingestion.seeds import LineupPages
from football_api.ingestion.wikipedia_season import RevisionStore

log = logging.getLogger(__name__)

MIN_SQUAD_STARTERS = 6  # starters of a side that must be the team's squad players for a pairing (D3)

# team id → QID → the person of the team's one squad entry with it
type SquadQids = Mapping[uuid.UUID, Mapping[str, uuid.UUID]]


@dataclass(frozen=True)
class SideEvents:
    """One side's events from a template, oriented to the match."""

    side: TemplateSide
    qids: Mapping[str, str]  # the side's player articles → QIDs


@dataclass(frozen=True)
class CardOut:
    player: TemplatePlayer
    kind: CardKind
    minute: int
    added_minute: int | None


# A card's name → the one player of the side it names (match-events: Event player resolution).
type CardResolver = Callable[[str, Sequence[tuple[TemplatePlayer, str]]], TemplatePlayer | None]


@dataclass
class TemplateEvents:
    """The templates paired with a season's matches, by match id, home side first."""

    by_match: dict[uuid.UUID, tuple[SideEvents, SideEvents]] = field(
        default_factory=lambda: dict[uuid.UUID, tuple[SideEvents, SideEvents]]()
    )
    cards_left_out: int = 0  # cards without a minute or naming none of the side's players (D4)

    def cards(self, match_id: uuid.UUID, home: bool, resolve: CardResolver) -> list[CardOut]:
        """The side's cards with a minute that name one of its players; the others are counted out (D4)."""
        side = self.by_match[match_id][0 if home else 1].side
        players = [s.player for s in side.starters] + list(side.came_on)
        out: list[CardOut] = []
        for card in side.cards:
            player = resolve(card.name, [(p, p.name) for p in players])
            if card.minute is None or player is None:
                self.cards_left_out += 1
                continue
            out.append(CardOut(player, card.kind, card.minute[0], card.minute[1]))
        return out


def _starter_qids(side: TemplateSide, qids: Mapping[str, str]) -> set[str]:
    return {qids[a] for s in side.starters if (a := s.player.article) is not None and a in qids}


def _fit(template: LineupTemplate, match: Match, qids: Mapping[str, str], squads: SquadQids) -> tuple[int, bool] | None:
    """How many starters of the weaker side are the team's squad players, and whether the sides are
    swapped; None when neither way reaches MIN_SQUAD_STARTERS on both sides."""
    home, away = _starter_qids(template.home, qids), _starter_qids(template.away, qids)
    home_squad, away_squad = set(squads.get(match.home_team_id, {})), set(squads.get(match.away_team_id, {}))
    best: tuple[int, bool] | None = None
    for swapped, (h, a) in ((False, (home, away)), (True, (away, home))):
        fit = min(len(h & home_squad), len(a & away_squad))
        if fit >= MIN_SQUAD_STARTERS and (best is None or fit > best[0]):
            best = (fit, swapped)
    return best


def _near(day: date | None, match: Match) -> bool:
    if day is None:
        return True
    if match.kickoff_utc is None:
        return False
    return abs((match.kickoff_utc.date() - day).days) <= 1


def played(match: Match) -> bool:
    """A match the coverage counts: completed with a score, not awarded (D6)."""
    return match.status is MatchStatus.COMPLETED and match.home_score is not None and not match.awarded


def pair_templates(
    templates: Sequence[tuple[LineupTemplate, Mapping[str, str]]], matches: Sequence[Match], squads: SquadQids, label: str
) -> TemplateEvents:
    """Each template with the one played match it fits best within a day (D3); a match takes the first
    template that pairs with it."""
    events = TemplateEvents()
    candidates = [m for m in matches if played(m)]
    for template, qids in templates:
        fits: list[tuple[int, Match, bool]] = []
        for m in candidates:
            if _near(template.day, m) and (f := _fit(template, m, qids, squads)) is not None:
                fits.append((f[0], m, f[1]))
        if not fits:
            log.warning("%s: a line-up template of %s pairs with no stored match", label, template.day)
            continue
        top = max(f for f, _, _ in fits)
        best = [(m, swapped) for f, m, swapped in fits if f == top]
        if len(best) > 1:
            log.warning("%s: a line-up template of %s fits %d matches equally; left out", label, template.day, len(best))
            continue
        match, swapped = best[0]
        if match.id in events.by_match:
            continue  # the match repeated on a later page
        sides = (SideEvents(template.home, qids), SideEvents(template.away, qids))
        events.by_match[match.id] = (sides[1], sides[0]) if swapped else sides
    return events


async def read_templates(store: RevisionStore, pages: LineupPages, year: int) -> list[tuple[LineupTemplate, Mapping[str, str]]]:
    """Every template of the pinned pages, in pin order, with the QIDs of the player articles it links."""
    out: list[tuple[LineupTemplate, Mapping[str, str]]] = []
    for pin in pages.pages:
        templates = parse_lineup_templates(await store.html(pin), year)
        qids = await store.qids(pin, linked_titles(templates))
        out += [(t, qids) for t in templates]
    return out

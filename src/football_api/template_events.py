"""Line-ups, substitutions and cards from German Wikipedia's match templates, for a season that
pins them (lineups-from-german-wikipedia D3, D4)."""

import logging
import re
import uuid
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta

from football_api.domain.enums import CardKind, MatchStatus
from football_api.infra.models import Match
from football_api.ingestion.lineup_templates import (
    STARTERS,
    LineupTemplate,
    TemplatePlayer,
    TemplateSide,
    linked_titles,
    parse_lineup_templates,
)
from football_api.ingestion.seeds import LineupPages
from football_api.ingestion.wikipedia_season import RevisionStore

log = logging.getLogger(__name__)

_COACH_TITLE = re.compile(r"^(?:Co-)?Trainer\s+|^Teamchef\s+")  # `Trainer Spalletti`

MIN_SQUAD_STARTERS = 6  # starters of a side that must be the team's squad players for a pairing (D3)

# team id → QID → the person of the team's one squad entry with it
type SquadQids = Mapping[uuid.UUID, Mapping[str, uuid.UUID]]
# team id → [(person, listed name)] of its squad
type Rosters = Mapping[uuid.UUID, Sequence[tuple[uuid.UUID, str]]]
# A team article's QID → the season's team it names: its seeded QID, or one of its `reference_wikidata`
type TeamQids = Mapping[str, uuid.UUID]
# A name → the one squad member it names (match-events: Event player resolution).
type NameResolver = Callable[[str, Sequence[tuple[uuid.UUID, str]]], uuid.UUID | None]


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

    def cards(
        self, match_id: uuid.UUID, home: bool, resolve: CardResolver, bench: Sequence[str] = (), coaches: Sequence[str] = ()
    ) -> list[CardOut]:
        """The side's cards with a minute that name one of its players, or else one of `bench`, the
        squad's other players, named as the squad lists them. A card naming one of `coaches` is
        no player's and is skipped; the others are counted out (D4)."""
        side = self.by_match[match_id][0 if home else 1].side
        players = [s.player for s in side.starters] + list(side.came_on)
        on_bench = [TemplatePlayer(name, None) for name in bench]
        staff = [(TemplatePlayer(name, None), name) for name in coaches]
        out: list[CardOut] = []
        for card in side.cards:
            player = resolve(card.name, [(p, p.name) for p in players]) or resolve(card.name, [(p, p.name) for p in on_bench])
            if player is None and staff and resolve(_COACH_TITLE.sub("", card.name), staff) is not None:
                continue
            if card.minute is None or player is None:
                self.cards_left_out += 1
                continue
            out.append(CardOut(player, card.kind, card.minute[0], card.minute[1]))
        return out


@dataclass(frozen=True)
class _Squads:
    qids: SquadQids
    rosters: Rosters
    resolve: NameResolver | None

    def members(self, side: TemplateSide, qids: Mapping[str, str], team: uuid.UUID) -> int:
        """How many of the side's starters are the team's squad players: by their article's QID,
        else by their name."""
        by_qid, roster = self.qids.get(team, {}), self.rosters.get(team, ())
        found: set[uuid.UUID] = set()
        for s in side.starters:
            qid = qids.get(s.player.article) if s.player.article else None
            person = by_qid.get(qid) if qid else None
            if person is None and self.resolve is not None and roster:
                person = self.resolve(s.player.name, roster)
            if person is not None:
                found.add(person)
        return len(found)


def _fit(template: LineupTemplate, match: Match, qids: Mapping[str, str], squads: _Squads) -> tuple[int, bool] | None:
    """How many starters of the weaker side are the team's squad players, and whether the sides are
    swapped; None when neither way reaches MIN_SQUAD_STARTERS on both sides."""
    best: tuple[int, bool] | None = None
    for swapped, (h, a) in ((False, (template.home, template.away)), (True, (template.away, template.home))):
        fit = min(squads.members(h, qids, match.home_team_id), squads.members(a, qids, match.away_team_id))
        if fit >= MIN_SQUAD_STARTERS and (best is None or fit > best[0]):
            best = (fit, swapped)
    return best


def _club_fit(template: LineupTemplate, match: Match, qids: Mapping[str, str], teams: TeamQids) -> bool | None:
    """Whether the template's two team articles name the match's teams swapped (True) or as written
    (False); None when they don't name them both (more-lineups-from-german-wikipedia D2)."""
    home = teams.get(qids.get(template.home.team, "")) if template.home.team else None
    away = teams.get(qids.get(template.away.team, "")) if template.away.team else None
    if home is None or away is None:
        return None
    if (home, away) == (match.home_team_id, match.away_team_id):
        return False
    if (away, home) == (match.home_team_id, match.away_team_id):
        return True
    return None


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
    templates: Sequence[tuple[LineupTemplate, Mapping[str, str]]],
    matches: Sequence[Match],
    squads: SquadQids,
    label: str,
    rosters: Rosters | None = None,
    resolve: NameResolver | None = None,
    teams: TeamQids | None = None,
    quiet: bool = False,
) -> TemplateEvents:
    """Each template with the one played match within a day whose teams its two team articles name,
    by `teams` (more-lineups-from-german-wikipedia D2), else with the one it fits best by its starters
    (D3); a match takes the first template that pairs with it. A starter counts as a squad player by
    their article's QID, else, with `rosters` and `resolve`, by their name. `quiet` logs nothing above
    debug level."""
    events = TemplateEvents()
    known = _Squads(squads, rosters or {}, resolve)
    candidates = [m for m in matches if played(m)]
    days = [m.kickoff_utc.date() for m in matches if m.kickoff_utc is not None]
    first, last = (min(days) - timedelta(days=1), max(days) + timedelta(days=1)) if days else (None, None)
    for template, qids in templates:
        fits: list[tuple[int, Match, bool]] = []
        if teams:
            for m in candidates:
                if _near(template.day, m) and (swapped := _club_fit(template, m, qids, teams)) is not None:
                    fits.append((STARTERS, m, swapped))
        if not fits:
            for m in candidates:
                if _near(template.day, m) and (f := _fit(template, m, qids, known)) is not None:
                    fits.append((f[0], m, f[1]))
        if not fits:
            # A list page holds other seasons' matches too: only a template within the season's
            # days is worth a warning (more-lineups-from-german-wikipedia D3).
            within = template.day is None or (first is not None and last is not None and first <= template.day <= last)
            (log.warning if within and not quiet else log.debug)("%s: a line-up template of %s pairs with no stored match", label, template.day)
            continue
        top = max(f for f, _, _ in fits)
        best = [(m, swapped) for f, m, swapped in fits if f == top]
        if len(best) > 1:
            (log.debug if quiet else log.warning)("%s: a line-up template of %s fits %d matches equally; left out", label, template.day, len(best))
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

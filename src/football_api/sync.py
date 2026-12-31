"""`just sync`: reconcile seeds, Wikidata and openfootball into the database.

Order: schema and run-lock checks → competitions and teams from `seeds/` → Wikidata
check of seeded QIDs → one transaction per competition-season for the openfootball
data. Every write is an upsert on a natural key (ingestion spec, "Idempotency"), so an
unchanged re-run rewrites identical values and creates nothing. A season whose inputs are
unchanged since its last successful sync is skipped altogether (`season_check`), unless
`--full`.

    python -m football_api.sync [--competition QID ...] [--verify] [--full] [--no-refresh]

Exit codes: 0 every requested season synced (verification findings never fail a run),
1 a season or the seed step failed, 2 usage error (e.g. unknown QID), 3 database schema
not migrated to head, 4 another sync holds the run lock.
"""

import argparse
import asyncio
import logging
import sys
import uuid
from collections import Counter, defaultdict
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping, Sequence
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import delete, select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from football_api.domain.enums import CardCoverage, ScorersCoverage, CoachRole, LineupRole, CompetitionFormat, Coverage, EntityType, MatchStatus, Played, PlayersCoverage, Publisher, SeasonStatus, Side, Stage, TeamKind
from football_api.box_goals import TeamOf, adds_up, fill_from_boxes
from football_api.template_events import TemplateEvents, pair_templates, read_templates
from football_api.template_events import played as played_match
from football_api.ingestion.lineup_templates import TemplatePlayer
from football_api.infra.db import get_engine, get_sessionmaker
from football_api.infra.models import (
    Card,
    CoachTeamSeason,
    Competition,
    ExternalRef,
    Goal,
    LineupEntry,
    Match,
    Person,
    PlayerTeamSeason,
    Season,
    Substitution,
    Team,
    TeamSeason,
    Venue,
)
from football_api.infra.settings import get_settings
from football_api.people import IdentityError, assign_people
from football_api.scorer_names import annotate_lineup_entries, link_scorers_by_name
from football_api.ingestion.countries import country_of
from football_api.ingestion.openfootball.events import MatchEvents, SideEvents, parse_events_file
from football_api.ingestion.openfootball.openliga import adding_up, parse_openliga_file
from football_api.ingestion.openfootball.json_reader import is_current, read_json
from football_api.ingestion.openfootball.names import (
    SIMILAR,
    PersonName,
    fold,
    short_name_matches,
    similarity,
    split_capitalised,
    with_shirt,
    words,
)
from football_api.ingestion.club_articles import candidates, match_candidate, plain_title
from football_api.ingestion.openfootball.squads import SquadPlayer, parse_more_squads, parse_per_team_squad
from football_api.ingestion.openfootball.text_parser import ParsedBoxCard, ParsedMatch, normalize_stage, parse_file
from football_api.ingestion.seeds import (
    AwardedSeeds,
    PlayerSeeds,
    CompetitionSeed,
    SeasonSource,
    TeamSeed,
    VenueSeed,
    VenueSeeds,
    load_awarded,
    load_competitions,
    load_players,
    load_venues,
    load_teams,
    parse_scoped_key,
)
from football_api.ingestion.sources import ensure_sources, openfootball_source
from football_api.ingestion.wikidata import WikidataUnavailable, verify_qids
from football_api.ingestion.title_qids import TitleQids, load_title_qids
from football_api.team_refs import WIKIPEDIA as TITLE_KEY, ref_source
from football_api.ingestion.item_names import load_item_names
from football_api.ingestion.table_lineups import table_templates, table_titles
from football_api.ingestion.wikipedia import WikipediaClient, parse_match_boxes
from football_api.ingestion.wikipedia_squads import (
    EntryFacts,
    match_rows,
    parse_squad_sections,
    row_item_names,
    section_team,
    shared_qids,
    squad_titles,
)
from football_api.ingestion.wikis import Wikis
from football_api.ingestion.wikipedia_season import (
    WIKIPEDIA,
    RevisionClient,
    RevisionStore,
    lineups_also,
    WikipediaSeasons,
    keep_scorers_if_complete,
    seeded_qids,
    source_of,
    team_keys,
    also_sources,
)
from football_api.season_check import (
    record_sync,
    season_fingerprint,
    season_pins,
    season_id,
    squad_paths,
    stored_checks,
    teams_fingerprint,
    with_titles,
)
from football_api.verification import ResultsReference, verify_pinned_events, verify_seasons

log = logging.getLogger("football_api.sync")

OPENFOOTBALL = "openfootball"
WIKIDATA = "wikidata"


# Arbitrary, fixed key for pg_try_advisory_lock: one sync at a time per database.
RUN_LOCK_KEY = 0x666F6F74  # "foot"


class SyncError(Exception):
    pass


class UnknownCompetitionError(SyncError):
    def __init__(self, qids: list[str]) -> None:
        super().__init__(f"no competition in seeds/competitions.yaml has Wikidata QID {', '.join(qids)}")


class SchemaNotMigratedError(SyncError):
    pass


class SyncInProgressError(SyncError):
    pass


class UnknownTeamError(SyncError):
    def __init__(self, path: str, line_no: int, name: str) -> None:
        super().__init__(f"{path}:{line_no}: unknown team {name!r} — add it to seeds/teams.yaml")


async def ensure_ref(session: AsyncSession, entity_type: EntityType, entity_id: uuid.UUID, source: str, source_id: str) -> None:
    existing = await session.scalar(
        select(ExternalRef).where(
            ExternalRef.entity_type == entity_type,
            ExternalRef.source == source,
            ExternalRef.source_id == source_id,
        )
    )
    if existing is None:
        session.add(ExternalRef(entity_type=entity_type, entity_id=entity_id, source=source, source_id=source_id))
    elif existing.entity_id != entity_id:
        raise SyncError(f"{source}:{source_id} already maps to another {entity_type.value} ({existing.entity_id})")


async def lookup_ref(session: AsyncSession, entity_type: EntityType, source: str, source_id: str) -> uuid.UUID | None:
    return await session.scalar(
        select(ExternalRef.entity_id).where(
            ExternalRef.entity_type == entity_type,
            ExternalRef.source == source,
            ExternalRef.source_id == source_id,
        )
    )


async def point_ref(session: AsyncSession, entity_type: EntityType, entity_id: uuid.UUID, source: str, source_id: str) -> None:
    """Like `ensure_ref`, but a reference to another entity is moved: a squad listing's person is
    decided by the identity pass, so it can change between syncs."""
    existing = await session.scalar(
        select(ExternalRef).where(
            ExternalRef.entity_type == entity_type, ExternalRef.source == source, ExternalRef.source_id == source_id
        )
    )
    if existing is None:
        session.add(ExternalRef(entity_type=entity_type, entity_id=entity_id, source=source, source_id=source_id))
    elif existing.entity_id != entity_id:
        existing.entity_id = entity_id


# --- seeds -------------------------------------------------------------------------


async def upsert_competition(session: AsyncSession, seed: CompetitionSeed) -> Competition:
    """Match the competition through its Wikidata QID (its only identity), else create it."""
    comp_id = await lookup_ref(session, EntityType.COMPETITION, WIKIDATA, seed.wikidata)
    comp = await session.get(Competition, comp_id) if comp_id else None
    if comp is None:
        comp = Competition()
        session.add(comp)
    comp.name, comp.country, comp.team_kind, comp.scope = seed.name, seed.country, seed.team_kind, seed.scope
    comp.format = seed.format
    await session.flush()
    await ensure_ref(session, EntityType.COMPETITION, comp.id, WIKIDATA, seed.wikidata)
    return comp


async def find_team(session: AsyncSession, seed: TeamSeed) -> Team | None:
    """Match a teams.yaml entry to its row through its external refs (aliases, QID).

    Entries carry no key of our own, so editing a name never creates a second team.
    """
    refs = [(OPENFOOTBALL, alias) for alias in seed.spelling_keys]
    if seed.wikidata:
        refs.append((WIKIDATA, seed.wikidata))
    refs += [(TITLE_KEY, key) for key in seed.wikipedia]
    known = {team_id for source, source_id in refs if (team_id := await lookup_ref(session, EntityType.TEAM, source, source_id))}
    if len(known) > 1:
        raise SyncError(f"teams.yaml entry {seed.name!r} matches {len(known)} existing teams; merge them by hand")
    return await session.get(Team, known.pop()) if known else None


async def release_moved_aliases(session: AsyncSession, seeds: list[TeamSeed]) -> None:
    """Drop the reference of an alias that now belongs to another entry: one listed under a seed
    while pointing at a team another seed claims through its Wikidata QID (an alias moved between
    clubs, e.g. `Liverpool (URU)` away from Liverpool F.C.). The entry it moved to then resolves
    to its own team."""
    owner_by_team: dict[uuid.UUID, int] = {}
    for i, seed in enumerate(seeds):
        if seed.wikidata and (team_id := await lookup_ref(session, EntityType.TEAM, WIKIDATA, seed.wikidata)):
            owner_by_team[team_id] = i
    for i, seed in enumerate(seeds):
        for alias in seed.spelling_keys:
            team_id = await lookup_ref(session, EntityType.TEAM, OPENFOOTBALL, alias)
            if team_id is not None and owner_by_team.get(team_id, i) != i:
                log.info("teams.yaml: alias %r moves from %s to %r", alias, team_id, seed.name)
                await session.execute(
                    delete(ExternalRef).where(
                        ExternalRef.entity_type == EntityType.TEAM,
                        ExternalRef.source == OPENFOOTBALL,
                        ExternalRef.source_id == alias,
                    )
                )


def check_team_keys(teams: list[TeamSeed], title_qids: TitleQids) -> None:
    """Each title key a team entry lists names an article the title seed has without an item: a club
    with an item is named by its QID (copa-del-rey-from-spanish-wikipedia D2)."""
    for team in teams:
        for key, qid in title_qids.qids_of(team.wikipedia).items():
            if key not in title_qids:
                raise SyncError(f"teams.yaml entry {team.name!r}: Wikipedia title {key!r} is not in seeds/wikipedia_qids.yaml; run `just wikipedia-qids`")
            if qid is not None:
                raise SyncError(f"teams.yaml entry {team.name!r}: Wikipedia title {key!r} has the item {qid}; name the team by it")


async def sync_teams(session: AsyncSession, seeds: list[TeamSeed]) -> None:
    await release_moved_aliases(session, seeds)
    for seed in seeds:
        team = await find_team(session, seed)
        if team is None:
            team = Team()
            session.add(team)
        team.name, team.country, team.kind = seed.name, seed.country, seed.kind
        await session.flush()
        for alias in seed.spelling_keys:
            await ensure_ref(session, EntityType.TEAM, team.id, OPENFOOTBALL, alias)
        # A spelling removed from the entry (or made year-scoped) no longer names the team.
        await session.execute(
            delete(ExternalRef).where(
                ExternalRef.entity_type == EntityType.TEAM,
                ExternalRef.entity_id == team.id,
                ExternalRef.source == OPENFOOTBALL,
                ExternalRef.source_id.not_in(seed.spelling_keys),
            )
        )
        if seed.wikidata:
            # A corrected QID replaces the old one rather than sitting next to it.
            await session.execute(
                delete(ExternalRef).where(
                    ExternalRef.entity_type == EntityType.TEAM,
                    ExternalRef.entity_id == team.id,
                    ExternalRef.source == WIKIDATA,
                    ExternalRef.source_id != seed.wikidata,
                )
            )
            await ensure_ref(session, EntityType.TEAM, team.id, WIKIDATA, seed.wikidata)
        # Articles without an item that name the team (copa-del-rey-from-spanish-wikipedia D2).
        for key in seed.wikipedia:
            await ensure_ref(session, EntityType.TEAM, team.id, TITLE_KEY, key)
        await session.execute(
            delete(ExternalRef).where(
                ExternalRef.entity_type == EntityType.TEAM,
                ExternalRef.entity_id == team.id,
                ExternalRef.source == TITLE_KEY,
                ExternalRef.source_id.not_in(seed.wikipedia),
            )
        )


async def verify_wikidata(competitions: list[CompetitionSeed], teams: list[TeamSeed]) -> None:
    """Warn about seeded QIDs that no longer exist. Identity never depends on this step.

    If the endpoint is down the check is skipped.
    """
    wanted = {c.wikidata: f"competition {c.name}" for c in competitions}
    wanted |= {t.wikidata: f"team {t.name}" for t in teams if t.wikidata}
    try:
        confirmed = await verify_qids(sorted(wanted), endpoint=get_settings().wikidata_endpoint)
    except WikidataUnavailable as exc:
        log.error("Wikidata check skipped: %s", exc)
        return
    for qid, what in sorted(wanted.items()):
        if qid not in confirmed:
            log.warning("%s: Wikidata has no item %s (deleted or merged?)", what, qid)


# --- openfootball --------------------------------------------------------------------


@dataclass
class SeasonContext:
    seed: CompetitionSeed
    src: SeasonSource
    season: Season
    sources: Path
    scorer_names_capitalised: bool
    squads: dict[uuid.UUID, list[tuple[uuid.UUID, str]]]  # team_id → [(person id, listed name)]
    awarded: AwardedSeeds = field(default_factory=AwardedSeeds)
    ref_source: str = OPENFOOTBALL  # external_ref source of the season's matches: openfootball or wikipedia
    clubs: dict[str, str] = field(default_factory=lambda: dict[str, str]())  # Wikipedia: QID → club article
    seen: set[uuid.UUID] = field(default_factory=lambda: set[uuid.UUID]())  # matches this sync matched or created
    # players.yaml `names`: team_id → folded source spelling → person id (resolve-player-names D4)
    names: dict[uuid.UUID, dict[str, uuid.UUID]] = field(default_factory=lambda: dict[uuid.UUID, dict[str, uuid.UUID]]())
    revisions: RevisionStore | None = None  # pinned Wikipedia revisions: a squads article (wikipedia-squads-and-coaches)
    # seeds/wikidata_names.yaml: QID → labels and aliases (pair-squad-rows-by-wikidata-names D2)
    item_names: Mapping[str, Sequence[str]] = field(default_factory=lambda: dict[str, Sequence[str]]())
    # team_id → its coaches' names, from the squads article: a template's card for one is no player's
    coach_names: dict[uuid.UUID, list[str]] = field(default_factory=lambda: dict[uuid.UUID, list[str]]())
    # team_id → QID → the person of the team's one squad entry with that QID (scorers-from-match-boxes D3)
    qids: dict[uuid.UUID, dict[str, uuid.UUID]] = field(default_factory=lambda: dict[uuid.UUID, dict[str, uuid.UUID]]())
    # seeds/venues.yaml: a Wikipedia box's stadium QID → its venue (eredivisie-venues-and-red-cards D2)
    venues: Mapping[str, VenueSeed] = field(default_factory=lambda: dict[str, VenueSeed]())
    # match id → the referee and attendance its source line gives, a Wikipedia box (eredivisie-from-dutch-wikipedia D2)
    officials: dict[uuid.UUID, tuple[str | None, int | None]] = field(
        default_factory=lambda: dict[uuid.UUID, tuple[str | None, int | None]]()
    )
    # Matches whose events came from English line-up tables (lineups-from-english-tables D4)
    table_matches: set[uuid.UUID] = field(default_factory=lambda: set[uuid.UUID]())
    # A team article's QID → the season's team (more-lineups-from-german-wikipedia D2)
    team_qids: dict[str, uuid.UUID] = field(default_factory=lambda: dict[str, uuid.UUID]())
    # match id → the sendings-off its Wikipedia box lists (eredivisie-venues-and-red-cards D4)
    box_cards: dict[uuid.UUID, list[ParsedBoxCard]] = field(default_factory=lambda: dict[uuid.UUID, list[ParsedBoxCard]]())


async def resolve_team(session: AsyncSession, path: str, line_no: int, name: str, year: int) -> uuid.UUID:
    """The team a source spelling names in a season starting in `year`: a plain spelling, or
    the one year-scoped spelling of that name whose years cover the season."""
    team_id = await lookup_ref(session, EntityType.TEAM, OPENFOOTBALL, name)
    if team_id is not None:
        return team_id
    rows = await session.execute(
        select(ExternalRef.source_id, ExternalRef.entity_id).where(
            ExternalRef.entity_type == EntityType.TEAM,
            ExternalRef.source == OPENFOOTBALL,
            ExternalRef.source_id.startswith(f"{name} @", autoescape=True),
        )
    )
    for key, entity_id in rows:
        parsed = parse_scoped_key(key)
        if parsed and parsed[0] == name and (parsed[1] is None or year >= parsed[1]) and (parsed[2] is None or year <= parsed[2]):
            return entity_id
    raise UnknownTeamError(path, line_no, name)


async def resolve_side(
    session: AsyncSession, src: SeasonSource, path: str, line_no: int, name: str, clubs: dict[str, str]
) -> uuid.UUID:
    """The team a match side names: an openfootball spelling, or for a Wikipedia season the QID of
    the club article its box links (design D5), or the title
    key of one without an item (copa-del-rey-from-spanish-wikipedia D2)."""
    if src.wikipedia_source is None:
        return await resolve_team(session, path, line_no, name, src.start_year)
    team_id = await lookup_ref(session, EntityType.TEAM, ref_source(name), name)
    if team_id is None:
        raise UnknownTeamError(path, line_no, f"{clubs.get(name, '?')} ({name})")
    return team_id


def kickoff_utc(m: ParsedMatch, tz: str, path: str) -> datetime | None:
    """Line offset first, then the file's configured zone (design.md, "Kickoff time zones").

    A match with a date but no time keeps its date: midnight UTC on that day, whatever the zone.
    A match without a date has no kickoff; none is estimated (la-liga-history-from-wikipedia D1).
    """
    if m.day is None:
        return None
    if m.kickoff is None:
        return date_only_kickoff(m.day)
    local = datetime.combine(m.day, m.kickoff)
    if m.utc_offset is not None:
        return (local - m.utc_offset).replace(tzinfo=UTC)
    if tz == "inline":
        raise SyncError(f"{path}:{m.line_no}: no UTC offset on the line and the file's tz is `inline`")
    return local.replace(tzinfo=ZoneInfo(tz)).astimezone(UTC)


def date_only_kickoff(day: date) -> datetime:
    return datetime.combine(day, time(0, 0), tzinfo=UTC)


def is_date_only(kickoff: datetime, day: date, tz: str) -> bool:
    """Whether a stored kickoff is the date-only placeholder for `day`, including the local-midnight
    value earlier syncs wrote for files with a named zone."""
    if kickoff == date_only_kickoff(day):
        return True
    return tz != "inline" and kickoff == datetime.combine(day, time(0, 0), tzinfo=ZoneInfo(tz)).astimezone(UTC)


async def upsert_venue(session: AsyncSession, name: str | None, city: str | None) -> uuid.UUID | None:
    if not name:
        return None
    venue = await session.scalar(select(Venue).where(Venue.name == name, Venue.city.is_not_distinct_from(city)))
    if venue is None:
        venue = Venue(name=name, city=city)
        session.add(venue)
        await session.flush()
    await ensure_ref(session, EntityType.VENUE, venue.id, OPENFOOTBALL, f"{name}, {city}" if city else name)
    return venue.id


async def upsert_seeded_venue(session: AsyncSession, m: ParsedMatch, venues: Mapping[str, VenueSeed]) -> uuid.UUID:
    """The venue of a Wikipedia box's stadium, by its QID, named from the venue seed; an existing venue
    of that name and city takes the QID instead of a second one being made (eredivisie-venues-and-red-cards D2)."""
    assert m.venue_qid is not None
    seed = venues.get(m.venue_qid)
    if seed is None:
        raise SyncError(f"stadium {m.venue_name or m.venue_qid} ({m.venue_qid}) has no entry in seeds/venues.yaml")
    venue_id = await lookup_ref(session, EntityType.VENUE, WIKIDATA, m.venue_qid)
    venue = await session.get(Venue, venue_id) if venue_id is not None else None
    if venue is None:
        venue = await session.scalar(select(Venue).where(Venue.name == seed.name, Venue.city.is_not_distinct_from(seed.city)))
    if venue is None:
        venue = Venue(name=seed.name, city=seed.city, country=seed.country)
        session.add(venue)
    else:
        venue.name, venue.city, venue.country = seed.name, seed.city, seed.country
    await session.flush()
    await ensure_ref(session, EntityType.VENUE, venue.id, WIKIDATA, m.venue_qid)
    return venue.id


Annotation = tuple[str, date | None, str | None]  # Wikipedia's name, date of birth and QID for an entry
Coaches = dict[tuple[uuid.UUID, int], tuple[str, CoachRole, str | None]]  # (team, ordinal) → name, role, QID


async def sync_squads(session: AsyncSession, ctx: SeasonContext, parsed: Sequence[tuple[ParsedMatch, uuid.UUID, uuid.UUID]] = ()) -> None:
    """The season's squads from its squads source, or without one, from its paired line-up templates
    (more-lineups-from-german-wikipedia D3); `parsed` holds its matches with their teams, home first."""
    squad_src = ctx.src.squads
    from_templates = squad_src is None and ctx.src.lineups_wikipedia is not None
    if squad_src is None and not from_templates:
        return
    # (team, squad line, external ref source and key, what Wikipedia says of it if known yet)
    listed: list[tuple[uuid.UUID, SquadPlayer, str, Annotation | None]] = []
    coaches: Coaches | None = None
    if squad_src is None:
        listed = await template_squads(ctx, parsed)
        coaches = {}
    elif squad_src.style == "lineups":
        listed = await lineup_squads(session, ctx)
        coaches = {}
    elif squad_src.style == "wikipedia":
        rows, coaches = await wikipedia_squads(session, ctx)
        twice = {k for k, n in Counter((t, sp.name.display) for t, sp, _ in rows).items() if n > 1}
        for team_id, sp, wiki in rows:
            name = with_shirt(sp.name.display, sp.shirt_number) if (team_id, sp.name.display) in twice else sp.name.display
            sp = replace(sp, name=replace(sp.name, display=name))
            listed.append((team_id, sp, f"{squad_src.wikipedia.title if squad_src.wikipedia else ''}#{sp.team}#{name}", wiki))
    else:
        players: list[SquadPlayer] = []
        for pattern, paths in zip(squad_src.files, squad_paths(ctx.src, ctx.sources), strict=True):
            if not paths:
                raise SyncError(f"squad pattern matched no files: {pattern}")
            for path in paths:
                text = path.read_text(encoding="utf-8")
                players += parse_more_squads(text) if squad_src.style == "more" else parse_per_team_squad(text)
        twice = {k for k, n in Counter((sp.team, sp.name.display) for sp in players).items() if n > 1}
        for sp in players:
            team_id = await resolve_team(session, squad_src.files[0], 0, sp.team, ctx.src.start_year)
            if (sp.team, sp.name.display) in twice:
                # Two players of one squad with one name (North Korea 2010's Pak Nam Chol): the shirt
                # number tells their entries apart (squad-file-rows D4).
                sp = replace(sp, name=replace(sp.name, display=with_shirt(sp.name.display, sp.shirt_number)))
            listed.append((team_id, sp, f"{ctx.src.file}#{sp.team}#{sp.name.display}", None))
    ref_source = WIKIPEDIA if squad_src is None or squad_src.style == "wikipedia" else OPENFOOTBALL

    existing: dict[tuple[uuid.UUID, str], PlayerTeamSeason] = {
        (e.team_id, e.listed_name): e
        for e in await session.scalars(select(PlayerTeamSeason).where(PlayerTeamSeason.season_id == ctx.season.id))
    }
    kept: set[tuple[uuid.UUID, str]] = set()
    annotated: dict[tuple[uuid.UUID, str], Annotation] = {}
    for team_id, sp, key, wiki in listed:
        name = sp.name.display
        entry = existing.get((team_id, name))
        if entry is None and (listed_as := await lookup_ref(session, EntityType.PLAYER, ref_source, key)):
            # The same squad listing, now resolving to another team (a spelling scoped by years in
            # teams.yaml): the entry follows it, keeping its person.
            entry = next((e for e in existing.values() if e.player_id == listed_as and e.listed_name == name), None)
            if entry is not None:
                del existing[(entry.team_id, name)]
                entry.team_id = team_id
                existing[(team_id, name)] = entry
        if entry is None:
            # A provisional person of its own; the identity pass after the sync groups it (D2).
            person = Person(
                display_name=name,
                given_name=sp.name.given,
                family_name=sp.name.family,
                birth_year=sp.birth_year,
                dob=sp.dob,
                position=sp.position,
            )
            session.add(person)
            await session.flush()
            entry = PlayerTeamSeason(team_id=team_id, season_id=ctx.season.id, listed_name=name, player_id=person.id)
            session.add(entry)
            existing[(team_id, name)] = entry
        entry.given_name, entry.family_name = sp.name.given, sp.name.family
        entry.birth_year, entry.dob, entry.position = sp.birth_year, sp.dob, sp.position
        # A club's template names no nationalities (more-lineups-from-german-wikipedia D3).
        club_template = from_templates and ctx.seed.team_kind is not TeamKind.NATIONAL
        entry.nationality = None if club_template else await squad_nationality(session, ctx, team_id, sp)
        entry.shirt_number = sp.shirt_number
        kept.add((team_id, name))
        if wiki is not None:
            annotated[(team_id, name)] = wiki
        await point_ref(session, EntityType.PLAYER, entry.player_id, ref_source, key)
        ctx.squads.setdefault(team_id, []).append((entry.player_id, name))
    for k, entry in existing.items():
        if k not in kept:  # no longer listed; a person left without entries goes in the identity pass
            await session.delete(entry)
    await session.flush()
    entries = {k: e for k, e in existing.items() if k in kept}
    if squad_src is not None and squad_src.style == "lineups":
        annotated = await annotate_from_club_articles(session, ctx, entries)
    elif coaches is None:
        annotated, coaches = await annotate_squads(ctx, entries)
    await store_annotations(session, ctx, entries, annotated, coaches or {})
    for (team_id, _), (name, _, _) in (coaches or {}).items():
        ctx.coach_names.setdefault(team_id, []).append(name)


async def template_squads(
    ctx: SeasonContext, parsed: Sequence[tuple[ParsedMatch, uuid.UUID, uuid.UUID]]
) -> list[tuple[uuid.UUID, SquadPlayer, str, Annotation | None]]:
    """Each team's squad from the line-up templates that pair with its matches by their teams
    (more-lineups-from-german-wikipedia D3): the starters and substitutes who came on, under the
    names the template writes, each annotated with their article's title and QID. Two players of
    one side with one written name are listed under their article titles."""
    pages = ctx.src.lineups_wikipedia
    assert pages is not None
    if ctx.revisions is None:
        raise SyncError(f"{ctx.seed.name} {ctx.src.label}: line-ups from Wikipedia, but no Wikipedia reader was given")
    # Stand-ins for the matches, which aren't stored yet: pairing by teams needs only their day,
    # teams and whether they were played.
    stand_ins: list[Match] = []
    for m, home, away in parsed:
        played = m.status is MatchStatus.COMPLETED and m.score is not None
        stand_ins.append(
            Match(
                id=uuid.uuid4(), home_team_id=home, away_team_id=away, status=m.status, awarded=m.awarded,
                home_score=m.score.home if played and m.score else None,
                kickoff_utc=datetime.combine(m.day, time(12), UTC) if m.day else None,
            )
        )
    read = await read_templates(ctx.revisions, pages, ctx.src.start_year)
    label = f"{ctx.seed.name} {ctx.src.label}"
    by_id = {m.id: m for m in stand_ins}
    # Pair by teams first; the players of those templates then let the others pair by their starters,
    # as the events step will with the squads this builds.
    known: dict[uuid.UUID, dict[str, uuid.UUID]] = defaultdict(dict)
    rosters: dict[uuid.UUID, list[tuple[uuid.UUID, str]]] = defaultdict(list)
    for match_id, sides in pair_templates(read, stand_ins, {}, label, teams=ctx.team_qids, quiet=True).by_match.items():
        match = by_id[match_id]
        for team_id, side in ((match.home_team_id, sides[0]), (match.away_team_id, sides[1])):
            for p in [s.player for s in side.side.starters] + list(side.side.came_on):
                qid = side.qids.get(p.article) if p.article else None
                person = known[team_id].setdefault(qid, uuid.uuid4()) if qid else uuid.uuid4()
                if p.name not in {n for _, n in rosters[team_id]}:
                    rosters[team_id].append((person, p.name))
    # The events step pairs these again and logs what doesn't pair.
    templates = pair_templates(read, stand_ins, known, label, rosters, resolve_player, teams=ctx.team_qids, quiet=True)
    listed: list[tuple[uuid.UUID, SquadPlayer, str, Annotation | None]] = []
    seen: set[tuple[uuid.UUID, str]] = set()
    for match_id, sides in templates.by_match.items():
        match = by_id[match_id]
        for team_id, side in ((match.home_team_id, sides[0]), (match.away_team_id, sides[1])):
            players = [s.player for s in side.side.starters] + list(side.side.came_on)
            twice = {n for n, k in Counter(p.name for p in players).items() if k > 1}
            for p in players:
                name = p.article if p.name in twice and p.article else p.name
                if (team_id, name) in seen:
                    continue
                seen.add((team_id, name))
                qid = side.qids.get(p.article) if p.article else None
                sp = SquadPlayer(team=str(team_id), name=PersonName(name), shirt_number=None, position=None, birth_year=None, dob=None, nationality_code=None)
                wiki: Annotation | None = (plain_title(p.article), None, qid) if p.article else None
                listed.append((team_id, sp, f"{pages.pages[0].title}#{team_id}#{name}", wiki))
    log.info("%s %s: squads of %d match(es) from Wikipedia templates", ctx.seed.name, ctx.src.label, len(templates.by_match))
    return listed


async def lineup_squads(session: AsyncSession, ctx: SeasonContext) -> list[tuple[uuid.UUID, SquadPlayer, str, Annotation | None]]:
    """Each club's squad from the events file: every distinct player its line-ups, substitutions and
    cards name, in the file's spelling (club-squads-from-lineups D1)."""
    path = ctx.src.events
    if path is None:
        raise SyncError(f"{ctx.seed.name} {ctx.src.label}: squads with style `lineups` need an events file")
    listed: list[tuple[uuid.UUID, SquadPlayer, str, Annotation | None]] = []
    seen: set[tuple[uuid.UUID, str]] = set()
    for pm, events in parse_events_file(ctx.sources / path, start_year=ctx.src.start_year, display_path=path):
        for team, side in ((pm.home, events.home), (pm.away, events.away)):
            if side is None:
                continue
            team_id = await resolve_team(session, path, pm.line_no, team, ctx.src.start_year)
            raws = [e.name for e in side.entries]
            raws += [n for sub in side.substitutions for n in (sub.player_off, sub.player_on)]
            raws += [c.name for c in side.cards]
            for raw in raws:
                name = split_capitalised(raw)
                if (team_id, name.display) in seen:
                    continue
                seen.add((team_id, name.display))
                sp = SquadPlayer(team=team, name=name, shirt_number=None, position=None, birth_year=None, dob=None, nationality_code=None)
                listed.append((team_id, sp, f"{path}#{team}#{name.display}", None))
    return listed


async def annotate_from_club_articles(
    session: AsyncSession, ctx: SeasonContext, entries: dict[tuple[uuid.UUID, str], PlayerTeamSeason]
) -> dict[tuple[uuid.UUID, str], Annotation]:
    """Each entry the links of its club's pinned season article name, with the article's title as its
    Wikipedia name and the title's QID (club-squads-from-lineups D3). A title two entries of one club
    match annotates neither."""
    clubs = ctx.src.squads.clubs if ctx.src.squads else {}
    if not clubs:
        return {}
    if ctx.revisions is None:
        raise SyncError(f"{ctx.seed.name} {ctx.src.label}: club articles are pinned, but no Wikipedia reader was given")
    path = ctx.src.events or ""
    by_team: dict[uuid.UUID, list[tuple[tuple[uuid.UUID, str], PlayerTeamSeason]]] = defaultdict(list)
    for key, entry in entries.items():
        by_team[entry.team_id].append((key, entry))
    annotated: dict[tuple[uuid.UUID, str], Annotation] = {}
    left: list[str] = []
    for team, pin in sorted(clubs.items()):
        team_id = await resolve_team(session, path, 0, team, ctx.src.start_year)
        found = candidates(await ctx.revisions.html(pin))
        qids = await ctx.revisions.qids(pin, {c.title for c in found})
        matched = {key: match_candidate(entry.listed_name, found) for key, entry in by_team.get(team_id, [])}
        titles = Counter(c.title for c in matched.values() if c is not None)
        for key, c in matched.items():
            if c is None or titles[c.title] > 1:
                left.append(f"{team}: {key[1]}")
                continue
            annotated[key] = (plain_title(c.title), None, qids.get(c.title))
    log.info(
        "%s %s: %d of %d squad entries matched a club article's player (%d clubs pinned)",
        ctx.seed.name, ctx.src.label, len(annotated), len(entries), len(clubs),
    )
    if left:
        log.debug("%s %s: entries without a club article player: %s", ctx.seed.name, ctx.src.label, ", ".join(sorted(left)))
    return annotated


async def wikipedia_squads(
    session: AsyncSession, ctx: SeasonContext
) -> tuple[list[tuple[uuid.UUID, SquadPlayer, Annotation]], Coaches]:
    """A season's squads read from its pinned squads article alone: one entry per row, in the squad
    of the team its section heading names, and the section's coaches (euro-and-copa-america-squads D1, D2)."""
    squad_src = ctx.src.squads
    assert squad_src is not None and squad_src.wikipedia is not None
    pin = squad_src.wikipedia
    if ctx.revisions is None:
        raise SyncError(f"{ctx.seed.name} {ctx.src.label}: a squads article is pinned, but no Wikipedia reader was given")
    sections = parse_squad_sections(await ctx.revisions.html(pin))
    qids = await ctx.revisions.qids(pin, squad_titles(sections))
    shared = shared_qids(sections, qids)
    playing = set(await session.scalars(select(TeamSeason.team_id).where(TeamSeason.season_id == ctx.season.id)))
    given = squad_src.sections or {}
    if stale := sorted(set(given) - {s.heading for s in sections}):
        raise SyncError(f"{pin.title}: `sections` names {', '.join(map(repr, stale))}, which no section has")
    rows: list[tuple[uuid.UUID, SquadPlayer, Annotation]] = []
    coaches: Coaches = {}
    taken: set[uuid.UUID] = set()
    for section in sections:
        if section.heading in given:
            qid = given[section.heading]
            if qid is None:  # a squad the season leaves out
                continue
            team_id = await lookup_ref(session, EntityType.TEAM, WIKIDATA, qid)
        else:
            team_id = await heading_team(session, section.heading, ctx.src.start_year, playing)
        if team_id is None or team_id not in playing:
            raise SyncError(f"{pin.title}: section {section.heading!r} names no team of the season")
        if team_id in taken:
            raise SyncError(f"{pin.title}: section {section.heading!r} names a team an earlier section has")
        taken.add(team_id)
        for row in section.rows:
            sp = SquadPlayer(
                team=section.heading,
                name=PersonName(row.name),
                shirt_number=row.shirt,
                position=row.position,
                birth_year=row.dob.year if row.dob else None,
                dob=row.dob,
                nationality_code=None,
            )
            rows.append((team_id, sp, (row.name, row.dob, row_qid(row.title, qids, shared))))
        for ordinal, coach in enumerate(section.coaches, start=1):
            coaches[(team_id, ordinal)] = (coach.name, coach.role, qids.get(coach.title) if coach.title else None)
    log.info("%s %s: %d squad entries and %d coaches from %s", ctx.seed.name, ctx.src.label, len(rows), len(coaches), pin.title)
    return rows, coaches


def row_qid(title: str | None, qids: dict[str, str], shared: set[str]) -> str | None:
    """The QID of a row's linked article, unless rows of several teams link it (afcon-squads D2)."""
    qid = qids.get(title) if title else None
    return qid if qid not in shared else None


async def heading_team(session: AsyncSession, heading: str, year: int, playing: set[uuid.UUID]) -> uuid.UUID | None:
    """The season's team a squads section heading names: through its source spellings, as a squad
    file's team line is read, or else by its name."""
    try:
        team_id = await resolve_team(session, heading, 0, heading, year)
    except UnknownTeamError:
        team_id = None
    if team_id in playing:
        return team_id
    named = list(await session.scalars(select(Team.id).where(Team.name == heading, Team.id.in_(playing))))
    return named[0] if len(named) == 1 else team_id


async def annotate_squads(
    ctx: SeasonContext, entries: dict[tuple[uuid.UUID, str], PlayerTeamSeason]
) -> tuple[dict[tuple[uuid.UUID, str], Annotation], Coaches]:
    """What the season's pinned Wikipedia squads article says of squad entries read from files: each
    row on the entry it matches, and each section's coaches (wikipedia-squads-and-coaches D3, D5, D8).
    Without a pin, nothing."""
    pin = ctx.src.squads.wikipedia if ctx.src.squads else None
    annotated: dict[tuple[uuid.UUID, str], Annotation] = {}
    coaches: Coaches = {}
    if pin is None:
        return annotated, coaches
    if ctx.revisions is None:
        raise SyncError(f"{ctx.seed.name} {ctx.src.label}: a squads article is pinned, but no Wikipedia reader was given")
    sections = parse_squad_sections(await ctx.revisions.html(pin))
    qids = await ctx.revisions.qids(pin, squad_titles(sections))
    shared = shared_qids(sections, qids)
    item_names = row_item_names(qids, shared, ctx.item_names)
    by_team: dict[uuid.UUID, list[tuple[tuple[uuid.UUID, str], EntryFacts]]] = defaultdict(list)
    for key, entry in entries.items():
        by_team[entry.team_id].append((key, EntryFacts(entry.listed_name, entry.shirt_number, entry.dob)))
    facts = {team: [f for _, f in items] for team, items in by_team.items()}
    taken: set[uuid.UUID] = set()
    left_rows = 0
    for section in sections:
        team = section_team(section, facts, taken)
        if team is None:
            raise SyncError(f"{pin.title}: section {section.heading!r} matches no squad of the season")
        taken.add(team)
        matched = match_rows(section.rows, by_team[team], item_names)
        left_rows += len(section.rows) - len(matched)
        for key, row in matched.items():
            annotated[key] = (row.name, row.dob, row_qid(row.title, qids, shared))
        for ordinal, coach in enumerate(section.coaches, start=1):
            coaches[(team, ordinal)] = (coach.name, coach.role, qids.get(coach.title) if coach.title else None)
    left = [entries[k].listed_name for k in entries if k not in annotated]
    log.info(
        "%s %s: %d of %d squad entries matched a Wikipedia row (%d rows left), %d coaches",
        ctx.seed.name, ctx.src.label, len(annotated), len(entries), left_rows, len(coaches),
    )
    if left:
        log.debug("%s %s: entries without a Wikipedia row: %s", ctx.seed.name, ctx.src.label, ", ".join(sorted(left)))
    return annotated, coaches


async def store_annotations(
    session: AsyncSession,
    ctx: SeasonContext,
    entries: dict[tuple[uuid.UUID, str], PlayerTeamSeason],
    annotated: dict[tuple[uuid.UUID, str], Annotation],
    coaches: Coaches,
) -> None:
    """Wikipedia's name, date of birth and QID on each squad entry, and the coaching entries."""
    shared: set[tuple[uuid.UUID, str]] = set()
    for key, entry in entries.items():
        name, dob, qid = annotated.get(key, (None, None, None))
        if (entry.wikipedia_name, entry.wikipedia_dob, entry.wikidata_id) != (name, dob, qid):
            entry.wikipedia_name, entry.wikipedia_dob, entry.wikidata_id = name, dob, qid
        if qid is not None:
            team = ctx.qids.setdefault(entry.team_id, {})
            if qid in team:
                shared.add((entry.team_id, qid))
            team[qid] = entry.player_id
    for team_id, qid in shared:  # two entries of one squad: it names neither
        del ctx.qids[team_id][qid]

    stored = {
        (c.team_id, c.ordinal): c
        for c in await session.scalars(select(CoachTeamSeason).where(CoachTeamSeason.season_id == ctx.season.id))
    }
    for (team, ordinal), (name, role, qid) in coaches.items():
        row = stored.pop((team, ordinal), None)
        if row is None:
            # A provisional person of its own; the identity pass after the sync groups it (D8).
            person = Person(display_name=name)
            session.add(person)
            await session.flush()
            row = CoachTeamSeason(team_id=team, season_id=ctx.season.id, ordinal=ordinal, person_id=person.id)
            session.add(row)
        if (row.listed_name, row.role, row.wikidata_id) != (name, role, qid):
            row.listed_name, row.role, row.wikidata_id = name, role, qid
    for row in stored.values():  # no longer named
        await session.delete(row)
    await session.flush()


async def squad_nationality(session: AsyncSession, ctx: SeasonContext, team_id: uuid.UUID, sp: SquadPlayer) -> str | None:
    """A national team's country. For a club, the country of the squad line's FIFA trigram, or the
    club's own country when the line has none (squad files write it only for foreign players)."""
    if ctx.seed.team_kind is TeamKind.NATIONAL or sp.nationality_code is None:
        return await session.scalar(select(Team.country).where(Team.id == team_id))
    try:
        return country_of(sp.nationality_code)
    except KeyError:
        raise SyncError(f"{sp.team}: {sp.name.display}: unknown FIFA code {sp.nationality_code!r}") from None


CLEAR_LEAD = 0.1  # how much closer a close spelling must be than the runner-up (resolve-player-names D2)


async def load_name_overrides(session: AsyncSession, ctx: SeasonContext, players: PlayerSeeds) -> None:
    """The season's `names` overrides, each to the person of its squad entry; an entry the squad
    doesn't list fails the season (resolve-player-names D4). A season without squads has none to name."""
    if ctx.src.squads is None:
        return
    for override in players.names_for(ctx.seed.wikidata, ctx.src.label):
        team_id = await lookup_ref(session, EntityType.TEAM, WIKIDATA, override.team)
        person = next((pid for pid, listed in ctx.squads.get(team_id, []) if listed == override.entry), None) if team_id else None
        if team_id is None or person is None:
            raise SyncError(f"players.yaml names: no squad entry {override.entry!r} ({override.team}) for {override.name!r}")
        ctx.names.setdefault(team_id, {})[fold(override.name)] = person


def resolve_player[P](name: str, squad: Sequence[tuple[P, str]], overrides: Mapping[str, P] | None = None) -> P | None:
    """The one squad member `name` names, or None (match-events spec, Event player resolution).

    Steps in order; the first that finds exactly one member decides, and one that finds several
    stops: an override, the same name (also without spaces), the same surname aligned from the
    end, the same words in any order, a given name alone, a single clearly closest spelling.
    """
    if overrides and (found := overrides.get(fold(name))) is not None:
        return found
    key = fold(name)
    joined = key.replace(" ", "")
    name_words = sorted(words(name))
    steps: list[Callable[[str], bool]] = [
        lambda listed: fold(listed) == key or fold(listed).replace(" ", "") == joined,
        lambda listed: short_name_matches(name, listed),
        lambda listed: bool(name_words) and sorted(words(listed)) == name_words,
        lambda listed: len(name_words) == 1 and len(words(listed)) > 1 and words(listed)[0] == name_words[0],
    ]
    for step in steps:
        hits = [p for p, listed in squad if step(listed)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            return None
    scored = sorted(((similarity(name, listed), i) for i, (_, listed) in enumerate(squad)), reverse=True)
    if scored and scored[0][0] >= SIMILAR and (len(scored) == 1 or scored[0][0] - scored[1][0] >= CLEAR_LEAD):
        log.debug("close spelling: %s -> %s (%.2f)", name, squad[scored[0][1]][1], scored[0][0])
        return squad[scored[0][1]][0]
    return None


async def sync_goals(session: AsyncSession, ctx: SeasonContext, match: Match, parsed: ParsedMatch) -> None:
    current = {g.ordinal: g for g in await session.scalars(select(Goal).where(Goal.match_id == match.id))}
    for ordinal, pg in enumerate(parsed.goals, 1):
        goal = current.get(ordinal)
        if goal is None:
            goal = Goal(match_id=match.id, ordinal=ordinal)
            session.add(goal)
        # The scoring side's squad; an own goal is scored by a player of the other side.
        team_id = match.home_team_id if (pg.side is Side.HOME) != pg.is_own_goal else match.away_team_id
        scorer = ctx.qids.get(team_id, {}).get(pg.qid) if pg.qid else None
        if scorer is None and pg.name:
            scorer = resolve_player(pg.name, ctx.squads.get(team_id, []), ctx.names.get(team_id))
        # A box's names are as written, whatever the file's (fill-goals-from-match-boxes D4).
        capitalised = ctx.scorer_names_capitalised and not parsed.goals_from_boxes
        source_name = split_capitalised(pg.name).display if capitalised and pg.name else pg.name
        # A goal no squad links keeps its scorer's QID; the identity pass points it at that QID's
        # person, a link kept while the QID stays (link-box-scorers-by-qid D2, D4).
        by_qid = scorer is None and pg.qid is not None
        if by_qid and goal.scorer_qid == pg.qid and goal.scorer_player_id is not None:
            scorer = goal.scorer_player_id
        goal.scorer_qid = pg.qid if by_qid else None
        goal.scorer_article = pg.article if by_qid else None
        goal.side = pg.side
        goal.scorer_player_id = scorer
        goal.scorer_name = None if scorer else source_name
        goal.scorer_listed_name = source_name
        goal.minute, goal.added_minute = pg.minute, pg.added_minute
        goal.is_penalty, goal.is_own_goal = pg.is_penalty, pg.is_own_goal
    await session.execute(delete(Goal).where(Goal.match_id == match.id, Goal.ordinal > len(parsed.goals)))


def occurrences(matches: list[ParsedMatch], team_of: dict[str, uuid.UUID]) -> list[int]:
    """Number each listing within its (stage, home, away): a pairing listed again after a game with
    a score is a further game (a cup re-replay); listed again after one without, it is the same
    game rescheduled (matches spec, Match record). A cancelled game counts as one of its own, so
    an abandoned match stays next to its replay (euro-and-copa-america-from-wikipedia D4)."""
    last: dict[tuple[Stage, uuid.UUID, uuid.UUID], tuple[int, bool]] = {}
    out: list[int] = []
    for m in matches:
        key = (normalize_stage(m.round_label)[0], team_of[m.home], team_of[m.away])
        previous, played = last.get(key, (0, True))
        occurrence = previous + 1 if played else previous
        last[key] = (occurrence, m.score is not None or m.status is MatchStatus.CANCELLED)
        out.append(occurrence)
    return out


async def sync_match(session: AsyncSession, ctx: SeasonContext, m: ParsedMatch, path: str, occurrence: int) -> Match:
    home_id = await resolve_side(session, ctx.src, path, m.line_no, m.home, ctx.clubs)
    away_id = await resolve_side(session, ctx.src, path, m.line_no, m.away, ctx.clubs)
    stage, matchday = normalize_stage(m.round_label)
    kickoff = kickoff_utc(m, ctx.src.tz, path)
    key = f"{path}#{stage.value}#{m.home}#{m.away}" + (f"#{occurrence}" if occurrence > 1 else "")
    match = await session.scalar(
        select(Match).where(
            Match.season_id == ctx.season.id,
            Match.stage == stage,
            Match.home_team_id == home_id,
            Match.away_team_id == away_id,
            Match.occurrence == occurrence,
        )
    )
    if match is None and kickoff is not None:
        # The source may have relabelled the round (`10. Runde` → `Round of 32`): reuse the match of
        # the same teams and date this sync hasn't matched yet, so it keeps its UUID.
        match = await session.scalar(
            select(Match)
            .where(
                Match.season_id == ctx.season.id,
                Match.home_team_id == home_id,
                Match.away_team_id == away_id,
                Match.id.not_in(ctx.seen),
                Match.kickoff_utc.between(kickoff - timedelta(days=1), kickoff + timedelta(days=1)),
            )
            .order_by(Match.kickoff_utc)
        )
        if match is not None:
            log.info("%s: %s v %s moved from %s to %s", path, m.home, m.away, match.stage.value, stage.value)
            match.stage, match.occurrence = stage, occurrence
            await session.execute(
                delete(ExternalRef).where(
                    ExternalRef.entity_type == EntityType.MATCH,
                    ExternalRef.entity_id == match.id,
                    ExternalRef.source == ctx.ref_source,
                )
            )
    if match is None:
        # The same listing, now resolving to another team (an alias moved to its own club in
        # teams.yaml): the match follows it and keeps its UUID.
        listed = await lookup_ref(session, EntityType.MATCH, ctx.ref_source, key)
        if listed is not None and listed not in ctx.seen:
            match = await session.get(Match, listed)
        if match is not None:
            log.info("%s: %s v %s now resolves to other teams", path, m.home, m.away)
            match.home_team_id, match.away_team_id = home_id, away_id
    if match is None:
        match = Match(
            season_id=ctx.season.id,
            stage=stage,
            home_team_id=home_id,
            away_team_id=away_id,
            occurrence=occurrence,
            kickoff_utc=kickoff,
        )
        session.add(match)
    else:
        # A time appearing for a date-only fixture on the same day is not a move, and neither is a
        # date appearing for a match that had none, nor a played match's date corrected
        # (kickoff-corrections-are-not-postponements D1).
        moved = (
            match.kickoff_utc is not None
            and match.status != MatchStatus.COMPLETED
            and m.day is not None
            and match.kickoff_utc != kickoff
            and not is_date_only(match.kickoff_utc, m.day, ctx.src.tz)
        )
        if moved and match.original_kickoff_utc is None:
            match.original_kickoff_utc = match.kickoff_utc
        elif m.day is not None and match.original_kickoff_utc is not None and is_date_only(match.original_kickoff_utc, m.day, ctx.src.tz):
            match.original_kickoff_utc = None  # recorded by earlier syncs for such a time appearing
    match.kickoff_utc = kickoff
    match.matchday, match.round_label, match.status = matchday, m.round_label, m.status
    match.awarded = m.awarded
    match.played = await played(session, ctx, m, home_id, away_id, path)
    match.venue_id = (
        await upsert_seeded_venue(session, m, ctx.venues) if m.venue_qid else await upsert_venue(session, m.venue_name, m.venue_city)
    )
    score = m.score
    match.home_score = score.home if score else None
    match.away_score = score.away if score else None
    match.decided_by = score.decided_by if score else None
    match.home_pens = score.home_pens if score else None
    match.away_pens = score.away_pens if score else None
    await session.flush()
    await ensure_ref(session, EntityType.MATCH, match.id, ctx.ref_source, key)
    ctx.seen.add(match.id)
    if m.referee is not None or m.attendance is not None:
        ctx.officials[match.id] = (m.referee, m.attendance)
    if m.cards is not None:
        ctx.box_cards[match.id] = m.cards
    match.goals_source = (
        Publisher.WIKIPEDIA if m.goals_listed and m.goals_from_boxes
        else Publisher.OPENFOOTBALL if m.goals_listed and m.goals_from_file  # goals-files-for-wikipedia-seasons D3
        else None
    )
    if m.goals_listed:
        await sync_goals(session, ctx, match, m)
    else:  # the source no longer lists them, or the season keeps none (scorers-from-match-boxes D2)
        await session.execute(delete(Goal).where(Goal.match_id == match.id))
    return match


def flag_awarded(
    seed: CompetitionSeed, src: SeasonSource, matches: list[ParsedMatch], awarded: AwardedSeeds, path: str
) -> list[ParsedMatch]:
    """A results grid can't mark a match awarded, so awarded.yaml does (la-liga-history-from-wikipedia
    D5), as for a box that gives the score without saying so (1942 Copa América): each entry of the
    season flags its pairing, and an entry that matches none fails the season."""
    entries = {(e.home, e.away) for e in awarded.matches if (e.competition, e.season) == (seed.wikidata, src.label)}
    missing = entries - {(m.home, m.away) for m in matches}
    if missing:
        raise SyncError(f"{path}: awarded.yaml lists {', '.join(f'{h} v {a}' for h, a in sorted(missing))}, not in the season")
    return [replace(m, awarded=True) if (m.home, m.away) in entries and m.score else m for m in matches]


async def played(
    session: AsyncSession, ctx: SeasonContext, m: ParsedMatch, home_id: uuid.UUID, away_id: uuid.UUID, path: str
) -> Played | None:
    """FULL for a completed match that isn't awarded; an awarded one's value from seeds/awarded.yaml,
    or None with a warning while it isn't curated (record-how-awarded-matches-ended D3)."""
    if m.status is not MatchStatus.COMPLETED:
        return None
    if not m.awarded:
        return Played.FULL
    home, away = await team_qid(session, home_id), await team_qid(session, away_id)
    value = ctx.awarded.played_for(ctx.seed.wikidata, ctx.src.label, home, away, m.day)
    if value is None:
        log.warning("%s:%d: awarded %s v %s is not in awarded.yaml; played left unknown", path, m.line_no, m.home, m.away)
        return None
    return Played(value)


async def season_team_qids(session: AsyncSession, team_ids: set[uuid.UUID], seeded: Mapping[str, str]) -> dict[str, uuid.UUID]:
    """Each QID a template's team article may name → the season's team: the team's own QID, or one
    of its `reference_wikidata` (more-lineups-from-german-wikipedia D2)."""
    own = {qid: team_id for team_id in team_ids if (qid := await team_qid(session, team_id)) is not None}
    return own | {ref: own[qid] for ref, qid in seeded.items() if qid in own}


async def team_qid(session: AsyncSession, team_id: uuid.UUID) -> str | None:
    return await session.scalar(
        select(ExternalRef.source_id).where(
            ExternalRef.entity_type == EntityType.TEAM, ExternalRef.entity_id == team_id, ExternalRef.source == WIKIDATA
        )
    )


# --- events (match-events) ------------------------------------------------------------

type MatchKey = tuple[date | None, uuid.UUID, uuid.UUID]  # (day as listed, home team, away team)


async def link_events(
    session: AsyncSession,
    path: str,
    events_file: list[tuple[ParsedMatch, MatchEvents]],
    synced: dict[MatchKey, list[Match]],
    year: int,
) -> dict[uuid.UUID, MatchEvents]:
    """Each events-file match → the one synced match of the same day and teams (design D2)."""
    linked: dict[uuid.UUID, MatchEvents] = {}
    for pm, events in events_file:
        home_id = await resolve_team(session, path, pm.line_no, pm.home, year)
        away_id = await resolve_team(session, path, pm.line_no, pm.away, year)
        candidates = synced.get((pm.day, home_id, away_id), [])
        if len(candidates) != 1:
            found = "no synced match" if not candidates else f"{len(candidates)} synced matches"
            raise SyncError(f"{path}:{pm.line_no}: {pm.home} v {pm.away} on {pm.day} links to {found}")
        linked[candidates[0].id] = events
    return linked


def event_name(raw: str) -> str:
    """Events files mark surnames in capitals, as squad files do: `Lionel MESSI` → `Lionel Messi`."""
    return split_capitalised(raw).display


async def sync_event_rows[R: (LineupEntry, Substitution, Card)](
    session: AsyncSession, model: type[R], match_ids: list[uuid.UUID], rows: dict[tuple[uuid.UUID, Side], list[dict[str, object]]]
) -> None:
    """Upsert `model` rows by (match, side, ordinal) in source order; delete ordinals the source no longer has."""
    current = {
        (r.match_id, r.side, r.ordinal): r for r in await session.scalars(select(model).where(model.match_id.in_(match_ids)))
    }
    for (match_id, side), values in rows.items():
        for ordinal, fields in enumerate(values, 1):
            row = current.pop((match_id, side, ordinal), None)
            if row is None:
                row = model(match_id=match_id, side=side, ordinal=ordinal)
                session.add(row)
            for name, value in fields.items():
                setattr(row, name, value)
    if current:
        await session.execute(delete(model).where(model.id.in_([r.id for r in current.values()])))


async def sync_events(session: AsyncSession, ctx: SeasonContext, synced: dict[MatchKey, list[Match]]) -> None:
    """Lineups, substitutions, cards, referee and attendance from the season's events file; without
    one, the referee and attendance the match's own source gives (eredivisie-from-dutch-wikipedia D2),
    and the sendings-off its Wikipedia box lists (eredivisie-venues-and-red-cards D4). A season
    pinning German templates takes its events from them (lineups-from-german-wikipedia D4)."""
    matches = [m for group in synced.values() for m in group]
    linked: dict[uuid.UUID, MatchEvents] = {}
    if ctx.src.events:
        events_file = parse_events_file(
            ctx.sources / ctx.src.events, start_year=ctx.src.start_year, display_path=ctx.src.events
        )
        linked = await link_events(session, ctx.src.events, events_file, synced, ctx.src.start_year)
    templates: TemplateEvents | None = None
    if ctx.src.lineups_wikipedia:
        if ctx.revisions is None:
            raise SyncError(f"{ctx.seed.name} {ctx.src.label}: line-ups from Wikipedia, but no Wikipedia reader was given")
        read = await read_templates(ctx.revisions, ctx.src.lineups_wikipedia, ctx.src.start_year)
        from_tables: set[int] = set()  # ids of the template sides read from English tables
        if ctx.src.lineups_wikipedia.tables:  # after the templates, so a template pairs first (lineups-from-english-tables D3)
            for pin in ctx.src.wikipedia_source or []:
                boxes = parse_match_boxes(await ctx.revisions.html(pin))
                qids = await ctx.revisions.qids(pin, table_titles(boxes))
                for t in table_templates(boxes):
                    from_tables |= {id(t.home), id(t.away)}
                    read.append((t, qids))
        templates = pair_templates(
            read, matches, ctx.qids, f"{ctx.seed.name} {ctx.src.label}", ctx.squads, resolve_player, teams=ctx.team_qids
        )
        ctx.table_matches = {m for m, sides in templates.by_match.items() if id(sides[0].side) in from_tables}
        log.info(
            "%s %s: line-ups of %d match(es) from Wikipedia templates, %d of them from English tables",
            ctx.seed.name, ctx.src.label, len(templates.by_match), len(ctx.table_matches),
        )

    lineups: dict[tuple[uuid.UUID, Side], list[dict[str, object]]] = {}
    substitutions: dict[tuple[uuid.UUID, Side], list[dict[str, object]]] = {}
    cards: dict[tuple[uuid.UUID, Side], list[dict[str, object]]] = {}
    for match in matches:
        events = linked.get(match.id, MatchEvents())
        referee, attendance = ctx.officials.get(match.id, (None, None))
        match.referee_name = event_name(events.referee) if events.referee else referee
        match.attendance = events.attendance if events.attendance is not None else attendance
        from_template = templates is not None and match.id in templates.by_match
        match.events_source = Publisher.WIKIPEDIA if from_template else None
        for side, team_id, side_events in (
            (Side.HOME, match.home_team_id, events.home),
            (Side.AWAY, match.away_team_id, events.away),
        ):
            key = (match.id, side)
            if templates is not None and from_template:
                lineups[key], substitutions[key], cards[key] = template_rows(ctx, templates, match.id, side, team_id)
                continue
            squad = ctx.squads.get(team_id, [])
            names = ctx.names.get(team_id)

            def player(raw: str) -> uuid.UUID | None:
                return resolve_player(raw, squad, names)

            se = side_events or SideEvents()
            lineups[key] = [
                {
                    "player_id": player(e.name), "player_name": event_name(e.name), "role": e.role,
                    "line_index": e.line_index, "is_captain": e.is_captain,
                }
                for e in se.entries
            ]
            substitutions[key] = [
                {
                    "minute": s.minute, "added_minute": s.added_minute,
                    "player_off_id": player(s.player_off), "player_off_name": event_name(s.player_off),
                    "player_on_id": player(s.player_on), "player_on_name": event_name(s.player_on),
                }
                for s in se.substitutions
            ]
            listed = se.cards if ctx.src.events else [c for c in ctx.box_cards.get(match.id, []) if c.side is side]
            cards[key] = [
                {
                    "minute": c.minute, "added_minute": c.added_minute,
                    "player_id": player(c.name), "player_name": event_name(c.name), "kind": c.kind,
                }
                for c in listed
            ]
    match_ids = [m.id for m in matches]
    await sync_event_rows(session, LineupEntry, match_ids, lineups)
    await sync_event_rows(session, Substitution, match_ids, substitutions)
    await sync_event_rows(session, Card, match_ids, cards)

    def coverage(rows: dict[tuple[uuid.UUID, Side], list[dict[str, object]]]) -> Coverage:
        return Coverage.FULL if any(rows.values()) else Coverage.NONE

    if templates is not None:
        template_coverage(ctx, templates, matches, substitutions, cards)
        return
    ctx.season.lineups_coverage = coverage(lineups)
    ctx.season.substitutions_coverage = coverage(substitutions)
    if ctx.src.events:
        ctx.season.cards_coverage = CardCoverage.FULL if any(cards.values()) else CardCoverage.NONE
    else:
        ctx.season.cards_coverage = CardCoverage.DISMISSALS if ctx.box_cards else CardCoverage.NONE


type EventRows = list[dict[str, object]]


def template_rows(
    ctx: SeasonContext, templates: TemplateEvents, match_id: uuid.UUID, side: Side, team_id: uuid.UUID
) -> tuple[EventRows, EventRows, EventRows]:
    """One side's line-up, substitutions and cards from its paired template (lineups-from-german-wikipedia D4):
    each player linked by their article's QID, then by name, and named as the template writes them."""
    events = templates.by_match[match_id][0 if side is Side.HOME else 1]
    squad = ctx.squads.get(team_id, [])
    names = ctx.names.get(team_id)
    by_qid = ctx.qids.get(team_id, {})

    def person(p: TemplatePlayer) -> uuid.UUID | None:
        qid = events.qids.get(p.article) if p.article else None
        found = by_qid.get(qid) if qid else None
        return found if found is not None else resolve_player(p.name, squad, names)

    t = events.side
    played = {p for p in (person(s.player) for s in t.starters) if p is not None} | {p for p in map(person, t.came_on) if p is not None}
    bench = [name for p, name in squad if p not in played]
    lineup: EventRows = []
    for s in t.starters:
        lineup.append({"player_id": person(s.player), "player_name": s.player.name, "role": LineupRole.STARTER, "line_index": s.line, "is_captain": s.captain})
    for p in t.came_on:
        lineup.append({"player_id": person(p), "player_name": p.name, "role": LineupRole.SUBSTITUTE, "line_index": None, "is_captain": p.name in t.captain_on})
    subs: EventRows = [
        {
            "minute": s.minute[0], "added_minute": s.minute[1],
            "player_off_id": person(s.off), "player_off_name": s.off.name,
            "player_on_id": person(s.on), "player_on_name": s.on.name,
        }
        for s in t.substitutions
    ]
    cards: EventRows = [
        {"minute": c.minute, "added_minute": c.added_minute, "player_id": person(c.player), "player_name": c.player.name, "kind": c.kind}
        for c in templates.cards(match_id, side is Side.HOME, resolve_player, bench, ctx.coach_names.get(team_id, ()))
    ]
    return lineup, subs, cards


def template_coverage(
    ctx: SeasonContext,
    templates: TemplateEvents,
    matches: list[Match],
    substitutions: dict[tuple[uuid.UUID, Side], EventRows],
    cards: dict[tuple[uuid.UUID, Side], EventRows],
) -> None:
    """The season's coverage from its templates (lineups-from-german-wikipedia D6), over its played matches."""
    counted = [m for m in matches if played_match(m)]
    with_lineups = [m for m in counted if m.id in templates.by_match]
    every = bool(counted) and len(with_lineups) == len(counted)
    ctx.season.lineups_coverage = Coverage.NONE if not with_lineups else Coverage.FULL if every else Coverage.PARTIAL
    all_paired = all(side.side.paired for m in with_lineups for side in templates.by_match[m.id])
    ctx.season.substitutions_coverage = (
        Coverage.NONE if not any(substitutions.values()) else Coverage.FULL if every and all_paired else Coverage.PARTIAL
    )
    assert ctx.src.lineups_wikipedia is not None
    complete = every and templates.cards_left_out == 0 and ctx.src.lineups_wikipedia.cards == "full"
    ctx.season.cards_coverage = (
        CardCoverage.NONE if not any(cards.values()) else CardCoverage.FULL if complete else CardCoverage.PARTIAL
    )
    if with_lineups:
        # The English pages too when a match took its table (lineups-from-english-tables D4).
        pages = ctx.src.lineups_wikipedia.pages + (list(ctx.src.wikipedia_source or []) if ctx.table_matches else [])
        ctx.season.source = {**ctx.season.source, "also": [*ctx.season.source.get("also", []), lineups_also(pages)]}
    if templates.cards_left_out:
        log.info("%s %s: %d card(s) without a minute or a player left out", ctx.seed.name, ctx.src.label, templates.cards_left_out)


def read_matches(seed: CompetitionSeed, s: SeasonSource, sources: Path) -> tuple[list[ParsedMatch], str]:
    assert s.file, f"{seed.name} {s.label} has no openfootball file"
    text_matches = parse_file(sources / s.file, start_year=s.start_year, display_path=s.file)
    if s.json_file:
        if not (sources / s.json_file).exists():
            log.info("%s %s: JSON mirror %s missing; using text file", seed.name, s.label, s.json_file)
            return rename_rounds(text_matches, s, s.file), s.file
        json_matches = read_json(sources / s.json_file)
        if is_current(json_matches, text_matches):
            return rename_rounds(json_matches, s, s.json_file), s.json_file
        log.info("%s %s: JSON mirror not current; using text file", seed.name, s.label)
    if seed.format is CompetitionFormat.LEAGUE:
        # League files without matchday headings, such as the Football League's first seasons:
        # every match is the league's (historic-top-flights-from-wikipedia).
        text_matches = [replace(m, round_label="League") if not m.round_label else m for m in text_matches]
    return rename_rounds(text_matches, s, s.file), s.file


def rename_rounds(matches: list[ParsedMatch], s: SeasonSource, path: str) -> list[ParsedMatch]:
    """Each part of a round label the seed's `rounds` lists becomes the label given, such as 1950's
    `Final Round`, a round robin (fix-world-cup-final-stages). A listed heading no match has fails the season."""
    if not s.rounds:
        return matches
    rounds = {h.lower(): label for h, label in s.rounds.items()}
    renamed: set[str] = set()
    out: list[ParsedMatch] = []
    for m in matches:
        parts = m.round_label.split(" / ")
        renamed |= rounds.keys() & {p.lower() for p in parts}
        out.append(replace(m, round_label=" / ".join(rounds.get(p.lower(), p) for p in parts)))
    if missing := sorted(h for h in s.rounds if h.lower() not in renamed):
        raise SyncError(f"{path}: no matches under the renamed heading(s) {', '.join(map(repr, missing))}")
    return out


def team_ids(session: AsyncSession, src: SeasonSource, path: str) -> TeamOf:
    """The home and away team of a match of the season's file, through the team aliases."""

    async def of(m: ParsedMatch) -> tuple[uuid.UUID, uuid.UUID]:
        home = await resolve_team(session, path, m.line_no, m.home, src.start_year)
        return home, await resolve_team(session, path, m.line_no, m.away, src.start_year)

    return of


SideOf = Callable[[ParsedMatch, str], Awaitable[uuid.UUID]]


async def add_openliga_goals(
    session: AsyncSession, src: SeasonSource, sources: Path, matches: list[ParsedMatch], side_of: SideOf | None = None
) -> None:
    """The goals of the season's `goals` file, each of its matches linked to the season's match of the same
    day and teams, or else of the same teams when only one match of the season has them; a match keeps them
    only when they add up to its score (league-goals-from-openliga D1, D2). `side_of` resolves a side of the
    season's matches (a Wikipedia season's, goals-files-for-wikipedia-seasons D2); by default its file's spelling."""
    assert src.goals
    from_wikipedia = src.wikipedia_source is not None

    async def default_side(m: ParsedMatch, name: str) -> uuid.UUID:
        return await resolve_team(session, src.file or src.goals or "", m.line_no, name, src.start_year)

    side = side_of or default_side
    key_of: dict[tuple[date | None, uuid.UUID, uuid.UUID], ParsedMatch] = {}
    by_teams: dict[tuple[uuid.UUID, uuid.UUID], list[ParsedMatch]] = defaultdict(list)
    for m in matches:
        home, away = await side(m, m.home), await side(m, m.away)
        key_of[(m.day, home, away)] = m
        by_teams[(home, away)].append(m)
        if m.score is not None and not m.awarded and m.score.home == m.score.away == 0:
            m.goals, m.goals_listed = [], True
    for om, lines in parse_openliga_file(sources / src.goals, start_year=src.start_year, display_path=src.goals):
        home = await resolve_team(session, src.goals, om.line_no, om.home, src.start_year)
        away = await resolve_team(session, src.goals, om.line_no, om.away, src.start_year)
        m = key_of.get((om.day, home, away))
        if m is None and len(pair := by_teams.get((home, away), [])) == 1:
            m = pair[0]  # dated differently (a rescheduled match): a league pairs two teams once each way
        if m is None and om.score is None:
            continue  # a fixture not played yet, which the two files may date differently
        if m is None:
            raise SyncError(f"{src.goals}:{om.line_no}: {om.home} v {om.away} on {om.day} links to no match of the season")
        if m.score is None or m.awarded or lines is None:
            continue
        goals = adding_up(lines, m.score.home, m.score.away)
        if goals is not None:
            m.goals, m.goals_listed, m.goals_from_file = goals, True, from_wikipedia


def short_matches(matches: list[ParsedMatch]) -> list[ParsedMatch]:
    """The matches played, not awarded, whose goals don't add up to their score (D1)."""
    return [m for m in matches if m.score is not None and not m.awarded and not adds_up(m)]


def scorers_coverage(matches: list[ParsedMatch]) -> ScorersCoverage:
    """From the season's goals themselves, whatever the source (honest-scorer-coverage D1): `none` when no
    match lists any, `full` when every match played that isn't awarded adds up to its score, else
    `partial`."""
    if not any(m.goals_listed for m in matches):
        return ScorersCoverage.NONE
    return ScorersCoverage.PARTIAL if short_matches(matches) else ScorersCoverage.FULL


def kept_scorers(seed: CompetitionSeed, src: SeasonSource, matches: list[ParsedMatch]) -> int:
    """The scorers a Wikipedia season keeps, returning how many played matches go without. A season keeps
    them only when every match lists them (scorers-from-match-boxes D2), but an Italian cup page's boxes
    keep theirs match by match, `partial` when some don't list as many as the score
    (coppa-italia-from-italian-wikipedia D4); an awarded or unplayed match has none to list."""
    if seed.format is CompetitionFormat.LEAGUE or src.wikipedia_layout != "boxes":
        return keep_scorers_if_complete(matches)
    for m in matches:
        if m.awarded or m.score is None:
            m.goals, m.goals_listed = [], False
    return 0


async def sync_season(
    session: AsyncSession,
    seed: CompetitionSeed,
    src: SeasonSource,
    sources: Path,
    awarded: AwardedSeeds | None = None,
    wikipedia: WikipediaSeasons | None = None,
    players: PlayerSeeds | None = None,
    venues: Mapping[str, VenueSeed] | None = None,
) -> int:
    comp = await upsert_competition(session, seed)
    clubs: dict[str, str] = {}
    if src.wikipedia_source:
        if wikipedia is None:
            raise SyncError(f"{seed.name} {src.label}: sourced from Wikipedia, but no Wikipedia reader was given")
        read = await wikipedia.read(
            src, grids=seed.format is CompetitionFormat.LEAGUE, super_cup=seed.format is CompetitionFormat.SUPER_CUP
        )
        matches, path, clubs = read.matches, read.path, read.clubs
        matches = flag_awarded(seed, src, matches, awarded or AwardedSeeds(), path)
        missing = kept_scorers(seed, src, matches)
        if missing:
            log.debug("%s %s: %d played match(es) without their scorers, so none kept", seed.name, src.label, missing)
        if src.goals:  # goals-files-for-wikipedia-seasons D2

            async def wiki_side(m: ParsedMatch, name: str) -> uuid.UUID:
                return await resolve_side(session, src, path, m.line_no, name, clubs)

            await add_openliga_goals(session, src, sources, matches, wiki_side)
    else:
        matches, path = read_matches(seed, src, sources)
        if src.goals:
            await add_openliga_goals(session, src, sources, matches)
        if src.goals_wikipedia:  # fill-goals-from-match-boxes
            if wikipedia is None:
                raise SyncError(f"{seed.name} {src.label}: goals from Wikipedia, but no Wikipedia reader was given")
            filled = await fill_from_boxes(session, wikipedia.store, src.goals_wikipedia, matches, team_ids(session, src, path))
            log.info("%s %s: goals of %d match(es) from Wikipedia match boxes", seed.name, src.label, filled)
    if not matches:
        raise SyncError(f"{path}: no matches in the source")
    season = await session.scalar(select(Season).where(Season.competition_id == comp.id, Season.label == src.label))
    if season is None:
        season = Season(competition_id=comp.id, label=src.label)
        session.add(season)
    days = [m.day for m in matches if m.day is not None]
    season.starts_on, season.ends_on = (min(days), max(days)) if days else (None, None)
    season.status = (
        SeasonStatus.COMPLETED
        if all(m.status is not MatchStatus.SCHEDULED for m in matches)
        else SeasonStatus.IN_PROGRESS
    )
    season.scorers_coverage = scorers_coverage(matches)
    if season.scorers_coverage is ScorersCoverage.PARTIAL:
        short = short_matches(matches)
        log.warning(
            "%s %s: %d played match(es) whose goals don't add up to the score, so scorers are partial: %s",
            seed.name, src.label, len(short),
            ", ".join(f"{path}:{m.line_no} {m.home} v {m.away}" for m in short[:5]) + (", ..." if len(short) > 5 else ""),
        )
    season.players_coverage = (
        PlayersCoverage.NONE if not src.squads
        else PlayersCoverage.APPEARED if src.squads.style == "lineups"
        else PlayersCoverage.FULL
    )
    season.source = {
        **(source_of(src) if src.wikipedia_source else openfootball_source(src)),
        "also": also_sources(
            src,
            scorers=any(m.goals_from_boxes and m.goals_listed for m in matches),
            file_scorers=any(m.goals_from_file and m.goals_listed for m in matches),
        ),
    }
    await session.flush()
    ref_source = WIKIPEDIA if src.wikipedia_source else OPENFOOTBALL
    await ensure_ref(session, EntityType.SEASON, season.id, ref_source, src.file or path)

    team_of: dict[str, uuid.UUID] = {}
    for m in matches:
        team_of[m.home] = await resolve_side(session, src, path, m.line_no, m.home, clubs)
        team_of[m.away] = await resolve_side(session, src, path, m.line_no, m.away, clubs)
    for team_id in set(team_of.values()):
        if await session.get(TeamSeason, (team_id, season.id)) is None:
            session.add(TeamSeason(team_id=team_id, season_id=season.id))
    # A team no longer in the source (an alias moved to another club) leaves the season.
    await session.execute(
        delete(TeamSeason).where(TeamSeason.season_id == season.id, TeamSeason.team_id.not_in(set(team_of.values())))
    )

    squads_style = src.squads.style if src.squads else None
    ctx = SeasonContext(
        seed,
        src,
        season,
        sources,
        # Files that write surnames in capitals: the World Cup's, and a league's text file
        # without squads (league-goals-from-text-files D3).
        scorer_names_capitalised=squads_style in ("more", "lineups") or (src.squads is None and not src.wikipedia_source),
        squads=defaultdict(list),
        awarded=awarded or AwardedSeeds(),
        ref_source=ref_source,
        clubs=clubs,
        revisions=wikipedia.store if wikipedia is not None else None,
        item_names=wikipedia.item_names if wikipedia is not None else {},
        venues=venues if venues is not None else {},
    )
    if src.lineups_wikipedia:
        ctx.team_qids = await season_team_qids(session, set(team_of.values()), wikipedia.seeded if wikipedia else {})
    await sync_squads(session, ctx, [(m, team_of[m.home], team_of[m.away]) for m in matches])
    if src.squads is None and ctx.squads:
        season.players_coverage = PlayersCoverage.APPEARED  # more-lineups-from-german-wikipedia D3
    await load_name_overrides(session, ctx, players or PlayerSeeds())
    synced: dict[MatchKey, list[Match]] = defaultdict(list)
    for m, occurrence in zip(matches, occurrences(matches, team_of), strict=True):
        match = await sync_match(session, ctx, m, path, occurrence)
        same_day = synced[(m.day, match.home_team_id, match.away_team_id)]
        if match not in same_day:  # a postponed game listed twice is one match
            same_day.append(match)
    await sync_events(session, ctx, synced)

    # Matches the source no longer lists go, with their references; goals and statuses cascade.
    stale = list(await session.scalars(select(Match.id).where(Match.season_id == season.id, Match.id.not_in(ctx.seen))))
    if stale:
        await session.execute(
            delete(ExternalRef).where(ExternalRef.entity_type == EntityType.MATCH, ExternalRef.entity_id.in_(stale))
        )
        await session.execute(delete(Match).where(Match.id.in_(stale)))
        log.info("%s %s: removed %d matches no longer in the source", seed.name, src.label, len(stale))
    return len(matches)


# --- run ---------------------------------------------------------------------------


@dataclass
class SyncReport:
    synced: list[tuple[CompetitionSeed, SeasonSource]] = field(
        default_factory=lambda: list[tuple[CompetitionSeed, SeasonSource]]()
    )
    unchanged: list[tuple[CompetitionSeed, SeasonSource]] = field(
        default_factory=lambda: list[tuple[CompetitionSeed, SeasonSource]]()
    )
    failed: list[tuple[CompetitionSeed, SeasonSource, Exception]] = field(
        default_factory=lambda: list[tuple[CompetitionSeed, SeasonSource, Exception]]()
    )


def select_competitions(competitions: list[CompetitionSeed], qids: list[str]) -> list[CompetitionSeed]:
    """The seeds for `--competition` QIDs, in seed order; all of them when none is given."""
    if not qids:
        return competitions
    unknown = sorted(set(qids) - {c.wikidata for c in competitions})
    if unknown:
        raise UnknownCompetitionError(unknown)
    return [c for c in competitions if c.wikidata in qids]


async def check_schema() -> None:
    """Migrations belong to the API container; a sync never runs them (design D5)."""
    head = ScriptDirectory.from_config(Config(str(get_settings().alembic_ini))).get_current_head()
    async with get_engine().connect() as conn:
        try:
            current = await conn.scalar(text("SELECT version_num FROM alembic_version"))
        except ProgrammingError:
            current = None
    if current != head:
        raise SchemaNotMigratedError(
            f"database schema is at {current or 'no revision'}, code expects {head}; run migrations first"
        )


@asynccontextmanager
async def run_lock() -> AsyncGenerator[None]:
    """Hold a session-level advisory lock for the whole run; a dead process releases it."""
    async with get_engine().connect() as conn:
        if not await conn.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": RUN_LOCK_KEY}):
            raise SyncInProgressError("another sync is in progress on this database")
        try:
            yield
        finally:
            await conn.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": RUN_LOCK_KEY})
            await conn.commit()


async def refresh_search(session: AsyncSession) -> None:
    """Rebuild the name search's view from the data just written, without blocking reads (name-search D1)."""
    await session.execute(text("REFRESH MATERIALIZED VIEW CONCURRENTLY search_name"))


async def run_sync(
    *,
    competitions: list[CompetitionSeed] | None = None,
    teams: list[TeamSeed] | None = None,
    awarded: AwardedSeeds | None = None,
    players: PlayerSeeds | None = None,
    venues: dict[str, VenueSeed] | None = None,
    refresh_sources: bool = True,
    verify: bool = False,
    full: bool = False,
    reference: ResultsReference | None = None,
    wikipedia: RevisionClient | None = None,
    wikipedia_qids: TitleQids | None = None,
    wikidata_names: Mapping[str, Sequence[str]] | None = None,
) -> SyncReport:
    """Sync every season of `competitions`; a failing season is logged and reported, not raised.

    A season whose fingerprint matches its last successful sync is skipped, unless `full`.
    With `verify`, the seasons that synced or were unchanged and name a reference are then
    verified against it (`reference` defaults to English Wikipedia), each only when something
    it depends on changed, unless `full`. Verification never fails the run.
    Seasons sourced from Wikipedia read their pinned revisions through `wikipedia` (default: English
    Wikipedia, opened only when a revision isn't cached yet), and the QIDs of the titles they link
    from `wikipedia_qids` (default: `seeds/wikipedia_qids.yaml`), and their items' names from
    `wikidata_names` (default: `seeds/wikidata_names.yaml`).
    """
    settings = get_settings()
    competitions = competitions if competitions is not None else load_competitions()
    teams = teams if teams is not None else load_teams()
    awarded = awarded if awarded is not None else load_awarded()
    players = players if players is not None else load_players()
    venues = venues if venues is not None else load_venues()
    title_qids = wikipedia_qids if wikipedia_qids is not None else load_title_qids()
    item_names = wikidata_names if wikidata_names is not None else load_item_names()
    sources = settings.sources_dir
    check_team_keys(teams, title_qids)
    await check_schema()
    report = SyncReport()
    async with run_lock(), AsyncExitStack() as stack:
        if wikipedia is None:
            wikipedia = Wikis(stack, settings.wikipedia_rest, settings.wikipedia_api)
        wiki_seasons = WikipediaSeasons(
            RevisionStore(sources / "wikipedia", wikipedia, title_qids, team_keys(teams)), seeded_qids(teams), item_names
        )
        if refresh_sources:
            ensure_sources(sources, competitions)

        maker = get_sessionmaker()
        async with maker() as session, session.begin():
            for comp_seed in competitions:
                await upsert_competition(session, comp_seed)
            await sync_teams(session, teams)
            stored = await stored_checks(session)
        if settings.wikidata_enabled:
            await verify_wikidata(competitions, teams)
        teams_fp = teams_fingerprint(teams)
        targets: list[tuple[CompetitionSeed, SeasonSource]] = []
        for comp_seed in competitions:
            for src in comp_seed.seasons:
                # One transaction per competition-season: a bad file leaves no partial writes.
                try:
                    fingerprint = season_fingerprint(
                        comp_seed,
                        src,
                        teams_fp,
                        sources,
                        # The season's seed entries: awarded.yaml, and players.yaml `names` (which change its links).
                        [
                            *awarded.season_entries(comp_seed.wikidata, src.label),
                            *players.names_for(comp_seed.wikidata, src.label),
                            # A box league names its venues from the venue seed (eredivisie-venues-and-red-cards D2).
                            *([VenueSeeds(venues)] if src.wikipedia_layout == "boxes" else []),
                        ],
                    )
                    last = stored.get((comp_seed.wikidata, src.label))
                    # The titles its pinned revisions linked last time, as the seed resolves them now (D3).
                    if (
                        not full
                        and last is not None
                        and last.linked_titles is not None
                        and last.source_fingerprint == with_titles(fingerprint, title_qids.qids_of(last.linked_titles), item_names)
                    ):
                        log.info("%s %s: unchanged, %d matches", comp_seed.name, src.label, last.matches)
                        report.unchanged.append((comp_seed, src))
                        targets.append((comp_seed, src))
                        continue
                    async with maker() as session, session.begin():
                        count = await sync_season(session, comp_seed, src, sources, awarded, wiki_seasons, players, venues)
                        synced_id = await season_id(session, comp_seed, src)
                        assert synced_id is not None
                        linked = wiki_seasons.store.linked_titles(season_pins(src))
                        synced_fp = with_titles(fingerprint, title_qids.qids_of(linked), item_names)
                        await record_sync(session, synced_id, synced_fp, datetime.now(UTC), linked)
                except Exception as exc:  # noqa: BLE001 — one bad season must not block the rest
                    log.error("%s %s: FAILED: %s", comp_seed.name, src.label, exc)
                    report.failed.append((comp_seed, src, exc))
                    continue
                log.info("%s %s: %d matches", comp_seed.name, src.label, count)
                report.synced.append((comp_seed, src))
                targets.append((comp_seed, src))
        # People across every squad entry, whatever this run synced (players-as-persons D2).
        try:
            async with maker() as session, session.begin():
                # Line-up squad entries no club article named, by known people (club-squads-from-lineups D4).
                by_known = await annotate_lineup_entries(session)
                identity = await assign_people(session, players)
                # Goals no squad or QID links, by their scorer's name (link-scorers-by-name D1).
                by_name = await link_scorers_by_name(session)
        except IdentityError as exc:
            raise SyncError(f"person identity: {exc}") from exc
        log.info("line-up squad entries named by known people: %d", by_known)
        log.info(
            "people: %d (%d new, %d merged into others, %d squad entries moved)",
            identity.people, identity.created, identity.merged, identity.moved,
        )
        log.info(
            "scorers by name: %d goals, %d linked, %d respelled, %d to %d people of names alone, %d changed",
            by_name.goals, by_name.linked, by_name.respelled, by_name.named_goals, by_name.named_people, by_name.changed,
        )
        async with maker() as session, session.begin():
            await refresh_search(session)
        if verify and settings.wikipedia_enabled:
            changed = None if full else {(c.wikidata, s.label) for c, s in report.synced}
            if reference is not None:
                await verify_seasons(targets, reference, changed=changed)
            else:
                async with WikipediaClient(rest=settings.wikipedia_rest, api=settings.wikipedia_api) as wiki:
                    await verify_seasons(targets, wiki, changed=changed)
            await verify_pinned_events(targets, wiki_seasons.store)
    return report


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m football_api.sync", description="Reconcile sources into the database.")
    parser.add_argument(
        "--competition", action="append", default=[], metavar="QID",
        help="sync only this competition (Wikidata QID); repeatable. Default: all",
    )
    parser.add_argument("--verify", action="store_true", help="verify synced seasons that have a reference")
    parser.add_argument(
        "--full", action="store_true", help="re-sync and re-verify every season, even those whose inputs are unchanged"
    )
    parser.add_argument("--no-refresh", action="store_true", help="use the existing source checkouts as they are")
    return parser.parse_args(argv)


async def _main(args: argparse.Namespace) -> int:
    try:
        competitions = select_competitions(load_competitions(), args.competition)
    except UnknownCompetitionError as exc:
        log.error("%s", exc)
        return 2
    try:
        report = await run_sync(
            competitions=competitions, refresh_sources=not args.no_refresh, verify=args.verify, full=args.full
        )
    except SchemaNotMigratedError as exc:
        log.error("%s", exc)
        return 3
    except SyncInProgressError as exc:
        log.error("%s", exc)
        return 4
    except SyncError as exc:
        log.error("sync failed: %s", exc)
        return 1
    finally:
        await get_engine().dispose()
    if report.failed:
        log.error("%d season(s) failed: %s", len(report.failed), ", ".join(f"{c.name} {s.label}" for c, s, _ in report.failed))
        return 1
    return 0


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    sys.exit(asyncio.run(_main(parse_args(argv))))


if __name__ == "__main__":
    main()


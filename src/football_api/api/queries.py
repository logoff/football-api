"""Reads shared by the REST and GraphQL APIs: filters, ordering, keyset paging and derived values.

Functions return ORM rows; each API turns them into its own response shapes, so both list the
same items in the same order and page them with the same cursors.
"""

import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import ColumnElement, DateTime, Select, case, exists, func, literal_column, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from football_api.api.errors import ApiError
from football_api.api.pagination import apply_keyset, encode_cursor
from football_api.domain.enums import (
    License,
    Publisher,
    CompetitionFormat,
    Coverage,
    PlayersCoverage,
    ScorersCoverage,
    SearchKind,
    DecidedBy,
    MatchStatus,
    EntityType,
    LineupRole,
    Side,
    Stage,
    TeamKind,
    VerificationAspect,
    VerificationReference,
    VerificationStatus,
)
from football_api.infra.models import (
    Card,
    CoachTeamSeason,
    Competition,
    ExternalRef,
    Goal,
    LineupEntry,
    NO_KICKOFF,
    NO_KICKOFF_SQL,
    Match,
    MatchVerification,
    Person,
    PersonAlias,
    PlayerTeamSeason,
    Season,
    StandingVerification,
    Substitution,
    Team,
    TeamSeason,
    Venue,
)

type MatchRow = tuple[Match, Season]


@dataclass(frozen=True)
class Listing[R]:
    items: list[R]
    cursors: list[str]  # each item's own cursor: listing after it continues with the next item
    next_cursor: str | None  # the last item's cursor when more items follow


def _listing[R](rows: Sequence[R], limit: int, key: Callable[[R], Sequence[object]]) -> Listing[R]:
    items = list(rows[:limit])
    cursors = [encode_cursor(key(r)) for r in items]
    return Listing(items, cursors, cursors[-1] if len(rows) > limit else None)


# --- search ------------------------------------------------------------------------

SEARCH_DEFAULT_LIMIT = 10
SEARCH_MAX_LIMIT = 50
SEARCH_TERM_LENGTH = (2, 100)


@dataclass(frozen=True)
class SearchHit:
    kind: SearchKind
    id: uuid.UUID
    name: str
    matched_name: str
    score: float
    country: str | None
    seasons: int
    first_year: int | None
    last_year: int | None


# Each entity once, scored by its best name; then score, a whole name equal to `q`, seasons, name and id
# (name-search D3, D4; mcp-server D5).
_SEARCH = text("""
SELECT kind, entity_id, name, matched, score, country, seasons, first_year, last_year FROM (
    SELECT DISTINCT ON (kind, entity_id)
           kind, entity_id, name, matched, country, seasons, first_year, last_year,
           round(word_similarity(lower(public.unaccent(:q)), folded)::numeric, 2)::float AS score,
           folded = lower(public.unaccent(:q)) AS exact
    FROM search_name
    WHERE lower(public.unaccent(:q)) <% folded
      AND (CAST(:kinds AS text[]) IS NULL OR kind = ANY(CAST(:kinds AS text[])))
    ORDER BY kind, entity_id, score DESC, exact DESC, matched
) hit
ORDER BY score DESC, exact DESC, seasons DESC, name, entity_id
LIMIT :limit
""")


async def search(session: AsyncSession, q: str, *, kinds: set[SearchKind] | None, limit: int) -> list[SearchHit]:
    """Competitions, teams, players and coaches with a name close to `q`, the likeliest first (name-search D6)."""
    term = q.strip()
    shortest, longest = SEARCH_TERM_LENGTH
    if not shortest <= len(term) <= longest:
        code = "query_too_short" if len(term) < shortest else "query_too_long"
        raise ApiError(422, code, f"`q` needs {shortest} to {longest} characters", {"min_length": shortest, "max_length": longest})
    rows = await session.execute(_SEARCH, {"q": term, "kinds": sorted(kinds) if kinds else None, "limit": limit})
    return [
        SearchHit(SearchKind(r.kind), r.entity_id, r.name, r.matched, r.score, r.country, r.seasons, r.first_year, r.last_year)
        for r in rows
    ]


# --- catalog -----------------------------------------------------------------------


async def competitions(
    session: AsyncSession, *, format: CompetitionFormat | None, limit: int, cursor: str | None
) -> Listing[Competition]:
    stmt = select(Competition)
    if format:
        stmt = stmt.where(Competition.format == format)
    rows = (await session.scalars(apply_keyset(stmt, [Competition.name, Competition.id], limit, cursor))).all()
    return _listing(rows, limit, lambda c: (c.name, c.id))


async def seasons(
    session: AsyncSession, *, competition_id: uuid.UUID | None, limit: int, cursor: str | None
) -> Listing[Season]:
    stmt = select(Season)
    if competition_id:
        stmt = stmt.where(Season.competition_id == competition_id)
    rows = (await session.scalars(apply_keyset(stmt, [Season.id], limit, cursor))).all()
    return _listing(rows, limit, lambda s: (s.id,))


async def teams(
    session: AsyncSession,
    *,
    competition_id: uuid.UUID | None,
    season_id: uuid.UUID | None,
    kind: TeamKind | None,
    limit: int,
    cursor: str | None,
) -> Listing[Team]:
    stmt = select(Team)
    if kind:
        stmt = stmt.where(Team.kind == kind)
    if competition_id or season_id:
        participation = select(TeamSeason.team_id).join(Season, Season.id == TeamSeason.season_id)
        if competition_id:
            participation = participation.where(Season.competition_id == competition_id)
        if season_id:
            participation = participation.where(Season.id == season_id)
        stmt = stmt.where(Team.id.in_(participation))
    rows = (await session.scalars(apply_keyset(stmt, [Team.name, Team.id], limit, cursor))).all()
    return _listing(rows, limit, lambda t: (t.name, t.id))


async def team_seasons(session: AsyncSession, team_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[Season]]:
    """The seasons each team took part in, by season ID."""
    rows = await session.execute(
        select(TeamSeason.team_id, Season)
        .join(Season, Season.id == TeamSeason.season_id)
        .where(TeamSeason.team_id.in_(team_ids))
        .order_by(Season.id)
    )
    out: dict[uuid.UUID, list[Season]] = {}
    for team_id, season in rows:
        out.setdefault(team_id, []).append(season)
    return out


async def players(
    session: AsyncSession,
    *,
    team_id: uuid.UUID | None,
    season_id: uuid.UUID | None,
    competition_id: uuid.UUID | None,
    limit: int,
    cursor: str | None,
) -> Listing[Person]:
    # A player is a person with a squad entry; a coach who never played isn't one.
    membership = select(PlayerTeamSeason.player_id).join(Season, Season.id == PlayerTeamSeason.season_id)
    if team_id:
        membership = membership.where(PlayerTeamSeason.team_id == team_id)
    if season_id:
        membership = membership.where(PlayerTeamSeason.season_id == season_id)
    if competition_id:
        membership = membership.where(Season.competition_id == competition_id)
    stmt = select(Person).where(Person.id.in_(membership))
    rows = (await session.scalars(apply_keyset(stmt, [Person.display_name, Person.id], limit, cursor))).all()
    return _listing(rows, limit, lambda p: (p.display_name, p.id))


async def player_squads(
    session: AsyncSession, person_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, list[tuple[PlayerTeamSeason, Season]]]:
    """Each person's squad entries with their season, oldest first (season start, then label)."""
    rows = await session.execute(
        select(PlayerTeamSeason, Season)
        .join(Season, Season.id == PlayerTeamSeason.season_id)
        .where(PlayerTeamSeason.player_id.in_(person_ids))
        .order_by(Season.starts_on.asc().nulls_first(), Season.label, Season.id)
    )
    out: dict[uuid.UUID, list[tuple[PlayerTeamSeason, Season]]] = {}
    for entry, season in rows:
        out.setdefault(entry.player_id, []).append((entry, season))
    return out


async def coaches(
    session: AsyncSession,
    *,
    team_id: uuid.UUID | None,
    season_id: uuid.UUID | None,
    competition_id: uuid.UUID | None,
    limit: int,
    cursor: str | None,
) -> Listing[Person]:
    """People with a coaching entry, each once (wikipedia-squads-and-coaches D9)."""
    membership = select(CoachTeamSeason.person_id).join(Season, Season.id == CoachTeamSeason.season_id)
    if team_id:
        membership = membership.where(CoachTeamSeason.team_id == team_id)
    if season_id:
        membership = membership.where(CoachTeamSeason.season_id == season_id)
    if competition_id:
        membership = membership.where(Season.competition_id == competition_id)
    stmt = select(Person).where(Person.id.in_(membership))
    rows = (await session.scalars(apply_keyset(stmt, [Person.display_name, Person.id], limit, cursor))).all()
    return _listing(rows, limit, lambda p: (p.display_name, p.id))


async def coaching(
    session: AsyncSession, person_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, list[tuple[CoachTeamSeason, Season]]]:
    """Each person's coaching entries with their season, oldest first."""
    rows = await session.execute(
        select(CoachTeamSeason, Season)
        .join(Season, Season.id == CoachTeamSeason.season_id)
        .where(CoachTeamSeason.person_id.in_(person_ids))
        .order_by(Season.starts_on.asc().nulls_first(), Season.label, Season.id, CoachTeamSeason.ordinal)
    )
    out: dict[uuid.UUID, list[tuple[CoachTeamSeason, Season]]] = {}
    for entry, season in rows:
        out.setdefault(entry.person_id, []).append((entry, season))
    return out


async def person_qids(session: AsyncSession, person_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, str]:
    """Each person's Wikidata QID, where they have one."""
    rows = await session.execute(
        select(ExternalRef.entity_id, ExternalRef.source_id).where(
            ExternalRef.entity_type == EntityType.PLAYER,
            ExternalRef.source == "wikidata",
            ExternalRef.entity_id.in_(person_ids),
        )
    )
    return {person_id: qid for person_id, qid in rows}


async def coach_coverage(session: AsyncSession, season_id: uuid.UUID) -> Coverage:
    """A season's coaches: `full` when its squads article named them, `none` otherwise."""
    found = await session.scalar(select(CoachTeamSeason.person_id).where(CoachTeamSeason.season_id == season_id).limit(1))
    return Coverage.FULL if found else Coverage.NONE


async def person(session: AsyncSession, id: uuid.UUID) -> Person | None:
    """A person by UUID, or by a UUID merged into them (players-as-persons D4)."""
    found = await session.get(Person, id)
    if found is None:
        target = await session.scalar(select(PersonAlias.person_id).where(PersonAlias.alias_id == id))
        found = await session.get(Person, target) if target else None
    return found


async def scored(session: AsyncSession, person_id: uuid.UUID) -> bool:
    """Whether a goal names the person as its scorer."""
    return await session.scalar(select(exists().where(Goal.scorer_player_id == person_id))) or False


async def squad_coverage(session: AsyncSession, season_id: uuid.UUID) -> PlayersCoverage:
    """A team-season squad's coverage: the season's `players` coverage, `none` for an unknown season."""
    season = await session.get(Season, season_id)
    return season.players_coverage if season else PlayersCoverage.NONE


async def venues(session: AsyncSession, *, limit: int, cursor: str | None) -> Listing[Venue]:
    rows = (await session.scalars(apply_keyset(select(Venue), [Venue.name, Venue.id], limit, cursor))).all()
    return _listing(rows, limit, lambda v: (v.name, v.id))


async def standing_checks(
    session: AsyncSession, season_id: uuid.UUID
) -> dict[tuple[uuid.UUID, Stage, int, str], StandingVerification]:
    """Each standings row's check against the reference, by (team, stage, phase, group or "")."""
    rows = await session.scalars(
        select(StandingVerification).where(
            StandingVerification.season_id == season_id,
            StandingVerification.reference == VerificationReference.WIKIPEDIA,
        )
    )
    return {(v.team_id, v.stage, v.phase, v.group_name): v for v in rows}


# --- matches -----------------------------------------------------------------------


def _match_select() -> Select[Match, Season]:
    return select(Match, Season).join(Season, Season.id == Match.season_id)


@dataclass(frozen=True)
class MatchFilter:
    """The match filters of the match list, team records and scorer tallies (team-records-and-top-scorers D1)."""

    competition_id: uuid.UUID | None = None
    season_id: uuid.UUID | None = None
    team_id: uuid.UUID | None = None
    opponent_id: uuid.UUID | None = None
    stage: Stage | None = None
    from_: date | None = None
    to: date | None = None

    def apply[*T](self, stmt: Select[*T]) -> Select[*T]:
        """Narrow a select that joins `Season` to the filtered matches; undated matches fail `from` and `to`."""
        if self.opponent_id and not self.team_id:
            raise ApiError(422, "opponent_without_team", "`opponent_id` needs `team_id`", {})
        if self.competition_id:
            stmt = stmt.where(Season.competition_id == self.competition_id)
        if self.season_id:
            stmt = stmt.where(Match.season_id == self.season_id)
        if self.stage:
            stmt = stmt.where(Match.stage == self.stage)
        if self.team_id:
            stmt = stmt.where(or_(Match.home_team_id == self.team_id, Match.away_team_id == self.team_id))
        if self.opponent_id:
            stmt = stmt.where(or_(Match.home_team_id == self.opponent_id, Match.away_team_id == self.opponent_id))
        if self.from_:
            stmt = stmt.where(Match.kickoff_utc >= datetime.combine(self.from_, time(0), tzinfo=UTC))
        if self.to:
            stmt = stmt.where(Match.kickoff_utc < datetime.combine(self.to + timedelta(days=1), time(0), tzinfo=UTC))
        return stmt


async def matches(
    session: AsyncSession,
    *,
    competition_id: uuid.UUID | None = None,
    season_id: uuid.UUID | None = None,
    team_id: uuid.UUID | None = None,
    opponent_id: uuid.UUID | None = None,
    stage: Stage | None = None,
    from_: date | None = None,
    to: date | None = None,
    verification: VerificationStatus | None = None,
    events_verification: VerificationStatus | None = None,
    goals_verification: VerificationStatus | None = None,
    limit: int,
    cursor: str | None,
) -> Listing[MatchRow]:
    where = MatchFilter(competition_id, season_id, team_id, opponent_id, stage, from_, to)
    stmt = where.apply(_match_select())
    for aspect, status in (
        (VerificationAspect.RESULT, verification),
        (VerificationAspect.EVENTS, events_verification),
        (VerificationAspect.GOALS, goals_verification),
    ):
        if status:
            stmt = stmt.where(
                exists().where(
                    MatchVerification.match_id == Match.id,
                    MatchVerification.reference == VerificationReference.WIKIPEDIA,
                    MatchVerification.aspect == aspect,
                    MatchVerification.status == status,
                )
            )
    # Matches without a date sort last (la-liga-history-from-wikipedia D2); `from`/`to` leave them out.
    kickoff = func.coalesce(Match.kickoff_utc, literal_column(NO_KICKOFF_SQL, DateTime(timezone=True)))
    rows = (await session.execute(apply_keyset(stmt, [kickoff, Match.id], limit, cursor))).all()
    return _listing(rows, limit, lambda r: (r[0].kickoff_utc or NO_KICKOFF, r[0].id))


# --- records -----------------------------------------------------------------------


@dataclass(frozen=True)
class RecordLine:
    played: int = 0
    won: int = 0
    drawn: int = 0
    lost: int = 0
    goals_for: int = 0
    goals_against: int = 0
    won_on_penalties: int = 0
    lost_on_penalties: int = 0
    awarded: int = 0

    def __add__(self, other: "RecordLine") -> "RecordLine":
        return RecordLine(*(a + b for a, b in zip(vars(self).values(), vars(other).values(), strict=True)))


@dataclass(frozen=True)
class TeamRecord:
    total: RecordLine
    home: RecordLine
    away: RecordLine
    first_kickoff: datetime | None
    last_kickoff: datetime | None
    seasons: int


async def team_record(session: AsyncSession, team_id: uuid.UUID, where: MatchFilter) -> TeamRecord:
    """A team's completed matches with a score, totalled at home and away (team-records-and-top-scorers D2)."""
    home = Match.home_team_id == team_id
    gf = case((home, Match.home_score), else_=Match.away_score)
    ga = case((home, Match.away_score), else_=Match.home_score)
    pf = case((home, Match.home_pens), else_=Match.away_pens)
    pa = case((home, Match.away_pens), else_=Match.home_pens)
    shootout = Match.decided_by == DecidedBy.PENALTIES

    def count(*conditions: ColumnElement[bool] | InstrumentedAttribute[bool]) -> ColumnElement[int]:
        return func.count().filter(*conditions) if conditions else func.count()

    stmt = where.apply(
        select(
            home.label("home"),
            count(), count(gf > ga), count(gf == ga), count(gf < ga),
            func.coalesce(func.sum(gf), 0), func.coalesce(func.sum(ga), 0),
            count(shootout, pf > pa), count(shootout, pf < pa), count(Match.awarded),
            func.min(Match.kickoff_utc), func.max(Match.kickoff_utc), func.array_agg(Match.season_id.distinct()),
        )
        .join(Season, Season.id == Match.season_id)
        .where(
            or_(Match.home_team_id == team_id, Match.away_team_id == team_id),
            Match.status == MatchStatus.COMPLETED,
            Match.home_score.is_not(None),
            Match.away_score.is_not(None),
        )
        .group_by(home)
    )
    lines = {True: RecordLine(), False: RecordLine()}
    kickoffs: list[datetime] = []
    seasons: set[uuid.UUID] = set()
    for row in await session.execute(stmt):
        is_home, played, won, drawn, lost, gf_sum, ga_sum, won_pens, lost_pens, awarded, first, last, season_ids = row
        lines[is_home] = RecordLine(played, won, drawn, lost, int(gf_sum), int(ga_sum), won_pens, lost_pens, awarded)
        kickoffs += [k for k in (first, last) if k is not None]
        seasons |= set(season_ids)
    return TeamRecord(
        total=lines[True] + lines[False], home=lines[True], away=lines[False],
        first_kickoff=min(kickoffs, default=None), last_kickoff=max(kickoffs, default=None), seasons=len(seasons),
    )


SCORERS_DEFAULT_LIMIT = 20
SCORERS_MAX_LIMIT = 200


@dataclass(frozen=True)
class Scorer:
    player_id: uuid.UUID | None
    name: str
    team_ids: list[uuid.UUID]
    goals: int
    penalties: int
    matches: int


@dataclass(frozen=True)
class ScorerTally:
    scorers: list[Scorer]
    seasons: int
    seasons_with_scorers: int
    seasons_with_partial_scorers: int


async def scorers(
    session: AsyncSession, where: MatchFilter, *, player_id: uuid.UUID | None, limit: int
) -> ScorerTally:
    """Scorers ranked by goals: a linked player across teams, else a name for a team (team-records-and-top-scorers D3).

    `where.team_id` selects the goals scored for that team; coverage counts the seasons of the matches it involves (D4).
    """
    scored_for = case((Goal.side == Side.HOME, Match.home_team_id), else_=Match.away_team_id)
    unlinked = Goal.scorer_player_id.is_(None)
    name_key = case((unlinked, Goal.scorer_name))
    team_key = case((unlinked, scored_for))
    goals = func.count().label("goals")
    penalties = func.count().filter(Goal.is_penalty).label("penalties")
    name = func.coalesce(func.min(Person.display_name), func.min(Goal.scorer_name)).label("name")
    team_filter = MatchFilter(**{**vars(where), "team_id": None, "opponent_id": None})
    stmt = team_filter.apply(
        select(
            Goal.scorer_player_id, name, func.array_agg(scored_for.distinct()), goals, penalties,
            func.count(Goal.match_id.distinct()),
        )
        .join(Match, Match.id == Goal.match_id)
        .join(Season, Season.id == Match.season_id)
        .outerjoin(Person, Person.id == Goal.scorer_player_id)
        .where(
            Match.status == MatchStatus.COMPLETED,
            Goal.is_own_goal.is_(False),
            or_(Goal.scorer_player_id.is_not(None), Goal.scorer_name.is_not(None)),
        )
        .group_by(Goal.scorer_player_id, name_key, team_key)
        .order_by(goals.desc(), penalties, name, Goal.scorer_player_id, team_key)
        .limit(limit)
    )
    if where.team_id:
        stmt = stmt.where(scored_for == where.team_id)
        if where.opponent_id:
            stmt = stmt.where(or_(Match.home_team_id == where.opponent_id, Match.away_team_id == where.opponent_id))
    elif where.opponent_id:
        raise ApiError(422, "opponent_without_team", "`opponent_id` needs `team_id`", {})
    if player_id:
        stmt = stmt.where(Goal.scorer_player_id == player_id)
    rows = (await session.execute(stmt)).all()
    coverage = where.apply(
        select(
            func.count(Season.id.distinct()),
            func.count(Season.id.distinct()).filter(Season.scorers_coverage == ScorersCoverage.FULL),
            func.count(Season.id.distinct()).filter(Season.scorers_coverage == ScorersCoverage.PARTIAL),
        )
        .select_from(Match)
        .join(Season, Season.id == Match.season_id)
        .where(Match.status == MatchStatus.COMPLETED)
    )
    seasons, with_scorers, partial = (await session.execute(coverage)).one()
    return ScorerTally(
        scorers=[Scorer(r[0], r[1], sorted(r[2]), r[3], r[4], r[5]) for r in rows],
        seasons=seasons, seasons_with_scorers=with_scorers, seasons_with_partial_scorers=partial,
    )


async def match(session: AsyncSession, id: uuid.UUID) -> MatchRow | None:
    return (await session.execute(_match_select().where(Match.id == id))).first()


async def verifications(
    session: AsyncSession, match_ids: Sequence[uuid.UUID]
) -> dict[tuple[uuid.UUID, VerificationAspect], MatchVerification]:
    """Each match's result, events and goals checks against the reference, by (match, aspect)."""
    rows = await session.scalars(
        select(MatchVerification).where(
            MatchVerification.match_id.in_(match_ids),
            MatchVerification.reference == VerificationReference.WIKIPEDIA,
        )
    )
    return {(v.match_id, v.aspect): v for v in rows}


async def goals(session: AsyncSession, match_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[tuple[Goal, str | None]]]:
    """Each match's goals in source order, with the resolved scorer's display name."""
    rows = await session.execute(
        select(Goal, Person.display_name)
        .outerjoin(Person, Person.id == Goal.scorer_player_id)
        .where(Goal.match_id.in_(match_ids))
        .order_by(Goal.match_id, Goal.ordinal)
    )
    out: dict[uuid.UUID, list[tuple[Goal, str | None]]] = {}
    for goal, name in rows:
        out.setdefault(goal.match_id, []).append((goal, name))
    return out


def formation(entries: Sequence[LineupEntry]) -> str | None:
    """Starters per source line group after the first (the goalkeeper), joined by `-`; null for one group."""
    lines = [e.line_index for e in entries if e.role is LineupRole.STARTER and e.line_index is not None]
    if not lines or max(lines) < 2:
        return None
    return "-".join(str(lines.count(i)) for i in range(2, max(lines) + 1))


async def lineup_entries(
    session: AsyncSession, match_ids: Sequence[uuid.UUID]
) -> dict[tuple[uuid.UUID, Side], list[LineupEntry]]:
    """Each match side's line-up in source order: starters, then the substitutes who came on."""
    rows = await session.scalars(
        select(LineupEntry).where(LineupEntry.match_id.in_(match_ids)).order_by(LineupEntry.side, LineupEntry.ordinal)
    )
    out: dict[tuple[uuid.UUID, Side], list[LineupEntry]] = {}
    for e in rows:
        out.setdefault((e.match_id, e.side), []).append(e)
    return out


def _when(row: Substitution | Card) -> tuple[int, int, bool, int]:
    return row.minute, row.added_minute or 0, row.side is Side.AWAY, row.ordinal


async def substitutions(session: AsyncSession, match_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[Substitution]]:
    """Each match's substitutions by minute, then home before away, then source order."""
    rows = await session.scalars(select(Substitution).where(Substitution.match_id.in_(match_ids)))
    out: dict[uuid.UUID, list[Substitution]] = {}
    for s in sorted(rows, key=_when):
        out.setdefault(s.match_id, []).append(s)
    return out


async def cards(session: AsyncSession, match_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, list[Card]]:
    """Each match's cards by minute, then home before away, then source order."""
    rows = await session.scalars(select(Card).where(Card.match_id.in_(match_ids)))
    out: dict[uuid.UUID, list[Card]] = {}
    for c in sorted(rows, key=_when):
        out.setdefault(c.match_id, []).append(c)
    return out


# --- lookups by ID -----------------------------------------------------------------


async def by_id[M: (Competition, Season, Team, Person, Venue)](
    session: AsyncSession, model: type[M], ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, M]:
    if not ids:
        return {}
    return {row.id: row for row in await session.scalars(select(model).where(model.id.in_(ids)))}


def match_license(match: Match, season: Season) -> License:
    """The match's season's license, or CC BY-SA when its goals came from Wikipedia match boxes
    (fill-goals-from-match-boxes D5) or its events from Wikipedia templates (lineups-from-german-wikipedia D5)."""
    if Publisher.WIKIPEDIA in (match.goals_source, match.events_source):
        return License.CC_BY_SA
    return License(season.source["license"])

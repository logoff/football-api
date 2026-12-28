"""Schema types, built from ORM rows (design D3). Field meanings follow the REST models in `api/schemas.py`."""

import enum
import uuid
from datetime import date, datetime
from typing import Annotated, Self

import strawberry
from strawberry import Info

from football_api.api import queries
from football_api.api.errors import undated_season
from football_api.api.graphql.connection import Connection, PageInfo, connection, edges_of, page_size
from football_api.api.graphql.context import Context
from football_api.domain.enums import (
    CardKind,
    CoachRole,
    CompetitionFormat,
    CompetitionScope,
    CardCoverage,
    PlayersCoverage,
    ScorersCoverage,
    Coverage,
    DecidedBy,
    LineupRole,
    MatchStatus,
    Played,
    SearchKind,
    SeasonStatus,
    Side,
    Stage,
    TeamKind,
    VerificationAspect,
    VerificationReference,
    VerificationStatus,
)
from football_api.infra import models as m
from football_api.season_tables import UndatedSeasonError, season_tables

for _enum in (CardKind, CoachRole, CompetitionFormat, CompetitionScope, DecidedBy, LineupRole, MatchStatus, Played, SeasonStatus, Side, Stage, TeamKind, VerificationStatus):
    strawberry.enum(_enum)

# Maps `datetime` in the schema (`StrawberryConfig.scalar_map`): REST's `Z` format.
UTC_DATETIME = strawberry.scalar(
    name="DateTime",
    description="UTC timestamp, ISO 8601 with a `Z` suffix",
    serialize=lambda v: v.strftime("%Y-%m-%dT%H:%M:%SZ"),
    parse_value=lambda v: datetime.fromisoformat(v),
)


# REST writes these two in lower case; GraphQL enum values follow REST (graphql-api spec, Parity with REST).
@strawberry.enum(name="Coverage", description="`partial`: some of the season's played matches have it, not all")
class CoverageValue(enum.Enum):
    FULL = strawberry.enum_value(Coverage.FULL.value, name="full")
    PARTIAL = strawberry.enum_value(Coverage.PARTIAL.value, name="partial")
    NONE = strawberry.enum_value(Coverage.NONE.value, name="none")


@strawberry.enum(name="VerificationReference")
class ReferenceValue(enum.Enum):
    WIKIPEDIA = strawberry.enum_value(VerificationReference.WIKIPEDIA.value, name="wikipedia")


@strawberry.enum(name="PlayersCoverage", description="`appeared`: the squads are the players who appeared in the season's matches")
class PlayersCoverageValue(enum.Enum):
    FULL = strawberry.enum_value(PlayersCoverage.FULL.value, name="full")
    APPEARED = strawberry.enum_value(PlayersCoverage.APPEARED.value, name="appeared")
    NONE = strawberry.enum_value(PlayersCoverage.NONE.value, name="none")


@strawberry.enum(name="ScorersCoverage", description="`partial`: some matches' goals don't add up to their score")
class ScorersCoverageValue(enum.Enum):
    FULL = strawberry.enum_value(ScorersCoverage.FULL.value, name="full")
    PARTIAL = strawberry.enum_value(ScorersCoverage.PARTIAL.value, name="partial")
    NONE = strawberry.enum_value(ScorersCoverage.NONE.value, name="none")


@strawberry.enum(
    name="CardCoverage",
    description="`partial`: some matches' cards, or some cards of them; `dismissals`: only sendings-off, each with the "
    "booking before a second yellow",
)
class CardCoverageValue(enum.Enum):
    FULL = strawberry.enum_value(CardCoverage.FULL.value, name="full")
    PARTIAL = strawberry.enum_value(CardCoverage.PARTIAL.value, name="partial")
    DISMISSALS = strawberry.enum_value(CardCoverage.DISMISSALS.value, name="dismissals")
    NONE = strawberry.enum_value(CardCoverage.NONE.value, name="none")


@strawberry.enum(name="SearchKind")
class SearchKindValue(enum.Enum):
    COMPETITION = strawberry.enum_value(SearchKind.COMPETITION.value, name="competition")
    TEAM = strawberry.enum_value(SearchKind.TEAM.value, name="team")
    PLAYER = strawberry.enum_value(SearchKind.PLAYER.value, name="player")
    COACH = strawberry.enum_value(SearchKind.COACH.value, name="coach")


def _coverage(value: Coverage) -> CoverageValue:
    return CoverageValue(value.value)


def _players_coverage(value: PlayersCoverage) -> PlayersCoverageValue:
    return PlayersCoverageValue(value.value)


def _scorers_coverage(value: ScorersCoverage) -> ScorersCoverageValue:
    return ScorersCoverageValue(value.value)


def _card_coverage(value: CardCoverage) -> CardCoverageValue:
    return CardCoverageValue(value.value)


type GInfo = Info[Context, None]


# --- catalog -----------------------------------------------------------------------


@strawberry.type
class Competition:
    id: uuid.UUID
    name: str
    country: str | None
    team_kind: TeamKind
    scope: CompetitionScope
    format: CompetitionFormat

    @classmethod
    def of(cls, c: m.Competition) -> Self:
        return cls(id=c.id, name=c.name, country=c.country, team_kind=c.team_kind, scope=c.scope, format=c.format)

    @strawberry.field
    async def seasons(self, info: GInfo, first: int | None = None, after: str | None = None) -> Connection["Season"] | None:
        async with info.context.db() as s:
            listing = await queries.seasons(s, competition_id=self.id, limit=page_size(first), cursor=after)
        return connection(listing, Season.of)


@strawberry.type
class SeasonCoverage:
    scorers: ScorersCoverageValue
    players: PlayersCoverageValue
    lineups: CoverageValue
    substitutions: CoverageValue
    cards: CardCoverageValue


# Publisher and license are strings, not enums: SPDX identifiers (`CC0-1.0`) aren't valid GraphQL enum values.
@strawberry.type
class SourcePage:
    title: str
    url: str


@strawberry.type
class AlsoSource:
    part: str = strawberry.field(description="`scorers`, `players` or `lineups`")
    publisher: str
    license: str
    pages: list[SourcePage]


@strawberry.type
class SeasonSource:
    publisher: str
    license: str
    pages: list[SourcePage]
    also: list[AlsoSource] = strawberry.field(description="Other sources parts of the season come from")


@strawberry.type
class Season:
    id: uuid.UUID
    competition_id: uuid.UUID
    label: str
    starts_on: date | None
    ends_on: date | None
    status: SeasonStatus
    coverage: SeasonCoverage
    source: SeasonSource
    row: strawberry.Private[m.Season]

    @classmethod
    def of(cls, s: m.Season) -> Self:
        return cls(
            id=s.id,
            competition_id=s.competition_id,
            label=s.label,
            starts_on=s.starts_on,
            ends_on=s.ends_on,
            status=s.status,
            coverage=SeasonCoverage(
                scorers=_scorers_coverage(s.scorers_coverage),
                players=_players_coverage(s.players_coverage),
                lineups=_coverage(s.lineups_coverage),
                substitutions=_coverage(s.substitutions_coverage),
                cards=_card_coverage(s.cards_coverage),
            ),
            source=SeasonSource(
                publisher=s.source["publisher"],
                license=s.source["license"],
                pages=[SourcePage(title=p["title"], url=p["url"]) for p in s.source["pages"]],
                also=[
                    AlsoSource(
                        part=a["part"], publisher=a["publisher"], license=a["license"],
                        pages=[SourcePage(title=p["title"], url=p["url"]) for p in a["pages"]],
                    )
                    for a in s.source.get("also", [])
                ],
            ),
            row=s,
        )

    @strawberry.field
    async def competition(self, info: GInfo) -> Competition | None:
        c = await info.context.loaders.competition.load(self.competition_id)
        return Competition.of(c) if c else None

    @strawberry.field
    async def teams(
        self, info: GInfo, kind: TeamKind | None = None, first: int | None = None, after: str | None = None
    ) -> Connection["Team"] | None:
        async with info.context.db() as s:
            listing = await queries.teams(
                s, competition_id=None, season_id=self.id, kind=kind, limit=page_size(first), cursor=after
            )
        return connection(listing, Team.of)

    @strawberry.field
    async def matches(
        self,
        info: GInfo,
        team_id: uuid.UUID | None = None,
        stage: Stage | None = None,
        from_: Annotated[date | None, strawberry.argument(name="from")] = None,
        to: date | None = None,
        verification: VerificationStatus | None = None,
        events_verification: VerificationStatus | None = None,
        goals_verification: VerificationStatus | None = None,
        first: int | None = None,
        after: str | None = None,
    ) -> Connection["Match"] | None:
        async with info.context.db() as s:
            listing = await queries.matches(
                s,
                season_id=self.id,
                team_id=team_id,
                stage=stage,
                from_=from_,
                to=to,
                verification=verification,
                events_verification=events_verification,
                goals_verification=goals_verification,
                limit=page_size(first),
                cursor=after,
            )
        return connection(listing, Match.of)

    @strawberry.field(description="The season's coaches, from its Wikipedia squads article; with `teamId`, one team's")
    async def coaches(
        self, info: GInfo, team_id: uuid.UUID | None = None, first: int | None = None, after: str | None = None
    ) -> "CoachConnection | None":
        return await _coaches(info, team_id=team_id, season_id=self.id, competition_id=None, first=first, after=after)

    @strawberry.field(description="Tables computed from the season's results; `asOf` in the season's time zone")
    async def standings(self, info: GInfo, as_of: date | None = None) -> "Standings":
        async with info.context.db() as s:
            try:
                tables = await season_tables(s, self.row, as_of)
            except UndatedSeasonError as exc:
                raise undated_season(exc) from exc
            checks = {} if as_of is not None else await queries.standing_checks(s, self.id)
        return Standings(
            season_id=self.id,
            as_of=as_of,
            tables=[
                StandingTable(
                    stage=t.key.stage,
                    phase=t.key.phase,
                    group=t.key.group,
                    status=t.status,
                    rows=[
                        StandingRow(
                            position=r.position,
                            team_id=r.team,
                            played=r.played,
                            won=r.won,
                            drawn=r.drawn,
                            lost=r.lost,
                            goals_for=r.goals_for,
                            goals_against=r.goals_against,
                            goal_difference=r.goal_difference,
                            points=r.points,
                            adjustments=[
                                StandingAdjustment(points=a.points, reason=a.reason, source=a.source)
                                for a in t.adjustments.get(r.team, [])
                            ],
                            tied=r.tied,
                            verification=Verification.of(checks.get((r.team, t.key.stage, t.key.phase, t.key.group or "")))
                            if t.status == "final"
                            else None,
                        )
                        for r in t.rows
                    ],
                )
                for t in tables
            ],
        )


@strawberry.type
class Team:
    id: uuid.UUID
    name: str
    country: str | None
    kind: TeamKind

    @classmethod
    def of(cls, t: m.Team) -> Self:
        return cls(id=t.id, name=t.name, country=t.country, kind=t.kind)

    @strawberry.field(description="The seasons the team took part in")
    async def seasons(self, info: GInfo) -> list[Season]:
        return [Season.of(s) for s in await info.context.loaders.team_seasons.load(self.id)]

    @strawberry.field(description="Squad players; with `seasonId`, that season's squad and its coverage")
    async def players(
        self, info: GInfo, season_id: uuid.UUID | None = None, first: int | None = None, after: str | None = None
    ) -> "PlayerConnection | None":
        return await _players(info, team_id=self.id, season_id=season_id, competition_id=None, first=first, after=after)

    @strawberry.field(
        description="Played, won, drawn and lost over the team's completed matches with a score, as "
        "`/v1/teams/{id}/record`; `opponentId` makes it a head-to-head"
    )
    async def record(
        self,
        info: GInfo,
        opponent_id: uuid.UUID | None = None,
        competition_id: uuid.UUID | None = None,
        season_id: uuid.UUID | None = None,
        stage: Stage | None = None,
        from_: Annotated[date | None, strawberry.argument(name="from", description="Kickoff on or after this UTC date")] = None,
        to: Annotated[date | None, strawberry.argument(description="Kickoff on or before this UTC date")] = None,
    ) -> "TeamRecord":
        where = queries.MatchFilter(competition_id, season_id, self.id, opponent_id, stage, from_, to)
        async with info.context.db() as s:
            return TeamRecord.of(await queries.team_record(s, self.id, where))


@strawberry.type(description="One team-season of a player, as that squad lists them")
class PlayerSquad:
    team_id: strawberry.Private[uuid.UUID]
    season_id: strawberry.Private[uuid.UUID]
    listed_name: str = strawberry.field(description="The name as this squad's source writes it")
    shirt_number: int | None
    position: str | None
    nationality: str | None = strawberry.field(description="For a national team, its country")
    wikipedia_name: str | None = strawberry.field(description="The name as the season's Wikipedia squads article writes it")

    @strawberry.field
    async def team(self, info: GInfo) -> "Team":
        t = await info.context.loaders.team.load(self.team_id)
        assert t is not None
        return Team.of(t)

    @strawberry.field
    async def season(self, info: GInfo) -> "Season":
        s = await info.context.loaders.season.load(self.season_id)
        assert s is not None
        return Season.of(s)


@strawberry.type
class Player:
    id: uuid.UUID
    display_name: str
    full_name: str | None
    given_name: str | None
    family_name: str | None
    birth_year: int | None
    dob: date | None
    nationality: str | None
    position: str | None

    @classmethod
    def of(cls, p: m.Person) -> Self:
        return cls(
            id=p.id,
            display_name=p.display_name,
            full_name=p.full_name,
            given_name=p.given_name,
            family_name=p.family_name,
            birth_year=p.birth_year,
            dob=p.dob,
            nationality=p.nationality,
            position=p.position,
        )

    @strawberry.field(description="Every team-season the player was in, oldest first")
    async def squads(self, info: GInfo) -> list[PlayerSquad]:
        return [
            PlayerSquad(
                team_id=e.team_id,
                season_id=e.season_id,
                listed_name=e.listed_name,
                shirt_number=e.shirt_number,
                position=e.position,
                nationality=e.nationality,
                wikipedia_name=e.wikipedia_name,
            )
            for e, _ in await info.context.loaders.player_squads.load(self.id)
        ]

    @strawberry.field(description="The person's Wikidata QID")
    async def wikidata_id(self, info: GInfo) -> str | None:
        return await info.context.loaders.person_qid.load(self.id)

    @strawberry.field(description="The same person as a coach; null when they never coached")
    async def coach(self, info: GInfo) -> "Coach | None":
        return await _coach(info, self.id)


@strawberry.type(description="One team-season a coach led, as the season's Wikipedia squads article names them")
class CoachingEntry:
    team_id: strawberry.Private[uuid.UUID]
    season_id: strawberry.Private[uuid.UUID]
    role: CoachRole
    listed_name: str = strawberry.field(description="The name as the squads article writes it")

    @strawberry.field
    async def team(self, info: GInfo) -> "Team":
        t = await info.context.loaders.team.load(self.team_id)
        assert t is not None
        return Team.of(t)

    @strawberry.field
    async def season(self, info: GInfo) -> "Season":
        s = await info.context.loaders.season.load(self.season_id)
        assert s is not None
        return Season.of(s)


@strawberry.type
class Coach:
    id: uuid.UUID = strawberry.field(description="The same UUID as the person's player record, for a coach who played")
    display_name: str
    dob: date | None = strawberry.field(description="Known only for a coach who also played")

    @classmethod
    def of(cls, p: m.Person) -> Self:
        return cls(id=p.id, display_name=p.display_name, dob=p.dob)

    @strawberry.field(description="Every team-season coached, oldest first")
    async def coaching(self, info: GInfo) -> list[CoachingEntry]:
        return [
            CoachingEntry(team_id=e.team_id, season_id=e.season_id, role=e.role, listed_name=e.listed_name)
            for e, _ in await info.context.loaders.coaching.load(self.id)
        ]

    @strawberry.field(description="The person's Wikidata QID")
    async def wikidata_id(self, info: GInfo) -> str | None:
        return await info.context.loaders.person_qid.load(self.id)

    @strawberry.field(description="The same person as a player; null when they never played")
    async def player(self, info: GInfo) -> Player | None:
        if not await info.context.loaders.player_squads.load(self.id):
            return None
        p = await info.context.loaders.player.load(self.id)
        return Player.of(p) if p else None


async def _coach(info: GInfo, person_id: uuid.UUID) -> Coach | None:
    if not await info.context.loaders.coaching.load(person_id):
        return None
    p = await info.context.loaders.player.load(person_id)
    return Coach.of(p) if p else None


@strawberry.type
class CoachCoverage:
    coaches: CoverageValue


@strawberry.type
class CoachConnection:
    edges: list["CoachEdge"]
    page_info: PageInfo
    coverage: CoachCoverage | None = strawberry.field(description="Present when filtering by team and season")


@strawberry.type
class CoachEdge:
    cursor: str
    node: Coach


async def _coaches(
    info: GInfo,
    *,
    team_id: uuid.UUID | None,
    season_id: uuid.UUID | None,
    competition_id: uuid.UUID | None,
    first: int | None,
    after: str | None,
) -> CoachConnection:
    async with info.context.db() as s:
        listing = await queries.coaches(
            s, team_id=team_id, season_id=season_id, competition_id=competition_id, limit=page_size(first), cursor=after
        )
        coverage = (
            CoachCoverage(coaches=_coverage(await queries.coach_coverage(s, season_id))) if team_id and season_id else None
        )
    edges, info_ = edges_of(listing, Coach.of)
    return CoachConnection(edges=[CoachEdge(cursor=e.cursor, node=e.node) for e in edges], page_info=info_, coverage=coverage)


@strawberry.type
class PlayerCoverage:
    players: PlayersCoverageValue


@strawberry.type
class PlayerConnection:
    edges: list["PlayerEdge"]
    page_info: PageInfo
    coverage: PlayerCoverage | None = strawberry.field(description="Present when filtering by team and season")


@strawberry.type
class PlayerEdge:
    cursor: str
    node: Player


async def _players(
    info: GInfo,
    *,
    team_id: uuid.UUID | None,
    season_id: uuid.UUID | None,
    competition_id: uuid.UUID | None,
    first: int | None,
    after: str | None,
) -> PlayerConnection:
    async with info.context.db() as s:
        listing = await queries.players(
            s, team_id=team_id, season_id=season_id, competition_id=competition_id, limit=page_size(first), cursor=after
        )
        coverage = (
            PlayerCoverage(players=_players_coverage(await queries.squad_coverage(s, season_id))) if team_id and season_id else None
        )
    edges, info_ = edges_of(listing, Player.of)
    return PlayerConnection(
        edges=[PlayerEdge(cursor=e.cursor, node=e.node) for e in edges], page_info=info_, coverage=coverage
    )


@strawberry.type
class Venue:
    id: uuid.UUID
    name: str
    city: str | None
    country: str | None

    @classmethod
    def of(cls, v: m.Venue) -> Self:
        return cls(id=v.id, name=v.name, city=v.city, country=v.country)


# --- matches -----------------------------------------------------------------------


@strawberry.type
class Verification:
    status: VerificationStatus
    reference: ReferenceValue
    checked_at: datetime

    @classmethod
    def of(cls, v: m.MatchVerification | m.StandingVerification | None) -> Self | None:
        return cls(status=v.status, reference=ReferenceValue(v.reference.value), checked_at=v.checked_at) if v else None


async def _player(info: GInfo, player_id: uuid.UUID | None) -> Player | None:
    p = await info.context.loaders.player.load(player_id) if player_id else None
    return Player.of(p) if p else None


@strawberry.type
class Goal:
    ordinal: int
    side: Side
    name: str = strawberry.field(description="Scorer name as shown (player's display name, or the source text)")
    minute: int | None
    added_minute: int | None
    is_penalty: bool
    is_own_goal: bool
    player_id: strawberry.Private[uuid.UUID | None]

    @strawberry.field(description="Resolved squad player; null when the source name is ambiguous")
    async def player(self, info: GInfo) -> Player | None:
        return await _player(info, self.player_id)


@strawberry.type
class LineupEntry:
    name: str
    role: LineupRole
    line: int | None
    is_captain: bool
    player_id: strawberry.Private[uuid.UUID | None]

    @strawberry.field
    async def player(self, info: GInfo) -> Player | None:
        return await _player(info, self.player_id)


@strawberry.type
class Lineup:
    formation: str | None
    entries: list[LineupEntry]

    @classmethod
    def of(cls, rows: list[m.LineupEntry]) -> Self:
        return cls(
            formation=queries.formation(rows),
            entries=[
                LineupEntry(name=e.player_name, role=e.role, line=e.line_index, is_captain=e.is_captain, player_id=e.player_id)
                for e in rows
            ],
        )


@strawberry.type
class Lineups:
    home: Lineup
    away: Lineup


@strawberry.type
class Substitution:
    side: Side
    minute: int
    added_minute: int | None
    player_off_name: str
    player_on_name: str
    player_off_id: strawberry.Private[uuid.UUID | None]
    player_on_id: strawberry.Private[uuid.UUID | None]

    @strawberry.field
    async def player_off(self, info: GInfo) -> Player | None:
        return await _player(info, self.player_off_id)

    @strawberry.field
    async def player_on(self, info: GInfo) -> Player | None:
        return await _player(info, self.player_on_id)


@strawberry.type
class Card:
    side: Side
    minute: int
    added_minute: int | None
    kind: CardKind
    name: str
    player_id: strawberry.Private[uuid.UUID | None]

    @strawberry.field
    async def player(self, info: GInfo) -> Player | None:
        return await _player(info, self.player_id)


@strawberry.type
class MatchCoverage:
    scorers: ScorersCoverageValue
    lineups: CoverageValue
    substitutions: CoverageValue
    cards: CardCoverageValue


@strawberry.type
class Match:
    id: uuid.UUID
    competition_id: uuid.UUID
    season_id: uuid.UUID
    stage: Stage
    matchday: int | None
    occurrence: int
    round_label: str
    kickoff_utc: datetime | None = strawberry.field(description="Null when the source gives no date for the match; such matches list last")
    original_kickoff_utc: datetime | None
    status: MatchStatus
    home_team_id: uuid.UUID
    away_team_id: uuid.UUID
    venue_id: uuid.UUID | None
    home_score: int | None
    away_score: int | None
    decided_by: DecidedBy | None
    home_pens: int | None
    away_pens: int | None
    awarded: bool
    played: Played | None
    referee: str | None
    attendance: int | None
    coverage: MatchCoverage
    license: str
    season_row: strawberry.Private[m.Season]

    @classmethod
    def of(cls, row: queries.MatchRow) -> Self:
        x, season = row
        return cls(
            id=x.id,
            competition_id=season.competition_id,
            season_id=x.season_id,
            stage=x.stage,
            matchday=x.matchday,
            occurrence=x.occurrence,
            round_label=x.round_label,
            kickoff_utc=x.kickoff_utc,
            original_kickoff_utc=x.original_kickoff_utc,
            status=x.status,
            home_team_id=x.home_team_id,
            away_team_id=x.away_team_id,
            venue_id=x.venue_id,
            home_score=x.home_score,
            away_score=x.away_score,
            decided_by=x.decided_by,
            home_pens=x.home_pens,
            away_pens=x.away_pens,
            awarded=x.awarded,
            played=x.played,
            referee=x.referee_name,
            attendance=x.attendance,
            coverage=MatchCoverage(
                scorers=_scorers_coverage(season.scorers_coverage),
                lineups=_coverage(season.lineups_coverage),
                substitutions=_coverage(season.substitutions_coverage),
                cards=_card_coverage(season.cards_coverage),
            ),
            license=queries.match_license(x, season).value,
            season_row=season,
        )

    @strawberry.field
    def season(self) -> Season:
        return Season.of(self.season_row)

    @strawberry.field
    async def competition(self, info: GInfo) -> Competition | None:
        c = await info.context.loaders.competition.load(self.competition_id)
        return Competition.of(c) if c else None

    @strawberry.field
    async def home_team(self, info: GInfo) -> Team | None:
        t = await info.context.loaders.team.load(self.home_team_id)
        return Team.of(t) if t else None

    @strawberry.field
    async def away_team(self, info: GInfo) -> Team | None:
        t = await info.context.loaders.team.load(self.away_team_id)
        return Team.of(t) if t else None

    @strawberry.field
    async def venue(self, info: GInfo) -> Venue | None:
        v = await info.context.loaders.venue.load(self.venue_id) if self.venue_id else None
        return Venue.of(v) if v else None

    @strawberry.field(description="Score check against an independent open reference; null when not verified")
    async def verification(self, info: GInfo) -> Verification | None:
        return Verification.of((await info.context.loaders.verifications.load(self.id)).get(VerificationAspect.RESULT))

    @strawberry.field(description="Line-ups, substitutions and cards checked against the reference's line-up table")
    async def events_verification(self, info: GInfo) -> Verification | None:
        return Verification.of((await info.context.loaders.verifications.load(self.id)).get(VerificationAspect.EVENTS))

    @strawberry.field(description="Scorers, minutes, penalties and own goals checked against the reference's match box")
    async def goals_verification(self, info: GInfo) -> Verification | None:
        return Verification.of((await info.context.loaders.verifications.load(self.id)).get(VerificationAspect.GOALS))

    @strawberry.field
    async def scorers(self, info: GInfo) -> list[Goal]:
        return [
            Goal(
                ordinal=g.ordinal,
                side=g.side,
                name=name or g.scorer_name or "",
                minute=g.minute,
                added_minute=g.added_minute,
                is_penalty=g.is_penalty,
                is_own_goal=g.is_own_goal,
                player_id=g.scorer_player_id if name else None,
            )
            for g, name in await info.context.loaders.goals.load(self.id)
        ]

    @strawberry.field
    async def lineups(self, info: GInfo) -> Lineups:
        sides = await info.context.loaders.lineups.load(self.id)
        return Lineups(home=Lineup.of(sides.get(Side.HOME, [])), away=Lineup.of(sides.get(Side.AWAY, [])))

    @strawberry.field(description="Ordered by minute, then source order")
    async def substitutions(self, info: GInfo) -> list[Substitution]:
        return [
            Substitution(
                side=s.side,
                minute=s.minute,
                added_minute=s.added_minute,
                player_off_name=s.player_off_name,
                player_on_name=s.player_on_name,
                player_off_id=s.player_off_id,
                player_on_id=s.player_on_id,
            )
            for s in await info.context.loaders.substitutions.load(self.id)
        ]

    @strawberry.field(description="Ordered by minute, then source order")
    async def cards(self, info: GInfo) -> list[Card]:
        return [
            Card(side=c.side, minute=c.minute, added_minute=c.added_minute, kind=c.kind, name=c.player_name, player_id=c.player_id)
            for c in await info.context.loaders.cards.load(self.id)
        ]


# --- standings ---------------------------------------------------------------------


@strawberry.type
class StandingAdjustment:
    points: int
    reason: str
    source: str


@strawberry.type
class StandingRow:
    position: int
    team_id: uuid.UUID
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
    adjustments: list[StandingAdjustment]
    tied: bool
    verification: Verification | None

    @strawberry.field
    async def team(self, info: GInfo) -> Team | None:
        t = await info.context.loaders.team.load(self.team_id)
        return Team.of(t) if t else None


@strawberry.type
class StandingTable:
    stage: Stage
    phase: int
    group: str | None
    status: str = strawberry.field(description="`final` or `provisional`")
    rows: list[StandingRow]


@strawberry.type
class Standings:
    season_id: uuid.UUID
    as_of: date | None
    tables: list[StandingTable]


# --- search ------------------------------------------------------------------------

SearchNode = Annotated[Competition | Team | Player | Coach, strawberry.union("SearchNode")]


@strawberry.type(description="A name search's hit, as `/v1/search` gives it, with its entity")
class SearchHit:
    kind: SearchKindValue
    id: uuid.UUID
    name: str
    matched_name: str = strawberry.field(description="The name that matched: the entity's own, or one a source gave it")
    score: float = strawberry.field(description="How closely `q` matches the name, 0.6 to 1")
    country: str | None = strawberry.field(description="A competition's or team's country, or a person's nationality")
    seasons: int = strawberry.field(description="Seasons in the data, which rank hits of equal score")
    first_year: int | None
    last_year: int | None

    @classmethod
    def of(cls, h: "queries.SearchHit") -> "SearchHit":
        return cls(
            kind=SearchKindValue(h.kind.value), id=h.id, name=h.name, matched_name=h.matched_name, score=h.score,
            country=h.country, seasons=h.seasons, first_year=h.first_year, last_year=h.last_year,
        )

    @strawberry.field(description="The competition, team, player or coach")
    async def node(self, info: GInfo) -> SearchNode:
        loaders = info.context.loaders
        match self.kind:
            case SearchKindValue.COMPETITION:
                c = await loaders.competition.load(self.id)
                node = Competition.of(c) if c else None
            case SearchKindValue.TEAM:
                t = await loaders.team.load(self.id)
                node = Team.of(t) if t else None
            case SearchKindValue.PLAYER:
                p = await loaders.player.load(self.id)
                node = Player.of(p) if p else None
            case SearchKindValue.COACH:
                node = await _coach(info, self.id)
        assert node is not None, f"search hit {self.kind} {self.id} has no entity"
        return node


# --- records -----------------------------------------------------------------------


@strawberry.type(description="Totals over completed matches with a score; a tie decided on penalties is drawn")
class RecordLine:
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    won_on_penalties: int
    lost_on_penalties: int
    awarded: int

    @classmethod
    def of(cls, line: queries.RecordLine) -> Self:
        return cls(**vars(line))


@strawberry.type
class TeamRecord:
    total: RecordLine
    home: RecordLine
    away: RecordLine
    first_kickoff: datetime | None
    last_kickoff: datetime | None
    seasons: int

    @classmethod
    def of(cls, r: queries.TeamRecord) -> Self:
        return cls(
            total=RecordLine.of(r.total), home=RecordLine.of(r.home), away=RecordLine.of(r.away),
            first_kickoff=r.first_kickoff, last_kickoff=r.last_kickoff, seasons=r.seasons,
        )


@strawberry.type(description="A scorer: a linked player across teams, or a name for a team")
class Scorer:
    player_id: strawberry.Private[uuid.UUID | None]
    team_ids: strawberry.Private[list[uuid.UUID]]
    name: str
    goals: int = strawberry.field(description="Own goals don't count")
    penalties: int
    matches: int = strawberry.field(description="Matches scored in")

    @classmethod
    def of(cls, sc: queries.Scorer) -> Self:
        return cls(
            player_id=sc.player_id, team_ids=sc.team_ids, name=sc.name, goals=sc.goals, penalties=sc.penalties,
            matches=sc.matches,
        )

    @strawberry.field(description="The linked player; null when the goals carry only a name")
    async def player(self, info: GInfo) -> Player | None:
        p = await info.context.loaders.player.load(self.player_id) if self.player_id else None
        return Player.of(p) if p else None

    @strawberry.field(description="Every team the goals were scored for")
    async def teams(self, info: GInfo) -> list[Team]:
        return [Team.of(t) for t in await info.context.loaders.team.load_many(self.team_ids) if t]


@strawberry.type
class ScorerCoverage:
    seasons: int = strawberry.field(description="Seasons of the completed matches in scope")
    seasons_with_scorers: int = strawberry.field(description="How many of them list every match's scorers")
    seasons_with_partial_scorers: int = strawberry.field(
        description="How many list some matches' scorers only (`partial`): their other matches' goals aren't counted"
    )


@strawberry.type(description="Scorers by goals, as `/v1/scorers`")
class ScorerTally:
    scorers: list[Scorer]
    coverage: ScorerCoverage

    @classmethod
    def of(cls, t: queries.ScorerTally) -> Self:
        return cls(
            scorers=[Scorer.of(sc) for sc in t.scorers],
            coverage=ScorerCoverage(
                seasons=t.seasons, seasons_with_scorers=t.seasons_with_scorers,
                seasons_with_partial_scorers=t.seasons_with_partial_scorers,
            ),
        )


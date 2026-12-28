"""SQLAlchemy models. See design.md, "Domain model" and "ID principles".

Every entity has a server-generated uuidv7 primary key (PostgreSQL 18). External
identifiers never live on entity tables; they go in ``external_ref``. No synced row
carries created/updated timestamps, so an unchanged re-sync leaves rows byte-for-byte
equal. ``match_verification`` is the exception by design: it is written by verification
runs, not by the sync, and records when each check happened. ``season_check`` is internal
bookkeeping of when each season was last synced and verified, never served.
"""

import uuid
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    MetaData,
    SmallInteger,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from football_api.domain.enums import (
    CardCoverage,
    CardKind,
    CompetitionFormat,
    CompetitionScope,
    Coverage,
    DecidedBy,
    EntityType,
    CoachRole,
    LineupRole,
    MatchStatus,
    Played,
    PlayersCoverage,
    Publisher,
    ScorersCoverage,
    SeasonStatus,
    Side,
    Stage,
    TeamKind,
    VerificationAspect,
    VerificationReference,
    VerificationStatus,
)

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _enum[E: StrEnum](enum_cls: type[E], name: str) -> SAEnum:
    def values(members: type[E]) -> list[str]:
        return [m.value for m in members]

    return SAEnum(enum_cls, name=name, values_callable=values)


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(primary_key=True, server_default=text("uuidv7()"))


class Competition(Base):
    __tablename__ = "competition"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(128))
    country: Mapped[str | None] = mapped_column(String(6))
    team_kind: Mapped[TeamKind] = mapped_column(_enum(TeamKind, "team_kind"))
    scope: Mapped[CompetitionScope] = mapped_column(_enum(CompetitionScope, "competition_scope"))
    format: Mapped[CompetitionFormat] = mapped_column(_enum(CompetitionFormat, "competition_format"))


class Season(Base):
    __tablename__ = "season"
    __table_args__ = (UniqueConstraint("competition_id", "label"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    competition_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("competition.id"))
    label: Mapped[str] = mapped_column(String(32))  # `1973 Metropolitano` (local-wikipedia-sources D5)
    starts_on: Mapped[date | None] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[SeasonStatus] = mapped_column(_enum(SeasonStatus, "season_status"))
    scorers_coverage: Mapped[ScorersCoverage] = mapped_column(_enum(ScorersCoverage, "scorer_coverage"))
    players_coverage: Mapped[PlayersCoverage] = mapped_column(_enum(PlayersCoverage, "players_coverage"))
    lineups_coverage: Mapped[Coverage] = mapped_column(_enum(Coverage, "coverage"), server_default=Coverage.NONE.value)
    substitutions_coverage: Mapped[Coverage] = mapped_column(
        _enum(Coverage, "coverage"), server_default=Coverage.NONE.value
    )
    cards_coverage: Mapped[CardCoverage] = mapped_column(
        _enum(CardCoverage, "card_coverage"), server_default=CardCoverage.NONE.value
    )
    # Where the season's data comes from: `{publisher, license, pages: [{title, url}]}` (season-sources).
    source: Mapped[dict[str, Any]] = mapped_column(JSONB)


class Team(Base):
    __tablename__ = "team"

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(128))
    country: Mapped[str | None] = mapped_column(String(6))
    kind: Mapped[TeamKind] = mapped_column(_enum(TeamKind, "team_kind"))


class TeamSeason(Base):
    __tablename__ = "team_season"

    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id"), primary_key=True)
    season_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("season.id"), primary_key=True, index=True
    )


class Venue(Base):
    __tablename__ = "venue"
    __table_args__ = (UniqueConstraint("name", "city", postgresql_nulls_not_distinct=True),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(String(128))
    city: Mapped[str | None] = mapped_column(String(128))
    country: Mapped[str | None] = mapped_column(String(6))


class Person(Base):
    """A person: one row for every squad entry the identity pass finds to be the same person.

    Names, birth year, date of birth, nationality and position are derived from the entries
    (players-as-persons D2); a future coaching role will point here too (D7).
    """

    __tablename__ = "person"

    id: Mapped[uuid.UUID] = _uuid_pk()
    display_name: Mapped[str] = mapped_column(String(128))
    full_name: Mapped[str | None] = mapped_column(String(160))
    given_name: Mapped[str | None] = mapped_column(String(128))
    family_name: Mapped[str | None] = mapped_column(String(128))
    birth_year: Mapped[int | None] = mapped_column(SmallInteger)
    dob: Mapped[date | None] = mapped_column(Date)
    nationality: Mapped[str | None] = mapped_column(String(6))
    position: Mapped[str | None] = mapped_column(String(8))


class PersonAlias(Base):
    """A UUID merged into another person; looked up only by id (players-as-persons D4)."""

    __tablename__ = "person_alias"

    alias_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), index=True)


class PlayerTeamSeason(Base):
    """A squad entry: one person in one team-season, as that squad file lists them."""

    __tablename__ = "player_team_season"
    __table_args__ = (
        UniqueConstraint("player_id", "team_id", "season_id", deferrable=True, initially="DEFERRED"),
    )

    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id"), primary_key=True)
    season_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("season.id"), primary_key=True)
    listed_name: Mapped[str] = mapped_column(String(128), primary_key=True)
    player_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), index=True)
    given_name: Mapped[str | None] = mapped_column(String(128))
    family_name: Mapped[str | None] = mapped_column(String(128))
    birth_year: Mapped[int | None] = mapped_column(SmallInteger)
    dob: Mapped[date | None] = mapped_column(Date)
    position: Mapped[str | None] = mapped_column(String(8))
    nationality: Mapped[str | None] = mapped_column(String(6))
    shirt_number: Mapped[int | None] = mapped_column(SmallInteger)
    # From the matched row of the season's pinned Wikipedia squads article (wikipedia-squads-and-coaches D5).
    wikipedia_name: Mapped[str | None] = mapped_column(String(128))
    wikipedia_dob: Mapped[date | None] = mapped_column(Date)
    wikidata_id: Mapped[str | None] = mapped_column(String(16))


class CoachTeamSeason(Base):
    """A coaching entry: one coach of one team-season, as its Wikipedia squads article names them
    (wikipedia-squads-and-coaches D8). The person is decided by the identity pass."""

    __tablename__ = "coach_team_season"

    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id"), primary_key=True)
    season_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("season.id"), primary_key=True)
    ordinal: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    person_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("person.id"), index=True)
    listed_name: Mapped[str] = mapped_column(String(128))
    role: Mapped[CoachRole] = mapped_column(_enum(CoachRole, "coach_role"))
    wikidata_id: Mapped[str | None] = mapped_column(String(16))


# Listings sort on coalesce(kickoff_utc, NO_KICKOFF_SQL), so matches without a date come last; the
# expression index `ix_match_kickoff_sort` (migration 6a2d4c8e1f30) is on the same text.
NO_KICKOFF = datetime(9999, 12, 31, 23, 59, 59, tzinfo=UTC)
NO_KICKOFF_SQL = "'9999-12-31 23:59:59+00'::timestamptz"


class Match(Base):
    __tablename__ = "match"
    __table_args__ = (
        UniqueConstraint("season_id", "stage", "home_team_id", "away_team_id", "occurrence"),
        CheckConstraint("home_team_id <> away_team_id", name="distinct_teams"),
        Index("ix_match_kickoff_sort", text(f"coalesce(kickoff_utc, {NO_KICKOFF_SQL})"), "id"),
    )

    id: Mapped[uuid.UUID] = _uuid_pk()
    season_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("season.id"))
    home_team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id"), index=True)
    away_team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id"), index=True)
    venue_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("venue.id"))
    # Null when the source gives no date (a results grid); no date is ever estimated.
    kickoff_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    original_kickoff_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[MatchStatus] = mapped_column(_enum(MatchStatus, "match_status"))
    home_score: Mapped[int | None] = mapped_column(SmallInteger)
    away_score: Mapped[int | None] = mapped_column(SmallInteger)
    decided_by: Mapped[DecidedBy | None] = mapped_column(_enum(DecidedBy, "decided_by"))
    home_pens: Mapped[int | None] = mapped_column(SmallInteger)
    away_pens: Mapped[int | None] = mapped_column(SmallInteger)
    stage: Mapped[Stage] = mapped_column(_enum(Stage, "stage"))
    matchday: Mapped[int | None] = mapped_column(SmallInteger)
    round_label: Mapped[str] = mapped_column(String(128))
    # 1, or 2+ for a pairing played again with the same home team in the same stage (a cup re-replay).
    occurrence: Mapped[int] = mapped_column(SmallInteger, server_default=text("1"))
    # Decided off the pitch (forfeit or disciplinary decision); the score is whatever the source records.
    awarded: Mapped[bool] = mapped_column(server_default=text("false"))
    # COMPLETED only: FULL unless awarded; an awarded match's value comes from seeds/awarded.yaml.
    played: Mapped[Played | None] = mapped_column(_enum(Played, "played"))
    referee_name: Mapped[str | None] = mapped_column(String(128))
    attendance: Mapped[int | None]
    # `Wikipedia` when the goals came from a pinned match box; null: from the season's source (fill-goals-from-match-boxes D4).
    goals_source: Mapped[Publisher | None] = mapped_column(_enum(Publisher, "publisher"))
    # `Wikipedia` when the line-ups, substitutions and cards came from a pinned German template; null:
    # from the season's events file, or none (lineups-from-german-wikipedia D4).
    events_source: Mapped[Publisher | None] = mapped_column(_enum(Publisher, "publisher"))


class Goal(Base):
    __tablename__ = "goal"
    __table_args__ = (UniqueConstraint("match_id", "ordinal"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    match_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("match.id", ondelete="CASCADE"))
    ordinal: Mapped[int] = mapped_column(SmallInteger)
    side: Mapped[Side] = mapped_column(_enum(Side, "side"))
    scorer_player_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    scorer_name: Mapped[str | None] = mapped_column(String(128))
    # The scorer as the source wrote it; the name pass links goals no squad or QID links from it
    # (link-scorers-by-name D5).
    scorer_listed_name: Mapped[str | None] = mapped_column(String(128))
    # A box goal no squad links: its scorer's Wikidata item and article, the title-map key
    # (link-box-scorers-by-qid D2); the identity pass points the goal at that QID's person (D3, D4).
    scorer_qid: Mapped[str | None] = mapped_column(String(16), index=True)
    scorer_article: Mapped[str | None] = mapped_column(String(300))
    minute: Mapped[int | None] = mapped_column(SmallInteger)
    added_minute: Mapped[int | None] = mapped_column(SmallInteger)
    is_own_goal: Mapped[bool] = mapped_column(default=False)
    is_penalty: Mapped[bool] = mapped_column(default=False)


class LineupEntry(Base):
    """A player who appeared for a side: a starter, or a substitute who came on (match-events)."""

    __tablename__ = "lineup_entry"
    __table_args__ = (UniqueConstraint("match_id", "side", "ordinal"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    match_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("match.id", ondelete="CASCADE"))
    side: Mapped[Side] = mapped_column(_enum(Side, "side"))
    ordinal: Mapped[int] = mapped_column(SmallInteger)
    player_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    player_name: Mapped[str] = mapped_column(String(128))
    role: Mapped[LineupRole] = mapped_column(_enum(LineupRole, "lineup_role"))
    # 1-based source line group of a starter (`GK - DEF - MID - FWD`); null for substitutes.
    line_index: Mapped[int | None] = mapped_column(SmallInteger)
    is_captain: Mapped[bool] = mapped_column(default=False)


class Substitution(Base):
    __tablename__ = "substitution"
    __table_args__ = (UniqueConstraint("match_id", "side", "ordinal"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    match_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("match.id", ondelete="CASCADE"))
    side: Mapped[Side] = mapped_column(_enum(Side, "side"))
    ordinal: Mapped[int] = mapped_column(SmallInteger)
    minute: Mapped[int] = mapped_column(SmallInteger)
    added_minute: Mapped[int | None] = mapped_column(SmallInteger)
    player_off_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    player_off_name: Mapped[str] = mapped_column(String(128))
    player_on_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    player_on_name: Mapped[str] = mapped_column(String(128))


class Card(Base):
    __tablename__ = "card"
    __table_args__ = (UniqueConstraint("match_id", "side", "ordinal"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    match_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("match.id", ondelete="CASCADE"))
    side: Mapped[Side] = mapped_column(_enum(Side, "side"))
    ordinal: Mapped[int] = mapped_column(SmallInteger)
    minute: Mapped[int] = mapped_column(SmallInteger)
    added_minute: Mapped[int | None] = mapped_column(SmallInteger)
    player_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("person.id"))
    player_name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[CardKind] = mapped_column(_enum(CardKind, "card_kind"))


class StandingVerification(Base):
    """A standings row's status against one reference's final table (verify-standings D4).

    (season, team, stage, phase, group) names the row: `group_name` is the table's group, or empty
    for a league and for groups the source doesn't name. The reference's values are never stored.
    """

    __tablename__ = "standing_verification"
    __table_args__ = (UniqueConstraint("season_id", "team_id", "stage", "phase", "group_name", "reference"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    season_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("season.id", ondelete="CASCADE"), index=True)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id", ondelete="CASCADE"))
    stage: Mapped[Stage] = mapped_column(_enum(Stage, "stage"))
    phase: Mapped[int]
    group_name: Mapped[str] = mapped_column(String(8), default="")
    reference: Mapped[VerificationReference] = mapped_column(_enum(VerificationReference, "verification_reference"))
    status: Mapped[VerificationStatus] = mapped_column(_enum(VerificationStatus, "verification_status"))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ExternalRef(Base):
    """Maps a canonical entity UUID to its identifier in an external source."""

    __tablename__ = "external_ref"
    __table_args__ = (UniqueConstraint("entity_type", "source", "source_id"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    entity_type: Mapped[EntityType] = mapped_column(_enum(EntityType, "entity_type"))
    entity_id: Mapped[uuid.UUID] = mapped_column(index=True)
    source: Mapped[str] = mapped_column(String(32))
    source_id: Mapped[str] = mapped_column(String(256))


class SeasonCheck(Base):
    """What each season's last sync and last complete verification saw (skip-unchanged-seasons D3).

    `source_fingerprint` hashes the sync's inputs; `reference_revisions` maps each Wikipedia page
    title the verification read to its revision ID. Titles and revision IDs only: never the
    reference's content. Internal, never served.
    """

    __tablename__ = "season_check"

    season_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("season.id", ondelete="CASCADE"), primary_key=True)
    source_fingerprint: Mapped[str | None] = mapped_column(String(64))
    synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reference_revisions: Mapped[dict[str, int] | None] = mapped_column(JSONB)
    reference_fingerprint: Mapped[str | None] = mapped_column(String(64))
    unpaired: Mapped[int | None]  # stored matches no reference match box paired with (cups and tournaments)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The titles the season's pinned Wikipedia revisions linked at its last sync (pinned-wikipedia-qids D3)
    linked_titles: Mapped[list[str] | None] = mapped_column(JSONB)


class MatchVerification(Base):
    """A match's status against one verification reference, for its result or its events. Never
    holds the reference's data."""

    __tablename__ = "match_verification"
    __table_args__ = (UniqueConstraint("match_id", "reference", "aspect"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    match_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("match.id", ondelete="CASCADE"))
    reference: Mapped[VerificationReference] = mapped_column(_enum(VerificationReference, "verification_reference"))
    aspect: Mapped[VerificationAspect] = mapped_column(_enum(VerificationAspect, "verification_aspect"))
    status: Mapped[VerificationStatus] = mapped_column(_enum(VerificationStatus, "verification_status"))
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

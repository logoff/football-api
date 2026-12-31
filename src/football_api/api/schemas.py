"""Response models. Timestamps serialise as ISO 8601 UTC with a `Z` suffix."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer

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
    License,
    LineupRole,
    MatchStatus,
    Played,
    Publisher,
    SearchKind,
    SeasonStatus,
    Side,
    Stage,
    TeamKind,
    VerificationReference,
    VerificationStatus,
)

UtcDatetime = Annotated[
    datetime,
    PlainSerializer(lambda v: v.strftime("%Y-%m-%dT%H:%M:%SZ"), return_type=str, when_used="json"),
]


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CompetitionOut(_Out):
    id: uuid.UUID
    name: str = Field(examples=["Premier League"])
    country: str | None = Field(description="ISO 3166-1 alpha-2, or a UK subdivision (GB-ENG); null for international", examples=["GB-ENG"])
    team_kind: TeamKind
    scope: CompetitionScope
    format: CompetitionFormat = Field(
        description="LEAGUE (round-robin), CUP (knockout open to the national pyramid), LEAGUE_CUP (knockout for league "
        "clubs only), SUPER_CUP (champions' play-off), TOURNAMENT (group or league phase, then knockouts)"
    )


_EVENTS_SOURCES = (
    "Sources with events: every FIFA World Cup (1930–2026) and FIFA Club World Cup (2000–2025), the 2025-26 "
    "Premier League, La Liga, Bundesliga, Serie A and Ligue 1, and, from German Wikipedia, every UEFA European "
    "Championship (1960–2024), the Copa América of 1916 to 1939, 1975 to 1991 and 1999 to 2024, Africa Cup of Nations "
    "matches (most of 2006 to 2012, finals before; every match from 2013, the gaps filled from English line-up tables), and the finals of the Champions League, Europa League, Cup "
    "Winners' Cup, Conference League, UEFA Super Cup (1997–2025), Copa Libertadores and Copa Sudamericana"
)


class SeasonCoverage(BaseModel):
    scorers: ScorersCoverage = Field(
        description="`full` when every match played lists as many goals as its score. `partial` when some don't add up: a match in such a season may lack some or all of its goals (Bundesliga 2009-10, 2010-11, 2013-14 to 2016-17, 2019-20, 2020-21, 2022-23 to 2024-25 and the season in progress, Coppa Italia 1935-36 to 1940-41, 1942-43, 1958-59 to 1960-61, 1964-65, 1965-66, 1974-75, 1979-80, 1984-85, 1989-90, 1997-98, 1999-00 to 2001-02, 2003-04 to 2007-08 and 2020-21 to 2024-25, Taça de Portugal 2019-20 to 2021-22, 2023-24, KNVB Cup 1935-36 to 1938-39, 1943-44, 1947-48, 1957-58, 1960-61, 1963-64 to 1965-66, 1967-68, 1970-71 to 1977-78, 1980-81 to 1985-86, 1988-89, 1992-93, 1998-99, 1999-00, 2010-11, 2011-12, 2020-21, 2024-25, Coupe de France 1917-18 to 1921-22, 1928-29, 1929-30, 2000-01, 2011-12, 2013-14 to 2016-17, 2018-19 to 2024-25, Copa del Rey 1922, 1943, 1962-63 to 1967-68, 1969, 1970-71, 1972-73 to 1975-76, 1977-78, 1982-83, 1983-84, 1988-89 to 1991-92, 1993-94 to 1998-99, 2005-06, 2007-08, 2014-15, 2016-17 and 2020-21 to 2024-25, DFB-Pokal 2020-21 and 2024-25, Euro 1972 to 1980 and 1996 to 2008, Club World Cup 2018 and 2020)"
    )
    players: PlayersCoverage = Field(
        description="`full` when the source publishes squad lists for this season; `appeared` when the squads are the players who appeared in its matches (the 2025-26 seasons of the Premier League, La Liga, Serie A, Bundesliga and Ligue 1, and the continental club seasons whose finals' line-ups come from German Wikipedia)"
    )
    lineups: Coverage = Field(
        description=f"`full` when the source lists the line-ups of every match played this season, `partial` when "
        f"only some. {_EVENTS_SOURCES}"
    )
    substitutions: Coverage = Field(
        description="`full` when the source lists substitutions. `partial` when some matches don't have them: a "
        "German Wikipedia template that gives minutes without saying who replaced whom stores none for its match, nor "
        "does an English line-up table where two changes of a side share a minute (Africa Cup of Nations 2013 to 2025). "
        "`none` for Club World Cup 2018 and 2019, whose source lists starters only, and for World Cups before 1970, "
        "which allowed no substitutions"
    )
    cards: CardCoverage = Field(
        description="`full` when the source lists cards: a match without cards in a `full` season had none. "
        "`partial` when some cards are missing (a German Wikipedia card without a minute, the Copa América of "
        "1975 to 1991). `dismissals` when it lists only sendings-off, each with the booking before a second "
        "yellow: a match without cards in such a season had no player sent off (Eredivisie 2010-11 to 2017-18)"
    )


_LICENSE = "SPDX identifier of the license this data is served under; see the README's data sources section"


class SourcePage(BaseModel):
    title: str = Field(examples=["england/2024-25/1-premierleague.txt"])
    url: str = Field(description="The page or file read; for Wikipedia, the exact revision")


class AlsoSourceOut(BaseModel):
    part: Literal["scorers", "players", "lineups"] = Field(
        description="What this source gives: `scorers` for matches the season's source lists without their goals, "
        "`players` for players' names and Wikidata items, `lineups` for matches' line-ups, substitutions and cards"
    )
    publisher: Publisher
    license: License = Field(description=_LICENSE)
    pages: list[SourcePage] = Field(description="What it was read from")


class SeasonSourceOut(BaseModel):
    publisher: Publisher
    license: License = Field(description=_LICENSE)
    pages: list[SourcePage] = Field(description="What the season was read from")
    also: list[AlsoSourceOut] = Field(default_factory=list[AlsoSourceOut], description="Other sources parts of the season come from")


class SeasonOut(_Out):
    id: uuid.UUID
    competition_id: uuid.UUID
    label: str = Field(examples=["2024-25"])
    starts_on: date | None
    ends_on: date | None
    status: SeasonStatus
    coverage: SeasonCoverage
    source: SeasonSourceOut


class TeamSeasonOut(BaseModel):
    season_id: uuid.UUID
    competition_id: uuid.UUID
    label: str = Field(examples=["2024-25"])


class TeamOut(_Out):
    id: uuid.UUID
    name: str = Field(examples=["Manchester United"])
    country: str | None
    kind: TeamKind
    seasons: list[TeamSeasonOut] | None = Field(default=None, description="Present with `expand=seasons`")


class PlayerSquadOut(BaseModel):
    team_id: uuid.UUID
    season_id: uuid.UUID
    competition_id: uuid.UUID
    label: str = Field(examples=["2022"], description="The season's label")
    listed_name: str = Field(examples=["Luka Modric"], description="The name as this squad's source writes it")
    shirt_number: int | None
    position: str | None = Field(examples=["MF"])
    nationality: str | None = Field(examples=["HR"], description="For a national team, its country")
    wikipedia_name: str | None = Field(
        default=None, examples=["Luka Modrić"], description="The name as the season's Wikipedia squads article writes it"
    )


class PlayerOut(_Out):
    id: uuid.UUID
    display_name: str = Field(examples=["Lionel Messi"])
    full_name: str | None
    given_name: str | None = Field(description="Only when the source marks the surname; never guessed")
    family_name: str | None
    birth_year: int | None
    dob: date | None
    nationality: str | None = Field(description="From the player's most recent squad")
    position: str | None = Field(examples=["FW"], description="From the player's most recent squad")
    wikidata_id: str | None = Field(default=None, examples=["Q615"], description="The person's Wikidata QID")
    squads: list[PlayerSquadOut] | None = Field(
        default=None, description="Present with `expand=squads`: every team-season, oldest first"
    )


class CoachingOut(BaseModel):
    team_id: uuid.UUID
    season_id: uuid.UUID
    competition_id: uuid.UUID
    label: str = Field(examples=["2018"], description="The season's label")
    role: CoachRole
    listed_name: str = Field(examples=["Didier Deschamps"], description="The name as the squads article writes it")


class CoachOut(_Out):
    id: uuid.UUID = Field(description="The same UUID as the person's player record, for a coach who played")
    display_name: str = Field(examples=["Didier Deschamps"])
    wikidata_id: str | None = Field(default=None, examples=["Q508711"], description="The person's Wikidata QID")
    dob: date | None = Field(description="Known only for a coach who also played")
    coaching: list[CoachingOut] = Field(default_factory=lambda: list[CoachingOut](), description="Every team-season coached, oldest first")


class VenueOut(_Out):
    id: uuid.UUID
    name: str = Field(examples=["Lusail Stadium"])
    city: str | None
    country: str | None


class PlayerRef(BaseModel):
    id: uuid.UUID
    display_name: str


class GoalOut(BaseModel):
    ordinal: int
    side: Side
    player: PlayerRef | None = Field(description="Resolved squad player; null when the source name is ambiguous")
    name: str = Field(description="Scorer name as shown (player's display name, or the source text)")
    minute: int | None
    added_minute: int | None = Field(description="Added time, e.g. 5 for `90+5'`")
    is_penalty: bool
    is_own_goal: bool


_EVENT_PLAYER = "Squad player the source name resolves to; null without squads or when the name is ambiguous"


class LineupEntryOut(BaseModel):
    player: PlayerRef | None = Field(description=_EVENT_PLAYER)
    name: str = Field(description="Player name as the source gives it", examples=["Reece James"])
    role: LineupRole = Field(description="`STARTER`, or `SUBSTITUTE` for a player who came on; unused substitutes aren't listed")
    line: int | None = Field(description="1-based line group the source lists a starter in (goalkeeper first); null for substitutes")
    is_captain: bool


class LineupOut(BaseModel):
    formation: str | None = Field(
        description="Starters per source line group after the goalkeeper, e.g. `4-3-3`. It reflects how the source "
        "groups the line-up, not a verified tactical shape; null when the source doesn't group it",
        examples=["4-3-3"],
    )
    entries: list[LineupEntryOut] = Field(description="Starters in source order, then the substitutes who came on")


class LineupsOut(BaseModel):
    home: LineupOut
    away: LineupOut


class SubstitutionOut(BaseModel):
    side: Side
    minute: int
    added_minute: int | None = Field(description="Added time, e.g. 5 for `90+5'`")
    player_off: PlayerRef | None = Field(description=_EVENT_PLAYER)
    player_off_name: str
    player_on: PlayerRef | None = Field(description=_EVENT_PLAYER)
    player_on_name: str


class CardOut(BaseModel):
    side: Side
    minute: int
    added_minute: int | None = Field(description="Added time, e.g. 2 for `90+2'`")
    kind: CardKind = Field(description="`SECOND_YELLOW` is the sending-off; the first yellow is its own `YELLOW` card")
    player: PlayerRef | None = Field(description=_EVENT_PLAYER)
    name: str


class MatchCoverage(BaseModel):
    scorers: ScorersCoverage = Field(description="The season's `scorers` coverage: `full`, `partial` or `none`")
    lineups: Coverage = Field(description="The season's `lineups` coverage")
    substitutions: Coverage = Field(description="The season's `substitutions` coverage")
    cards: CardCoverage = Field(description="The season's `cards` coverage: `full`, `partial`, `dismissals` or `none`")


class MatchVerificationOut(BaseModel):
    status: VerificationStatus = Field(
        description="`VERIFIED` both sources agree; `MISMATCH` they differ; "
        "`UNCONFIRMED` the reference has no result yet; `SOURCE_BEHIND` only the reference has one"
    )
    reference: VerificationReference = Field(description="The independent source compared against")
    checked_at: UtcDatetime


class MatchOut(BaseModel):
    id: uuid.UUID
    competition_id: uuid.UUID
    season_id: uuid.UUID
    stage: Stage
    matchday: int | None = Field(description="Matchday, or the round's number when `stage` is ROUND")
    occurrence: int = Field(
        description="1, or 2+ for a pairing played again with the same home team in the same stage (a cup re-replay)",
        examples=[1],
    )
    round_label: str = Field(description="Round as written in the source", examples=["First stage / Group A"])
    kickoff_utc: UtcDatetime | None = Field(description="Null when the source gives no date for the match; such matches list last")
    original_kickoff_utc: UtcDatetime | None = Field(description="Set when a later sync observed the kickoff move")
    status: MatchStatus
    home_team_id: uuid.UUID
    away_team_id: uuid.UUID
    venue_id: uuid.UUID | None
    home_score: int | None = Field(description="Score at end of play, including extra time")
    away_score: int | None
    decided_by: DecidedBy | None
    home_pens: int | None
    away_pens: int | None
    awarded: bool = Field(
        description="Decided off the pitch (forfeit or disciplinary decision), as the source marks it; the score is "
        "the one the source records, which can be the score when play stopped"
    )
    played: Played | None = Field(
        description="How much of a COMPLETED match was played: FULL (to the end), PARTIAL (abandoned) or NONE (never "
        "kicked off). Always FULL unless awarded; null for other statuses, and for an awarded match not yet curated"
    )
    referee: str | None = Field(description="Referee's name, when the source gives it", examples=["Alireza Faghani"])
    attendance: int | None = Field(description="Spectators, when the source gives it", examples=[81118])
    coverage: MatchCoverage
    license: License = Field(
        description=f"The license of the match's season, or `CC-BY-SA-4.0` when its goals came from Wikipedia match boxes or its events from German Wikipedia. {_LICENSE}"
    )
    verification: MatchVerificationOut | None = Field(
        description="Score check against an independent open reference; null when the match isn't verified. "
        "Only the outcome is shown, never the reference's own values"
    )
    events_verification: MatchVerificationOut | None = Field(
        description="Line-ups, substitutions and cards checked against the same reference's line-up table: "
        "`UNCONFIRMED` when it has no table for the match, `SOURCE_BEHIND` when only it has line-ups; "
        "null when the match isn't checked"
    )
    goals_verification: MatchVerificationOut | None = Field(
        description="Scorers, minutes, penalties and own goals checked against the same reference's match box: "
        "`UNCONFIRMED` when the box lists no scorers, `SOURCE_BEHIND` when only it lists them; "
        "null when the match isn't checked (no paired box, the scores differ, or the season stores no goals)"
    )
    home_team: TeamOut | None = Field(default=None, description="Present with `expand=teams`")
    away_team: TeamOut | None = Field(default=None, description="Present with `expand=teams`")
    venue: VenueOut | None = Field(default=None, description="Present with `expand=venue`")
    scorers: list[GoalOut] | None = Field(default=None, description="Present with `expand=scorers`")
    lineups: LineupsOut | None = Field(default=None, description="Present with `expand=lineups`")
    substitutions: list[SubstitutionOut] | None = Field(
        default=None, description="Present with `expand=substitutions`; ordered by minute, then source order"
    )
    cards: list[CardOut] | None = Field(
        default=None, description="Present with `expand=cards`; ordered by minute, then source order"
    )


class SearchHitOut(BaseModel):
    kind: SearchKind
    id: uuid.UUID = Field(description="The entity's UUID, for its own endpoint (`/v1/teams/{id}`, …)")
    name: str = Field(examples=["AFC Ajax"], description="The entity's name; a person's display name")
    matched_name: str = Field(
        examples=["Ajax"], description="The name that matched: the entity's own, or one a source gave it"
    )
    score: float = Field(examples=[1.0], description="How closely `q` matches the name, 0.6 to 1")
    country: str | None = Field(
        examples=["NL"], description="A competition's or team's country, or a person's nationality"
    )
    seasons: int = Field(
        examples=[181],
        description="Seasons in the data: a competition's seasons, a team's team-seasons, a player's squads, "
        "a coach's coaching entries",
    )
    first_year: int | None = Field(examples=[1956], description="The year the entity's first season starts")
    last_year: int | None = Field(examples=[2026], description="The year the entity's last season ends")


class SearchResults(BaseModel):
    data: list[SearchHitOut] = Field(description="Best match first: by score, then by seasons")


class RecordLineOut(BaseModel):
    played: int = Field(description="Completed matches with a score")
    won: int
    drawn: int = Field(description="Including ties decided on penalties")
    lost: int
    goals_for: int = Field(description="Final scores, after extra time; shoot-outs don't count")
    goals_against: int
    won_on_penalties: int = Field(description="Shoot-outs won, among the drawn")
    lost_on_penalties: int
    awarded: int = Field(description="Matches decided off the pitch, counted with their recorded score")


class TeamRecordOut(BaseModel):
    total: RecordLineOut
    home: RecordLineOut = Field(description="As the stored home team, a final at a neutral ground included")
    away: RecordLineOut
    first_kickoff: UtcDatetime | None = Field(description="The first dated match's kickoff")
    last_kickoff: UtcDatetime | None = Field(description="The last dated match's kickoff")
    seasons: int = Field(description="Seasons the matches belong to")


class ScorerTeamOut(BaseModel):
    id: uuid.UUID
    name: str


class ScorerOut(BaseModel):
    player: PlayerRef | None = Field(description="The linked player; null when the goals carry only a name")
    name: str = Field(description="The player's display name, or the name as the source writes it")
    teams: list[ScorerTeamOut] = Field(description="Every team the goals were scored for")
    goals: int = Field(description="Own goals don't count")
    penalties: int
    matches: int = Field(description="Matches scored in")


class ScorerCoverage(BaseModel):
    seasons: int = Field(description="Seasons of the completed matches selected by `competition_id`, `season_id` and `team_id`")
    seasons_with_scorers: int = Field(description="How many of them list every match's scorers")
    seasons_with_partial_scorers: int = Field(
        description="How many list some matches' scorers only (`partial`): their other matches' goals aren't counted"
    )


class ScorerTallyOut(BaseModel):
    data: list[ScorerOut] = Field(description="Most goals first, then fewer penalties, then name")
    coverage: ScorerCoverage


class Page[T](BaseModel):
    data: list[T]
    next_cursor: str | None = Field(description="Pass as `cursor` to get the next page; null on the last page")


class PlayerCoverage(BaseModel):
    players: PlayersCoverage


class PlayerPage(Page[PlayerOut]):
    coverage: PlayerCoverage | None = Field(
        default=None, description="Present when filtering by `team_id` and `season_id`"
    )


class CoachCoverage(BaseModel):
    coaches: Coverage


class CoachPage(Page[CoachOut]):
    coverage: CoachCoverage | None = Field(default=None, description="Present when filtering by `team_id` and `season_id`")


class StandingAdjustmentOut(BaseModel):
    points: int = Field(examples=[-8], description="Added to the team's total; negative for a deduction")
    reason: str
    source: str = Field(description="Where the adjustment is documented")


class StandingRowOut(BaseModel):
    position: int
    team_id: uuid.UUID
    team: TeamOut | None = Field(default=None, description="Present with `expand=teams`")
    played: int
    won: int
    drawn: int
    lost: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int = Field(description="Including adjustments")
    adjustments: list[StandingAdjustmentOut]
    tied: bool = Field(
        description="Results alone don't separate this team from a neighbour: the order then comes from a "
        "curated decision (play-off, lots, fair play) or, failing one, team name"
    )
    verification: MatchVerificationOut | None = Field(
        default=None,
        description="This row against the reference's final table; null for provisional tables and with `as_of`",
    )


class StandingTableOut(BaseModel):
    stage: Stage = Field(description="`LEAGUE` for a league or league phase, `GROUP` for a group stage")
    phase: int = Field(description="1, or 2 for a second group round (World Cup 1974–1982)")
    group: str | None = Field(examples=["A"], description="Null for a league, and for groups the source doesn't name")
    status: Literal["final", "provisional"]
    rows: list[StandingRowOut]


class StandingsOut(BaseModel):
    season_id: uuid.UUID
    as_of: date | None = Field(description="The date the tables were computed for; null for the latest results")
    tables: list[StandingTableOut]

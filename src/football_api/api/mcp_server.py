"""The MCP server at `/mcp`: read-only tools over the REST handlers (mcp-server design D1–D4).

Each tool opens a session and calls the `/v1` handler it wraps, so it returns the REST response
model with the same values and validation; an `ApiError` becomes a tool error with its code.
"""

import uuid
from collections.abc import Awaitable, Callable
from datetime import date
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field
from sqlalchemy.ext.asyncio import AsyncSession

from football_api.api import queries, v1
from football_api.api.errors import ApiError
from football_api.api.schemas import (
    CoachOut,
    CompetitionOut,
    MatchOut,
    Page,
    PlayerOut,
    ScorerTallyOut,
    SearchResults,
    SeasonOut,
    StandingsOut,
    TeamOut,
    TeamRecordOut,
)
from football_api.domain.enums import CompetitionFormat, SearchKind, Stage
from football_api.infra.db import get_sessionmaker

INSTRUCTIONS = """\
Football (soccer) results and statistics: domestic leagues and cups, continental and world \
competitions, from their first seasons where the sources reach.

- Every tool but `search`, `list_competitions` and `list_seasons` takes UUIDs. Find them with \
`search` (competitions, teams, players, coaches by name; case, accents and small typos don't \
matter), then pass the hit's `id`.
- Check `coverage` before saying something didn't happen. A season or match lists scorers, \
squads, line-ups, substitutions and cards only where its coverage says `full` (`partial`: only \
some matches', or for cards some cards; `dismissals` for cards: only sendings-off). `none` means not \
known, not zero. `top_scorers` reports how many seasons in scope list every match's scorers and \
how many only some: say so when it's fewer than all.
- Some older seasons have no match dates (`kickoff_utc` null). `from` and `to` leave undated \
matches out; filter by `season_id` instead to include them.
- Records count completed matches: a tie decided on penalties is drawn, with shoot-outs counted \
apart.
- Credit the sources when you use the data: openfootball (CC0), Wikipedia (CC BY-SA 4.0; a \
season's `source` names its pages) and Wikidata.
"""

READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)

MATCHES_DEFAULT_LIMIT = 20
MATCHES_MAX_LIMIT = 100

Id = Annotated[uuid.UUID, Field(description="A UUID, from `search` or another tool's result")]
OptionalId = Annotated[uuid.UUID | None, Field(description="A UUID, from `search` or another tool's result")]
Cursor = Annotated[str | None, Field(description="A previous result's `next_cursor`, to continue the list")]
From = Annotated[date | None, Field(description="Kickoff on or after this date (UTC); leaves undated matches out")]
To = Annotated[date | None, Field(description="Kickoff on or before this date (UTC); leaves undated matches out")]


async def _call[T](handler: Callable[[AsyncSession], Awaitable[T]]) -> T:
    """Run a REST handler in its own session; its refusal becomes a tool error the model can read."""
    async with get_sessionmaker()() as session:
        try:
            return await handler(session)
        except ApiError as exc:
            raise ToolError(f"{exc.code}: {exc.message}") from exc


def create_mcp_server() -> MCPServer:
    server = MCPServer(name="football-api", title="Football API", instructions=INSTRUCTIONS, log_level="WARNING")

    @server.tool(annotations=READ_ONLY)
    async def search(  # pyright: ignore[reportUnusedFunction]
        q: Annotated[str, Field(description="A name or part of one, 2 to 100 characters")],
        kinds: Annotated[list[SearchKind] | None, Field(description="Only these kinds")] = None,
        limit: Annotated[int, Field(ge=1, le=queries.SEARCH_MAX_LIMIT)] = queries.SEARCH_DEFAULT_LIMIT,
    ) -> SearchResults:
        """Find competitions, teams, players and coaches by name, best match first. Use it to get the
        ids every other tool takes. Each hit has its country, seasons in the data and first and last
        year, to tell namesakes apart."""
        kind = ",".join(kinds) if kinds else None
        return await _call(lambda s: v1.search(s, q, kind=kind, limit=limit))

    @server.tool(annotations=READ_ONLY)
    async def list_competitions(  # pyright: ignore[reportUnusedFunction]
        format: Annotated[CompetitionFormat | None, Field(description="Only competitions of this format")] = None,
    ) -> Page[CompetitionOut]:
        """Every competition in the data: leagues, cups, super cups and tournaments."""
        return await _call(lambda s: v1.list_competitions(s, format=format, limit=200, cursor=None))

    @server.tool(annotations=READ_ONLY)
    async def list_seasons(  # pyright: ignore[reportUnusedFunction]
        competition_id: Id, cursor: Cursor = None
    ) -> Page[SeasonOut]:
        """A competition's seasons, with what each lists (`coverage`) and the source it was read from."""
        return await _call(lambda s: v1.list_seasons(s, competition_id=competition_id, limit=200, cursor=cursor))

    @server.tool(annotations=READ_ONLY)
    async def get_standings(  # pyright: ignore[reportUnusedFunction]
        season_id: Id,
        as_of: Annotated[date | None, Field(description="The table as of this date; default: the final one")] = None,
    ) -> StandingsOut:
        """A season's league table, or one table per group, computed from its results with the
        competition's ranking rules and curated point deductions."""
        return await _call(lambda s: v1.get_standings(s, season_id, as_of=as_of, expand="teams"))

    @server.tool(annotations=READ_ONLY)
    async def list_matches(  # pyright: ignore[reportUnusedFunction]
        competition_id: OptionalId = None,
        season_id: OptionalId = None,
        team_id: OptionalId = None,
        opponent_id: Annotated[
            uuid.UUID | None, Field(description="With `team_id`: only matches against this team (head-to-head)")
        ] = None,
        stage: Stage | None = None,
        from_: From = None,
        to: To = None,
        limit: Annotated[int, Field(ge=1, le=MATCHES_MAX_LIMIT)] = MATCHES_DEFAULT_LIMIT,
        cursor: Cursor = None,
    ) -> Page[MatchOut]:
        """Matches with their scores and teams, oldest first; undated matches come last. Use
        `get_match` for scorers, line-ups and cards, and `get_team_record` for totals."""
        return await _call(
            lambda s: v1.list_matches(
                s, competition_id=competition_id, season_id=season_id, team_id=team_id, opponent_id=opponent_id,
                stage=stage, from_=from_, to=to, verification=None, events_verification=None, goals_verification=None, expand="teams",
                limit=limit, cursor=cursor,
            )
        )

    @server.tool(annotations=READ_ONLY)
    async def get_match(match_id: Id) -> MatchOut:  # pyright: ignore[reportUnusedFunction]
        """One match with everything known about it: teams, venue, scorers, line-ups, substitutions,
        cards, referee and attendance, and its `coverage` saying which of these are listed."""
        return await _call(lambda s: v1.get_match(s, match_id, expand=",".join(sorted(v1.MATCH_EXPANDS))))

    @server.tool(annotations=READ_ONLY)
    async def get_team(team_id: Id) -> TeamOut:  # pyright: ignore[reportUnusedFunction]
        """A team and every season it played in the data."""
        return await _call(lambda s: v1.get_team(s, team_id, expand="seasons"))

    @server.tool(annotations=READ_ONLY)
    async def get_team_record(  # pyright: ignore[reportUnusedFunction]
        team_id: Id,
        opponent_id: Annotated[uuid.UUID | None, Field(description="Only matches against this team (head-to-head)")] = None,
        competition_id: OptionalId = None,
        season_id: OptionalId = None,
        stage: Stage | None = None,
        from_: From = None,
        to: To = None,
    ) -> TeamRecordOut:
        """A team's played, won, drawn and lost, goals for and against, in total, at home and away.
        A tie decided on penalties counts as drawn, with shoot-outs counted apart."""
        return await _call(
            lambda s: v1.get_team_record(
                s, team_id, opponent_id=opponent_id, competition_id=competition_id, season_id=season_id,
                stage=stage, from_=from_, to=to,
            )
        )

    @server.tool(annotations=READ_ONLY)
    async def top_scorers(  # pyright: ignore[reportUnusedFunction]
        competition_id: OptionalId = None,
        season_id: OptionalId = None,
        team_id: Annotated[uuid.UUID | None, Field(description="Only goals scored for this team")] = None,
        player_id: Annotated[uuid.UUID | None, Field(description="Only this player's goals")] = None,
        limit: Annotated[int, Field(ge=1, le=queries.SCORERS_MAX_LIMIT)] = queries.SCORERS_DEFAULT_LIMIT,
    ) -> ScorerTallyOut:
        """Scorers ranked by goals, without own goals. `coverage` says how many of the seasons in scope
        list every match's scorers and how many only some: goals not listed aren't counted."""
        return await _call(
            lambda s: v1.list_scorers(
                s, competition_id=competition_id, season_id=season_id, team_id=team_id, player_id=player_id,
                limit=limit,
            )
        )

    @server.tool(annotations=READ_ONLY)
    async def get_player(player_id: Id) -> PlayerOut:  # pyright: ignore[reportUnusedFunction]
        """A player and every squad they were listed in (national teams at tournaments, and clubs
        where squads are known)."""
        return await _call(lambda s: v1.get_player(s, player_id, expand="squads"))

    @server.tool(annotations=READ_ONLY)
    async def get_coach(coach_id: Id) -> CoachOut:  # pyright: ignore[reportUnusedFunction]
        """A coach and every team-season coached."""
        return await _call(lambda s: v1.get_coach(s, coach_id))

    return server

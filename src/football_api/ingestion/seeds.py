"""Typed loaders for the hand-curated seed files under `seeds/`."""

import re
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, RootModel, TypeAdapter, model_validator

from football_api.domain.enums import CompetitionFormat, CompetitionScope, TeamKind
from football_api.infra.settings import get_settings


class _Seed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Criterion = Literal[
    "goal_difference",
    "goals_for",
    "goal_ratio",
    "wins",
    "away_wins",
    "away_goals_for",
    "h2h_points",
    "h2h_goal_difference",
    "h2h_goals_for",
    "h2h_away_goals_for",
    "h2h_reapply",
    "opponents_points",
    "opponents_goal_difference",
    "opponents_goals_for",
]


class Bonus(_Seed):
    """Extra points for a win by `margin` goals or more, or for scoring `goals` or more whatever the
    result (historic-top-flights-from-wikipedia D4)."""

    margin: int | None = Field(default=None, ge=2)
    goals: int | None = Field(default=None, ge=1)
    points: int = Field(ge=1)

    @model_validator(mode="after")
    def _one_rule(self) -> "Bonus":
        if (self.margin is None) == (self.goals is None):
            raise ValueError("a bonus needs exactly one of `margin` or `goals`")
        return self

    def earned(self, goals_for: int, goals_against: int) -> int:
        if self.margin is not None:
            return self.points if goals_for - goals_against >= self.margin else 0
        assert self.goals is not None
        return self.points if goals_for >= self.goals else 0


class Points(_Seed):
    win: int
    draw: int
    loss: int = 0
    bonus: Bonus | None = None

    def for_result(self, goals_for: int, goals_against: int, *, won: bool | None = None) -> int:
        """Points for one match: `won` settles it when the score doesn't (a winner by penalties or
        an awarded match), otherwise the score decides. Any bonus is added."""
        if won is None:
            won = goals_for > goals_against if goals_for != goals_against else None
        base = self.draw if won is None else self.win if won else self.loss
        return base + (self.bonus.earned(goals_for, goals_against) if self.bonus else 0)


class StandingsEra(_Seed):
    """Ranking rules from a season on: points per result and tie-breakers (standings design D4)."""

    start: int = Field(alias="from", description="First season's start year this era applies to")
    points: Points
    tiebreakers: list[Criterion]


class WikipediaPin(_Seed):
    """A Wikipedia page at one revision: what a season sourced from Wikipedia reads (design D1), on
    English Wikipedia unless `wiki` names another (local-wikipedia-sources D1)."""

    title: str
    revision: int
    wiki: str = Field(default="en", pattern=r"^[a-z]{2,3}$", description="The wiki's language code")


class SquadSource(_Seed):
    style: Literal["more", "per-team", "wikipedia", "lineups"] = Field(
        description="The squad files' format, or `wikipedia`: the squads article is the only source of the "
        "season's squads (euro-and-copa-america-squads D1), or `lineups`: each club's squad is the players its "
        "events file names (club-squads-from-lineups D1)"
    )
    files: list[str] = Field(default_factory=lambda: list[str]())
    wikipedia: WikipediaPin | None = Field(
        default=None,
        description="The season's English Wikipedia squads article, pinned: its rows annotate the squad entries "
        "and its coach lines give the coaches (wikipedia-squads-and-coaches)",
    )
    sections: dict[str, str | None] | None = Field(
        default=None,
        description="With style `wikipedia`: the team QID a section heading names when the heading isn't one of the "
        "season's teams' names, or null for a squad the season leaves out (euro-and-copa-america-squads D2)",
    )

    clubs: dict[str, WikipediaPin] = Field(
        default_factory=lambda: dict[str, WikipediaPin](),
        description="With style `lineups`: each club's English Wikipedia season article, pinned, by the team's name in "
        "the events file; its squad and statistics sections annotate the club's entries (club-squads-from-lineups D2)",
    )

    @model_validator(mode="after")
    def _source(self) -> "SquadSource":
        if self.style == "lineups":
            if self.files or self.wikipedia is not None or self.sections is not None:
                raise ValueError("squads with style `lineups` take no files, `wikipedia` pin or `sections`")
            return self
        if self.clubs:
            raise ValueError("`clubs` is only for squads with style `lineups`")
        if self.style == "wikipedia":
            if self.wikipedia is None or self.files:
                raise ValueError("squads with style `wikipedia` need a `wikipedia` pin and no files")
        elif not self.files:
            raise ValueError(f"squads with style `{self.style}` need files")
        elif self.sections is not None:
            raise ValueError("`sections` is only for squads with style `wikipedia`")
        return self


_OPENFOOTBALL_FIELDS = ("file", "tz", "json_file", "events", "goals", "goals_wikipedia", "squads")
# Options of a Wikipedia season.
WIKIPEDIA_OPTIONS = (
    "wikipedia_grids", "wikipedia_boxes", "wikipedia_skip", "wikipedia_qids", "wikipedia_abandoned", "wikipedia_tables", "wikipedia_from",
    "wikipedia_redated",
    "wikipedia_readmitted",
    "wikipedia_eliminated",
    "wikipedia_row_qids", "wikipedia_partial_grid", "wikipedia_layout", "wikipedia_dates", "wikipedia_corrections",
)
# Season options left out of the season fingerprint while unset, so adding one doesn't change every season's.
OPTIONAL_FIELDS = (*WIKIPEDIA_OPTIONS, "rounds", "goals", "goals_wikipedia", "lineups_wikipedia")


class LineupPages(_Seed):
    """German Wikipedia pages whose `{{Fußball Gruppenspiel}}` templates give a season's line-ups,
    substitutions and cards (lineups-from-german-wikipedia D1)."""

    pages: list[WikipediaPin] = Field(min_length=1, description="The pages, each pinned to a revision, in reading order")
    tables: bool = Field(
        default=False,
        description="Also the line-up tables of the season's own English pages (`wikipedia_source`), for the matches no "
        "template gives (lineups-from-english-tables D3)",
    )
    cards: Literal["full", "partial"] = Field(
        default="full",
        description="`partial` when the templates plainly miss cards, which the season's coverage then says (D6)",
    )

    @model_validator(mode="after")
    def _distinct(self) -> "LineupPages":
        if len({(p.wiki, p.title) for p in self.pages}) != len(self.pages):
            raise ValueError("a line-up page is pinned twice")
        return self


class AbandonedMatch(_Seed):
    """A box for a match that was abandoned and then replayed: stored CANCELLED without a score
    (euro-and-copa-america-from-wikipedia D4)."""

    day: date = Field(alias="date")
    home: str = Field(description="Home team's QID")
    away: str = Field(description="Away team's QID")
    reason: str


class RedatedBox(_Seed):
    """A match box whose date the page gets wrong, such as a year outside the season: read on `date`
    instead (coppa-italia-from-italian-wikipedia D1)."""

    given: date = Field(description="The date the box gives")
    home: str = Field(description="The home club as the box shows it")
    away: str = Field(description="The away club as the box shows it")
    day: date = Field(alias="date", description="The date it was played")
    reason: str


class DatesSource(_Seed):
    """Another Wikipedia page that dates a league season read from results grids, matched to the grid's
    matches by home and away club; the grid keeps the scores (eredivisie-dates-from-other-wikis D1)."""

    layout: Literal["boxes", "paired_lists", "dated_grids"] = Field(
        description="How the page gives its matches, as `wikipedia_layout`; `dated_grids`, results grids with numbered "
        "columns whose cells' tooltips give each match's matchday and date, dating only the matches whose score the "
        "grid's agrees with (la-liga-dates-from-russian-wikipedia D1, D2)"
    )
    source: list[WikipediaPin] = Field(min_length=1, description="The pages, each pinned to a revision")
    qids: dict[str, str] | None = Field(
        default=None, min_length=1, description="As the season's `wikipedia_qids`, for the titles this page links"
    )
    row_qids: dict[str, str] | None = Field(
        default=None, min_length=1, description="As the season's `wikipedia_row_qids`, for the names this page shows"
    )
    tz: str = Field(default="UTC", description="IANA zone of the page's kickoff times")


_SCORE_TEXT = r"^\d+–\d+$"


class ScoreCorrection(_Seed):
    """One match whose stored score the corrections' page gives otherwise (settle-wikipedia-differences D1)."""

    home: str = Field(pattern=r"^Q\d+$", description="The home club's Wikidata QID, as stored")
    away: str = Field(pattern=r"^Q\d+$", description="The away club's Wikidata QID, as stored")
    was: str = Field(pattern=_SCORE_TEXT, description="The score the season's pages give, `1–0`: the correction applies only to it")
    score: str = Field(pattern=_SCORE_TEXT, description="The score the corrections' page gives, `1–2`")

    def goals(self, text: str) -> tuple[int, int]:
        home, away = text.split("–")
        return int(home), int(away)


class Corrections(_Seed):
    """Scores a second Wikipedia gives otherwise, where a third source sides with it
    (settle-wikipedia-differences D1, D2). The season credits the page."""

    source: WikipediaPin = Field(description="The page whose scores these are, pinned to a revision")
    evidence: str = Field(min_length=1, description="The third source that sides with the page, such as an RSSSF page")
    matches: list[ScoreCorrection] = Field(min_length=1)


class SeasonSource(_Seed):
    label: str
    start_year: int
    file: str | None = Field(default=None, description="openfootball text file; absent for a Wikipedia season")
    # A Wikipedia season's matches are date-only, so the zone only matters for openfootball files.
    tz: str = Field(default="UTC", description="IANA zone of the file's kickoff times, or `inline`")
    json_file: str | None = Field(default=None, alias="json")
    events: str | None = Field(
        default=None, description="openfootball `-full` text file with the season's lineups, substitutions and cards"
    )
    goals: str | None = Field(
        default=None,
        description="openfootball text file converted from OpenLigaDB whose goal lines, each with the running "
        "score, give this season's scorers (league-goals-from-openliga)",
    )
    squads: SquadSource | None = None
    wikipedia: str | None = Field(
        default=None, description="English Wikipedia article whose results grid verifies this season"
    )
    ranking: Literal["points", "points_per_game"] = "points"
    wikipedia_source: list[WikipediaPin] | None = Field(
        default=None,
        min_length=1,
        description="The season article and sub-articles, each pinned to a revision, that this season is read "
        "from instead of openfootball (season-sources)",
    )
    goals_wikipedia: list[WikipediaPin] | None = Field(
        default=None,
        min_length=1,
        description="The Wikipedia pages, each pinned to a revision, whose match boxes give the scorers of matches "
        "this openfootball season lists without them (fill-goals-from-match-boxes)",
    )
    lineups_wikipedia: LineupPages | None = Field(
        default=None,
        description="German Wikipedia pages whose match templates give the line-ups, substitutions and cards of "
        "a season without an events file (lineups-from-german-wikipedia)",
    )
    wikipedia_grids: list[str] | None = Field(
        default=None,
        min_length=1,
        description="Sections whose results grids a league season sourced from Wikipedia reads, when its pages "
        "have more than one grid (la-liga-history-from-wikipedia D4)",
    )
    wikipedia_boxes: list[str] | None = Field(
        default=None,
        min_length=1,
        description="Sections whose match boxes a league season sourced from Wikipedia also reads, besides its "
        "grids, such as a final after group grids (historic-top-flights-from-wikipedia D3)",
    )
    wikipedia_skip: list[str] | None = Field(
        default=None,
        min_length=1,
        description="Section headings whose match boxes a Wikipedia season doesn't read, such as qualifying rounds "
        "(cup-winners-cup-and-uefa-cup-from-wikipedia D3)",
    )
    wikipedia_qids: dict[str, str] | None = Field(
        default=None,
        min_length=1,
        description="Wikidata QIDs for club titles a box links to an article that doesn't exist "
        "(cup-winners-cup-and-uefa-cup-from-wikipedia D4)",
    )
    wikipedia_row_qids: dict[str, str] | None = Field(
        default=None,
        min_length=1,
        description="Wikidata QIDs for results grid rows by the name the row shows, for rows that link the same "
        "article; the column at the same position takes it too (eredivisie-and-primeira-liga D3)",
    )
    wikipedia_partial_grid: bool | None = Field(
        default=None,
        description="The season didn't play every pair both ways: a blank or dash grid cell is no match, not a "
        "cancelled one (argentina-and-brazil-top-flights D2)",
    )
    rounds: dict[str, str] | None = Field(
        default=None,
        min_length=1,
        description="Headings a season reads as the round label given, such as `Results: Group stage` for a "
        "tournament played as one round robin: a Wikipedia section heading or sub-article suffix, or a part of an openfootball round "
        "label (euro-and-copa-america-from-wikipedia D3, fix-world-cup-final-stages)",
    )
    wikipedia_abandoned: list[AbandonedMatch] | None = Field(
        default=None,
        min_length=1,
        description="Matches of a Wikipedia season that were abandoned and replayed (euro-and-copa-america-from-wikipedia D4)",
    )

    wikipedia_redated: list[RedatedBox] | None = Field(
        default=None,
        min_length=1,
        description="Match boxes of an Italian cup page whose dates the page gets wrong (coppa-italia-from-italian-wikipedia D1)",
    )

    wikipedia_readmitted: dict[str, str] | None = Field(
        default=None,
        min_length=1,
        description="Clubs of an Italian cup season, by QID, that lost a tie and still played the next round, "
        "with the page's reason (more-coppa-italia-seasons-from-italian-wikipedia D1)",
    )

    wikipedia_eliminated: dict[str, str] | None = Field(
        default=None,
        min_length=1,
        description="Clubs of a cup season, by QID, that won a tie and were then thrown out of the cup, so played no "
        "later round, with the page's reason (coupe-de-france-from-french-wikipedia D2)",
    )

    wikipedia_layout: Literal["lists", "unlinked_grids", "paired_lists", "boxes"] | None = Field(
        default=None,
        description="How a league season's pages give its matches when not as linked results grids: `lists`, one "
        "table per round with home, result and away columns; `unlinked_grids`, results grids whose rows show plain "
        "names and whose columns abbreviations (local-wikipedia-sources D3, D4); `paired_lists`, one table per pair "
        "of matchdays with both legs of each fixture in a row (serie-a-from-italian-wikipedia D1); `boxes`, one match "
        "box per match under its matchday's heading (eredivisie-from-dutch-wikipedia D1)",
    )

    wikipedia_corrections: Corrections | None = Field(
        default=None,
        description="Scores of a league season read from results grids that another Wikipedia page gives "
        "otherwise and a third source confirms (settle-wikipedia-differences D1)",
    )
    wikipedia_dates: DatesSource | None = Field(
        default=None,
        description="Another page whose dates and matchdays a league season read from results grids takes, each "
        "match by its clubs (eredivisie-dates-from-other-wikis D1)",
    )

    wikipedia_tables: bool | None = Field(
        default=None,
        description="Also read the results tables of a cup season's pages, besides its match boxes "
        "(domestic-cup-history-from-wikipedia D1, D2)",
    )
    wikipedia_from: str | None = Field(
        default=None,
        description="The earliest round a Wikipedia cup season keeps; the bracket is checked from it to the final "
        "(domestic-cup-history-from-wikipedia D4)",
    )

    @model_validator(mode="after")
    def _one_source(self) -> "SeasonSource":
        if self.wikipedia_source is not None:
            given = [f for f in (*_OPENFOOTBALL_FIELDS, "wikipedia") if f in self.model_fields_set]
            # List and box times are local (local-wikipedia-sources D3, eredivisie-from-dutch-wikipedia D2).
            if self.wikipedia_layout in ("lists", "boxes") and "tz" in given:
                given.remove("tz")
            if self.squads is not None and self.squads.style == "wikipedia":  # euro-and-copa-america-squads D1
                given.remove("squads")
            if "goals" in given:  # a league's openliga goals file (goals-files-for-wikipedia-seasons D1)
                given.remove("goals")
            if given:
                raise ValueError(f"season {self.label}: `wikipedia_source` excludes {', '.join(given)}")
            titles = [p.title for p in self.wikipedia_source]
            if len(titles) != len(set(titles)):
                raise ValueError(f"season {self.label}: a page is pinned twice")
            if self.wikipedia_dates is not None and self.wikipedia_layout not in (None, "unlinked_grids"):
                raise ValueError(f"season {self.label}: `wikipedia_dates` dates a season read from results grids")
        elif given := [f for f in WIKIPEDIA_OPTIONS if getattr(self, f) is not None]:
            raise ValueError(f"season {self.label}: `{given[0]}` needs `wikipedia_source`")
        elif self.file is None or "tz" not in self.model_fields_set:
            raise ValueError(f"season {self.label}: needs `file` and `tz`, or `wikipedia_source`")
        if self.squads is not None and self.squads.style == "lineups" and not self.events:
            raise ValueError(f"season {self.label}: squads with style `lineups` need an `events` file")
        if self.lineups_wikipedia is not None and self.events is not None:
            raise ValueError(f"season {self.label}: `lineups_wikipedia` excludes `events`")
        if self.goals_wikipedia is not None and len({p.title for p in self.goals_wikipedia}) != len(self.goals_wikipedia):
            raise ValueError(f"season {self.label}: a goal page is pinned twice")
        return self


class CompetitionSeed(_Seed):
    name: str
    country: str | None = None
    team_kind: TeamKind
    scope: CompetitionScope
    format: CompetitionFormat
    wikidata: str = Field(description="Wikidata QID; the competition's identity across syncs")
    seasons: list[SeasonSource] = Field(min_length=1)
    standings: list[StandingsEra] = Field(default_factory=list[StandingsEra])

    @model_validator(mode="after")
    def _unique_labels(self) -> "CompetitionSeed":
        labels = [s.label for s in self.seasons]
        if len(labels) != len(set(labels)):
            raise ValueError(f"{self.name}: duplicate season label")
        if self.format is not CompetitionFormat.LEAGUE and any(
            s.wikipedia_grids or s.wikipedia_boxes or s.wikipedia_row_qids or s.wikipedia_partial_grid
            or s.wikipedia_layout not in (None, "boxes") or s.wikipedia_dates
            for s in self.seasons
        ):
            raise ValueError(
                f"{self.name}: `wikipedia_grids`, `wikipedia_boxes`, `wikipedia_row_qids`, `wikipedia_partial_grid`, "
                "`wikipedia_dates` and a `wikipedia_layout` but `boxes` (coppa-italia-from-italian-wikipedia D1) are only "
                "for leagues, which are read from results grids or match lists"
            )
        starts = [e.start for e in self.standings]
        if starts != sorted(set(starts)):
            raise ValueError(f"{self.name}: standings eras must have increasing `from` years")
        return self

    def era(self, season: SeasonSource) -> StandingsEra | None:
        """The ranking rules `season` uses: the last era starting at or before it."""
        eras = [e for e in self.standings if e.start <= season.start_year]
        return eras[-1] if eras else None


class ScopedSpelling(_Seed):
    """An openfootball spelling that names this team only in seasons starting in [from, until]:
    `Yugoslavia` is the 1920–1992 team until 1992 and FR Yugoslavia from 1993."""

    name: str
    start: int | None = Field(default=None, alias="from")
    until: int | None = None

    @property
    def key(self) -> str:
        """The spelling's external reference: `Yugoslavia @1993-`, `Yugoslavia @-1992`."""
        return f"{self.name} @{self.start or ''}-{self.until or ''}"

    def covers(self, year: int) -> bool:
        return (self.start is None or year >= self.start) and (self.until is None or year <= self.until)


def parse_scoped_key(key: str) -> tuple[str, int | None, int | None] | None:
    """`Yugoslavia @1993-` → ("Yugoslavia", 1993, None); None for a plain spelling."""
    m = re.fullmatch(r"(.+) @(\d*)-(\d*)", key)
    return (m[1], int(m[2]) if m[2] else None, int(m[3]) if m[3] else None) if m else None


class TeamSeed(_Seed):
    name: str
    kind: TeamKind
    country: str | None
    wikidata: str | None = None
    openfootball: list[str | ScopedSpelling] = Field(
        default_factory=list[str | ScopedSpelling],
        description="Every openfootball spelling; none for a team known only from Wikipedia seasons, which its QID identifies",
    )
    reference_wikidata: list[str] = Field(
        default_factory=list[str],
        description="Other Wikidata items that verification references use for this same side "
        "(the Dutch East Indies of 1938 as Indonesia); never used for identity",
    )
    wikipedia: list[str] = Field(
        default_factory=list[str],
        description="Title-map keys of articles without a Wikidata item that name this team "
        "(`[es] Club Deportivo Larramendi`); without a QID, the first is its identity",
    )

    @model_validator(mode="after")
    def _identified(self) -> "TeamSeed":
        if not self.openfootball and not self.wikidata and not self.wikipedia:
            raise ValueError(f"team {self.name}: needs an openfootball spelling, a Wikidata QID or a Wikipedia title")
        return self

    @property
    def identity(self) -> str:
        """What a Wikipedia season names the team by: its QID, else its first title key."""
        return self.wikidata or (self.wikipedia[0] if self.wikipedia else "")

    @property
    def spelling_keys(self) -> list[str]:
        """The external-reference key of each spelling: the name itself, or a scoped key."""
        return [s if isinstance(s, str) else s.key for s in self.openfootball]


class PointsAdjustment(_Seed):
    """Points added to (or, negative, taken from) a team's table total, with why and where from."""

    competition: str = Field(description="Competition's Wikidata QID")
    season: str = Field(description="Season label")
    team: str = Field(description="Team's Wikidata QID, as in teams.yaml")
    points: int
    reason: str
    source: str
    effective: date | None = Field(default=None, description="Applies to tables as of this date on; whole season if absent")


class TieOrder(_Seed):
    """The final order of teams that results leave level (a play-off, lots, fair play)."""

    competition: str
    season: str
    order: list[str] = Field(min_length=2, description="Team QIDs, best first")
    reason: str
    source: str


class PlacedLast(_Seed):
    """Teams a sporting judge placed at the bottom of the final table whatever their points, such
    as Juventus in Serie A 2005-06 (historic-top-flights-from-wikipedia)."""

    competition: str
    season: str
    teams: list[str] = Field(min_length=1, description="Team QIDs, in their final order at the bottom")
    reason: str
    source: str


class AwardedWinner(_Seed):
    """An awarded match the source records with a level score (no goals awarded) that still has a
    winner: the win and the loss count, the goals stay as recorded."""

    competition: str
    season: str
    home: str = Field(description="Home team's QID")
    away: str = Field(description="Away team's QID")
    winner: Literal["home", "away"]
    reason: str
    source: str


class StandingsSeeds(_Seed):
    adjustments: list[PointsAdjustment] = Field(default_factory=list[PointsAdjustment])
    orders: list[TieOrder] = Field(default_factory=list[TieOrder])
    awards: list[AwardedWinner] = Field(default_factory=list[AwardedWinner])
    last: list[PlacedLast] = Field(default_factory=list[PlacedLast])

    def check(self, competitions: list[CompetitionSeed], teams: list[TeamSeed]) -> "StandingsSeeds":
        """Every entry must name a seeded competition, season and team (standings design D5)."""
        seasons = {(c.wikidata, s.label) for c in competitions for s in c.seasons}
        qids = {t.wikidata for t in teams if t.wikidata}
        entries: list[tuple[str, str, list[str]]] = [(a.competition, a.season, [a.team]) for a in self.adjustments]
        entries += [(o.competition, o.season, o.order) for o in self.orders]
        entries += [(w.competition, w.season, [w.home, w.away]) for w in self.awards]
        entries += [(p.competition, p.season, p.teams) for p in self.last]
        for competition, season, team_qids in entries:
            if (competition, season) not in seasons:
                raise ValueError(f"standings.yaml: no season {season!r} of competition {competition}")
            for qid in team_qids:
                if qid not in qids:
                    raise ValueError(f"standings.yaml: team {qid} is not in teams.yaml")
        return self


PlayedValue = Literal["FULL", "PARTIAL", "NONE"]


class AwardedMatch(_Seed):
    """How much of one awarded match was played (record-how-awarded-matches-ended D2)."""

    competition: str
    season: str
    home: str = Field(description="Home team's QID")
    away: str = Field(description="Away team's QID")
    played: PlayedValue
    reason: str
    source: str


class AwardedTeam(_Seed):
    """How much was played of every awarded match of a team from a date on: an expelled club's
    remaining fixtures."""

    competition: str
    season: str
    team: str = Field(description="Team's QID")
    start: date = Field(alias="from")
    played: PlayedValue
    reason: str
    source: str


class AwardedSeeds(_Seed):
    matches: list[AwardedMatch] = Field(default_factory=list[AwardedMatch])
    teams: list[AwardedTeam] = Field(default_factory=list[AwardedTeam])

    def check(self, competitions: list[CompetitionSeed], teams: list[TeamSeed]) -> "AwardedSeeds":
        """Every entry names a seeded competition, season and team; no match is listed twice, and a
        match entry doesn't repeat the value of a team entry for one of its teams."""
        seasons = {(c.wikidata, s.label) for c in competitions for s in c.seasons}
        qids = {t.wikidata for t in teams if t.wikidata}
        entries = [(m.competition, m.season, [m.home, m.away]) for m in self.matches]
        entries += [(t.competition, t.season, [t.team]) for t in self.teams]
        for competition, season, team_qids in entries:
            if (competition, season) not in seasons:
                raise ValueError(f"awarded.yaml: no season {season!r} of competition {competition}")
            for qid in team_qids:
                if qid not in qids:
                    raise ValueError(f"awarded.yaml: team {qid} is not in teams.yaml")
        seen: set[tuple[str, str, str, str]] = set()
        for m in self.matches:
            key = (m.competition, m.season, m.home, m.away)
            if key in seen:
                raise ValueError(f"awarded.yaml: {m.home} v {m.away} ({m.competition} {m.season}) listed twice")
            seen.add(key)
        team_values = {(t.competition, t.season, t.team): t.played for t in self.teams}
        if len(team_values) != len(self.teams):
            raise ValueError("awarded.yaml: a team is listed twice for one season")
        for m in self.matches:
            for qid in (m.home, m.away):
                if team_values.get((m.competition, m.season, qid)) == m.played:
                    raise ValueError(f"awarded.yaml: {m.home} v {m.away} repeats the team entry for {qid}")
        return self

    def played_for(
        self, competition: str, season: str, home: str | None, away: str | None, day: date | None
    ) -> PlayedValue | None:
        """The curated value for an awarded match: its own entry, else a team entry from `day` on."""
        for m in self.matches:
            if (m.competition, m.season, m.home, m.away) == (competition, season, home, away):
                return m.played
        for t in self.teams:
            if (t.competition, t.season) == (competition, season) and t.team in (home, away) and day is not None and day >= t.start:
                return t.played
        return None

    def season_entries(self, competition: str, season: str) -> list[_Seed]:
        """The entries of one season, for its sync fingerprint."""
        return [e for e in [*self.matches, *self.teams] if (e.competition, e.season) == (competition, season)]


class EntryRef(_Seed):
    """A squad entry: competition and team by Wikidata QID, season label, and the name as listed.
    With `role: coach`, a coaching entry and the name as its squads article writes it."""

    competition: str
    season: str
    team: str
    name: str
    role: Literal["player", "coach"] = "player"

    def describe(self) -> str:
        coach = ", coach" if self.role == "coach" else ""
        return f"{self.name} ({self.team}, {self.competition} {self.season}{coach})"


class PlayerOverride(_Seed):
    entries: list[EntryRef] = Field(min_length=1)
    source: str
    reason: str | None = None


class NameOverride(EntryRef):
    """A spelling goals and events use in one team-season (`name`) for the squad entry listed as `entry`."""

    entry: str
    source: str


class PlayerSeeds(_Seed):
    """`seeds/players.yaml`: corrections to the person identity rule (players-as-persons) and to
    name resolution (resolve-player-names)."""

    same: list[PlayerOverride] = Field(default_factory=lambda: list[PlayerOverride]())
    distinct: list[PlayerOverride] = Field(default_factory=lambda: list[PlayerOverride]())
    names: list[NameOverride] = Field(default_factory=lambda: list[NameOverride]())

    def names_for(self, competition: str, season: str) -> list[NameOverride]:
        return [n for n in self.names if (n.competition, n.season) == (competition, season)]

    def check(self, competitions: list[CompetitionSeed], teams: list[TeamSeed]) -> "PlayerSeeds":
        """Every entry and name names a seeded competition season and team; `same` lists two or more."""
        seasons = {(c.wikidata, s.label) for c in competitions for s in c.seasons}
        qids = {t.wikidata for t in teams if t.wikidata}
        refs: list[EntryRef] = [e for o in self.same + self.distinct for e in o.entries]
        for e in refs + list(self.names):
            if (e.competition, e.season) not in seasons:
                raise ValueError(f"players.yaml: no season {e.season!r} of competition {e.competition}")
            if e.team not in qids:
                raise ValueError(f"players.yaml: team {e.team} is not in teams.yaml")
        for override in self.same:
            if len(override.entries) < 2:
                raise ValueError(f"players.yaml: same ({override.source}) lists fewer than two entries")
        return self


def _load(path: Path) -> object:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


class CrossCheckSeason(_Seed):
    """One season's page in a second Wikipedia (cross-check-wikipedia-seasons D1)."""

    label: str = Field(description="The season's label, as in competitions.yaml")
    title: str
    revision: int
    qids: dict[str, str] | None = Field(default=None, min_length=1, description="QIDs for titles the grid links otherwise, as `wikipedia_qids`")


class CrossCheck(_Seed):
    """A second Wikipedia's results grids for a league's seasons, read only to compare their scores
    with the stored ones (cross-check-wikipedia-seasons D1, D2)."""

    competition: str = Field(pattern=r"^Q\d+$", description="The competition's Wikidata QID")
    wiki: str = Field(pattern=r"^[a-z]{2,3}$")
    layout: Literal["grids", "numbered_grids"] = Field(
        description="`grids`, rows and columns linking their clubs; `numbered_grids`, columns numbered 1 to N in row order"
    )
    seasons: list[CrossCheckSeason] = Field(min_length=1)

    def pin(self, season: CrossCheckSeason) -> WikipediaPin:
        return WikipediaPin(title=season.title, revision=season.revision, wiki=self.wiki)


def load_cross_checks(path: Path | None = None) -> list[CrossCheck]:
    file = path or get_settings().seeds_dir / "cross_checks.yaml"
    return TypeAdapter(list[CrossCheck]).validate_python(_load(file) or []) if file.exists() else []


def load_competitions(path: Path | None = None) -> list[CompetitionSeed]:
    data = _load(path or get_settings().seeds_dir / "competitions.yaml")
    competitions = TypeAdapter(list[CompetitionSeed]).validate_python(data)
    qids = [c.wikidata for c in competitions]
    if len(qids) != len(set(qids)):
        raise ValueError("duplicate Wikidata QID in competitions.yaml")
    return competitions


def load_teams(path: Path | None = None) -> list[TeamSeed]:
    data = _load(path or get_settings().seeds_dir / "teams.yaml")
    teams = TypeAdapter(list[TeamSeed]).validate_python(data)
    seen_qids: dict[str, str] = {}
    seen_aliases: dict[str, str] = {}
    seen_keys: dict[str, str] = {}
    for team in teams:
        for key in team.wikipedia:
            if key in seen_keys:
                raise ValueError(f"Wikipedia title {key!r} listed under both {seen_keys[key]} and {team.name}")
            seen_keys[key] = team.name
        if team.wikidata:
            if team.wikidata in seen_qids:
                raise ValueError(f"Wikidata {team.wikidata} listed under both {seen_qids[team.wikidata]} and {team.name}")
            seen_qids[team.wikidata] = team.name
        for alias in team.spelling_keys:
            if alias in seen_aliases:
                raise ValueError(f"openfootball alias {alias!r} listed under both {seen_aliases[alias]} and {team.name}")
            seen_aliases[alias] = team.name
    scoped: dict[str, list[tuple[ScopedSpelling, str]]] = {}
    for team in teams:
        for spelling in team.openfootball:
            if isinstance(spelling, ScopedSpelling):
                scoped.setdefault(spelling.name, []).append((spelling, team.name))
    for name, ranges in scoped.items():
        if name in seen_aliases:
            raise ValueError(f"openfootball alias {name!r} is both plain ({seen_aliases[name]}) and year-scoped")
        for i, (a, team_a) in enumerate(ranges):
            for b, team_b in ranges[i + 1 :]:
                if (a.until is None or b.start is None or a.until >= b.start) and (b.until is None or a.start is None or b.until >= a.start):
                    raise ValueError(f"openfootball alias {name!r}: years overlap for {team_a} and {team_b}")
    for team in teams:
        for qid in team.reference_wikidata:
            if qid in seen_qids:
                raise ValueError(f"{team.name}: reference Wikidata {qid} is {seen_qids[qid]}'s own item")
    return teams


def load_standings(
    path: Path | None = None, competitions: list[CompetitionSeed] | None = None, teams: list[TeamSeed] | None = None
) -> StandingsSeeds:
    """`seeds/standings.yaml`, checked against the competition and team seeds."""
    seeds_dir = get_settings().seeds_dir
    path = path or seeds_dir / "standings.yaml"
    data: object = _load(path) if path.exists() else None
    seeds = StandingsSeeds.model_validate(data or {})
    return seeds.check(
        competitions if competitions is not None else load_competitions(),
        teams if teams is not None else load_teams(),
    )


class VenueSeed(_Seed):
    """A ground a Wikipedia match box links, by its Wikidata QID (eredivisie-venues-and-red-cards D2)."""

    name: str = Field(description="The name the most recent pinned season's boxes give the ground")
    city: str
    country: str | None = Field(default=None, description="ISO 3166-1 alpha-2, like teams")


class VenueSeeds(RootModel[dict[str, VenueSeed]]):
    """The whole venue seed, as one entry of a season's fingerprint."""


_VENUE_QID = re.compile(r"Q[1-9]\d*")


def load_venues(path: Path | None = None) -> dict[str, VenueSeed]:
    """`seeds/venues.yaml`: Wikidata QID → the venue's name, city and country."""
    path = path or get_settings().seeds_dir / "venues.yaml"
    data: object = _load(path) if path.exists() else None
    venues = TypeAdapter(dict[str, VenueSeed]).validate_python(data or {})
    if bad := sorted(q for q in venues if not _VENUE_QID.fullmatch(q)):
        raise ValueError(f"venues.yaml: {bad[0]!r} is not a Wikidata QID")
    if len({(v.name, v.city) for v in venues.values()}) != len(venues):
        raise ValueError("venues.yaml: two grounds share a name and city")
    return venues


def load_awarded(
    path: Path | None = None, competitions: list[CompetitionSeed] | None = None, teams: list[TeamSeed] | None = None
) -> AwardedSeeds:
    """`seeds/awarded.yaml`, checked against the competition and team seeds."""
    path = path or get_settings().seeds_dir / "awarded.yaml"
    data: object = _load(path) if path.exists() else None
    seeds = AwardedSeeds.model_validate(data or {})
    return seeds.check(
        competitions if competitions is not None else load_competitions(),
        teams if teams is not None else load_teams(),
    )


def load_players(
    path: Path | None = None, competitions: list[CompetitionSeed] | None = None, teams: list[TeamSeed] | None = None
) -> PlayerSeeds:
    """`seeds/players.yaml`, checked against the competition and team seeds."""
    path = path or get_settings().seeds_dir / "players.yaml"
    data: object = _load(path) if path.exists() else None
    seeds = PlayerSeeds.model_validate(data or {})
    return seeds.check(
        competitions if competitions is not None else load_competitions(),
        teams if teams is not None else load_teams(),
    )

"""Scorers by name: goals of team-seasons without a squad linked to people by the scorer's name
(link-scorers-by-name).

Runs after the identity pass, over every season, because a player's spellings and the people they
match come from many seasons and competitions. The result is a pure function of the stored data:
a goal this pass links never makes its person a candidate (D3).
"""

import logging
import re
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from sqlalchemy import Integer, String, bindparam, case, cast, delete, exists, extract, func, select, text, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.asyncio import AsyncSession

from football_api.domain.enums import EntityType, PlayersCoverage, Side
from football_api.infra.models import ExternalRef, Goal, Match, Person, PersonAlias, PlayerTeamSeason, Season
from football_api.ingestion.openfootball.names import fold, short_name_matches

log = logging.getLogger(__name__)

NAME_WINDOW = 10  # years between a goal and a candidate spelling (link-scorers-by-name D4)
CAREER = 20  # the most years one name's clubs may span to be one person (people-from-scorer-names D2)


@dataclass(frozen=True)
class Known:
    """A person known at a team in a year, by one spelling (D3)."""

    person_id: uuid.UUID
    spelling: str
    team_id: uuid.UUID
    year: int


@dataclass(frozen=True)
class NamedGoal:
    """A goal the pass decides: its source's spelling, its scoring team and its year (D2)."""

    id: uuid.UUID
    listed: str
    team_id: uuid.UUID
    year: int


type Outcome = tuple[uuid.UUID | None, str]  # (person, or None and the name to keep)


def abbreviated(name: str) -> bool:
    return any(w.endswith(".") for w in name.split())


def _surname(name: str) -> str:
    parts = fold(name).split()
    return parts[-1] if parts else ""


def spelling_matches(name: str, spelling: str) -> bool:
    """`name` names the person written `spelling`: the same folded, or aligned from the surname
    with each word equal or abbreviated (`H. Kane`, `Harry Kane`)."""
    return fold(name) == fold(spelling) or short_name_matches(name, spelling)


class _Resolver:
    def __init__(self, goals: Sequence[NamedGoal], known: Iterable[Known]) -> None:
        self.by_team: dict[uuid.UUID, list[Known]] = defaultdict(list)
        self.by_surname: dict[str, list[Known]] = defaultdict(list)
        for k in known:
            self.by_team[k.team_id].append(k)
            self.by_surname[_surname(k.spelling)].append(k)
        # The club's full spellings among these goals' own source names (D4 step 3).
        self.fulls: dict[uuid.UUID, list[tuple[str, int]]] = defaultdict(list)
        for g in goals:
            if len(g.listed.split()) > 1 and not abbreviated(g.listed):
                self.fulls[g.team_id].append((g.listed, g.year))

    @staticmethod
    def _people(name: str, year: int, candidates: Iterable[Known]) -> set[uuid.UUID]:
        return {k.person_id for k in candidates if abs(k.year - year) <= NAME_WINDOW and spelling_matches(name, k.spelling)}

    def resolve(self, g: NamedGoal) -> Outcome:
        steps = [self.by_team.get(g.team_id, [])]
        if len(g.listed.split()) > 1:
            steps.append(self.by_surname.get(_surname(g.listed), []))
        for candidates in steps:
            people = self._people(g.listed, g.year, candidates)
            if len(people) == 1:
                return next(iter(people)), g.listed
            if people:
                return None, g.listed
        if abbreviated(g.listed):
            spellings: dict[str, Counter[str]] = defaultdict(Counter)
            for spelling, year in self.fulls.get(g.team_id, []):
                if abs(year - g.year) <= NAME_WINDOW and short_name_matches(g.listed, spelling):
                    spellings[fold(spelling)][spelling] += 1
            if len(spellings) == 1:
                written = next(iter(spellings.values()))
                return None, min(written, key=lambda s: (-written[s], s))
        return None, g.listed


@dataclass(frozen=True)
class LeftGoal:
    """A goal the name pass leaves unlinked, with the name it keeps (people-from-scorer-names D1)."""

    id: uuid.UUID
    name: str
    team_id: uuid.UUID
    year: int
    person_id: uuid.UUID | None  # the person it points at now, if any
    listed: str = ""  # its source's spelling, when the name kept is the club's full one


def _span(goals: Sequence[LeftGoal]) -> tuple[int, int]:
    years = [g.year for g in goals]
    return min(years), max(years)


_INITIAL = re.compile(r"(?<![^\s.-])([A-Z])\.(?=\w)")


def spaced(name: str) -> str:
    """The name with a space after each initial's dot (`A.Plea` → `A. Plea`, `J.-P.Mateta` → `J.-P. Mateta`)."""
    return _INITIAL.sub(r"\1. ", name).replace(".  ", ". ").replace(". -", ".-")


def by_club_goals(by_club: dict[tuple[uuid.UUID, str], list[LeftGoal]]) -> Iterable[LeftGoal]:
    return (g for gs in by_club.values() for g in gs)


def name_people(goals: Iterable[LeftGoal]) -> list[list[LeftGoal]]:
    """The unlinked goals of two or more written name words, grouped into people (D2): one club and
    one folded name, split where seasons are more than NAME_WINDOW years apart; an abbreviated name
    joins the club's one full name it abbreviates. Full names of several clubs join when their years
    follow one another, a player being at one club at a time, and only when an abbreviation somewhere
    shows the name's first word is a given name (`F. Niederlechner`); namesakes in the same years never
    join."""
    by_club: dict[tuple[uuid.UUID, str], list[LeftGoal]] = defaultdict(list)
    for g in goals:
        name = spaced(g.name)
        if len(name.split()) >= 2:
            by_club[(g.team_id, fold(name))].append(g)
    spellings: dict[tuple[uuid.UUID, str], str] = {k: spaced(v[0].name) for k, v in by_club.items()}
    # Folded full names an abbreviation matched, here or when the club's full spelling replaced it.
    given: set[str] = {fold(spaced(g.name)) for g in by_club_goals(by_club) if abbreviated(spaced(g.listed)) and not abbreviated(spaced(g.name))}
    for key in sorted(k for k in by_club if abbreviated(spellings[k])):
        team, _ = key
        fulls = [k for k in by_club if k[0] == team and not abbreviated(spellings[k]) and short_name_matches(spellings[key], spellings[k])]
        given |= {k[1] for k in fulls}
        if len(fulls) == 1:
            by_club[fulls[0]] += by_club.pop(key)
    clusters: list[list[LeftGoal]] = []
    for key in sorted(by_club, key=lambda k: (str(k[0]), k[1])):
        run: list[LeftGoal] = []
        for g in sorted(by_club[key], key=lambda g: (g.year, str(g.id))):
            if run and g.year - run[-1].year > NAME_WINDOW:
                clusters.append(run)
                run = []
            run.append(g)
        clusters.append(run)
    by_name: dict[str, list[list[LeftGoal]]] = defaultdict(list)
    for c in clusters:
        full = [g for g in c if not abbreviated(spaced(g.name))]
        if full and fold(spaced(full[0].name)) in given:
            by_name[fold(spaced(full[0].name))].append(c)
    joined: set[int] = set()
    out: list[list[LeftGoal]] = []
    for same in by_name.values():
        if len({c[0].team_id for c in same}) < 2:
            continue
        spans = sorted((_span(c), i) for i, c in enumerate(same))
        disjoint = all(spans[i][0][1] < spans[i + 1][0][0] <= spans[i][0][1] + NAME_WINDOW for i in range(len(spans) - 1))
        if disjoint and max(s[0][1] for s in spans) - spans[0][0][0] <= CAREER:
            out.append([g for c in same for g in c])
            joined |= {id(c) for c in same}
    out += [c for c in clusters if id(c) not in joined]
    return out


def resolve_names(goals: Sequence[NamedGoal], known: Iterable[Known]) -> dict[uuid.UUID, Outcome]:
    """Each goal's person, or the name it keeps (ingestion: Scorers by name, Scorer name steps)."""
    resolver = _Resolver(goals, known)
    return {g.id: resolver.resolve(g) for g in goals}


@dataclass
class NameReport:
    goals: int = 0  # goals the pass decides
    linked: int = 0  # of them, referencing a person
    respelled: int = 0  # of them, keeping the club's full spelling
    named_people: int = 0  # people of unlinked names alone (people-from-scorer-names)
    named_goals: int = 0  # goals linked to them
    changed: int = 0  # goals written


async def _load(session: AsyncSession) -> tuple[list[NamedGoal], list[Known], dict[uuid.UUID, tuple[uuid.UUID | None, str | None]]]:
    scoring_team = case(((Goal.side == Side.HOME) != Goal.is_own_goal, Match.home_team_id), else_=Match.away_team_id)
    year = cast(func.coalesce(extract("year", Season.starts_on), extract("year", Match.kickoff_utc)), Integer)
    squad = exists().where(PlayerTeamSeason.team_id == scoring_team, PlayerTeamSeason.season_id == Match.season_id)

    goals: list[NamedGoal] = []
    current: dict[uuid.UUID, tuple[uuid.UUID | None, str | None]] = {}
    known: list[Known] = []
    rows = await session.execute(
        select(Goal.id, Goal.scorer_listed_name, scoring_team, year, Goal.scorer_player_id, Goal.scorer_name, squad, Goal.scorer_qid)
        .join(Match, Match.id == Goal.match_id)
        .join(Season, Season.id == Match.season_id)
        .where(Goal.scorer_player_id.is_not(None) | Goal.scorer_listed_name.is_not(None), year.is_not(None))
    )
    linked_goals: set[tuple[uuid.UUID, uuid.UUID, int]] = set()
    for gid, listed, team, y, pid, name, has_squad, qid in rows:
        if qid is None and not has_squad and listed is not None:
            goals.append(NamedGoal(gid, listed, team, y))
            current[gid] = (pid, name)
        elif pid is not None:
            # Linked by squad or by QID: its person is known at the scoring team (D3).
            linked_goals.add((pid, team, y))
    names = {pid: name for pid, name in await session.execute(select(Person.id, Person.display_name))}
    for pid, team, y in linked_goals:
        known.append(Known(pid, names[pid], team, y))
    entries = await session.execute(
        select(
            PlayerTeamSeason.player_id,
            PlayerTeamSeason.listed_name,
            PlayerTeamSeason.team_id,
            extract("year", func.coalesce(Season.starts_on, Season.ends_on)),
        )
        .join(Season, Season.id == PlayerTeamSeason.season_id)
        .where(Season.starts_on.is_not(None) | Season.ends_on.is_not(None))
    )
    for pid, listed, team, y in entries:
        known.append(Known(pid, listed, team, int(y)))
        known.append(Known(pid, names[pid], team, int(y)))
    return goals, known, current


_UUIDS = ARRAY(PG_UUID(as_uuid=True))
SCORER_NAME = "scorer_name"  # the external_ref source marking a person of unlinked names alone (D3)


def keep_ids(people: Sequence[Sequence[LeftGoal]], marked: set[uuid.UUID]) -> list[uuid.UUID | None]:
    """Each person keeps the marked person most of its goals point at, the larger person first; None:
    a new person (D3)."""
    order = sorted(range(len(people)), key=lambda i: (-len(people[i]), min(str(g.id) for g in people[i])))
    taken: set[uuid.UUID] = set()
    ids: list[uuid.UUID | None] = [None] * len(people)
    for i in order:
        counts = Counter(g.person_id for g in people[i] if g.person_id in marked)
        for candidate, _ in sorted(counts.items(), key=lambda kv: (-kv[1], str(kv[0]))):
            if candidate is not None and candidate not in taken:
                ids[i] = candidate
                taken.add(candidate)
                break
    return ids


def _display(goals: Sequence[LeftGoal]) -> str:
    """The most written full spelling, else the most written; the first in order on a tie."""
    written = Counter(spaced(g.name) for g in goals)
    full = [n for n in written if not abbreviated(n)] or list(written)
    return min(full, key=lambda n: (-written[n], n))


async def _name_people(
    session: AsyncSession, goals: Sequence[NamedGoal], outcomes: dict[uuid.UUID, Outcome], current: dict[uuid.UUID, tuple[uuid.UUID | None, str | None]],
    report: NameReport,
) -> tuple[dict[uuid.UUID, Outcome], list[Person]]:
    """Outcomes with the unlinked goals of two or more name words pointing at people of their own (D2,
    D3), and the marked people no longer needed: each becomes an alias of whoever takes most of its
    goals, and the caller deletes it once its goals have moved."""
    marked = {
        r.entity_id: r
        for r in await session.scalars(select(ExternalRef).where(ExternalRef.entity_type == EntityType.PLAYER, ExternalRef.source == SCORER_NAME))
    }
    by_id = {g.id: g for g in goals}
    left = [
        LeftGoal(gid, name, by_id[gid].team_id, by_id[gid].year, current[gid][0], by_id[gid].listed)
        for gid, (pid, name) in outcomes.items()
        if pid is None
    ]
    people = name_people(left)
    ids = keep_ids(people, set(marked))
    persons = {p.id: p for p in await session.scalars(select(Person).where(Person.id.in_(set(marked))))} if marked else {}
    out = dict(outcomes)
    for group, pid in zip(people, ids, strict=True):
        name = _display(group)
        if pid is None:
            person = Person(display_name=name)
            session.add(person)
            await session.flush()
            session.add(ExternalRef(entity_type=EntityType.PLAYER, entity_id=person.id, source=SCORER_NAME, source_id=str(person.id)))
            pid = person.id
        elif persons[pid].display_name != name:
            persons[pid].display_name = name
        for g in group:
            out[g.id] = (pid, name)
        report.named_people += 1
        report.named_goals += len(group)
    used = {pid for pid in ids if pid is not None}
    # A marked person no longer needed: an alias of the person most of its goals now point at.
    went: dict[uuid.UUID, Counter[uuid.UUID]] = defaultdict(Counter)
    for gid, (old, _) in current.items():
        if old is not None and old in marked and old not in used and (new := out.get(gid, (None, ""))[0]) is not None:
            went[old][new] += 1
    retired: list[Person] = []
    for old in sorted(set(marked) - used, key=str):
        await session.delete(marked[old])
        retired.append(persons[old])
        if went.get(old):
            target = min(went[old].items(), key=lambda kv: (-kv[1], str(kv[0])))[0]
            await session.execute(update(PersonAlias).where(PersonAlias.person_id == old).values(person_id=target))
            session.add(PersonAlias(alias_id=old, person_id=target))
        else:
            await session.execute(delete(PersonAlias).where(PersonAlias.person_id == old))
    await session.flush()
    return out, retired


async def link_scorers_by_name(session: AsyncSession) -> NameReport:
    """Point each goal of a team-season without a squad at the person its scorer name resolves to,
    or keep a name; only the goals that differ are written (D1)."""
    goals, known, current = await _load(session)
    report = NameReport(goals=len(goals))
    resolved = resolve_names(goals, known)
    for pid, _ in resolved.values():
        report.linked += pid is not None
    outcomes, retired = await _name_people(session, goals, resolved, current, report)
    listed = {g.id: g.listed for g in goals}
    changes: list[tuple[uuid.UUID, uuid.UUID | None, str | None]] = []
    for gid, (pid, name) in outcomes.items():
        if pid is None and name != listed[gid]:
            report.respelled += 1
        wanted = (pid, None if pid is not None else name)
        if current[gid] != wanted:
            changes.append((gid, *wanted))
    report.changed = len(changes)
    if changes:
        ids, pids, names = (list(col) for col in zip(*sorted(changes, key=lambda c: c[0]), strict=True))
        await session.execute(
            text(
                """
                UPDATE goal g SET scorer_player_id = v.pid, scorer_name = v.name
                FROM unnest(:ids, :pids, :names) AS v(id, pid, name)
                WHERE g.id = v.id
                """
            ).bindparams(bindparam("ids", type_=_UUIDS), bindparam("pids", type_=_UUIDS), bindparam("names", type_=ARRAY(String))),
            {"ids": ids, "pids": pids, "names": names},
        )
    # People of names alone no longer needed go; a goal another pass left on one keeps its name (D3).
    for old in retired:
        await session.execute(
            update(Goal).where(Goal.scorer_player_id == old.id).values(scorer_player_id=None, scorer_name=old.display_name)
        )
        await session.delete(old)
    await session.flush()
    return report



async def annotate_lineup_entries(session: AsyncSession) -> int:
    """Squad entries from line-ups that no club article annotated take the QID of the one person with
    a QID the scorer-name steps find for their name, club and year (club-squads-from-lineups D4).
    Runs before the identity pass, over every season, so the result doesn't depend on which seasons
    synced first; the QIDs it gave are decided again each time. Returns the number of entries annotated."""
    year = cast(extract("year", func.coalesce(Season.starts_on, Season.ends_on)), Integer)
    rows = (
        await session.execute(
            select(PlayerTeamSeason, Season.players_coverage, year)
            .join(Season, Season.id == PlayerTeamSeason.season_id)
            .where(year.is_not(None))
        )
    ).all()
    of_qid: dict[uuid.UUID, str] = {}
    known: list[Known] = []
    held: Counter[tuple[uuid.UUID, uuid.UUID, str]] = Counter()
    left: list[tuple[PlayerTeamSeason, NamedGoal]] = []
    for entry, coverage, y in rows:
        # An article annotates with a name; a QID without one is this pass's own.
        if coverage is PlayersCoverage.APPEARED and entry.wikipedia_name is None:
            left.append((entry, NamedGoal(uuid.uuid4(), entry.listed_name, entry.team_id, y)))
        elif entry.wikidata_id is not None:
            key = uuid.uuid5(uuid.NAMESPACE_URL, entry.wikidata_id)
            of_qid[key] = entry.wikidata_id
            held[(entry.team_id, entry.season_id, entry.wikidata_id)] += 1
            for spelling in {entry.listed_name, entry.wikipedia_name}:
                if spelling is not None:
                    known.append(Known(key, spelling, entry.team_id, y))
    outcomes = resolve_names([g for _, g in left], known)
    chosen = {g.id: of_qid[p] for _, g in left if (p := outcomes[g.id][0]) is not None}
    # A QID another entry of the team-season holds, or two entries would take, is neither's: one person
    # plays once in a season (players-as-persons D2).
    wanted = Counter((e.team_id, e.season_id, chosen[g.id]) for e, g in left if g.id in chosen)
    annotated = 0
    for entry, g in left:
        qid = chosen.get(g.id)
        if qid is not None and (held[(entry.team_id, entry.season_id, qid)] or wanted[(entry.team_id, entry.season_id, qid)] > 1):
            qid = None
        if entry.wikidata_id != qid:
            entry.wikidata_id = qid
        annotated += qid is not None
    await session.flush()
    return annotated

"""Person identity: group every squad entry into people (change players-as-persons, design D2).

The grouping is a pure function of the entries and `seeds/players.yaml`, so its result doesn't
depend on which competitions synced or in what order. Entries are role-agnostic: a future
coaching role can feed the same pass (D7).
"""

import logging
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import bindparam, delete, select, text, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from football_api.domain.enums import EntityType
from football_api.infra.models import Competition, ExternalRef, Person, PersonAlias, PlayerTeamSeason, Season, Team
from football_api.ingestion.openfootball.names import fold
from football_api.ingestion.seeds import EntryRef, PlayerSeeds

log = logging.getLogger(__name__)

WIKIDATA = "wikidata"

type EntryKey = tuple[uuid.UUID, uuid.UUID, str]  # (team_id, season_id, listed_name)


class IdentityError(Exception):
    """An override that can't be applied: an unknown entry, or one person twice in a season."""


@dataclass(frozen=True)
class Entry:
    """One person in one team-season, with what that squad says about them."""

    key: EntryKey
    name: str
    birth_year: int | None
    dob: date | None
    nationality: str | None
    person_id: uuid.UUID | None = None
    recency: tuple[date, str] = (date.min, "")  # season start, then label: later is more recent
    ref: EntryRef | None = None
    given_name: str | None = None
    family_name: str | None = None
    position: str | None = None
    competition_id: uuid.UUID | None = None

    @property
    def season_id(self) -> uuid.UUID:
        return self.key[1]


@dataclass
class _Group:
    entries: list[Entry] = field(default_factory=lambda: list[Entry]())

    @property
    def seasons(self) -> set[uuid.UUID]:
        return {e.season_id for e in self.entries}

    def has_nationality(self, nationality: str) -> bool:
        return any(e.nationality == nationality for e in self.entries)

    def accepts(self, entries: Iterable[Entry]) -> bool:
        """A person is in at most one squad per season."""
        return self.seasons.isdisjoint(e.season_id for e in entries)


def _by_season(entries: Sequence[Entry]) -> list[list[Entry]]:
    """`entries` split so that no part has two of one season (a source listing a person twice)."""
    parts: list[list[Entry]] = []
    for e in entries:
        part = next((p for p in parts if all(x.season_id != e.season_id for x in p)), None)
        if part is None:
            parts.append([e])
        else:
            part.append(e)
    return parts


def _sort_key(e: Entry) -> tuple[str, str, str, str]:
    return (str(e.key[1]), str(e.key[0]), e.key[2], e.name)


def group_by_rule(entries: Iterable[Entry]) -> list[list[Entry]]:
    """People by the identity rule (ingestion spec, Player identity).

    Same folded name and birth year, and either the same date of birth or, when one is unknown,
    the same nationality. An entry without a date of birth that would join more than one person
    stays its own, with the other dob-less entries of its nationality.
    """
    buckets: dict[tuple[str, int], list[Entry]] = defaultdict(list)
    groups: list[list[Entry]] = []
    for e in sorted(entries, key=_sort_key):
        if e.birth_year is None:
            groups.append([e])
        else:
            buckets[(fold(e.name), e.birth_year)].append(e)
    for bucket in buckets.values():
        by_dob: dict[date, list[Entry]] = defaultdict(list)
        undated: dict[str | None, list[Entry]] = defaultdict(list)
        for e in bucket:
            if e.dob is not None:
                by_dob[e.dob].append(e)
            else:
                undated[e.nationality].append(e)
        dated = [_Group(part) for dob in sorted(by_dob) for part in _by_season(by_dob[dob])]
        extra: list[_Group] = []
        for nationality in sorted(undated, key=lambda n: n or ""):
            for part in _by_season(undated[nationality]):
                candidates = [g for g in dated if nationality is not None and g.has_nationality(nationality)]
                if len(candidates) == 1 and candidates[0].accepts(part):
                    candidates[0].entries.extend(part)
                else:
                    extra.append(_Group(part))
        groups += [g.entries for g in dated + extra]
    return groups


def group_entries(entries: Sequence[Entry], seeds: PlayerSeeds) -> list[list[Entry]]:
    """People by the rule, corrected by the seed: `distinct` entries form a person of their own,
    and `same` joins the people holding its entries."""
    by_ref = {e.ref: e for e in entries if e.ref is not None}
    synced = {(r.competition, r.season) for r in by_ref}

    def resolve(refs: Sequence[EntryRef], kind: str) -> list[Entry]:
        """The entries of seasons in the database; one missing from a synced season is an error."""
        present = [r for r in refs if (r.competition, r.season) in synced]
        missing = [r for r in present if r not in by_ref]
        if missing:
            raise IdentityError(f"players.yaml {kind}: no squad entry {', '.join(r.describe() for r in missing)}")
        return [by_ref[r] for r in present]

    apart = [group for o in seeds.distinct if (group := resolve(o.entries, "distinct"))]
    pinned = {e.key for group in apart for e in group}
    if sum(len(g) for g in apart) != len(pinned):
        raise IdentityError("players.yaml: an entry is listed in more than one distinct override")
    groups = group_by_rule(e for e in entries if e.key not in pinned) + apart

    for override in seeds.same:
        joined = resolve(override.entries, "same")
        if len(joined) < 2:
            continue  # its seasons aren't all synced (a scoped database)
        keys = {e.key for e in joined}
        hit = [g for g in groups if any(e.key in keys for e in g)]
        merged = [e for g in hit for e in g]
        if len({e.season_id for e in merged}) != len(merged):
            raise IdentityError(f"players.yaml same ({override.source}): one person twice in a season")
        groups = [g for g in groups if not any(e.key in keys for e in g)] + [merged]
    return groups


def assign_ids(groups: Sequence[Sequence[Entry]]) -> list[uuid.UUID | None]:
    """Each group keeps the UUID most of its entries point at, the oldest on a tie; a UUID two
    groups want goes to the larger. None: the group needs a new person."""
    order = sorted(range(len(groups)), key=lambda i: (-len(groups[i]), min(_sort_key(e) for e in groups[i])))
    taken: set[uuid.UUID] = set()
    ids: list[uuid.UUID | None] = [None] * len(groups)
    for i in order:
        counts = Counter(e.person_id for e in groups[i] if e.person_id is not None)
        for candidate, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            if candidate not in taken:
                ids[i] = candidate
                taken.add(candidate)
                break
    return ids


def display_spelling(entries: Sequence[Entry]) -> Entry:
    """The entry whose spelling shows: the one with diacritics when spellings differ only in
    accents, case or punctuation, the most recent otherwise (and on a tie)."""
    latest = sorted(entries, key=lambda e: e.recency)
    if len({fold(e.name) for e in entries}) == 1:
        return max(reversed(latest), key=lambda e: sum(not c.isascii() for c in e.name))
    return latest[-1]


def describe(entries: Sequence[Entry]) -> str:
    return "; ".join(f"{e.ref.describe() if e.ref else e.name}" for e in entries)


# --- database ------------------------------------------------------------------------


async def load_entries(session: AsyncSession) -> list[Entry]:
    comp_ref = aliased(ExternalRef)
    team_ref = aliased(ExternalRef)
    rows = await session.execute(
        select(PlayerTeamSeason, Season.label, Season.starts_on, Season.competition_id, comp_ref.source_id, team_ref.source_id)
        .join(Season, Season.id == PlayerTeamSeason.season_id)
        .join(Competition, Competition.id == Season.competition_id)
        .join(Team, Team.id == PlayerTeamSeason.team_id)
        .outerjoin(
            comp_ref,
            (comp_ref.entity_type == EntityType.COMPETITION)
            & (comp_ref.source == WIKIDATA)
            & (comp_ref.entity_id == Competition.id),
        )
        .outerjoin(
            team_ref,
            (team_ref.entity_type == EntityType.TEAM) & (team_ref.source == WIKIDATA) & (team_ref.entity_id == Team.id),
        )
    )
    entries: list[Entry] = []
    for pts, label, starts_on, competition_id, comp_qid, team_qid in rows:
        ref = EntryRef(competition=comp_qid, season=label, team=team_qid, name=pts.listed_name) if comp_qid and team_qid else None
        entries.append(
            Entry(
                key=(pts.team_id, pts.season_id, pts.listed_name),
                name=pts.listed_name,
                birth_year=pts.birth_year,
                dob=pts.dob,
                nationality=pts.nationality,
                person_id=pts.player_id,
                recency=(starts_on or date.min, label),
                ref=ref,
                given_name=pts.given_name,
                family_name=pts.family_name,
                position=pts.position,
                competition_id=competition_id,
            )
        )
    return entries


_UUIDS = ARRAY(PG_UUID(as_uuid=True))

# Events point at the person of their team-season's entry: (old person, season) → new person.
_REPOINT = {
    "goal": ["scorer_player_id"],
    "lineup_entry": ["player_id"],
    "substitution": ["player_off_id", "player_on_id"],
    "card": ["player_id"],
}


async def _repoint_events(session: AsyncSession, moves: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]) -> None:
    if not moves:
        return
    olds, seasons, news = (list(col) for col in zip(*moves, strict=True))
    for table, columns in _REPOINT.items():
        for column in columns:
            stmt = text(
                f"""
                UPDATE {table} t SET {column} = v.new
                FROM unnest(:olds, :seasons, :news) AS v(old, season, new), match m
                WHERE t.match_id = m.id AND m.season_id = v.season AND t.{column} = v.old
                """
            ).bindparams(
                bindparam("olds", type_=_UUIDS), bindparam("seasons", type_=_UUIDS), bindparam("news", type_=_UUIDS)
            )
            await session.execute(stmt, {"olds": olds, "seasons": seasons, "news": news})


@dataclass
class IdentityReport:
    people: int = 0
    created: int = 0
    merged: int = 0  # person rows that became aliases
    moved: int = 0  # entries now pointing at another person


async def assign_people(session: AsyncSession, seeds: PlayerSeeds) -> IdentityReport:
    """Group every squad entry into people and write the result; an unchanged run writes nothing."""
    entries = await load_entries(session)
    groups = group_entries(entries, seeds)
    ids = assign_ids(groups)
    report = IdentityReport(people=len(groups))

    persons = {p.id: p for p in await session.scalars(select(Person))}
    for i, group in enumerate(groups):
        if ids[i] is None:
            person = Person(display_name=display_spelling(group).name)
            session.add(person)
            await session.flush()
            persons[person.id] = person
            ids[i] = person.id
            report.created += 1

    # Entries and events follow their new person.
    moves: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]] = []
    took: dict[uuid.UUID, Counter[uuid.UUID]] = defaultdict(Counter)  # old person → new person → entries
    for group, new_id in zip(groups, ids, strict=True):
        assert new_id is not None
        for e in group:
            if e.person_id is not None:
                took[e.person_id][new_id] += 1
            if e.person_id != new_id:
                team_id, season_id, listed_name = e.key
                await session.execute(
                    update(PlayerTeamSeason)
                    .where(
                        PlayerTeamSeason.team_id == team_id,
                        PlayerTeamSeason.season_id == season_id,
                        PlayerTeamSeason.listed_name == listed_name,
                    )
                    .values(player_id=new_id)
                )
                if e.person_id is not None:
                    moves.append((e.person_id, season_id, new_id))
                report.moved += 1
    await _repoint_events(session, moves)

    # People left without entries become aliases of whoever took most of them.
    live = {i for i in ids if i is not None}
    for old_id in sorted(set(persons) - live):
        targets = took.get(old_id)
        target = min(targets.items(), key=lambda kv: (-kv[1], kv[0]))[0] if targets else None
        refs = (ExternalRef.entity_type == EntityType.PLAYER) & (ExternalRef.entity_id == old_id)
        if target is None:
            await session.execute(delete(ExternalRef).where(refs))
            await session.execute(delete(PersonAlias).where(PersonAlias.person_id == old_id))
        else:
            await session.execute(update(ExternalRef).where(refs).values(entity_id=target))
            await session.execute(update(PersonAlias).where(PersonAlias.person_id == old_id).values(person_id=target))
            session.add(PersonAlias(alias_id=old_id, person_id=target))
            report.merged += 1
        await session.flush()
        await session.execute(delete(Person).where(Person.id == old_id))

    # Derived fields, written only where they change.
    for group, person_id in zip(groups, ids, strict=True):
        assert person_id is not None
        person = persons[person_id]
        shown = display_spelling(group)
        latest = max(group, key=lambda e: e.recency)
        dob = next((e.dob for e in group if e.dob is not None), None)
        values = {
            "display_name": shown.name,
            "given_name": shown.given_name,
            "family_name": shown.family_name,
            "birth_year": shown.birth_year,
            "dob": dob,
            "nationality": latest.nationality,
            "position": latest.position,
        }
        for attr, value in values.items():
            if getattr(person, attr) != value:
                setattr(person, attr, value)
        if len({e.competition_id for e in group}) > 1 and len({e.dob for e in group}) > 1:
            log.debug("joined by nationality across competitions: %s", describe(group))
    await session.flush()
    return report

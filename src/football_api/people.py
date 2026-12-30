"""Person identity: group every squad and coaching entry into people (players-as-persons D2,
wikipedia-squads-and-coaches D6).

The grouping is a pure function of the entries and `seeds/players.yaml`, so its result doesn't
depend on which competitions synced or in what order. Entries with a Wikidata QID group by it;
the name rule groups the others; the seed's overrides correct both.
"""

import logging
import re
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import cast
from datetime import date

from sqlalchemy import String, bindparam, delete, func, select, text, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from football_api.domain.enums import EntityType, PlayersCoverage
from football_api.infra.models import (
    CoachTeamSeason,
    Competition,
    ExternalRef,
    Goal,
    Person,
    PersonAlias,
    PlayerTeamSeason,
    Season,
    Team,
)
from football_api.ingestion.openfootball.names import fold, without_shirt
from football_api.ingestion.seeds import EntryRef, PlayerSeeds
from football_api.ingestion.wikis import split_key

log = logging.getLogger(__name__)

WIKIDATA = "wikidata"
SCORER_NAME = "scorer_name"  # people of unlinked scorer names alone (scorer_names.SCORER_NAME)

type EntryKey = tuple[uuid.UUID, uuid.UUID, str]  # (team_id, season_id, listed_name)
PLAYER, COACH = "player", "coach"


def coach_key(team_id: uuid.UUID, season_id: uuid.UUID, ordinal: int) -> EntryKey:
    """A coaching entry's key: its ordinal behind a NUL, which no listed name contains."""
    return (team_id, season_id, f"\0coach {ordinal}")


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
    role: str = PLAYER
    qid: str | None = None  # the Wikidata QID its Wikipedia row or coach line links
    wiki_name: str | None = None  # the name as its Wikipedia row writes it
    wiki_dob: date | None = None
    # Its season's squads come from line-ups, where a player moving club mid-season has an entry at
    # each club (club-squads-from-lineups D6).
    transfers: bool = False

    @property
    def season_id(self) -> uuid.UUID:
        return self.key[1]

    @property
    def slot(self) -> tuple[uuid.UUID, uuid.UUID | None]:
        """What a person holds once: a season, or a team-season where players move club mid-season."""
        return (self.key[1], self.key[0] if self.transfers else None)

    @property
    def born(self) -> date | None:
        """The date of birth the rule compares: Wikipedia's, or else the squad file's (D6)."""
        return self.wiki_dob or self.dob

    @property
    def year(self) -> int | None:
        return self.wiki_dob.year if self.wiki_dob else self.birth_year


@dataclass
class _Group:
    entries: list[Entry] = field(default_factory=lambda: list[Entry]())

    @property
    def seasons(self) -> set[tuple[uuid.UUID, uuid.UUID | None]]:
        """The slots its playing entries hold (`Entry.slot`)."""
        return {e.slot for e in self.entries if e.role == PLAYER}

    def has_nationality(self, nationality: str) -> bool:
        return any(e.nationality == nationality for e in self.entries)

    def accepts(self, entries: Iterable[Entry]) -> bool:
        """A person is in at most one squad per season, or per team-season where players move club."""
        return self.seasons.isdisjoint(e.slot for e in entries)


def _by_season(entries: Sequence[Entry]) -> list[list[Entry]]:
    """`entries` split so that no part plays twice in one season (a source listing a person twice);
    coaching entries stay with the first part."""
    parts: list[list[Entry]] = []
    coaching = [e for e in entries if e.role != PLAYER]
    for e in entries:
        if e.role != PLAYER:
            continue
        part = next((p for p in parts if all(x.slot != e.slot for x in p)), None)
        if part is None:
            parts.append([e])
        else:
            part.append(e)
    if coaching:
        if parts:
            parts[0] += coaching
        else:
            parts.append(coaching)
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
        if e.year is None:
            groups.append([e])
        else:
            buckets[(fold(e.name), e.year)].append(e)
    for bucket in buckets.values():
        by_dob: dict[date, list[Entry]] = defaultdict(list)
        undated: dict[str | None, list[Entry]] = defaultdict(list)
        for e in bucket:
            if e.born is not None:
                by_dob[e.born].append(e)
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


def _qid(group: Sequence[Entry]) -> str | None:
    return next((e.qid for e in group if e.qid), None)


def group_people(entries: Iterable[Entry]) -> list[list[Entry]]:
    """People by QID, then by the rule (ingestion spec, Player identity; D6).

    The rule groups the playing entries. A rule group holding entries of several QIDs splits by
    QID; an entry of it without a QID joins the one QID part whose dates of birth it shares, or
    else stays its own. Parts of one QID are then joined, and coaching entries join their QID's
    person or stay their own. A person never plays twice in one season.
    """
    entries = sorted(entries, key=_sort_key)
    parts: list[list[Entry]] = []
    for group in group_by_rule(e for e in entries if e.role == PLAYER):
        qids = sorted({e.qid for e in group if e.qid})
        if len(qids) <= 1:
            parts.append(group)
            continue
        by_qid = {q: [e for e in group if e.qid == q] for q in qids}
        for e in (e for e in group if not e.qid):
            fits = [q for q, part in by_qid.items() if e.born is not None and any(x.born == e.born for x in part)]
            if len(fits) == 1 and _Group(by_qid[fits[0]]).accepts([e]):
                by_qid[fits[0]].append(e)
            else:
                parts.append([e])
        parts += by_qid.values()
    for e in entries:
        if e.role != PLAYER:
            parts.append([e])

    people: list[list[Entry]] = []
    by_qid: dict[str, list[Entry]] = {}
    for part in parts:
        qid = _qid(part)
        if qid is None:
            people.append(part)
        elif qid in by_qid:
            by_qid[qid].extend(part)
        else:
            by_qid[qid] = list(part)
    for qid in sorted(by_qid):
        group = by_qid[qid]
        if _Group(group).seasons and len(_Group(group).seasons) != sum(e.role == PLAYER for e in group):
            # Two entries of one season: those the rule brought in leave first, then the rest split.
            linked = [e for e in group if e.qid or e.role != PLAYER]
            loose = [e for e in group if not e.qid and e.role == PLAYER]
            split = _by_season(linked)
            for e in loose:
                if _Group(split[0]).accepts([e]):
                    split[0].append(e)
                else:
                    split.append([e])
            if len(split) > 1:
                log.warning("%s: one person twice in a season, kept apart: %s", qid, describe(group))
            people += split
        else:
            people.append(group)
    return join_wiki_names(join_yearless(people))


def join_wiki_names(people: list[list[Entry]]) -> list[list[Entry]]:
    """People of one team whose entries Wikipedia writes with one name and one date of birth are one
    person, whatever the squad files call them (`Alfred` and `Alfie Rogers`, `Joseph` and `Joe Lee`),
    unless they hold different QIDs or play in one season (people-from-scorer-names D6)."""
    owner = {e.key: i for i, group in enumerate(people) for e in group}
    parent = list(range(len(people)))
    seasons = [_Group(group).seasons for group in people]
    qids = [{e.qid for e in group if e.qid} for group in people]

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    written: dict[tuple[uuid.UUID, str, date], list[Entry]] = defaultdict(list)
    for group in people:
        for e in group:
            if e.role == PLAYER and e.wiki_name and e.born is not None:
                written[(e.key[0], fold(e.wiki_name), e.born)].append(e)
    for key in sorted(written, key=lambda k: (str(k[0]), k[1], k[2])):
        roots = sorted({find(owner[e.key]) for e in written[key]})
        for other in roots[1:]:
            mine, theirs = find(roots[0]), find(other)
            if mine == theirs or not seasons[mine].isdisjoint(seasons[theirs]) or len(qids[mine] | qids[theirs]) > 1:
                continue
            parent[theirs] = mine
            seasons[mine] |= seasons[theirs]
            qids[mine] |= qids[theirs]
    joined: dict[int, list[Entry]] = defaultdict(list)
    for i, group in enumerate(people):
        joined[find(i)].extend(group)
    return list(joined.values())


YEARLESS_WINDOW = 10  # years between two squads of a team that a year-less entry's name may join


def _yearless(e: Entry) -> bool:
    """A squad row with neither a QID nor a birth year: early squad articles often give only a name."""
    return e.role == PLAYER and e.qid is None and e.year is None


def join_yearless(people: list[list[Entry]]) -> list[list[Entry]]:
    """A year-less entry is the person of its team's other entries with its folded name within
    YEARLESS_WINDOW years, when they are one person, or when only year-less entries have it: one
    who plays for a national team in 1922 and 1926 under one name is one player
    (join-yearless-squad-entries D1). Two people with a year or QID there leave it its own, and a
    person never plays twice in one season."""
    owner = {e.key: i for i, group in enumerate(people) for e in group}
    parent = list(range(len(people)))
    seasons = [_Group(group).seasons for group in people]

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    named: dict[tuple[uuid.UUID, str], list[Entry]] = defaultdict(list)
    for group in people:
        for e in group:
            if e.role == PLAYER:
                named[(e.key[0], fold(e.name))].append(e)
    for same in named.values():
        for e in (x for x in same if _yearless(x)):
            year = e.recency[0].year
            near = [x for x in same if x is not e and abs(x.recency[0].year - year) <= YEARLESS_WINDOW]
            anchored = {find(owner[x.key]) for x in near if not _yearless(x)}
            if len(anchored) > 1:
                continue
            for target in sorted(anchored or {find(owner[x.key]) for x in near}):
                mine, theirs = find(owner[e.key]), target
                if mine != theirs and seasons[mine].isdisjoint(seasons[theirs]):
                    parent[theirs] = mine
                    seasons[mine] |= seasons[theirs]
    joined: dict[int, list[Entry]] = defaultdict(list)
    for i, group in enumerate(people):
        joined[find(i)].extend(group)
    return list(joined.values())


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
    groups = group_people(e for e in entries if e.key not in pinned) + apart

    for override in seeds.same:
        joined = resolve(override.entries, "same")
        if len(joined) < 2:
            continue  # its seasons aren't all synced (a scoped database)
        keys = {e.key for e in joined}
        hit = [g for g in groups if any(e.key in keys for e in g)]
        merged = [e for g in hit for e in g]
        if len({e.qid for e in merged if e.qid}) > 1:
            log.info("players.yaml same (%s): joins QIDs %s", override.source, sorted({e.qid for e in merged if e.qid}))
        playing = [e for e in merged if e.role == PLAYER]
        if len({e.slot for e in playing}) != len(playing):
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


def derived(group: Sequence[Entry]) -> dict[str, object]:
    """A person's stored fields from their entries (players-as-persons D2, wikipedia-squads-and-coaches D7).

    The shown name is the Wikipedia spelling of the most recent entry that has one, else today's
    spelling rule; names marked by the squad file are kept only when they spell the shown name.
    The date of birth is the most recent Wikipedia one, else the squad files'. Nationality and
    position come from the playing role; a coach-only person shows their latest coaching name.
    """
    playing = [e for e in group if e.role == PLAYER]
    named = sorted((e for e in playing if e.wiki_name), key=lambda e: e.recency)
    if named:
        shown = named[-1]
        same = fold(shown.wiki_name or "") == fold(shown.name)
        display, given, family = shown.wiki_name, shown.given_name if same else None, shown.family_name if same else None
    elif playing:
        shown = display_spelling(playing)
        display, given, family = shown.name, shown.given_name, shown.family_name
    else:
        shown = max(group, key=lambda e: e.recency)
        display, given, family = shown.name, None, None
    wiki_dated = sorted((e for e in playing if e.wiki_dob), key=lambda e: e.recency)
    if wiki_dated:
        dob: date | None = wiki_dated[-1].wiki_dob
        birth_year = dob.year if dob else None
    else:
        dob = next((e.dob for e in playing if e.dob is not None), None)
        birth_year = shown.birth_year if playing else None
    latest = max(playing, key=lambda e: e.recency) if playing else None
    return {
        "display_name": display,
        "given_name": given,
        "family_name": family,
        "birth_year": birth_year,
        "dob": dob,
        "nationality": latest.nationality if latest else None,
        "position": latest.position if latest else None,
    }


def person_qid(group: Sequence[Entry]) -> str | None:
    """The QID of the most recent entry that has one (two only through a `same` override)."""
    linked = sorted((e for e in group if e.qid), key=lambda e: (e.recency, e.role == PLAYER))
    return linked[-1].qid if linked else None


_DISAMBIGUATION = re.compile(r"\s*\([^()]*\)$")


def scorer_name(articles: Counter[str]) -> str:
    """A person of goals alone is named after the article their goals link most often, without a
    trailing disambiguation, the alphabetically first on a tie (link-box-scorers-by-qid D3)."""
    key = min(articles.items(), key=lambda kv: (-kv[1], kv[0]))[0]
    return _DISAMBIGUATION.sub("", split_key(key)[1]) or split_key(key)[1]


def qid_holders(groups: Sequence[Sequence[Entry]], ids: Sequence[uuid.UUID | None]) -> dict[str, uuid.UUID]:
    """Each QID's person: the one holding most of its entries, the oldest UUID on a tie (a split)."""
    claims: dict[str, list[tuple[int, uuid.UUID]]] = defaultdict(list)
    for group, person_id in zip(groups, ids, strict=True):
        assert person_id is not None
        if (qid := person_qid(group)) is not None:
            claims[qid].append((sum(e.qid == qid for e in group), person_id))
    return {qid: min(c, key=lambda x: (-x[0], x[1]))[1] for qid, c in claims.items()}


_SCORER_FIELDS = ("full_name", "given_name", "family_name", "birth_year", "dob", "nationality", "position")


def describe(entries: Sequence[Entry]) -> str:
    return "; ".join(f"{e.ref.describe() if e.ref else e.name}" for e in entries)


# --- database ------------------------------------------------------------------------


async def load_entries(session: AsyncSession) -> list[Entry]:
    comp_ref = aliased(ExternalRef)
    team_ref = aliased(ExternalRef)
    rows = await session.execute(
        select(
            PlayerTeamSeason, Season.label, Season.starts_on, Season.competition_id, comp_ref.source_id, team_ref.source_id,
            Season.players_coverage,
        )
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
    for pts, label, starts_on, competition_id, comp_qid, team_qid, players_coverage in rows:
        ref = EntryRef(competition=comp_qid, season=label, team=team_qid, name=pts.listed_name) if comp_qid and team_qid else None
        entries.append(
            Entry(
                key=(pts.team_id, pts.season_id, pts.listed_name),
                name=without_shirt(pts.listed_name),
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
                qid=pts.wikidata_id,
                wiki_name=pts.wikipedia_name,
                wiki_dob=pts.wikipedia_dob,
                transfers=players_coverage is PlayersCoverage.APPEARED,
            )
        )
    coaches = await session.execute(
        select(CoachTeamSeason, Season.label, Season.starts_on, Season.competition_id, comp_ref.source_id, team_ref.source_id)
        .join(Season, Season.id == CoachTeamSeason.season_id)
        .join(Competition, Competition.id == Season.competition_id)
        .join(Team, Team.id == CoachTeamSeason.team_id)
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
    for cts, label, starts_on, competition_id, comp_qid, team_qid in coaches:
        ref = (
            EntryRef(competition=comp_qid, season=label, team=team_qid, name=cts.listed_name, role=COACH)
            if comp_qid and team_qid
            else None
        )
        entries.append(
            Entry(
                key=coach_key(cts.team_id, cts.season_id, cts.ordinal),
                name=cts.listed_name,
                birth_year=None,
                dob=None,
                nationality=None,
                person_id=cts.person_id,
                recency=(starts_on or date.min, label),
                ref=ref,
                competition_id=competition_id,
                role=COACH,
                qid=cts.wikidata_id,
            )
        )
    return entries


_UUIDS = ARRAY(PG_UUID(as_uuid=True))

# Events point at the person of their team-season's entry: (old person, season, team) → new person.
# The team keeps apart a player's two clubs of one season (club-squads-from-lineups D6); an own goal's
# scorer plays for the side it isn't credited to.
_REPOINT = {
    "goal": (["scorer_player_id"], "t.is_own_goal"),
    "lineup_entry": (["player_id"], "false"),
    "substitution": (["player_off_id", "player_on_id"], "false"),
    "card": (["player_id"], "false"),
}


async def _repoint_events(session: AsyncSession, moves: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]]) -> None:
    if not moves:
        return
    olds, seasons, teams, news = (list(col) for col in zip(*moves, strict=True))
    for table, (columns, own) in _REPOINT.items():
        for column in columns:
            stmt = text(
                f"""
                UPDATE {table} t SET {column} = v.new
                FROM unnest(:olds, :seasons, :teams, :news) AS v(old, season, team, new), match m
                WHERE t.match_id = m.id AND m.season_id = v.season AND t.{column} = v.old
                  AND v.team = CASE WHEN (t.side = 'HOME') <> {own} THEN m.home_team_id ELSE m.away_team_id END
                """
            ).bindparams(
                bindparam("olds", type_=_UUIDS), bindparam("seasons", type_=_UUIDS),
                bindparam("teams", type_=_UUIDS), bindparam("news", type_=_UUIDS),
            )
            await session.execute(stmt, {"olds": olds, "seasons": seasons, "teams": teams, "news": news})


@dataclass
class IdentityReport:
    people: int = 0
    created: int = 0
    merged: int = 0  # person rows that became aliases
    moved: int = 0  # entries now pointing at another person
    scorers: int = 0  # people of goals alone (link-box-scorers-by-qid D3)


async def assign_people(session: AsyncSession, seeds: PlayerSeeds) -> IdentityReport:
    """Group every squad entry into people and write the result; an unchanged run writes nothing."""
    entries = await load_entries(session)
    groups = group_entries(entries, seeds)
    ids = assign_ids(groups)
    report = IdentityReport(people=len(groups))

    persons = {p.id: p for p in await session.scalars(select(Person))}
    for i, group in enumerate(groups):
        if ids[i] is None:
            person = Person(display_name=cast(str, derived(group)["display_name"]))
            session.add(person)
            await session.flush()
            persons[person.id] = person
            ids[i] = person.id
            report.created += 1

    # Entries and events follow their new person.
    moves: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID, uuid.UUID]] = []
    took: dict[uuid.UUID, Counter[uuid.UUID]] = defaultdict(Counter)  # old person → new person → entries
    for group, new_id in zip(groups, ids, strict=True):
        assert new_id is not None
        for e in group:
            if e.person_id is not None:
                took[e.person_id][new_id] += 1
            if e.person_id != new_id and e.role != PLAYER:
                team_id, season_id, _ = e.key
                ordinal = int(e.key[2].rsplit(" ", 1)[1])
                await session.execute(
                    update(CoachTeamSeason)
                    .where(
                        CoachTeamSeason.team_id == team_id,
                        CoachTeamSeason.season_id == season_id,
                        CoachTeamSeason.ordinal == ordinal,
                    )
                    .values(person_id=new_id)
                )
                report.moved += 1
            elif e.person_id != new_id:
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
                    moves.append((e.person_id, season_id, team_id, new_id))
                report.moved += 1
    await _repoint_events(session, moves)

    # Each QID a goal keeps is one person: its entries' person, or a person of those goals alone,
    # found again by the QID's Wikidata reference (link-box-scorers-by-qid D3).
    holders = qid_holders(groups, ids)
    live = {i for i in ids if i is not None}
    ref_of = {
        r.source_id: r.entity_id
        for r in await session.scalars(
            select(ExternalRef).where(ExternalRef.entity_type == EntityType.PLAYER, ExternalRef.source == WIKIDATA)
        )
    }
    qid_of_person = {pid: qid for qid, pid in ref_of.items()}
    articles: dict[str, Counter[str]] = defaultdict(Counter)
    for qid, article, n in await session.execute(
        select(Goal.scorer_qid, Goal.scorer_article, func.count()).where(Goal.scorer_qid.is_not(None)).group_by(Goal.scorer_qid, Goal.scorer_article)
    ):
        articles[cast(str, qid)][article or ""] += n
    scorer_people: dict[str, uuid.UUID] = {}
    for qid in sorted(articles.keys() - holders.keys()):
        name = scorer_name(articles[qid])
        pid = ref_of.get(qid)
        if pid is None or pid not in persons or pid in live:
            person = Person(display_name=name)
            session.add(person)
            await session.flush()
            persons[person.id] = person
            pid = person.id
            report.created += 1
        person = persons[pid]
        for attr, value in (("display_name", name), *((f, None) for f in _SCORER_FIELDS)):
            if getattr(person, attr) != value:
                setattr(person, attr, value)
        scorer_people[qid] = pid
    report.scorers = len(scorer_people)
    live |= set(scorer_people.values())
    # People of unlinked scorer names alone are the name pass's to keep or retire
    # (people-from-scorer-names D3).
    live |= set(
        await session.scalars(
            select(ExternalRef.entity_id).where(ExternalRef.entity_type == EntityType.PLAYER, ExternalRef.source == SCORER_NAME)
        )
    )

    # Goals follow their QID's person; only the rows that differ change (D4).
    person_of = {qid: holders.get(qid) or scorer_people[qid] for qid in articles}
    if person_of:
        qids, pids = zip(*sorted(person_of.items()), strict=True)
        await session.execute(
            text(
                """
                UPDATE goal g SET scorer_player_id = v.pid, scorer_name = NULL
                FROM unnest(:qids, :pids) AS v(qid, pid)
                WHERE g.scorer_qid = v.qid AND (g.scorer_player_id IS DISTINCT FROM v.pid OR g.scorer_name IS NOT NULL)
                """
            ).bindparams(bindparam("qids", type_=ARRAY(String)), bindparam("pids", type_=_UUIDS)),
            {"qids": list(qids), "pids": list(pids)},
        )

    # People left without entries or goals become aliases of whoever took most of their entries,
    # or of the person that now holds their QID.
    for old_id in sorted(set(persons) - live):
        targets = took.get(old_id)
        target = min(targets.items(), key=lambda kv: (-kv[1], kv[0]))[0] if targets else None
        if target is None and (qid := qid_of_person.get(old_id)) is not None:
            target = holders.get(qid)
        refs = (ExternalRef.entity_type == EntityType.PLAYER) & (ExternalRef.entity_id == old_id)
        if target is None:
            await session.execute(delete(ExternalRef).where(refs))
            await session.execute(delete(PersonAlias).where(PersonAlias.person_id == old_id))
            # Goals still pointing at a person that goes keep the name instead, as an unlinked
            # goal does (league-goals-from-text-files D2).
            await session.execute(
                update(Goal)
                .where(Goal.scorer_player_id == old_id)
                .values(scorer_player_id=None, scorer_name=persons[old_id].display_name)
            )
        else:
            await session.execute(update(ExternalRef).where(refs).values(entity_id=target))
            await session.execute(update(PersonAlias).where(PersonAlias.person_id == old_id).values(person_id=target))
            # Goals left with them in other seasons (a goal linked by name) follow the merge
            # (link-scorers-by-name D6).
            await session.execute(update(Goal).where(Goal.scorer_player_id == old_id).values(scorer_player_id=target))
            session.add(PersonAlias(alias_id=old_id, person_id=target))
            report.merged += 1
        await session.flush()
        await session.execute(delete(Person).where(Person.id == old_id))

    # Derived fields and Wikidata references, written only where they change.
    refs = list(
        await session.scalars(
            select(ExternalRef).where(ExternalRef.entity_type == EntityType.PLAYER, ExternalRef.source == WIKIDATA)
        )
    )
    for group, person_id in zip(groups, ids, strict=True):
        assert person_id is not None
        person = persons[person_id]
        for attr, value in derived(group).items():
            if getattr(person, attr) != value:
                setattr(person, attr, value)
        if len({e.competition_id for e in group}) > 1 and len({e.born for e in group if e.role == PLAYER}) > 1:
            log.debug("joined by nationality across competitions: %s", describe(group))
        if _qid(group) and len({fold(e.name) for e in group if e.role == PLAYER}) > 1:
            log.debug("joined by QID %s: %s", _qid(group), describe(group))
    # A QID is one person's: its entries' (`qid_holders`), or its goals' alone.
    wanted = {(pid, qid) for qid, pid in holders.items()} | {(pid, qid) for qid, pid in scorer_people.items()}
    for ref in refs:
        if (ref.entity_id, ref.source_id) not in wanted:
            await session.delete(ref)
    await session.flush()
    have = {(r.entity_id, r.source_id) for r in refs}
    for person_id, qid in sorted(wanted - have, key=lambda pq: pq[1]):
        session.add(ExternalRef(entity_type=EntityType.PLAYER, entity_id=person_id, source=WIKIDATA, source_id=qid))
    await session.flush()
    return report

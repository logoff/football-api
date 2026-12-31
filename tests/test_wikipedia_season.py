"""Wikipedia as a season source: headings, pinned revisions and their cache, boxes to matches
(ingestion spec: Wikipedia season source, Pinned revisions are cached, Stage from section headings,
Walkovers, Results grid cells, Grid sections, Awarded matches in grids; design D2–D5, and
la-liga-history-from-wikipedia D4, D5)."""

from collections.abc import Iterable, Mapping
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import func, select

from football_api.domain.enums import CompetitionFormat, DecidedBy, EntityType, MatchStatus, Played, ScorersCoverage, Side, Stage, TeamKind
from football_api.infra.db import get_sessionmaker
from football_api.infra.models import ExternalRef, Goal, Match, Season, Team, TeamSeason
from football_api.ingestion.openfootball.text_parser import normalize_stage
from football_api.ingestion.seeds import AwardedSeeds, CompetitionSeed, SeasonSource, TeamSeed, WikipediaPin
from football_api.ingestion.title_qids import MissingTitlesError, TitleQids
from football_api.ingestion.wikipedia import (
    WikipediaUnavailable,
    parse_match_boxes,
    parse_result_tables,
    parse_results_grid,
    parse_season_grids,
    parse_subarticle_titles,
)
from football_api.ingestion.wikipedia_season import (
    RevisionStore,
    WikipediaSourceError,
    cup_label,
    grid_label,
    read_grid_season,
    read_season,
    round_label,
    seeded_qids,
    also_sources,
    source_of,
)
from football_api.season_tables import season_tables
from football_api.standings import group_of, phase_of
from football_api.sync import SyncReport, run_sync
from football_api.wikipedia_pins import box_diff, pins_yaml, rows
from football_api.wikipedia_pins import read as pins_read


def club(name: str) -> str:
    return f'<a href="./{name.replace(" ", "_")}" title="{name}">{name}</a>'


def box(day: str, home: str, away: str, score: str) -> str:
    return (
        f'<div class="footballbox"><div class="fdate"><span class="dtstart">{day}</span></div>'
        f'<table class="fevent"><tbody><tr><th class="fhome">{club(home)}</th><th class="fscore">{score}</th>'
        f'<th class="faway">{club(away)}</th></tr></tbody></table></div>'
    )


def section(heading: str, *content: str, level: int = 2) -> str:
    return f'<section><div class="mw-heading mw-heading{level}"><h{level}>{heading}</h{level}></div>{"".join(content)}</section>'


MAIN = "1960–61 European Cup"
MAIN_HTML = (
    "<html><head><title>1960–61 European Cup</title></head><body>"
    + section(
        "First round",
        section("First leg", box("1960-09-14", "Alpha F.C.", "Beta F.C.", "2–1"), level=3),
        section("Second leg", box("1960-09-28", "Beta F.C.", "Alpha F.C.", "1–0"), level=3),
        section("Play-off", box("1960-10-05", "Alpha F.C.", "Beta F.C.", "3–2 (a.e.t.)"), level=3),
    )
    + section(
        "Quarter-finals",
        section("First leg", box("1961-01-18", "Gamma F.C.", "Delta F.C.", "w/o"), level=3),
        section("Second leg", box("1961-02-01", "Delta F.C.", "Gamma F.C.", "0–3 (awd.)"), level=3),
    )
    + section("Final", box("1961-05-31", "Alpha F.C.", "Gamma F.C.", "1–1 (4–3 p)"))
    + "</body></html>"
)
GROUPS = f"{MAIN} second group stage"
GROUPS_HTML = section("Groups", section("Group B", box("1961-03-01", "Beta F.C.", "Delta F.C.", "2–2"), level=3))
QIDS = {"Alpha F.C.": "Q1", "Beta F.C.": "Q2", "Gamma F.C.": "Q3", "Delta F.C.": "Q4"}


class FakeWikipedia:
    def __init__(self, pages: dict[tuple[str, int], str], qids: Mapping[str, str | None]) -> None:
        self.pages, self.qid_map = pages, qids
        self.requests: list[str] = []

    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        self.requests.append(f"html {title} {revision}")
        if (title, revision) not in self.pages:
            raise WikipediaUnavailable(f"{title} revision {revision}: HTTP 404")
        return self.pages[(title, revision)]

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        titles = list(titles)
        self.requests.append(f"qids {len(titles)}")
        return {t: q for t in titles if (q := self.qid_map.get(t)) is not None}


def store_of(cache: Path, wiki: FakeWikipedia) -> RevisionStore:
    """The fake's QIDs as the title seed (pinned-wikipedia-qids D1)."""
    return RevisionStore(cache, wiki, TitleQids(wiki.qid_map))


def season(*pins: tuple[str, int]) -> SeasonSource:
    return SeasonSource.model_validate(
        {"label": "1960-61", "start_year": 1960, "wikipedia_source": [{"title": t, "revision": r} for t, r in pins]}
    )


def fake() -> FakeWikipedia:
    return FakeWikipedia({(MAIN, 100): MAIN_HTML, (GROUPS, 200): GROUPS_HTML}, QIDS)


def test_boxes_carry_their_section_headings() -> None:
    boxes = parse_match_boxes(MAIN_HTML)
    assert [b.heading for b in boxes][:3] == [("First round", "First leg"), ("First round", "Second leg"), ("First round", "Play-off")]
    assert boxes[2].extra_time and not boxes[0].extra_time


@pytest.mark.parametrize(
    ("suffix", "heading", "label", "stage", "number"),
    [
        ("", ("First round", "First leg"), "First round", Stage.ROUND, 1),
        ("", ("Quarter-finals", "Play-off"), "Quarter-finals", Stage.QF, None),
        ("", ("Final", "Replay"), "Final", Stage.FINAL, None),
        ("", ("Preliminary round", "Second leg"), "Preliminary round", Stage.PRELIMINARY, None),
        ("first group stage", ("Groups", "Group A"), "First group stage / Group A", Stage.GROUP, None),
        ("knockout phase", ("Round of 16", "Matches"), "Round of 16", Stage.R16, None),
        ("first round", ("Matches",), "First round", Stage.ROUND, 1),
        # Wrappers name no stage (cup-winners-cup-and-uefa-cup-from-wikipedia D2).
        ("", ("Final phase", "Third round"), "Third round", Stage.ROUND, 3),
        ("", ("Tournament phase", "Semi-finals"), "Semi-finals", Stage.SF, None),
        ("", ("Qualifying phase", "Preliminary round"), "Preliminary round", Stage.PRELIMINARY, None),
        ("", ("Final stages", "Knockout round play-offs"), "Knockout round play-offs", Stage.PLAYOFF, None),
        # A heading naming one tie names no stage (libertadores-history-from-wikipedia D3).
        ("", ("Round of 16", "Match A"), "Round of 16", Stage.R16, None),
        ("", ("Quarterfinals", "Match S1"), "Quarterfinals", Stage.QF, None),
        ("", ("Semifinals", "Match F2"), "Semifinals", Stage.SF, None),
        ("round 1", ("Matches", "Match G1"), "Round 1", Stage.ROUND, 1),
    ],
)
def test_round_label_from_page_and_headings(suffix: str, heading: tuple[str, ...], label: str, stage: Stage, number: int | None) -> None:
    assert round_label(suffix, heading) == label
    assert normalize_stage(label) == (stage, number)


def test_second_group_stage_is_phase_two() -> None:
    assert (phase_of("Second group stage / Group B"), group_of("Second group stage / Group B")) == (2, "B")
    assert phase_of("First group stage / Group B") == 1


def test_discovery_skips_other_competitions_and_sports() -> None:
    links = "".join(
        f'<a href="./{t.replace(" ", "_")}">{t}</a>'
        for t in (f"{MAIN} first round", "1960–61 European Cup Winners' Cup", "1960–61 European Cup (handball)")
    )
    assert parse_subarticle_titles(links, MAIN) == [f"{MAIN} first round"]


SUPER = "1987 European Super Cup"
SUPER_HTML = (
    f"<html><head><title>{SUPER}</title></head><body>"
    + section(
        "Match details",
        section("First leg", box("1987-11-24", "Alpha F.C.", "Beta F.C.", "1–0"), level=3),
        section("Second leg", box("1988-01-06", "Beta F.C.", "Alpha F.C.", "0–1"), level=3),
    )
    + "</body></html>"
)
SUPER_ONE = f"<html><head><title>{SUPER}</title></head><body>" + section("Match", section("Details", box("1987-11-24", "Alpha F.C.", "Beta F.C.", "1–1"), level=3)) + "</body></html>"
SUPER_REPLAY = (
    f"<html><head><title>{SUPER}</title></head><body>"
    + section("Match", section("Details", box("1987-11-24", "Alpha F.C.", "Beta F.C.", "1–1"), level=3))
    + section("Replay", section("Details", box("1987-11-30", "Alpha F.C.", "Beta F.C.", "4–0"), level=3))
    + "</body></html>"
)
SUPER_FOUR = (
    f"<html><head><title>{SUPER}</title></head><body>"
    + section(
        "Matches",
        section("Semi-finals", box("1987-11-20", "Alpha F.C.", "Beta F.C.", "1–0"), box("1987-11-21", "Gamma F.C.", "Delta F.C.", "2–0"), level=3),
        section("Final", box("1987-11-24", "Alpha F.C.", "Gamma F.C.", "1–1 (5–4 p)"), level=3),
    )
    + "</body></html>"
)


@pytest.mark.parametrize(
    ("html", "stages"),
    [
        (SUPER_HTML, [Stage.FINAL, Stage.FINAL]),
        (SUPER_ONE, [Stage.FINAL]),
        (SUPER_REPLAY, [Stage.FINAL, Stage.FINAL]),
        (SUPER_FOUR, [Stage.SF, Stage.SF, Stage.FINAL]),
    ],
    ids=["two legs", "one match", "replay", "four teams"],
)
async def test_super_cup_box_under_details_is_the_final(tmp_path: Path, html: str, stages: list[Stage]) -> None:
    """european-super-cups-from-wikipedia D2: `Match`, `Match details` and `Details` name no stage."""
    src = season((SUPER, 100))
    read = await read_season(src, store_of(tmp_path, FakeWikipedia({(SUPER, 100): html}, QIDS)), {}, super_cup=True)
    assert [normalize_stage(m.round_label)[0] for m in read.matches] == stages


async def test_details_heading_fails_outside_a_super_cup(tmp_path: Path) -> None:
    src = season((SUPER, 100))
    with pytest.raises(WikipediaSourceError, match="'Match details' names no stage"):
        await read_season(src, store_of(tmp_path, FakeWikipedia({(SUPER, 100): SUPER_HTML}, QIDS)), {})


async def test_read_season_from_pins(tmp_path: Path) -> None:
    read = await read_season(season((MAIN, 100), (GROUPS, 200)), store_of(tmp_path, fake()), {})
    got = [(m.round_label, m.day, m.home, m.away, m.status, m.score, m.awarded) for m in read.matches]
    assert [g[:4] for g in got] == [
        ("First round", date(1960, 9, 14), "Q1", "Q2"),
        ("First round", date(1960, 9, 28), "Q2", "Q1"),
        ("First round", date(1960, 10, 5), "Q1", "Q2"),
        ("Quarter-finals", date(1961, 1, 18), "Q3", "Q4"),
        ("Quarter-finals", date(1961, 2, 1), "Q4", "Q3"),
        ("Final", date(1961, 5, 31), "Q1", "Q3"),
        ("Second group stage / Group B", date(1961, 3, 1), "Q2", "Q4"),
    ]
    play_off, walkover, awarded, final = read.matches[2], read.matches[3], read.matches[4], read.matches[5]
    assert play_off.score and play_off.score.decided_by is DecidedBy.EXTRA_TIME
    assert (walkover.status, walkover.score) == (MatchStatus.CANCELLED, None)
    assert awarded.awarded and awarded.score and (awarded.score.home, awarded.score.away) == (0, 3)
    assert final.score and (final.score.decided_by, final.score.home_pens, final.score.away_pens) == (DecidedBy.PENALTIES, 4, 3)
    assert all(m.kickoff is None for m in read.matches)
    assert (read.path, read.clubs["Q1"]) == (MAIN, "Alpha F.C.")


async def test_revisions_are_fetched_once_and_titles_never_looked_up(tmp_path: Path) -> None:
    wiki = fake()
    src = season((MAIN, 100), (GROUPS, 200))
    first = await read_season(src, store_of(tmp_path, wiki), {})
    assert wiki.requests == [f"html {MAIN} 100", f"html {GROUPS} 200"]
    wiki.requests.clear()
    again = await read_season(src, store_of(tmp_path, wiki), {})
    assert wiki.requests == [] and again == first


async def test_article_moved_after_the_pin_keeps_the_seeded_qid(tmp_path: Path) -> None:
    """Wikipedia now sends `Alpha F.C.` to a disambiguation page; the seed still says Q1 (the Limerick case)."""
    wiki = FakeWikipedia({(MAIN, 100): MAIN_HTML}, QIDS | {"Alpha F.C.": "Q999"})
    read = await read_season(season((MAIN, 100)), RevisionStore(tmp_path, wiki, TitleQids(QIDS)), {})
    assert read.matches[0].home == "Q1" and wiki.requests == [f"html {MAIN} 100"]


async def test_title_missing_from_the_seed_fails_naming_it(tmp_path: Path) -> None:
    store = RevisionStore(tmp_path, fake(), TitleQids({t: q for t, q in QIDS.items() if t != "Delta F.C."}))
    with pytest.raises(MissingTitlesError, match=r"1960–61 European Cup \(revision 100\): 1 linked title\(s\) not in seeds/wikipedia_qids.yaml: 'Delta F.C.'; run `just wikipedia-qids`"):
        await read_season(season((MAIN, 100)), store, {})


async def test_linked_titles_are_kept_per_revision(tmp_path: Path) -> None:
    store = store_of(tmp_path, fake())
    await read_season(season((MAIN, 100), (GROUPS, 200)), store, {})
    assert store.linked_titles([WikipediaPin(title=GROUPS, revision=200)]) == ["Beta F.C.", "Delta F.C."]
    assert store.linked_titles([WikipediaPin(title=MAIN, revision=100)]) == sorted(QIDS)


async def test_unreachable_revision_fails(tmp_path: Path) -> None:
    with pytest.raises(WikipediaUnavailable):
        await read_season(season((MAIN, 101)), store_of(tmp_path, fake()), {})


async def test_unknown_heading_fails_naming_page_and_revision(tmp_path: Path) -> None:
    wiki = FakeWikipedia({(MAIN, 100): section("Trivia", box("1960-09-14", "Alpha F.C.", "Beta F.C.", "1–0"))}, QIDS)
    with pytest.raises(WikipediaSourceError, match=r"1960–61 European Cup \(revision 100\): heading 'Trivia'"):
        await read_season(season((MAIN, 100)), store_of(tmp_path, wiki), {})


async def test_club_without_qid_fails(tmp_path: Path) -> None:
    wiki = FakeWikipedia({(MAIN, 100): MAIN_HTML}, QIDS | {"Gamma F.C.": None})  # an article without an item
    with pytest.raises(WikipediaSourceError, match="'Gamma F.C.' has no Wikidata QID"):
        await read_season(season((MAIN, 100)), store_of(tmp_path, wiki), {})


async def test_reference_qids_fold_to_the_seeded_team(tmp_path: Path) -> None:
    teams = [TeamSeed(name="Alpha", kind=TeamKind.CLUB, country=None, wikidata="Q10", reference_wikidata=["Q1"])]
    read = await read_season(season((MAIN, 100)), store_of(tmp_path, fake()), seeded_qids(teams))
    assert read.matches[0].home == "Q10"


def test_source_links_each_pinned_revision() -> None:
    assert source_of(season((MAIN, 100), (GROUPS, 200))) == {
        "publisher": "Wikipedia",
        "license": "CC-BY-SA-4.0",
        "pages": [
            {"title": MAIN, "url": "https://en.wikipedia.org/w/index.php?oldid=100"},
            {"title": GROUPS, "url": "https://en.wikipedia.org/w/index.php?oldid=200"},
        ],
    }


def test_also_names_the_goal_pages_and_the_players_pages() -> None:
    """fill-goals-from-match-boxes D5: goal pages only once a match took its goals from them."""
    src = SeasonSource.model_validate(
        {
            "label": "2018", "start_year": 2018, "file": "worldcup/2018--russia/cup.txt", "tz": "UTC",
            "goals_wikipedia": [{"title": "2018 FIFA World Cup", "revision": 7}],
            "squads": {"style": "more", "files": ["worldcup/2018--russia/squads.txt"], "wikipedia": {"title": "2018 FIFA World Cup squads", "revision": 9}},
        }
    )
    wiki = {"publisher": "Wikipedia", "license": "CC-BY-SA-4.0"}
    players = {"part": "players", **wiki, "pages": [{"title": "2018 FIFA World Cup squads", "url": "https://en.wikipedia.org/w/index.php?oldid=9"}]}
    scorers = {"part": "scorers", **wiki, "pages": [{"title": "2018 FIFA World Cup", "url": "https://en.wikipedia.org/w/index.php?oldid=7"}]}
    assert also_sources(src, scorers=True) == [scorers, players]
    assert also_sources(src, scorers=False) == [players]


def test_wikipedia_season_takes_a_goals_file_and_credits_it() -> None:
    """goals-files-for-wikipedia-seasons D1, D3: the file is credited once a match took its goals from it."""
    src = SeasonSource.model_validate(
        {
            "label": "2009-10", "start_year": 2009, "goals": "deutschland/openliga/2009-10_de.1.txt",
            "wikipedia_source": [{"title": "Fußball-Bundesliga 2009-2010", "revision": 5, "wiki": "it"}],
        }
    )
    scorers = {
        "part": "scorers", "publisher": "openfootball", "license": "CC0-1.0",
        "pages": [
            {
                "title": "deutschland/openliga/2009-10_de.1.txt",
                "url": "https://github.com/openfootball/deutschland/blob/master/openliga/2009-10_de.1.txt",
            }
        ],
    }
    assert also_sources(src, scorers=False, file_scorers=True) == [scorers]
    assert also_sources(src, scorers=False) == []


def test_source_links_the_revision_on_its_wiki() -> None:
    src = SeasonSource.model_validate(
        {"label": "1931", "start_year": 1931, "wikipedia_source": [{"title": "Campeonato 1931", "revision": 100, "wiki": "es"}]}
    )
    assert source_of(src)["pages"] == [{"title": "Campeonato 1931", "url": "https://es.wikipedia.org/w/index.php?oldid=100"}]


class TwoWikis(FakeWikipedia):
    """Pages keyed by wiki too, as revision IDs are per wiki."""

    def __init__(self, pages: dict[tuple[str, str, int], str], qids: Mapping[str, str | None]) -> None:
        super().__init__({}, qids)
        self.wiki_pages = pages

    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        self.requests.append(f"html {wiki} {title} {revision}")
        return self.wiki_pages[(wiki, title, revision)]


async def test_same_revision_on_two_wikis_reads_each_page(tmp_path: Path) -> None:
    wiki = TwoWikis({("en", "A", 7): "<p>english</p>", ("es", "B", 7): "<p>spanish</p>"}, {})
    for _ in range(2):  # the second pass reads the cache
        store = store_of(tmp_path, wiki)
        assert await store.html(WikipediaPin(title="A", revision=7)) == "<p>english</p>"
        assert await store.html(WikipediaPin(title="B", revision=7, wiki="es")) == "<p>spanish</p>"
    assert wiki.requests == ["html en A 7", "html es B 7"]
    assert (tmp_path / "7.html").is_file() and (tmp_path / "es" / "7.html").is_file()


async def test_titles_resolve_through_their_wikis_entries(tmp_path: Path) -> None:
    store = RevisionStore(tmp_path, fake(), TitleQids({"River Plate": "Q1", "[es] River Plate": "Q2", "es:River Plate": None}))
    es = WikipediaPin(title="X", revision=1, wiki="es")
    assert await store.qids(es, {"River Plate"}) == {"River Plate": "Q2"}
    assert await store.qids(WikipediaPin(title="X", revision=1), {"River Plate"}) == {"River Plate": "Q1"}
    assert store.linked_titles([es]) == ["[es] River Plate"]


async def test_title_missing_on_another_wiki_names_wiki_and_revision(tmp_path: Path) -> None:
    store = RevisionStore(tmp_path, fake(), TitleQids({"River Plate": "Q1"}))
    with pytest.raises(MissingTitlesError, match=r"X \(es revision 1\).*'\[es\] River Plate'"):
        await store.qids(WikipediaPin(title="X", revision=1, wiki="es"), {"River Plate"})


@pytest.mark.parametrize(
    "extra",
    [{"file": "x.txt"}, {"tz": "Europe/Madrid"}, {"json": "x.json"}, {"events": "x.txt"}, {"wikipedia": "1960–61 European Cup"}],
)
def test_wikipedia_season_excludes_other_sources(extra: dict[str, str]) -> None:
    with pytest.raises(ValueError, match="excludes"):
        SeasonSource.model_validate({"label": "1960-61", "start_year": 1960, "wikipedia_source": [{"title": MAIN, "revision": 1}], **extra})


def test_season_needs_a_source() -> None:
    with pytest.raises(ValueError, match="needs `file` and `tz`"):
        SeasonSource.model_validate({"label": "1960-61", "start_year": 1960, "file": "x.txt"})
    with pytest.raises(ValueError, match="pinned twice"):
        season((MAIN, 1), (MAIN, 2))


def test_team_needs_a_spelling_or_a_qid() -> None:
    assert TeamSeed(name="Djurgårdens IF", kind=TeamKind.CLUB, country="SE", wikidata="Q207548").openfootball == []
    with pytest.raises(ValueError, match="spelling, a Wikidata QID or a Wikipedia title"):
        TeamSeed(name="Nobody", kind=TeamKind.CLUB, country=None)



# --- sync (needs the database) --------------------------------------------------------------------

CUP = {"name": "UEFA Champions League", "team_kind": "CLUB", "scope": "CONTINENTAL", "format": "TOURNAMENT", "wikidata": "Q18756"}
CLUBS = [TeamSeed(name=n.removesuffix(" F.C."), kind=TeamKind.CLUB, country=None, wikidata=q) for n, q in QIDS.items()]


def cup(*seasons: SeasonSource) -> list[CompetitionSeed]:
    return [CompetitionSeed.model_validate({**CUP, "seasons": [s.model_dump(by_alias=True, exclude_unset=True) for s in seasons]})]


def season_of(label: str, *pins: tuple[str, int]) -> SeasonSource:
    return season(*pins).model_copy(update={"label": label, "start_year": int(label[:4])})


async def wiki_sync(competitions: list[CompetitionSeed], teams: list[TeamSeed], wiki: FakeWikipedia) -> SyncReport:
    return await run_sync(competitions=competitions, teams=teams, refresh_sources=False, wikipedia=wiki, wikipedia_qids=TitleQids(wiki.qid_map))


@pytest.mark.db
async def test_wikipedia_season_syncs_from_its_pins(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    report = await wiki_sync(cup(season((MAIN, 100), (GROUPS, 200))), fixture_teams + CLUBS, fake())
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        [row] = (await session.execute(select(Season))).scalars().all()
        assert row.source["license"] == "CC-BY-SA-4.0"
        matches = (await session.scalars(select(Match).order_by(Match.kickoff_utc))).all()
        assert len(matches) == 7
        assert {(m.stage, m.status) for m in matches} >= {(Stage.ROUND, MatchStatus.COMPLETED), (Stage.QF, MatchStatus.CANCELLED), (Stage.GROUP, MatchStatus.COMPLETED)}
        refs = set(await session.scalars(select(ExternalRef.source).where(ExternalRef.entity_type == EntityType.MATCH)))
        assert refs == {"wikipedia"}
        # Teams with no openfootball spelling took part, identified by their QIDs.
        names = set(await session.scalars(select(Team.name).join(TeamSeason).where(TeamSeason.season_id == row.id)))
        assert names == {"Alpha", "Beta", "Gamma", "Delta"}
    assert (fresh_db / "wikipedia" / "100.html").is_file()


@pytest.mark.db
async def test_unseeded_qid_fails_the_season(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    report = await wiki_sync(cup(season((MAIN, 100))), fixture_teams + CLUBS[:3], fake())
    [(_, _, exc)] = report.failed
    assert "unknown team 'Delta F.C. (Q4)'" in str(exc)


@pytest.mark.db
async def test_title_seed_changes_resync_only_the_seasons_linking_them(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    """pinned-wikipedia-qids D3: a corrected entry re-syncs the seasons that link its title; a new entry, none."""
    wiki = fake()
    older, newer = season_of("1959-60", (GROUPS, 200)), season_of("1960-61", (MAIN, 100))  # GROUPS links no Alpha
    teams = [*fixture_teams, *CLUBS, TeamSeed(name="Alpha (other item)", kind=TeamKind.CLUB, country=None, wikidata="Q10")]

    async def sync_with(qids: Mapping[str, str | None]) -> SyncReport:
        return await run_sync(competitions=cup(older, newer), teams=teams, refresh_sources=False, wikipedia=wiki, wikipedia_qids=TitleQids(qids))

    assert len((await sync_with(dict(QIDS))).synced) == 2
    grown = await sync_with(QIDS | {"Epsilon F.C.": "Q5"})
    assert (grown.synced, len(grown.unchanged)) == ([], 2)
    corrected = await sync_with(QIDS | {"Alpha F.C.": "Q10"})
    assert [s.label for _, s in corrected.synced] == ["1960-61"] and [s.label for _, s in corrected.unchanged] == ["1959-60"]


@pytest.mark.db
async def test_pinned_seasons_resync_only_when_a_pin_moves(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    wiki = fake()
    wiki.pages[(MAIN, 101)] = MAIN_HTML.replace("2–1", "2–0")
    older, newer = season_of("1959-60", (GROUPS, 200)), season_of("1960-61", (MAIN, 100))
    teams = fixture_teams + CLUBS
    assert len((await wiki_sync(cup(older, newer), teams, wiki)).synced) == 2
    wiki.requests.clear()
    again = await wiki_sync(cup(older, newer), teams, wiki)
    assert (len(again.unchanged), wiki.requests) == (2, [])  # cached: no request at all
    moved = await wiki_sync(cup(older, season_of("1960-61", (MAIN, 101))), teams, wiki)
    assert [s.label for _, s in moved.synced] == ["1960-61"] and [s.label for _, s in moved.unchanged] == ["1959-60"]
    async with get_sessionmaker()() as session:
        assert await session.scalar(select(func.count()).select_from(Match).where(Match.home_score == 2, Match.away_score == 0)) == 1


async def test_pins_tool_lists_box_changes(tmp_path: Path) -> None:
    wiki = fake()
    wiki.pages[(MAIN, 101)] = MAIN_HTML.replace("2–1", "2–0")
    store = store_of(tmp_path, wiki)
    old = rows(await read_season(season((MAIN, 100)), store, {}))
    new = rows(await read_season(season((MAIN, 101)), store, {}))
    assert box_diff(old, new) == [
        "- First round | 1960-09-14 | Alpha F.C. | Beta F.C. | 2–1 REGULAR",
        "+ First round | 1960-09-14 | Alpha F.C. | Beta F.C. | 2–0 REGULAR",
    ]
    assert pins_yaml([WikipediaPin(title=MAIN, revision=100)]) == 'wikipedia_source:\n  - {title: "1960–61 European Cup", revision: 100}'


# --- league seasons from results grids (la-liga-history-from-wikipedia) ------------------------
LIGA = "1979–80 La Liga"
GRID_QIDS = {"Alpha CF": "Q1", "Beta CF": "Q2", "Gamma CF": "Q3", "Old Gamma": "Q3", "Delta CF": "Q4"}


def grid(rows: list[str], cells: list[list[str]], columns: list[str] | None = None) -> str:
    """A results grid: `rows` link the home clubs, `columns` (default: the same) the away clubs."""
    head = "<tr><th>Home \\ Away</th>" + "".join(f"<th>{club(c)}</th>" for c in columns or rows) + "</tr>"
    body = "".join(
        f"<tr><th>{club(r)}</th>" + "".join(f"<td>{'—' if i == j else c}</td>" for j, c in enumerate(row)) + "</tr>"
        for i, (r, row) in enumerate(zip(rows, cells, strict=True))
    )
    return f'<table class="wikitable">{head}{body}</table>'


THREE = ["Alpha CF", "Beta CF", "Gamma CF"]
SCORES = [["", "2–1", "1–1"], ["0–0", "", "3–2"], ["1–0", "", ""]]  # Gamma v Beta has no result
LIGA_HTML = section("Results", grid(THREE, SCORES)) + section("Relegation play-off", "<p>no grid here</p>")


def grid_page(*sections: str) -> str:
    return f"<html><head><title>{LIGA}</title></head><body>{''.join(sections)}</body></html>"


def grid_season(revision: int = 100, grids: list[str] | None = None) -> SeasonSource:
    data: dict[str, object] = {"label": "1979-80", "start_year": 1979, "wikipedia_source": [{"title": LIGA, "revision": revision}]}
    if grids:
        data["wikipedia_grids"] = grids
    return SeasonSource.model_validate(data)


def grid_fake(html: str, revision: int = 100) -> FakeWikipedia:
    return FakeWikipedia({(LIGA, revision): html}, GRID_QIDS)


async def read_grid(tmp_path: Path, html: str, grids: list[str] | None = None) -> list[tuple[str, str, str, str]]:
    got = await read_grid_season(grid_season(grids=grids), store_of(tmp_path, grid_fake(html)), {})
    return [
        (m.round_label, m.home, m.away, f"{m.score.home}–{m.score.away}" if m.score else m.status.value) for m in got.matches
    ]


def test_grids_carry_headings_and_positions() -> None:
    [g] = parse_season_grids(grid_page(LIGA_HTML))
    assert g.heading == ("Results",) and g.rows == THREE == g.columns
    assert [(c.row, c.column, c.score) for c in g.cells][:2] == [(0, 1, (2, 1)), (0, 2, (1, 1))]
    assert len(g.cells) == 6  # the diagonal is skipped
    # Verification's reader is unchanged: the first grid, by title.
    reference = parse_results_grid(grid_page(LIGA_HTML))
    assert reference is not None and len(reference.cells) == 6


@pytest.mark.parametrize(
    ("heading", "label"),
    [
        (("Results",), "League"),
        (("Regular season", "Results"), "League"),
        (("Championship group", "Results"), "Championship group"),
        (("Relegation play-off", "Results"), None),
        (("Trivia",), None),
        (("Results", "Group A"), "Group A"),
        (("First Division", "Results"), None),  # not selected: not a league heading
        (("Results", "Result table"), "League"),  # Série A 2015 (argentina-and-brazil-top-flights)
        (("Fixtures and results",), "League"),  # Série A 2006
        (("Confrontos",), "League"),  # Portuguese Wikipedia, Série A 2005
        (("Resultados",), "League"),  # Portuguese Wikipedia, Primeira Liga 1934-35 (primeira-liga-from-portuguese-wikipedia)
        (("Calendário",), "League"),  # Primeira Divisão 1960-61
        (("Tabela de resultados",), "League"),  # Primeira Divisão 1985-86
        (("Tabela de Resultados",), "League"),  # Primeira Divisão 1987-88, capitalised
    ],
)
def test_grid_label(heading: tuple[str, ...], label: str | None) -> None:
    assert grid_label(heading) == label


def test_a_selected_section_wraps_its_grid() -> None:
    """Whole-Football-League articles: the season selects `First Division` (historic-top-flights D2)."""
    assert grid_label(("First Division", "Results"), ["First Division"]) == "League"
    assert grid_label(("Second Division", "Results"), ["First Division"]) is None
    assert grid_label(("First Division", "First Division results"), ["First Division"]) == "League"  # 1983-84


async def test_grid_club_without_an_article_takes_its_qid_from_the_seed(tmp_path: Path) -> None:
    """Serie A 1946-47 links `F.BC Unione Venezia`, which has no article (historic-top-flights)."""
    html = grid_page(section("Results", grid(["Alpha CF", "Nowhere CF"], [["", "2–1"], ["0–0", ""]])))
    data: dict[str, object] = {
        "label": "1979-80", "start_year": 1979, "wikipedia_source": [{"title": LIGA, "revision": 100}],
        "wikipedia_qids": {"Nowhere CF": "Q9"},
    }
    got = await read_grid_season(SeasonSource.model_validate(data), store_of(tmp_path, grid_fake(html)), {})
    assert [(m.home, m.away) for m in got.matches] == [("Q1", "Q9"), ("Q9", "Q1")]
    data["wikipedia_qids"] = {"Nowhere CF": "Q9", "Elsewhere CF": "Q8"}
    with pytest.raises(WikipediaSourceError, match="Elsewhere CF"):
        await read_grid_season(SeasonSource.model_validate(data), store_of(tmp_path, grid_fake(html)), {})


def named_club(title: str, name: str) -> str:
    """A row header showing `name` and linking `title`, as Sittardia's links `Fortuna Sittard`."""
    return f'<a href="./{title.replace(" ", "_")}" title="{title}">{name}</a>'


def fortuna_grid() -> str:
    """Eredivisie 1959-60 to 1967-68: Fortuna '54 and Sittardia both link `Fortuna Sittard` (eredivisie-and-primeira-liga D3)."""
    head = "<tr><th>Home \\ Away</th>" + "".join(
        f"<th>{c}</th>" for c in (club("Alpha CF"), named_club("Fortuna Sittard", "F54"), named_club("Fortuna Sittard", "SIT"))
    ) + "</tr>"
    names = [club("Alpha CF"), named_club("Fortuna Sittard", "Fortuna '54"), named_club("Fortuna Sittard", "Sittardia")]
    body = "".join(
        f"<tr><th>{n}</th>" + "".join(f"<td>{'—' if i == j else c}</td>" for j, c in enumerate(row)) + "</tr>"
        for i, (n, row) in enumerate(zip(names, [["", "2–1", "1–1"], ["0–0", "", "3–2"], ["1–0", "4–0", ""]], strict=True))
    )
    return grid_page(section("Results", f'<table class="wikitable">{head}{body}</table>'))


def test_grids_carry_the_names_their_rows_show() -> None:
    [g] = parse_season_grids(fortuna_grid())
    assert g.rows == ["Alpha CF", "Fortuna Sittard", "Fortuna Sittard"]
    assert g.row_names == ["Alpha CF", "Fortuna '54", "Sittardia"]


async def test_two_rows_resolving_to_one_club_fail(tmp_path: Path) -> None:
    """Two rows linking one article, or a redirect to a club with its own row, as 1958-59's
    `Scheveningen Holland Sport` to `ADO Den Haag` (D2)."""
    with pytest.raises(WikipediaSourceError, match=r"revision 100\): rows 2 \(\"Fortuna '54\", 'Fortuna Sittard'\) and 3 \('Sittardia', 'Fortuna Sittard'\) are both Q5"):
        await read_grid_season(grid_season(), store_of(tmp_path / "a", FakeWikipedia({(LIGA, 100): fortuna_grid()}, GRID_QIDS | {"Fortuna Sittard": "Q5"})), {})
    # Two QIDs of one seeded team are one club too.
    html = grid_page(section("Results", grid(["Alpha CF", "Beta CF", "Delta CF"], SCORES)))
    with pytest.raises(WikipediaSourceError, match=r"rows 2 \('Beta CF', 'Beta CF'\) and 3 \('Delta CF', 'Delta CF'\) are both Q2"):
        await read_grid_season(grid_season(), store_of(tmp_path / "b", grid_fake(html)), {"Q4": "Q2"})
    # A seeded title QID tells a redirect apart.
    data = grid_season().model_dump(by_alias=True, exclude_unset=True) | {"wikipedia_qids": {"Delta CF": "Q9"}}
    got = await read_grid_season(SeasonSource.model_validate(data), store_of(tmp_path / "b", grid_fake(html)), {"Q4": "Q2"})
    assert {m.home for m in got.matches} == {"Q1", "Q2", "Q9"}


async def test_row_qids_by_the_name_the_row_shows(tmp_path: Path) -> None:
    wiki = FakeWikipedia({(LIGA, 100): fortuna_grid()}, GRID_QIDS | {"Fortuna Sittard": "Q5"})
    data = grid_season().model_dump(by_alias=True, exclude_unset=True) | {"wikipedia_row_qids": {"Fortuna '54": "Q6", "Sittardia": "Q7"}}
    got = await read_grid_season(SeasonSource.model_validate(data), store_of(tmp_path, wiki), {})
    assert [(m.home, m.away) for m in got.matches] == [("Q1", "Q6"), ("Q1", "Q7"), ("Q6", "Q1"), ("Q6", "Q7"), ("Q7", "Q1"), ("Q7", "Q6")]
    assert got.clubs == {"Q1": "Alpha CF", "Q6": "Fortuna '54", "Q7": "Sittardia"}
    data["wikipedia_row_qids"] = {"Fortuna 54": "Q6", "Sittardia": "Q7"}
    with pytest.raises(WikipediaSourceError, match="`wikipedia_row_qids` names 'Fortuna 54', which no grid row shows"):
        await read_grid_season(SeasonSource.model_validate(data), store_of(tmp_path, wiki), {})


async def test_group_grids_and_a_final_box(tmp_path: Path) -> None:
    """Division 1 1932-33: two group grids, then a final read from its match box (historic-top-flights D3)."""
    html = grid_page(
        section("Results", section("Group A", grid(THREE[:2], [["", "2–1"], ["0–0", ""]]), level=3),
                section("Group B", grid(["Gamma CF", "Delta CF"], [["", "1–0"], ["3–3", ""]]), level=3)),
        section("Final", box("1933-05-14", "Alpha CF", "Gamma CF", "4–3")),
        section("Relegation play-off", box("1933-05-21", "Beta CF", "Delta CF", "1–0")),
    )
    data: dict[str, object] = {
        "label": "1979-80", "start_year": 1979, "wikipedia_source": [{"title": LIGA, "revision": 100}],
        "wikipedia_grids": ["Results"], "wikipedia_boxes": ["Final"],
    }
    got = await read_grid_season(SeasonSource.model_validate(data), store_of(tmp_path, grid_fake(html)), {})
    labels = [(m.round_label, m.home, m.away, m.day) for m in got.matches]
    assert labels[:2] == [("Group A", "Q1", "Q2", None), ("Group A", "Q2", "Q1", None)]
    assert labels[-1] == ("Final", "Q1", "Q3", date(1933, 5, 14))
    assert len(labels) == 5  # the relegation play-off's box isn't read

    # A listed section without boxes fails.
    data["wikipedia_boxes"] = ["Final", "Replay"]
    with pytest.raises(WikipediaSourceError, match="Replay"):
        await read_grid_season(SeasonSource.model_validate(data), store_of(tmp_path, grid_fake(html)), {})


def test_named_groups_map_to_their_group() -> None:
    assert normalize_stage("Championship group")[0] is Stage.GROUP and group_of("Championship group") == "Championship"
    assert normalize_stage("League") == (Stage.LEAGUE, None)
    assert group_of("First group stage") is None and group_of("Second group stage / Group A") == "A"


async def test_league_season_from_its_grid(tmp_path: Path) -> None:
    assert await read_grid(tmp_path, grid_page(LIGA_HTML)) == [
        ("League", "Q1", "Q2", "2–1"),
        ("League", "Q1", "Q3", "1–1"),
        ("League", "Q2", "Q1", "0–0"),
        ("League", "Q2", "Q3", "3–2"),
        ("League", "Q3", "Q1", "1–0"),
        ("League", "Q3", "Q2", "CANCELLED"),
    ]


async def test_row_and_column_named_differently_pair_by_position(tmp_path: Path) -> None:
    html = grid_page(section("Results", grid(["Alpha CF", "Beta CF", "Old Gamma"], SCORES, columns=THREE)))
    matches = await read_grid(tmp_path, html)
    assert len(matches) == 6 and all(home != away for _, home, away, _ in matches)


async def test_row_and_column_that_dont_match_fail(tmp_path: Path) -> None:
    html = grid_page(section("Results", grid(["Alpha CF", "Beta CF", "Delta CF"], SCORES, columns=THREE)))
    with pytest.raises(WikipediaSourceError, match=r"revision 100\): row 3 is 'Delta CF' \(Q4\) but column 3 is 'Gamma CF' \(Q3\)"):
        await read_grid(tmp_path, html)


async def test_cell_that_is_not_a_score_fails(tmp_path: Path) -> None:
    html = grid_page(section("Results", grid(THREE, [["", "2–1", "1–1"], ["0–0", "", "3–2"], ["1–0", "a", ""]])))
    with pytest.raises(WikipediaSourceError, match="Gamma CF v Beta CF reads 'a'"):
        await read_grid(tmp_path, html)


# --- partial grids (argentina-and-brazil-top-flights D2) ---------------------------------------
SINGLE = [["", "2–1", "—"], ["", "", "3–2"], ["1–0", "–", ""]]  # each pair once, the other way round blank or a dash


async def read_partial_grid(tmp_path: Path, cells: list[list[str]]) -> list[tuple[str, str, str, str]]:
    src = grid_season().model_copy(update={"wikipedia_partial_grid": True})
    got = await read_grid_season(src, store_of(tmp_path, grid_fake(grid_page(section("Results", grid(THREE, cells))))), {})
    return [(m.round_label, m.home, m.away, f"{m.score.home}–{m.score.away}" if m.score else m.status.value) for m in got.matches]


async def test_partial_grid_stores_only_its_scored_cells(tmp_path: Path) -> None:
    assert await read_partial_grid(tmp_path, SINGLE) == [
        ("League", "Q1", "Q2", "2–1"),
        ("League", "Q2", "Q3", "3–2"),
        ("League", "Q3", "Q1", "1–0"),
    ]


async def test_partial_grid_still_fails_on_text_that_is_not_a_score(tmp_path: Path) -> None:
    with pytest.raises(WikipediaSourceError, match="Gamma CF v Beta CF reads 'P'"):
        await read_partial_grid(tmp_path, [["", "2–1", ""], ["", "", "3–2"], ["1–0", "P", ""]])


async def test_grid_without_the_flag_still_cancels_blank_cells(tmp_path: Path) -> None:
    matches = await read_grid(tmp_path, grid_page(section("Results", grid(THREE, SINGLE))))
    assert [m for m in matches if m[3] == "CANCELLED"] == [
        ("League", "Q1", "Q3", "CANCELLED"),
        ("League", "Q2", "Q1", "CANCELLED"),
        ("League", "Q3", "Q2", "CANCELLED"),
    ]


async def test_cell_marked_c_is_a_cancelled_match_in_any_grid(tmp_path: Path) -> None:
    cells = [["", "2–1", ""], ["", "", "C"], ["1–0", "", ""]]
    assert ("League", "Q2", "Q3", "CANCELLED") in await read_partial_grid(tmp_path, cells)
    assert ("League", "Q2", "Q3", "CANCELLED") in await read_grid(tmp_path, grid_page(section("Results", grid(THREE, cells))))


def test_partial_grid_needs_a_wikipedia_league_season() -> None:
    with pytest.raises(ValueError, match="`wikipedia_partial_grid` needs `wikipedia_source`"):
        SeasonSource.model_validate({"label": "2014", "start_year": 2014, "file": "x.txt", "tz": "UTC", "wikipedia_partial_grid": True})
    cup = {"name": "Cup", "team_kind": "CLUB", "scope": "DOMESTIC", "format": "CUP", "wikidata": "Q9"}
    partial = grid_season().model_dump(by_alias=True, exclude_unset=True) | {"wikipedia_partial_grid": True}
    with pytest.raises(ValueError, match="only for leagues"):
        CompetitionSeed.model_validate({**cup, "seasons": [partial]})


async def test_second_phase_in_groups(tmp_path: Path) -> None:
    two = [["", "1–0"], ["2–2", ""]]
    html = grid_page(
        section("Regular season", section("Results", grid(THREE, SCORES), level=3)),
        section("Championship group", section("Results", grid(THREE[:2], two), level=3)),
        section("Relegation group", section("Results", grid(THREE[1:], two), level=3)),
    )
    matches = await read_grid(tmp_path, html, ["Regular season", "Championship group", "Relegation group"])
    assert [m[0] for m in matches] == ["League"] * 6 + ["Championship group"] * 2 + ["Relegation group"] * 2


async def test_only_the_seeded_sections_are_read(tmp_path: Path) -> None:
    # As in 1950-51: the relegation group's own `Results` subsection isn't the league's `Results`.
    relegation = section("Results", grid(["Beta CF", "Delta CF"], [["", "1–0"], ["2–2", ""]]), level=3)
    html = grid_page(LIGA_HTML, section("Relegation group", relegation))
    assert len(await read_grid(tmp_path, html, ["Results"])) == 6


async def test_several_grids_and_no_sections_fail(tmp_path: Path) -> None:
    html = grid_page(LIGA_HTML, section("Relegation group", grid(["Beta CF", "Delta CF"], [["", "1–0"], ["2–2", ""]])))
    with pytest.raises(WikipediaSourceError, match=r"2 results grids .*revision 100\): Results; .*Relegation group"):
        await read_grid(tmp_path, html)
    with pytest.raises(WikipediaSourceError, match="no results grid under the section 'Second phase'"):
        await read_grid(tmp_path, html, ["Results", "Second phase"])


def test_grids_need_a_wikipedia_league_season() -> None:
    with pytest.raises(ValueError, match="needs `wikipedia_source`"):
        SeasonSource.model_validate({"label": "2024-25", "start_year": 2024, "file": "x.txt", "tz": "UTC", "wikipedia_grids": ["Results"]})
    cup = {"name": "Cup", "team_kind": "CLUB", "scope": "DOMESTIC", "format": "CUP", "wikidata": "Q9"}
    with pytest.raises(ValueError, match="only for leagues"):
        CompetitionSeed.model_validate({**cup, "seasons": [grid_season(grids=["Results"]).model_dump(by_alias=True, exclude_unset=True)]})
    rows = grid_season().model_dump(by_alias=True, exclude_unset=True) | {"wikipedia_row_qids": {"Sittardia": "Q7"}}
    with pytest.raises(ValueError, match="only for leagues"):
        CompetitionSeed.model_validate({**cup, "seasons": [rows]})


async def test_pins_tool_lists_cell_changes(tmp_path: Path) -> None:
    wiki = FakeWikipedia({(LIGA, 100): grid_page(LIGA_HTML), (LIGA, 101): grid_page(LIGA_HTML.replace("3–2", "3–3"))}, GRID_QIDS)
    store = store_of(tmp_path, wiki)
    old = rows(await read_grid_season(grid_season(100), store, {}))
    new = rows(await read_grid_season(grid_season(101), store, {}))
    assert box_diff(old, new) == [
        "- League | no date | Beta CF | Gamma CF | 3–2 REGULAR",
        "+ League | no date | Beta CF | Gamma CF | 3–3 REGULAR",
    ]


# --- sync ---------------------------------------------------------------------------------

LEAGUE = {"name": "La Liga", "country": "ES", "team_kind": "CLUB", "scope": "DOMESTIC", "format": "LEAGUE", "wikidata": "Q324867"}
GRID_CLUBS = [TeamSeed(name=n, kind=TeamKind.CLUB, country=None, wikidata=q) for n, q in GRID_QIDS.items() if n != "Old Gamma"]


def league(src: SeasonSource) -> list[CompetitionSeed]:
    return [CompetitionSeed.model_validate({**LEAGUE, "seasons": [src.model_dump(by_alias=True, exclude_unset=True)]})]


async def grid_sync(teams: list[TeamSeed], awarded: AwardedSeeds | None = None, html: str = grid_page(LIGA_HTML)) -> SyncReport:
    # Never the shipped awarded.yaml, whose real La Liga 1979-80 entry this fake season would trip.
    return await run_sync(
        competitions=league(grid_season()), teams=teams, awarded=awarded or AwardedSeeds(), refresh_sources=False, wikipedia=grid_fake(html), wikipedia_qids=TitleQids(GRID_QIDS)
    )


def awarded_entry(home: str, away: str) -> AwardedSeeds:
    return AwardedSeeds.model_validate(
        {"matches": [{"competition": "Q324867", "season": "1979-80", "home": home, "away": away, "played": "NONE", "reason": "r", "source": "s"}]}
    )


@pytest.mark.db
async def test_grid_season_syncs_without_dates(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    report = await grid_sync(fixture_teams + GRID_CLUBS)
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        row = (await session.scalars(select(Season).where(Season.label == "1979-80"))).one()
        assert row.source["license"] == "CC-BY-SA-4.0" and row.starts_on is None
        matches = (await session.scalars(select(Match).where(Match.season_id == row.id))).all()
    assert len(matches) == 6 and all(m.kickoff_utc is None and m.stage is Stage.LEAGUE for m in matches)
    assert sorted(m.status for m in matches) == [MatchStatus.CANCELLED] + [MatchStatus.COMPLETED] * 5


@pytest.mark.db
async def test_awarded_match_from_the_seed(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    report = await grid_sync(fixture_teams + GRID_CLUBS, awarded_entry("Q3", "Q1"))
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        flagged = (await session.scalars(select(Match).where(Match.awarded))).all()
    assert [(m.home_score, m.away_score, m.played) for m in flagged] == [(1, 0, Played.NONE)]


@pytest.mark.db
async def test_awarded_entry_without_its_match_fails(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    report = await grid_sync(fixture_teams + GRID_CLUBS + [TeamSeed(name="Epsilon", kind=TeamKind.CLUB, country=None, wikidata="Q5")], awarded_entry("Q5", "Q1"))
    [(_, _, exc)] = report.failed
    assert "awarded.yaml lists Q5 v Q1, not in the season" in str(exc)


# --- skipped sections and seeded QIDs (cup-winners-cup-and-uefa-cup-from-wikipedia D3, D4) --------


def with_options(src: SeasonSource, **options: object) -> SeasonSource:
    return SeasonSource.model_validate({**src.model_dump(by_alias=True, exclude_unset=True), **options})


async def test_skipped_sections_are_not_read(tmp_path: Path) -> None:
    src = with_options(season((MAIN, 100)), wikipedia_skip=["Quarter-finals"])
    read = await read_season(src, store_of(tmp_path, fake()), {})
    assert {m.round_label for m in read.matches} == {"First round", "Final"}


async def test_skipped_section_that_isnt_there_fails(tmp_path: Path) -> None:
    src = with_options(season((MAIN, 100)), wikipedia_skip=["Quarter-finals", "Preliminary round"])
    with pytest.raises(WikipediaSourceError, match="no boxes under the skipped section\\(s\\) 'Preliminary round'"):
        await read_season(src, store_of(tmp_path, fake()), {})


async def test_seeded_qid_for_a_club_without_an_article(tmp_path: Path) -> None:
    wiki = FakeWikipedia({(MAIN, 100): MAIN_HTML}, QIDS | {"Delta F.C.": None})
    with pytest.raises(WikipediaSourceError, match="'Delta F.C.' has no Wikidata QID"):
        await read_season(season((MAIN, 100)), store_of(tmp_path / "a", wiki), {})
    read = await read_season(with_options(season((MAIN, 100)), wikipedia_qids={"Delta F.C.": "Q4"}), store_of(tmp_path / "b", wiki), {})
    assert "Q4" in {m.away for m in read.matches} | {m.home for m in read.matches}


async def test_seeded_qid_no_box_links_fails(tmp_path: Path) -> None:
    src = with_options(season((MAIN, 100)), wikipedia_qids={"Nobody F.C.": "Q9"})
    with pytest.raises(WikipediaSourceError, match="names 'Nobody F.C.', which no box links"):
        await read_season(src, store_of(tmp_path, fake()), {})


@pytest.mark.parametrize("option", [{"wikipedia_skip": ["Qualifying round"]}, {"wikipedia_qids": {"X": "Q1"}}])
def test_wikipedia_options_need_a_wikipedia_season(option: dict[str, object]) -> None:
    [name] = option
    with pytest.raises(ValueError, match=f"`{name}` needs `wikipedia_source`"):
        SeasonSource.model_validate({"label": "2024-25", "start_year": 2024, "file": "x.txt", "tz": "UTC", **option})


async def test_pins_tool_reads_seeded_options(tmp_path: Path) -> None:
    wiki = fake()
    wiki.pages[(MAIN, 101)] = MAIN_HTML.replace("2–1", "2–0")
    store = store_of(tmp_path, wiki)
    old = with_options(season((MAIN, 100)), wikipedia_skip=["Quarter-finals"])
    new = old.model_copy(update={"wikipedia_source": [WikipediaPin(title=MAIN, revision=101)]})
    diff = box_diff(rows(await pins_read(old, store, CompetitionFormat.CUP)), rows(await pins_read(new, store, CompetitionFormat.CUP)))
    assert diff == [
        "- First round | 1960-09-14 | Alpha F.C. | Beta F.C. | 2–1 REGULAR",
        "+ First round | 1960-09-14 | Alpha F.C. | Beta F.C. | 2–0 REGULAR",
    ]


# --- renamed headings and abandoned matches (euro-and-copa-america-from-wikipedia D3, D4) ----------

ROBIN = "1916 South American Championship"
ROBIN_HTML = (
    f"<html><head><title>{ROBIN}</title></head><body>"
    + section(
        "Results",
        box("1916-07-02", "Alpha F.C.", "Beta F.C.", "4–0"),
        box("1916-07-06", "Gamma F.C.", "Delta F.C.", "6–1"),
        box("1916-07-08", "Beta F.C.", "Delta F.C.", "1–1"),
        box("1916-07-10", "Gamma F.C.", "Beta F.C.", "1–1"),
        box("1916-07-12", "Alpha F.C.", "Delta F.C.", "2–1"),
        box("1916-07-16", "Gamma F.C.", "Alpha F.C.", "0–0"),
        box("1916-07-17", "Gamma F.C.", "Alpha F.C.", "0–0"),
        section("Play-off", box("1916-07-20", "Alpha F.C.", "Beta F.C.", "1–0"), level=3),
    )
    + "</body></html>"
)
ABANDONED = {"date": "1916-07-16", "home": "Q3", "away": "Q1", "reason": "Abandoned at 0-0 after crowd trouble; replayed"}


def robin() -> FakeWikipedia:
    return FakeWikipedia({(ROBIN, 300): ROBIN_HTML}, QIDS)


def test_round_robin_heading_renamed_to_a_group_stage() -> None:
    assert round_label("", ("Group stage", "Play-off")) == "Group stage"
    assert normalize_stage("Group stage") == (Stage.GROUP, None) and group_of("Group stage") is None
    assert normalize_stage("Second group stage") == (Stage.GROUP, None) and phase_of("Second group stage") == 2


async def test_renamed_heading_gives_the_round_label(tmp_path: Path) -> None:
    src = with_options(season((ROBIN, 300)), rounds={"results": "Group stage"})
    read = await read_season(src, store_of(tmp_path, robin()), {})
    assert len(read.matches) == 8 and {m.round_label for m in read.matches} == {"Group stage"}


async def test_unrenamed_round_robin_names_no_stage(tmp_path: Path) -> None:
    with pytest.raises(WikipediaSourceError, match="heading 'Results' names no stage"):
        await read_season(season((ROBIN, 300)), store_of(tmp_path, robin()), {})


async def test_final_round_renamed_to_a_second_group_stage(tmp_path: Path) -> None:
    html = ROBIN_HTML.replace("<h2>Results</h2>", "<h2>Final round</h2>")
    wiki = FakeWikipedia({(ROBIN, 300): html}, QIDS)
    plain = await read_season(season((ROBIN, 300)), store_of(tmp_path / "a", wiki), {})
    assert {normalize_stage(m.round_label)[0] for m in plain.matches} == {Stage.FINAL}
    src = with_options(season((ROBIN, 300)), rounds={"Final round": "Second group stage"})
    read = await read_season(src, store_of(tmp_path / "b", wiki), {})
    assert {m.round_label for m in read.matches} == {"Second group stage"}


async def test_sub_article_suffix_renamed(tmp_path: Path) -> None:
    """`2025 Copa Sudamericana first stage` holds its boxes under `Matches`, so the round is the page's suffix."""
    first = f"{MAIN} first stage"
    html = section("Matches", box("1960-08-01", "Alpha F.C.", "Delta F.C.", "1–0"))
    wiki = FakeWikipedia({(MAIN, 100): MAIN_HTML, (first, 400): html}, QIDS)
    src = with_options(season((MAIN, 100), (first, 400)), rounds={"First stage": "Preliminary round"})
    read = await read_season(src, store_of(tmp_path, wiki), {})
    renamed = [m for m in read.matches if m.day == date(1960, 8, 1)]
    assert [m.round_label for m in renamed] == ["Preliminary round"]
    assert normalize_stage(renamed[0].round_label) == (Stage.PRELIMINARY, None)


async def test_renamed_heading_that_isnt_there_fails(tmp_path: Path) -> None:
    src = with_options(season((MAIN, 100)), rounds={"Results": "Group stage"})
    with pytest.raises(WikipediaSourceError, match="no boxes under the renamed section\\(s\\) 'Results'"):
        await read_season(src, store_of(tmp_path, fake()), {})


async def test_abandoned_match_is_cancelled_and_its_replay_kept(tmp_path: Path) -> None:
    src = with_options(season((ROBIN, 300)), rounds={"Results": "Group stage"}, wikipedia_abandoned=[ABANDONED])
    read = await read_season(src, store_of(tmp_path, robin()), {})
    gamma_alpha = [m for m in read.matches if (m.home, m.away) == ("Q3", "Q1")]
    assert [(m.day, m.status, m.score) for m in gamma_alpha] == [
        (date(1916, 7, 16), MatchStatus.CANCELLED, None),
        (date(1916, 7, 17), MatchStatus.COMPLETED, gamma_alpha[1].score),
    ]
    assert gamma_alpha[1].score is not None and (gamma_alpha[1].score.home, gamma_alpha[1].score.away) == (0, 0)


async def test_abandoned_match_no_box_holds_fails(tmp_path: Path) -> None:
    stale = {**ABANDONED, "date": "1916-07-15"}
    src = with_options(season((ROBIN, 300)), rounds={"Results": "Group stage"}, wikipedia_abandoned=[stale])
    with pytest.raises(WikipediaSourceError, match="lists Q3 v Q1 on 1916-07-15, which no box holds"):
        await read_season(src, store_of(tmp_path, robin()), {})


def test_abandoned_matches_need_a_wikipedia_season() -> None:
    with pytest.raises(ValueError, match="`wikipedia_abandoned` needs `wikipedia_source`"):
        SeasonSource.model_validate({"label": "1916", "start_year": 1916, "file": "x.txt", "tz": "UTC", "wikipedia_abandoned": [ABANDONED]})


async def test_grid_season_rejects_rounds(tmp_path: Path) -> None:
    src = with_options(grid_season(), rounds={"Results": "Group stage"})
    with pytest.raises(WikipediaSourceError, match="a league's grids have none"):
        await read_grid_season(src, store_of(tmp_path, grid_fake(grid_page(LIGA_HTML))), {})


async def test_pins_tool_reads_renames_and_abandoned_matches(tmp_path: Path) -> None:
    wiki = robin()
    wiki.pages[(ROBIN, 301)] = ROBIN_HTML.replace("4–0", "3–0")
    store = store_of(tmp_path, wiki)
    old = with_options(season((ROBIN, 300)), rounds={"Results": "Group stage"}, wikipedia_abandoned=[ABANDONED])
    new = old.model_copy(update={"wikipedia_source": [WikipediaPin(title=ROBIN, revision=301)]})
    assert "Group stage | 1916-07-16 | Gamma F.C. | Alpha F.C. | no result" in {" | ".join(r) for r in rows(await pins_read(old, store, CompetitionFormat.CUP))}
    diff = box_diff(rows(await pins_read(old, store, CompetitionFormat.CUP)), rows(await pins_read(new, store, CompetitionFormat.CUP)))
    assert diff == [
        "- Group stage | 1916-07-02 | Alpha F.C. | Beta F.C. | 4–0 REGULAR",
        "+ Group stage | 1916-07-02 | Alpha F.C. | Beta F.C. | 3–0 REGULAR",
    ]


@pytest.mark.db
async def test_round_robin_table_counts_the_replay_not_the_abandoned_match(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    src = with_options(season((ROBIN, 300)), rounds={"Results": "Group stage"}, wikipedia_abandoned=[ABANDONED])
    report = await wiki_sync(cup(src), fixture_teams + CLUBS, robin())
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        row = (await session.scalars(select(Season))).one()
        matches = (await session.scalars(select(Match).where(Match.season_id == row.id))).all()
        assert sorted(m.status for m in matches) == [MatchStatus.CANCELLED] + [MatchStatus.COMPLETED] * 7
        assert {m.stage for m in matches} == {Stage.GROUP}
        gamma_alpha = sorted((m.occurrence, m.status) for m in matches if m.status is MatchStatus.CANCELLED or m.home_score == m.away_score == 0)
        assert gamma_alpha == [(1, MatchStatus.CANCELLED), (2, MatchStatus.COMPLETED)]
        [table] = await season_tables(session, row)
    # The play-off repeats Alpha v Beta, so it stays out; the abandoned match is cancelled.
    assert sorted(r.played for r in table.rows) == [3, 3, 3, 3]


@pytest.mark.db
async def test_awarded_yaml_flags_a_box_that_doesnt_say_so(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    # 1942 Copa América: Argentina v Chile reads 0–0, but Argentina was given the win.
    src = with_options(season((ROBIN, 300)), rounds={"Results": "Group stage"}, wikipedia_abandoned=[ABANDONED])
    entry = {"competition": "Q18756", "season": "1960-61", "home": "Q3", "away": "Q2", "played": "PARTIAL", "reason": "r", "source": "s"}
    report = await run_sync(
        competitions=cup(src), teams=fixture_teams + CLUBS, awarded=AwardedSeeds.model_validate({"matches": [entry]}), refresh_sources=False, wikipedia=robin(), wikipedia_qids=TitleQids(QIDS)
    )
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        flagged = (await session.scalars(select(Match).where(Match.awarded))).all()
    assert [(m.home_score, m.away_score, m.played) for m in flagged] == [(1, 1, Played.PARTIAL)]


# --- Results tables (domestic-cup-history-from-wikipedia) ---------------------------------------


def cup_table(*rows: tuple[str, str, str, str]) -> str:
    """`Tie no | Home team | Score | Away team | Date`; a tie number `Replay` marks a replay."""
    head = "<tr><th>Tie no</th><th>Home team</th><th>Score</th><th>Away team</th><th>Date</th></tr>"
    body = "".join(
        f"<tr><td>{'<i>Replay</i>' if home.startswith('*') else n}</td><td>{club(home.lstrip('*'))}</td><td>{score}</td><td>{club(away)}</td><td>{day}</td></tr>"
        for n, (home, score, away, day) in enumerate(rows, 1)
    )
    return f'<table class="wikitable">{head}{body}</table>'


def legs_table(*rows: tuple[str, str, str, str, str]) -> str:
    head = "<tr><th>Team 1</th><th>Agg.</th><th>Team 2</th><th>1st leg</th><th>2nd leg</th></tr>"
    body = "".join(f"<tr><td>{club(a)}</td><td>{agg}</td><td>{club(b)}</td><td>{l1}</td><td>{l2}</td></tr>" for a, agg, b, l1, l2 in rows)
    return f'<table class="wikitable">{head}{body}</table>'


FA_CUP = "1958–59 FA Cup"


def test_cup_table_rows_and_replays() -> None:
    html = section("Third round proper", cup_table(
        ("Alpha F.C.", "1–1", "Beta F.C.", "10 January 1959"),
        ("*Beta F.C.", "2–1 (a.e.t.)", "Alpha F.C.", "14 January 1959"),
        ("Gamma F.C.", "Bye", "Delta F.C.", "10 January 1959"),
    ))
    rows = parse_result_tables(html)
    assert [(r.day, r.home, r.away, r.score, r.extra_time, r.heading) for r in rows] == [
        (date(1959, 1, 10), "Alpha F.C.", "Beta F.C.", (1, 1), False, ("Third round proper",)),
        (date(1959, 1, 14), "Beta F.C.", "Alpha F.C.", (2, 1), True, ("Third round proper",)),
    ]


def test_two_legged_ties_without_dates() -> None:
    rows = parse_result_tables(section("Quarter-finals", legs_table(("Alpha F.C.", "1–2", "Beta F.C.", "1–0", "0–2"))))
    assert [(r.day, r.home, r.away, r.score) for r in rows] == [(None, "Alpha F.C.", "Beta F.C.", (1, 0)), (None, "Beta F.C.", "Alpha F.C.", (2, 0))]


def test_a_standings_table_is_no_results_table() -> None:
    html = '<table class="wikitable"><tr><th>Pos</th><th>Team</th><th>Pts</th></tr><tr><td>1</td><td>x</td><td>3</td></tr></table>'
    assert parse_result_tables(html) == []


@pytest.mark.parametrize(
    ("label", "expected"),
    [("Results / First round proper", "First round"), ("Sixth round proper", "Round 6"), ("Final / Match details", "Final"), ("Ties / Semi-finals", "Semi-finals"), ("Third round / 2nd Replays", "Third round"),
     ("First round / Northern section", "First round"), ("Last 32", "Round of 32"),
     ("Bracket / Elimination rounds / Section 1 / First round", "First round"), ("First round / Zone A", "First round"),
     ("First round / North-East", "First round"), ("Final stage / Round of 16", "Round of 16"),
     ("Round 7 / Ties involving overseas teams", "Round 7"), ("Round 8 / Overseas ties", "Round 8"),
     ("Main tournament / First round", "First round"), ("First round / District 3", "First round"), ("First round / District North", "First round"),
     ("First round / Central Zone", "First round"), ("First round / Azores Zone", "First round"), ("First round / Southern District", "First round"),
     ("Second round / Série D", "Second round")],
)
def test_cup_labels(label: str, expected: str) -> None:
    assert cup_label(label) == expected


CUP_HTML = (
    f"<html><head><title>{FA_CUP}</title></head><body>"
    + section("Results", section("First round proper", cup_table(("Alpha F.C.", "3–0", "Beta F.C.", "15 November 1958"), ("Gamma F.C.", "0–1", "Delta F.C.", "15 November 1958")), level=3))
    + section("Semi-finals", cup_table(("Alpha F.C.", "1–1", "Delta F.C.", "14 March 1959"), ("*Delta F.C.", "0–2", "Alpha F.C.", "18 March 1959")))
    + section("Final", cup_table(("Alpha F.C.", "2–1", "Epsilon F.C.", "2 May 1959")), box("1959-05-02", "Alpha F.C.", "Epsilon F.C.", "2–1"))
    + "</body></html>"
)
CUP_QIDS = QIDS | {"Epsilon F.C.": "Q5"}


def cup_season(**options: object) -> SeasonSource:
    return SeasonSource.model_validate(
        {"label": "1958-59", "start_year": 1958, "wikipedia_source": [{"title": FA_CUP, "revision": 100}], **options}
    )


async def test_tables_are_opt_in(tmp_path: Path) -> None:
    read = await read_season(cup_season(), store_of(tmp_path, FakeWikipedia({(FA_CUP, 100): CUP_HTML}, CUP_QIDS)), {})
    assert [(m.round_label, m.home, m.away) for m in read.matches] == [("Final", "Q1", "Q5")]


async def test_tables_with_boxes(tmp_path: Path) -> None:
    store = store_of(tmp_path, FakeWikipedia({(FA_CUP, 100): CUP_HTML}, CUP_QIDS))
    read = await read_season(cup_season(wikipedia_tables=True), store, {})
    got = [(m.round_label, m.day, m.home, m.away) for m in read.matches]
    assert got == [
        ("Final", date(1959, 5, 2), "Q1", "Q5"),  # the box; the table's copy of the final is dropped
        ("First round", date(1958, 11, 15), "Q1", "Q2"),
        ("First round", date(1958, 11, 15), "Q3", "Q4"),
        ("Semi-finals", date(1959, 3, 14), "Q1", "Q4"),
        ("Semi-finals", date(1959, 3, 18), "Q4", "Q1"),
    ]


async def test_a_leg_box_is_the_tables_row(tmp_path: Path) -> None:
    """A box under `Finals / 1st leg` is the `Finals` table's first leg, not another match
    (fairs-cup-and-mitropa-cup-from-wikipedia D3)."""
    html = (
        f"<html><head><title>{FA_CUP}</title></head><body>"
        + section(
            "Finals",
            legs_table(("Alpha F.C.", "3–2", "Epsilon F.C.", "2–1", "1–1")),
            section("1st leg", box("1959-05-02", "Alpha F.C.", "Epsilon F.C.", "2–1"), level=3),
            section("2nd leg", box("1959-05-09", "Epsilon F.C.", "Alpha F.C.", "1–1"), level=3),
        )
        + "</body></html>"
    )
    store = store_of(tmp_path, FakeWikipedia({(FA_CUP, 100): html}, CUP_QIDS))
    read = await read_season(cup_season(wikipedia_tables=True), store, {})
    assert [(m.round_label, m.day, m.home, m.away) for m in read.matches] == [
        ("Finals / 1st leg", date(1959, 5, 2), "Q1", "Q5"),
        ("Finals / 2nd leg", date(1959, 5, 9), "Q5", "Q1"),
    ]


async def test_kept_rounds_and_a_complete_bracket(tmp_path: Path) -> None:
    store = store_of(tmp_path, FakeWikipedia({(FA_CUP, 100): CUP_HTML}, CUP_QIDS))
    kept = await read_season(cup_season(wikipedia_tables=True, wikipedia_from="Semi-finals"), store, {})
    assert {m.round_label for m in kept.matches} == {"Semi-finals", "Final"}


async def test_a_missing_tie_fails_the_bracket(tmp_path: Path) -> None:
    # Gamma v Delta's winner never plays the semi-final: Epsilon, who had no first-round tie, does.
    html = (
        f"<html><head><title>{FA_CUP}</title></head><body>"
        + section("First round", cup_table(("Alpha F.C.", "3–0", "Beta F.C.", "15 November 1958"), ("Gamma F.C.", "0–1", "Delta F.C.", "15 November 1958")))
        + section("Final", box("1959-05-02", "Alpha F.C.", "Epsilon F.C.", "2–1"))
        + "</body></html>"
    )
    store = store_of(tmp_path, FakeWikipedia({(FA_CUP, 100): html}, CUP_QIDS))
    with pytest.raises(WikipediaSourceError, match="First round has 2 ties but 1 of its clubs play Final"):
        await read_season(cup_season(wikipedia_tables=True, wikipedia_from="First round"), store, {})


async def test_clubs_of_dropped_rounds_need_no_qid(tmp_path: Path) -> None:
    """A round before `wikipedia_from` isn't kept, so its clubs aren't resolved."""
    html = CUP_HTML.replace(club("Beta F.C."), club("Nowhere F.C."), 1)  # first round only
    store = store_of(tmp_path, FakeWikipedia({(FA_CUP, 100): html}, CUP_QIDS | {"Nowhere F.C.": None}))
    kept = await read_season(cup_season(wikipedia_tables=True, wikipedia_from="Semi-finals"), store, {})
    assert {m.round_label for m in kept.matches} == {"Semi-finals", "Final"}
    with pytest.raises(WikipediaSourceError, match="'Nowhere F.C.' has no Wikidata QID"):
        await read_season(cup_season(wikipedia_tables=True, wikipedia_from="First round"), store, {})


def test_box_dated_with_a_bare_iso_date() -> None:
    """The 2007 Copa Libertadores first stage writes `2007-01-30` without {{Start date}} (libertadores-history-from-wikipedia D2)."""
    html = box("2007-01-30", "Alpha F.C.", "Beta F.C.", "1–2").replace('<span class="dtstart">2007-01-30</span>', "2007-01-30")
    assert parse_match_boxes(html)[0].day == date(2007, 1, 30)


FINALS = f"{MAIN} Finals"


async def test_match_boxed_on_two_pages_is_read_once(tmp_path: Path) -> None:
    """The edition and its finals article box the same final, linking a club by another title and
    swapping the play-off's sides (libertadores-history-from-wikipedia D4)."""
    main = section(
        "Finals",
        box("1961-05-24", "Alpha F.C.", "Gamma F.C.", "2–0"),
        box("1961-05-31", "Gamma F.C.", "Alpha F.C.", "3–2"),
        box("1961-06-03", "Gamma F.C.", "Alpha F.C.", "2–4"),
    )
    finals = section(
        "Match details",
        section("First leg", box("1961-05-24", "Alpha", "Gamma F.C.", "2–0"), level=3),
        section("Second leg", box("1961-05-31", "Gamma F.C.", "Alpha", "3–2"), level=3),
        section("Playoff", box("1961-06-03", "Alpha", "Gamma F.C.", "4–2"), level=3),
    )
    wiki = FakeWikipedia({(MAIN, 100): main, (FINALS, 500): finals}, QIDS | {"Alpha": "Q1"})
    read = await read_season(season((MAIN, 100), (FINALS, 500)), store_of(tmp_path, wiki), {})
    got = [(m.round_label, m.day, m.home, m.away) for m in read.matches]
    assert got == [
        ("Finals", date(1961, 5, 24), "Q1", "Q3"),
        ("Finals", date(1961, 5, 31), "Q3", "Q1"),
        ("Finals", date(1961, 6, 3), "Q3", "Q1"),
    ]


async def test_misdated_replay_with_another_score_stays(tmp_path: Path) -> None:
    """FA Cup 2013-14 gives a first-round replay the first match's date, sides swapped: two matches, since
    the goals differ (libertadores-history-from-wikipedia D4)."""
    html = section(
        "First round",
        box("2013-11-02", "Delta F.C.", "Alpha F.C.", "1–1"),
        section("Replay", box("2013-11-02", "Alpha F.C.", "Delta F.C.", "1–2"), level=3),
    )
    wiki = FakeWikipedia({(MAIN, 100): html}, QIDS)
    read = await read_season(season((MAIN, 100)), store_of(tmp_path, wiki), {})
    assert [(m.home, m.away) for m in read.matches] == [("Q4", "Q1"), ("Q1", "Q4")]


def scored_box(day: str, home: str, away: str, score: str, scorers: tuple[str, str] | None) -> str:
    """A box with its scorer row: each side's `name minute'` lines, or no row at all."""
    if scorers is None:
        return box(day, home, away, score)
    goal = '<span class="fb-goal"><span><span title="Goal"></span></span><span> </span><span>{}</span></span>'
    cells = [
        "<br/>".join(f"{name} {goal.format(minute)}" for name, minute in (line.rsplit(" ", 1) for line in side.split("; ") if line))
        for side in scorers
    ]
    row = f'<tr class="fgoals"><td class="fhgoal">{cells[0]}</td><td></td><td class="fagoal">{cells[1]}</td></tr>'
    return box(day, home, away, score).replace("</tbody>", row + "</tbody>")


SCORED = "1970–71 European Cup"


def scored_fake(second: tuple[str, str] | None) -> FakeWikipedia:
    html = section(
        "First round",
        scored_box("1970-09-16", "Alpha F.C.", "Beta F.C.", "2–1", ("Ann Smith 10'; Bo Jones 90+2'", "Cy Brown 55'")),
        scored_box("1970-09-30", "Beta F.C.", "Alpha F.C.", "0–0", None),
        scored_box("1970-10-01", "Gamma F.C.", "Delta F.C.", "1–0", second),
        box("1970-10-14", "Delta F.C.", "Gamma F.C.", "0–3 (awd.)"),
    )
    return FakeWikipedia({(SCORED, 300): html}, QIDS)


@pytest.mark.db
async def test_box_scorers_are_stored_when_every_match_lists_them(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    """A goalless draw and an awarded match list none (scorers-from-match-boxes D2)."""
    report = await wiki_sync(cup(season_of("1970-71", (SCORED, 300))), fixture_teams + CLUBS, scored_fake(("Di Gray 70'", "")))
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        assert await session.scalar(select(Season.scorers_coverage)) is ScorersCoverage.FULL
        goals = (await session.execute(select(Goal.side, Goal.scorer_listed_name, Goal.minute, Goal.added_minute).join(Match).order_by(Match.kickoff_utc, Goal.ordinal))).all()
        assert [tuple(g) for g in goals] == [
            (Side.HOME, "Ann Smith", 10, None), (Side.HOME, "Bo Jones", 90, 2), (Side.AWAY, "Cy Brown", 55, None), (Side.HOME, "Di Gray", 70, None),
        ]


@pytest.mark.db
async def test_one_match_without_scorers_leaves_the_season_without(fresh_db: Path, fixture_teams: list[TeamSeed]) -> None:
    """Scorer coverage is the season's: a match without its scorers takes every match's away."""
    report = await wiki_sync(cup(season_of("1970-71", (SCORED, 300))), fixture_teams + CLUBS, scored_fake(None))
    assert not report.failed, report.failed
    async with get_sessionmaker()() as session:
        assert await session.scalar(select(Season.scorers_coverage)) is ScorersCoverage.NONE
        assert await session.scalar(select(func.count()).select_from(Goal)) == 0


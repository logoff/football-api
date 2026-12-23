"""Dutch Wikipedia's match boxes: one `{{Footballbox2}}` per match under its matchday's heading, read
from the template's parameters, with the kickoff, scorers, attendance and referee each gives
(ingestion spec: Box leagues; eredivisie-from-dutch-wikipedia D1–D4), and their stadiums and
sendings-off (eredivisie-venues-and-red-cards D1–D4)."""

import json
from collections.abc import Iterable
from datetime import date, time
from html import escape
from pathlib import Path

import pytest

from football_api.domain.enums import CardKind, MatchStatus, Side
from football_api.ingestion.openfootball.text_parser import ParsedBoxCard
from football_api.ingestion.seeds import SeasonSource
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia import BoxGoal, parse_template_boxes
from football_api.ingestion.wikipedia_season import (
    RevisionStore,
    WikipediaSourceError,
    box_time,
    keep_scorers_if_complete,
    list_day,
    read_grid_season,
)

TITLE = "Eredivisie 2013/14/Wedstrijden"
QIDS = {"[nl] Feyenoord": "Q1", "[nl] FC Utrecht": "Q2", "[nl] AFC Ajax": "Q3", "[nl] PSV (voetbalclub)": "Q4", "[nl] Graziano Pellè": "Q5"}


def box(day: str, home: str, score: str, away: str, **params: str) -> str:
    """A `{{Footballbox2}}` as Parsoid renders it: a table whose `data-mw` holds the parameters."""
    values = {"date": day, "time": "", "team1": home, "score": score, "team2": away, "goals1": "", "goals2": ""} | params
    mw = {"parts": [{"template": {"target": {"wt": "Footballbox2\n", "href": "./Sjabloon:Footballbox2"}, "params": {k: {"wt": v} for k, v in values.items()}, "i": 0}}]}
    return f'<table about="#mwt1" typeof="mw:Transclusion" data-mw="{escape(json.dumps(mw))}"><tr><td>{escape(score)}</td></tr></table>'


def section(heading: str, *content: str) -> str:
    return f"<section><h2>{heading}</h2>{''.join(content)}</section>"


FEY, UTR, AJA, PSV = "[[Feyenoord]]", "[[FC Utrecht]]", "[[AFC Ajax|Ajax]]", "[[PSV (voetbalclub)|PSV]]"


class FakeWikis:
    def __init__(self, html: str) -> None:
        self.html = html

    async def revision_html(self, title: str, revision: int, wiki: str = "en") -> str:
        return self.html

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        return {}


def store_of(tmp_path: Path, html: str) -> RevisionStore:
    return RevisionStore(tmp_path, FakeWikis(html), TitleQids(QIDS))


def season(**extra: object) -> SeasonSource:
    return SeasonSource.model_validate(
        {
            "label": "2013-14", "start_year": 2013, "tz": "Europe/Amsterdam", "wikipedia_layout": "boxes",
            "wikipedia_source": [{"title": TITLE, "revision": 1, "wiki": "nl"}],
        }
        | extra
    )


def test_box_reads_its_parameters_links_and_numbers() -> None:
    [b] = parse_template_boxes(
        section(
            "Speelronde 1",
            box(
                "8 augustus 2015<ref name=\"staking\" />", FEY, "[[De Klassieker|3 – 2]]", "[[FC_Utrecht#Historie|Utrecht]]",
                time="20:45 uur", attendance="47.500", referee="{{BE-VLAG}} [[Kevin Blom (scheidsrechter)|Blom]]",
            ),
        )
    )
    assert (b.heading, b.date, b.time, b.home, b.away, b.score) == (("Speelronde 1",), "8 augustus 2015", "20:45 uur", "Feyenoord", "FC Utrecht", "3 – 2")
    assert (b.attendance, b.referee) == (47500, "Kevin Blom")


@pytest.mark.parametrize(
    ("attendance", "referee", "read"),
    [
        ("", "", (None, None)),
        ("[[Jochem Kamphuis|Kamphuis]]", "11.125", (None, None)),  # the two swapped: neither reads
        ("999", "[[Jan Keizer]] (verving [[Charles Corver]])", (999, None)),  # two referees: neither is the one
        ("1,234", "Leo Horn", (1234, "Leo Horn")),  # a plain name
    ],
)
def test_attendance_and_referee_read_only_when_unambiguous(attendance: str, referee: str, read: tuple[int | None, str | None]) -> None:
    [b] = parse_template_boxes(section("Speelronde 1", box("1 mei 1960", FEY, "1 – 0", UTR, attendance=attendance, referee=referee)))
    assert (b.attendance, b.referee) == read


def test_goals_read_minutes_and_notes_each_side() -> None:
    goals1 = "[[Colin Kâzım-Richards|Kazim-Richards]] {{goal|22}}<br />[[Rick Karsdorp|Karsdorp]] {{rode kaart|0|50}}<br />[[Dirk Kuijt]] {{goal|81|pen.|90+2}}"
    goals2 = "{{goal|74||90+6|p}} [[Sébastien Haller (voetballer)|Haller]]<br />Jansen {{goal|–|e.d.}}"
    [b] = parse_template_boxes(section("Speelronde 1", box("8 augustus 2015", FEY, "3 – 3", UTR, goals1=goals1, goals2=goals2)))
    assert b.goals == (
        BoxGoal(True, "Colin Kâzım-Richards", 22, None, False, False, "Colin Kâzım-Richards"),
        BoxGoal(True, "Dirk Kuijt", 81, None, True, False, "Dirk Kuijt"),
        BoxGoal(True, "Dirk Kuijt", 90, 2, False, False, "Dirk Kuijt"),
        BoxGoal(False, "Sébastien Haller", 74, None, False, False, "Sébastien Haller (voetballer)"),
        BoxGoal(False, "Sébastien Haller", 90, 6, True, False, "Sébastien Haller (voetballer)"),
        BoxGoal(False, "Jansen", None, None, False, True, None),
    )


@pytest.mark.parametrize(
    ("score", "goals1", "goals"),
    [
        ("0 – 0", "", ()),
        ("2 – 0", "[[Abe Lenstra]] {{goal|10}}", None),  # one of two listed
        ("1 – 0", "[[Abe Lenstra]] {{goal|}}", (BoxGoal(True, "Abe Lenstra", None, None, False, False, "Abe Lenstra"),)),
        ("Afgelast", "", None),
        ("1 – 0", "{{goal|}}", None),  # a goal icon naming no scorer
    ],
)
def test_goals_only_when_as_many_as_the_score(score: str, goals1: str, goals: tuple[BoxGoal, ...] | None) -> None:
    [b] = parse_template_boxes(section("Speelronde 1", box("1 mei 1960", FEY, score, UTR, goals1=goals1)))
    assert b.goals == goals


def test_score_in_italics_keeps_them() -> None:
    [b] = parse_template_boxes(section("Speelronde 13", box("20 november 2011", FEY, "''0 – 0''", UTR)))
    assert b.score == "''0 – 0''"


def test_other_templates_are_not_boxes() -> None:
    assert parse_template_boxes('<div typeof="mw:Transclusion" data-mw="{&quot;parts&quot;: []}"></div>') == []


@pytest.mark.parametrize(
    ("text", "day"), [("1 december 2012", date(2012, 12, 1)), ("15 december", date(2013, 12, 15)), ("2 maart", date(2014, 3, 2))]
)
def test_dutch_days(text: str, day: date) -> None:
    assert list_day(text, 2013, True, 8) == day


@pytest.mark.parametrize(("text", "kickoff"), [("20:45", time(20, 45)), ("14:30 uur", time(14, 30)), ("19;45", time(19, 45)), ("", None)])
def test_box_time(text: str, kickoff: time | None) -> None:
    assert box_time(text) == kickoff


async def test_box_season_reads_matchdays_replays_and_details(tmp_path: Path) -> None:
    page = section(
        "Speelronde 1",
        box("2 augustus 2013", FEY, "3 – 0", UTR, time="20:45 uur", attendance="40.000", referee="[[Kevin Blom]]",
            goals1="[[Graziano Pellè]] {{goal|10||20||30}}"),
        box("3 augustus 2013", AJA, "Afgelast<ref>[https://nos.nl x]</ref>", PSV, time="18:45"),
    ) + section(
        "Speelronde 2",
        box("10 augustus 2013", UTR, "Gestaakt 19' (0 – 0)", AJA, time="14:30 uur"),
        box("", PSV, "1 – 1", FEY),
    ) + section(
        "Inhaalronde 1", box("2 oktober 2013", AJA, "2 – 1", PSV, time="20:00"),
    ) + section(
        "Inhaalronde 2", box("4 december 2013", UTR, "1 – 1", AJA, time="20:45 uur<br />(restant 71 minuten)"),
    )
    read = await read_grid_season(season(), store_of(tmp_path, page), {})
    assert [(m.round_label, m.day, m.kickoff, m.home, m.away, m.score and (m.score.home, m.score.away), m.status) for m in read.matches] == [
        ("Matchday 1", date(2013, 8, 2), time(20, 45), "Q1", "Q2", (3, 0), MatchStatus.COMPLETED),
        ("Matchday 2", date(2013, 8, 10), time(14, 30), "Q2", "Q3", None, MatchStatus.CANCELLED),  # abandoned, before its replay
        ("Matchday 2", None, None, "Q4", "Q1", (1, 1), MatchStatus.COMPLETED),
        ("Matchday 1", date(2013, 10, 2), time(20, 0), "Q3", "Q4", (2, 1), MatchStatus.COMPLETED),  # the one called off
        ("Matchday 2", date(2013, 12, 4), time(20, 45), "Q2", "Q3", (1, 1), MatchStatus.COMPLETED),
    ]
    first = read.matches[0]
    assert (first.attendance, first.referee, first.goals_listed) == (40000, "Kevin Blom", True)
    assert [(g.side, g.name, g.minute) for g in first.goals] == [(Side.HOME, "Graziano Pellè", m) for m in (10, 20, 30)]
    # The scorer's article gives their QID (link-box-scorers-by-qid D1).
    assert {(g.qid, g.article) for g in first.goals} == {("Q5", "[nl] Graziano Pellè")}
    assert not read.matches[2].goals_listed  # 1–1 without its scorers


async def test_match_called_off_and_never_played_fails(tmp_path: Path) -> None:
    page = section("Speelronde 1", box("3 augustus 2013", AJA, "Uitgesteld", PSV))
    with pytest.raises(WikipediaSourceError, match=r"called off and never played: AFC Ajax v PSV \(voetbalclub\) \(Matchday 1\)"):
        await read_grid_season(season(), store_of(tmp_path, page), {})


async def test_score_in_italics_is_an_abandoned_match_the_seed_names(tmp_path: Path) -> None:
    page = section("Speelronde 13", box("20 november 2013", FEY, "''0 – 0''", UTR)) + section(
        "Inhaalronde 13", box("7 december 2013", FEY, "0 – 0", UTR)
    )
    with pytest.raises(WikipediaSourceError, match=r"reads \"''0 – 0''\", not a score"):
        await read_grid_season(season(), store_of(tmp_path, page), {})
    abandoned = [{"date": "2013-11-20", "home": "Q1", "away": "Q2", "reason": "fog"}]
    read = await read_grid_season(season(wikipedia_abandoned=abandoned), store_of(tmp_path, page), {})
    assert [(m.status, m.score is None) for m in read.matches] == [(MatchStatus.CANCELLED, True), (MatchStatus.COMPLETED, False)]


async def test_heading_without_a_matchday_takes_the_label_rounds_gives(tmp_path: Path) -> None:
    page = section("Speelronde 1", box("2 augustus 1999", FEY, "1 – 0", UTR)) + section("Inhaalronde", box("1 december 1999", AJA, "2 – 5", PSV))
    with pytest.raises(WikipediaSourceError, match="heading 'Inhaalronde' names no matchday; name its round in `rounds`"):
        await read_grid_season(season(), store_of(tmp_path, page), {})
    read = await read_grid_season(season(rounds={"Inhaalronde": "League"}), store_of(tmp_path, page), {})
    assert [m.round_label for m in read.matches] == ["Matchday 1", "League"]
    plain = section("Speelronde 1", box("2 augustus 1999", FEY, "1 – 0", UTR))
    with pytest.raises(WikipediaSourceError, match="no boxes under the renamed heading"):
        await read_grid_season(season(rounds={"Inhaalronde": "League"}), store_of(tmp_path / "plain", plain), {})


async def test_clubs_take_the_seeded_qids_and_a_stale_one_fails(tmp_path: Path) -> None:
    page = section("Speelronde 1", box("2 augustus 1956", "[[GVAV-Rapiditas]]", "1 – 0", UTR))
    read = await read_grid_season(season(wikipedia_qids={"GVAV-Rapiditas": "Q9"}), store_of(tmp_path, page), {})
    assert (read.matches[0].home, read.clubs["Q9"]) == ("Q9", "GVAV-Rapiditas")
    with pytest.raises(WikipediaSourceError, match="`wikipedia_qids` names 'Rapid JC', which no box links"):
        await read_grid_season(season(wikipedia_qids={"GVAV-Rapiditas": "Q9", "Rapid JC": "Q8"}), store_of(tmp_path, page), {})


def test_box_season_may_give_its_time_zone() -> None:
    assert season().tz == "Europe/Amsterdam"
    with pytest.raises(ValueError, match="excludes tz"):
        season(wikipedia_layout="paired_lists")


@pytest.mark.parametrize(
    ("stadium", "read"),
    [
        ("[[Stadion Feijenoord|De Kuip]]", "Stadion Feijenoord"),
        ("[[Parkstad Limburg Stadion]]Yoshiaki Takagi", "Parkstad Limburg Stadion"),  # stray text after the link
        ("De Kuip", ""),  # named without a link
        ("", None),
    ],
)
def test_stadium_reads_as_the_article_it_links(stadium: str, read: str | None) -> None:
    [b] = parse_template_boxes(section("Speelronde 1", box("1 mei 2015", FEY, "1 – 0", UTR, stadium=stadium)))
    assert b.stadium == read


async def test_box_matches_take_their_stadiums_qid(tmp_path: Path) -> None:
    """eredivisie-venues-and-red-cards D1: the venue is the item the stadium links; none without one."""
    page = section(
        "Speelronde 1",
        box("2 augustus 2013", FEY, "Gestaakt 19' (0 – 0)", UTR, stadium="[[Stadion Feijenoord|De Kuip]]"),
        box("3 augustus 2013", AJA, "2 – 1", PSV, stadium=""),
    ) + section("Inhaalronde 1", box("4 december 2013", FEY, "1 – 1", UTR, stadium="[[Stadion Feijenoord]]"))
    store = RevisionStore(tmp_path, FakeWikis(page), TitleQids(QIDS | {"[nl] Stadion Feijenoord": "Q330298"}))
    read = await read_grid_season(season(), store, {})
    assert [(m.status, m.venue_qid, m.venue_name) for m in read.matches] == [
        (MatchStatus.CANCELLED, "Q330298", "Stadion Feijenoord"),  # abandoned, but played there
        (MatchStatus.COMPLETED, None, None),
        (MatchStatus.COMPLETED, "Q330298", "Stadion Feijenoord"),
    ]


async def test_stadium_without_a_link_or_an_item_fails(tmp_path: Path) -> None:
    plain = section("Speelronde 1", box("2 augustus 2013", FEY, "1 – 0", UTR, stadium="De Kuip"))
    with pytest.raises(WikipediaSourceError, match="Feyenoord v FC Utrecht names its stadium without a link"):
        await read_grid_season(season(), store_of(tmp_path / "plain", plain), {})
    linked = section("Speelronde 1", box("2 augustus 2013", FEY, "1 – 0", UTR, stadium="[[Het Kasteel]]"))
    store = RevisionStore(tmp_path / "linked", FakeWikis(linked), TitleQids(QIDS | {"[nl] Het Kasteel": None}))
    with pytest.raises(WikipediaSourceError, match="stadium article 'Het Kasteel' has no Wikidata QID"):
        await read_grid_season(season(), store, {})


@pytest.mark.parametrize(
    ("line", "cards"),
    [
        ("{{rode kaart|0|4}} [[Purrel Fränkel|Fränkel]]", [(CardKind.RED, (4, None))]),
        ("{{rode kaart|2|48|68}} [[Jens Janse|Janse]]", [(CardKind.YELLOW, (48, None)), (CardKind.SECOND_YELLOW, (68, None))]),
        ("[[Kees Luijckx|Luijckx]] {{rode kaart|1|30|90+2}}", [(CardKind.YELLOW, (30, None)), (CardKind.RED, (90, 2))]),
        ("Malki {{rode kaart|1|87}}", [(CardKind.RED, (87, None))]),  # one minute: the dismissal's
        ("[[Alje Schut|Schut]] {{rode kaart|0|}}", []),  # no minute, no card
    ],
)
def test_sendings_off_read_as_sent_off(line: str, cards: list[tuple[CardKind, tuple[int, int | None]]]) -> None:
    """eredivisie-venues-and-red-cards D3."""
    [b] = parse_template_boxes(
        section("Speelronde 1", box("1 mei 2015", FEY, "1 – 0", UTR, goals1="[[Graziano Pellè]] {{goal|10}}", goals2=line))
    )
    assert [(c.home, c.kind, c.minute) for c in b.cards] == [(False, kind, minute) for kind, minute in cards]
    assert all(c.name in line for c in b.cards)
    assert [g.name for g in b.goals or ()] == ["Graziano Pellè"]  # a card line is no scorer


async def test_box_season_keeps_its_sendings_off_with_its_scorers(tmp_path: Path) -> None:
    """eredivisie-venues-and-red-cards D4: the cards go where the scorers go."""
    page = section(
        "Speelronde 1",
        box("2 augustus 2013", FEY, "1 – 0", UTR, goals1="[[Graziano Pellè]] {{goal|10}}", goals2="{{rode kaart|0|79}} [[Donny Gorter|Gorter]]"),
        box("3 augustus 2013", AJA, "0 – 0", PSV),
    )
    read = await read_grid_season(season(), store_of(tmp_path, page), {})
    assert [m.cards for m in read.matches] == [[ParsedBoxCard(Side.AWAY, "Donny Gorter", 79, None, CardKind.RED)], []]
    assert keep_scorers_if_complete(read.matches) == 0
    assert read.matches[0].cards == [ParsedBoxCard(Side.AWAY, "Donny Gorter", 79, None, CardKind.RED)]

    unlisted = page.replace("{{goal|10}}", "")  # 1–0 without its scorer: the season keeps neither
    read = await read_grid_season(season(), store_of(tmp_path / "unlisted", unlisted), {})
    assert keep_scorers_if_complete(read.matches) == 1
    assert [m.cards for m in read.matches] == [None, None]

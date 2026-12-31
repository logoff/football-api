"""Italian Wikipedia's cup match boxes: one `{{Incontro di club}}` per match, read from the template's
parameters and the clubs its top row links, under headings read as English rounds; a cup season read
from them, its ties checked by date (coppa-italia-from-italian-wikipedia D1–D4)."""

import json
from collections.abc import Iterable
from datetime import date
from html import escape
from pathlib import Path

import pytest

from football_api.domain.enums import CompetitionFormat, DecidedBy, ScorersCoverage
from football_api.ingestion.openfootball.text_parser import ParsedGoal, ParsedMatch, ParsedScore
from football_api.ingestion.seeds import CompetitionSeed, SeasonSource
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia import BoxGoal, italian_round_label, italian_turn_label, parse_italian_boxes
from football_api.ingestion.wikipedia_season import RevisionStore, WikipediaSourceError, check_ties, read_season
from football_api.domain.enums import Side
from football_api.sync import kept_scorers, scorers_coverage

TITLE = "Coppa Italia 1963-1964"
GENOA, ROMA, LAZIO, NAPOLI = "Genoa Cricket and Football Club", "Associazione Sportiva Roma", "Società Sportiva Lazio", "Società Sportiva Calcio Napoli"
SHORT = {GENOA: "Genoa", ROMA: "Roma", LAZIO: "Lazio", NAPOLI: "Napoli"}
QIDS = {f"[it] {GENOA}": "Q1", f"[it] {ROMA}": "Q2", f"[it] {LAZIO}": "Q3", f"[it] {NAPOLI}": "Q4", "[it] Pedro Manfredini": "Q9"}


def side(club: str | None, shown: str) -> str:
    """A side's cell of the box's top row: the club's link, or its name without one, and its crest."""
    crest = '<span typeof="mw:File"><a href="./File:Crest.svg"><img/></a></span>'
    if club is None:
        return f"<td>{escape(shown)}{crest}</td>"
    return f'<td><a rel="mw:WikiLink" href="./{escape(club.replace(" ", "_"))}" title="{escape(club)}">{escape(shown)}</a>{crest}</td>'


def box(home: str | None, away: str | None, **params: str) -> str:
    """An `{{Incontro di club}}` as Parsoid renders it: the template's parameters in `data-mw`, and its
    top row with the city and date, the home club, the score, the away club and the ground."""
    shown = (params.pop("shown1", SHORT.get(home or "", "?")), params.pop("shown2", SHORT.get(away or "", "?")))
    values = {"Giornomese": "6 settembre", "Anno": "1963", "Squadra 1": shown[0], "Squadra 2": shown[1], "Punteggio 1": "1", "Punteggio 2": "0"} | params
    mw = {"parts": [{"template": {"target": {"wt": "Incontro di club\n"}, "params": {k: {"wt": v} for k, v in values.items()}, "i": 0}}]}
    row = (
        '<td><a rel="mw:WikiLink" href="./Genova" title="Genova">Genova</a><br/>6 settembre 1963</td>'
        f"{side(home, shown[0])}<td>score</td>{side(away, shown[1])}<td>Stadio</td>"
    )
    return (
        f'<span about="#mwt1" typeof="mw:Transclusion" data-mw="{escape(json.dumps(mw))}"></span>'
        f'<table about="#mwt1" class="idc-maintable"><tbody><tr>{row}</tr></tbody></table>'
    )


def section(heading: str, *content: str) -> str:
    return f"<section><h2>{heading}</h2>{''.join(content)}</section>"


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
        {"label": "1963-64", "start_year": 1963, "wikipedia_layout": "boxes", "wikipedia_source": [{"title": TITLE, "revision": 1, "wiki": "it"}]}
        | extra
    )


def test_box_reads_its_date_clubs_score_and_scorers() -> None:
    page = section(
        "Finale",
        box(GENOA, ROMA, shown1="Genova 1893", **{
            "Punteggio 1": "2", "Punteggio 2": "1", "Supplementari": "X",
            "Marcatori 1": "[[Pedro Manfredini|Manfredini]] {{goal|10|rig.}}<br/>Bianchi {{Goal|95}}",
            "Marcatori 2": "{{Goal|30|aut}} [[Pedro Manfredini|Manfredini]]",
        }),
    )
    [it] = parse_italian_boxes(page, 1963)
    assert it.box is not None and it.names == ("Genova 1893", "Roma") and it.unlinked == ()
    b = it.box
    # The club is the article its cell links, under the name it had that season.
    assert (b.day, b.home, b.away, b.score, b.shootout, b.extra_time) == (date(1963, 9, 6), GENOA, ROMA, (2, 1), None, True)
    assert b.goals == (
        BoxGoal(True, "Pedro Manfredini", 10, None, True, False, "Pedro Manfredini"),
        BoxGoal(True, "Bianchi", 95, None, False, False, None),
        BoxGoal(False, "Pedro Manfredini", 30, None, False, True, "Pedro Manfredini"),  # an own goal, under the side it counts for
    )


def test_shoot_out_awarded_and_goals_short_of_the_score() -> None:
    page = (
        box(LAZIO, NAPOLI, **{"Punteggio 1": "1", "Punteggio 2": "1", "TiriExtra": "rig", "PuntiTiriExtra 1": "4", "PuntiTiriExtra 2": "5",
                              "Marcatori 1": "Rossi {{goal|5}}"})
        + box(GENOA, ROMA, **{"Punteggio 1": "0", "Punteggio 2": "2", "Note": "{{tavolino}}"})
    )
    shootout, awarded = (it.box for it in parse_italian_boxes(page, 1963))
    assert shootout is not None and (shootout.shootout, shootout.extra_time, shootout.goals) == ((4, 5), True, None)
    assert awarded is not None and awarded.awarded and awarded.goals is None


def test_a_box_without_its_year_or_a_date() -> None:
    page = box(GENOA, ROMA, Giornomese="12 maggio", Anno="") + box(LAZIO, NAPOLI, Giornomese="", Anno="")
    may, undated = parse_italian_boxes(page, 1963)
    assert may.box is not None and may.box.day == date(1964, 5, 12)  # before July: the season's second year
    assert undated.box is not None and undated.box.day is None


def test_the_year_closing_the_day_or_followed_by_a_link() -> None:
    page = (
        box(GENOA, ROMA, Giornomese="17 agosto 2000", Anno="2000")
        + box(LAZIO, NAPOLI, Giornomese="12 settembre", Anno="1970 [[Central European Summer Time|CEST]]")
        + box(GENOA, LAZIO, Giornomese="3 maggio 2001", Anno="2000")
    )
    august, september, contradicted = parse_italian_boxes(page, 2000)
    assert august.box is not None and august.box.day == date(2000, 8, 17)
    assert september.box is not None and september.box.day == date(1970, 9, 12)
    assert contradicted.box is None


def test_a_club_without_a_link_is_the_name_it_shows() -> None:
    red = '<td><a rel="mw:WikiLink" href="./Unione_Sportiva_Mantovana?action=edit&amp;redlink=1">US Mantovana</a></td>'
    page = box(None, ROMA, shown1="Audace Livorno") + box(LAZIO, NAPOLI).replace(side(LAZIO, "Lazio"), red)
    plain, redlink = parse_italian_boxes(page, 1963)
    assert plain.box is not None and (plain.box.home, plain.unlinked) == ("Audace Livorno", ("Audace Livorno",))
    assert redlink.box is not None and (redlink.box.home, redlink.unlinked) == ("US Mantovana", ("US Mantovana",))


@pytest.mark.parametrize(
    ("headings", "label"),
    [
        (("Risultati", "Primo turno"), "Round 1"),
        (("Primo turno", "Girone 7"), "Round 1 / Group 7"),
        (("Risultati", "Fase a gironi", "Girone B", "Risultati"), "Group B"),
        (("Ottavi di finale", "Andata"), "Round of 16"),
        (("Tabellone torneo (dai sedicesimi)", "Sedicesimi di finale"), "Round of 32"),
        (("Quarti di finale", "Tabellini"), "Quarter-finals"),
        (("Risultati", "Fase finale", "Finali", "Ritorno"), "Final"),
        (("Finale", "Ripetizione"), "Final"),
        (("Risultati", "Finale 3º posto"), "Third place"),
        (("Gruppo finale", "Tabellini"), "Group stage, last round"),
        (("Calendario", "Qualificazioni squadre di Serie B"), "Qualifying"),
        (("Fase finale", "Tabellini"), None),  # names no round: the box's own `Turno` gives it
        (("Albo d'oro",), None),
    ],
)
def test_headings_read_as_english_rounds(headings: tuple[str, ...], label: str | None) -> None:
    assert italian_round_label(headings) == label


def test_turno_reads_as_the_round_without_its_leg() -> None:
    assert italian_turn_label("Quarti di finale - Andata") == "Quarter-finals"
    assert italian_turn_label("1ª giornata") is None


async def test_cup_season_reads_rounds_and_takes_the_turno_under_a_bare_heading(tmp_path: Path) -> None:
    page = section("Primo turno", box(GENOA, ROMA), box(LAZIO, NAPOLI, Giornomese="8 settembre")) + section(
        "Fase finale", section("Tabellini", box(GENOA, LAZIO, Giornomese="20 ottobre", Turno="Finale"))
    )
    read = await read_season(season(), store_of(tmp_path, page), {})
    assert [(m.round_label, m.day, m.home, m.away, m.score) for m in read.matches] == [
        ("Round 1", date(1963, 9, 6), "Q1", "Q2", ParsedScore(1, 0, DecidedBy.REGULAR)),
        ("Round 1", date(1963, 9, 8), "Q3", "Q4", ParsedScore(1, 0, DecidedBy.REGULAR)),
        ("Final", date(1963, 10, 20), "Q1", "Q3", ParsedScore(1, 0, DecidedBy.REGULAR)),
    ]


async def test_heading_naming_no_round_fails_unless_rounds_names_it(tmp_path: Path) -> None:
    page = section("Spareggio per l'Europa", box(GENOA, ROMA))
    with pytest.raises(WikipediaSourceError, match="names no round"):
        await read_season(season(), store_of(tmp_path, page), {})
    read = await read_season(season(rounds={"Spareggio per l'Europa": "Play-off"}), store_of(tmp_path, page), {})
    assert [m.round_label for m in read.matches] == ["Play-off"]


async def test_a_club_without_a_link_needs_its_qid_from_the_seed(tmp_path: Path) -> None:
    page = section("Finale", box(None, ROMA, shown1="Audace Livorno"))
    with pytest.raises(WikipediaSourceError, match="doesn't link 'Audace Livorno'"):
        await read_season(season(), store_of(tmp_path, page), {})
    read = await read_season(season(wikipedia_qids={"Audace Livorno": "Q7"}), store_of(tmp_path, page), {})
    assert [(m.home, m.away) for m in read.matches] == [("Q7", "Q2")]


async def test_a_misdated_box_reads_on_the_date_the_seed_gives(tmp_path: Path) -> None:
    page = section("Finale", box(GENOA, ROMA, Anno="1964"))
    fix = {"given": "1964-09-06", "home": "Genoa", "away": "Roma", "date": "1963-09-06", "reason": "the year after the final"}
    read = await read_season(season(wikipedia_redated=[fix]), store_of(tmp_path, page), {})
    assert read.matches[0].day == date(1963, 9, 6)
    with pytest.raises(WikipediaSourceError, match="`wikipedia_redated` lists Genoa v Roma on 1965-01-01"):
        await read_season(season(wikipedia_redated=[fix | {"given": "1965-01-01"}]), store_of(tmp_path, page), {})


def match(label: str, day: int, home: str, away: str) -> ParsedMatch:
    return ParsedMatch(1, label, date(1963, 9, day), None, None, home, away, ParsedScore(1, 0, DecidedBy.REGULAR))


def test_ties_pass_with_a_qualifier_between_rounds_and_clubs_joining_later() -> None:
    check_ties(
        [
            match("Round 1", 1, "A", "B"), match("Round 1", 1, "C", "D"), match("Round 1", 1, "E", "F"),
            match("Qualifying", 5, "C", "E"),  # two winners play for a place in round 2
            match("Round 2", 10, "A", "C"), match("Round 2", 10, "G", "H"),  # G and H join here
            match("Play-off", 12, "C", "H"),  # a play-off for a European place isn't playing on
            match("Semi-finals", 15, "A", "G"), match("Semi-finals", 16, "G", "A"),  # two legs, one tie
            match("Final", 20, "A", "X"),
        ],
        TITLE, {},
    )


def test_a_tie_whose_winner_plays_on_under_another_item_fails() -> None:
    with pytest.raises(WikipediaSourceError, match=r"Round 1: 0 of Alpha \(A\) v Beta \(B\) play again after 1963-09-01"):
        check_ties([match("Round 1", 1, "A", "B"), match("Final", 9, "A2", "C")], TITLE, {"A": "Alpha", "B": "Beta"})
    with pytest.raises(WikipediaSourceError, match="2 of"):
        check_ties([match("Round 1", 1, "A", "B"), match("Final", 9, "A", "B")], TITLE, {})


def test_a_club_readmitted_after_losing_plays_on() -> None:
    lost = [match("Round 3", 1, "A", "B"), match("Round 4", 9, "A", "C"), match("Round 4", 9, "B", "D"), match("Final", 15, "A", "B")]
    check_ties(lost, TITLE, {}, {"A": "readmitted to even out round 4"})
    with pytest.raises(WikipediaSourceError, match="2 of"):
        check_ties(lost, TITLE, {})
    with pytest.raises(WikipediaSourceError, match="`wikipedia_readmitted` lists E"):
        check_ties(lost, TITLE, {}, {"A": "readmitted", "E": "never lost"})


def test_a_club_thrown_out_after_winning_plays_no_later_round() -> None:
    """coupe-de-france-from-french-wikipedia D2: A won round 8, then was thrown out; its round 9 match isn't one."""
    out = [match("Round 8", 1, "A", "B"), match("Round 9", 9, "C", "D"), match("Final", 15, "C", "E")]
    check_ties(out, TITLE, {}, None, {"A": "abandoned match, both clubs thrown out"})
    with pytest.raises(WikipediaSourceError, match="0 of"):
        check_ties(out, TITLE, {})
    with pytest.raises(WikipediaSourceError, match="`wikipedia_eliminated` lists E"):
        check_ties(out, TITLE, {}, None, {"A": "thrown out", "E": "never won"})


def cup() -> CompetitionSeed:
    return CompetitionSeed.model_validate(
        {"name": "Coppa Italia", "country": "IT", "team_kind": "CLUB", "scope": "DOMESTIC", "format": "CUP", "wikidata": "Q169918",
         "seasons": [season().model_dump(by_alias=True, exclude_unset=True)]}
    )


def test_a_cup_season_may_be_read_from_boxes_but_not_from_grids() -> None:
    assert cup().format is CompetitionFormat.CUP
    with pytest.raises(ValueError, match="only for leagues"):
        CompetitionSeed.model_validate(cup().model_dump(by_alias=True, exclude_unset=True) | {
            "seasons": [season(wikipedia_layout="paired_lists").model_dump(by_alias=True, exclude_unset=True)]
        })


def test_box_cup_seasons_keep_their_scorers_match_by_match() -> None:
    def played(goals: int, *, listed: bool = True, awarded: bool = False) -> ParsedMatch:
        m = match("Round 1", 1, "A", "B")
        m.score = ParsedScore(1 if goals or not listed else 0, 0, DecidedBy.REGULAR)
        m.goals, m.goals_listed, m.awarded = [ParsedGoal(Side.HOME, "Rossi", 5, None, False, False)] * goals, listed, awarded
        return m

    matches = [played(1), played(0, listed=False), played(1, awarded=True)]
    assert kept_scorers(cup(), season(), matches) == 0
    assert [len(m.goals) for m in matches] == [1, 0, 0]  # the awarded match lists none
    assert scorers_coverage(matches) is ScorersCoverage.PARTIAL


def test_an_undated_match_of_a_later_round_plays_again() -> None:
    """copa-del-rey-from-spanish-wikipedia D3: a later round from an English table without dates."""
    from football_api.ingestion.openfootball.text_parser import ParsedMatch as M

    def m(label: str, day: date | None, home: str, away: str) -> M:
        return M(line_no=1, round_label=label, day=day, kickoff=None, utc_offset=None, home=home, away=away, score=ParsedScore(1, 0, DecidedBy.REGULAR))

    check_ties([m("Round 5", date(1973, 2, 7), "A", "B"), m("Round of 16", None, "A", "C"), m("Round of 16", None, "D", "E")], "t", {})

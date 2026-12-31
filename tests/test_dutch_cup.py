"""Dutch Wikipedia's cup seasons: results tables with a row per match and each goal's running score, and
`{{Footballbox2}}` in later seasons, under headings read as English rounds (knvb-cup-from-dutch-wikipedia D1)."""

import json
from datetime import date
from html import escape

import pytest

from football_api.ingestion.wikipedia import BoxGoal, dutch_round_label, parse_dutch_cup

AJAX = '<b><a rel="mw:WikiLink" href="./AFC_Ajax" title="AFC Ajax">Ajax</a></b>'
SPARTA = '<a rel="mw:WikiLink" href="./Sparta_Rotterdam" title="Sparta Rotterdam">Sparta Rotterdam</a>'


def link(title: str, shown: str | None = None) -> str:
    return f'<a rel="mw:WikiLink" href="./{title.replace(" ", "_")}" title="{title}">{shown or title}</a>'


def row(day: str = "9 oktober 1985", match: str = f"{AJAX} – {SPARTA}", score: str = "3 – 0 (0 – 0)", goals: str = "") -> str:
    return f"<tr><td>{day}</td><td>{match}</td><td>{score}</td><td>{goals}</td></tr>"


def table(*rows: str) -> str:
    head = "<tr><th>Datum</th><th>Wedstrijd</th><th>Uitslag</th><th>Scoreverloop</th></tr>"
    return f'<table class="wikitable">{head}{"".join(rows)}</table>'


def section(heading: str, *content: str) -> str:
    return f"<section><h2>{heading}</h2>{''.join(content)}</section>"


def box(**params: str) -> str:
    values = {"date": "1 december 2012", "team1": "[[AFC Ajax|Ajax]]", "team2": "[[PSV (voetbalclub)|PSV]]", "score": "2 – 1"} | params
    mw = {"parts": [{"template": {"target": {"wt": "Footballbox2\n"}, "params": {k: {"wt": v} for k, v in values.items()}, "i": 0}}]}
    return f'<div about="#mwt1" typeof="mw:Transclusion" data-mw="{escape(json.dumps(mw))}">box</div>'


def test_a_row_with_its_clubs_date_and_score() -> None:
    (it,) = parse_dutch_cup(section("Eerste ronde", table(row())))
    assert it.box is not None
    assert (it.box.home, it.box.away, it.box.day, it.box.score) == ("AFC Ajax", "Sparta Rotterdam", date(1985, 10, 9), (3, 0))
    assert it.names == ("Ajax", "Sparta Rotterdam") and it.written == ("Eerste ronde",) and not it.box.extra_time


def test_goals_go_to_the_side_their_running_score_raises() -> None:
    goals = f"54' {link('Gerald Vanenburg')} 1-0, 60' {link('Danny Blind')} ({link('Eigen doelpunt', 'e.d.')}) 1-1, 74' {link('Marco van Basten')} ({link('Strafschop', 'pen')}) 2-1"
    (it,) = parse_dutch_cup(table(row(score="2 – 1 (0 – 0)", goals=goals)))
    assert it.box is not None and it.box.goals == (
        BoxGoal(True, "Gerald Vanenburg", 54, None, False, False, "Gerald Vanenburg"),
        BoxGoal(False, "Danny Blind", 60, None, False, True, "Danny Blind"),
        BoxGoal(True, "Marco van Basten", 74, None, True, False, "Marco van Basten"),
    )


def test_goals_that_dont_reach_the_score_are_unknown() -> None:
    (it,) = parse_dutch_cup(table(row(goals=f"54' {link('Gerald Vanenburg')} 1-0")))
    assert it.box is not None and it.box.goals is None


@pytest.mark.parametrize(
    ("score", "notes", "extra", "shootout"),
    [
        ("2 – 2 n.v. (2 – 2) (0 – 0)", "VVV wint na strafschoppen", True, None),
        ("2 – 1 n.s.d. (1 – 1) (1 – 0)", "", True, None),
        ("1 – 1 n.v. (1 – 1) (0 – 0) (4 – 3 pen.)", "", True, (4, 3)),
    ],
)
def test_extra_time_golden_goals_and_shootouts(score: str, notes: str, extra: bool, shootout: tuple[int, int] | None) -> None:
    (it,) = parse_dutch_cup(table(row(score=score, goals=notes)))
    assert it.box is not None and it.box.extra_time is extra and it.box.shootout == shootout


def test_byes_and_withdrawals_are_no_match_and_an_awarded_match_keeps_its_score() -> None:
    (awarded,) = parse_dutch_cup(table(row(score="Vrijgeloot"), row(score="Trekt zich terug"), row(score="5 – 0**", goals="Reglementair i.v.m. staken")))
    assert awarded.box is not None and awarded.box.awarded and awarded.box.score == (5, 0) and awarded.box.goals is None


def test_a_club_without_a_link_is_named_as_shown() -> None:
    (it,) = parse_dutch_cup(table(row(match=f"The Rising Hope – {SPARTA}", score="5 – 0")))
    assert it.box is not None and it.box.home == "The Rising Hope" and it.unlinked == ("The Rising Hope",)


def test_a_row_without_a_date_is_undated() -> None:
    (it,) = parse_dutch_cup(table(row(day="")))
    assert it.box is not None and it.box.day is None


def test_a_footballbox2() -> None:
    (it,) = parse_dutch_cup(section("Wedstrijden", section("Achtste finales", box(score="1 – 1 (0 – 0, 1 – 1) n.v.<br /><small>(4 – 3 pen.)</small>"))))
    assert it.box is not None
    assert (it.box.home, it.box.away, it.box.day, it.box.score, it.box.shootout) == ("AFC Ajax", "PSV (voetbalclub)", date(2012, 12, 1), (1, 1), (4, 3))
    assert it.box.extra_time and dutch_round_label(it.written) == "Round of 16"


@pytest.mark.parametrize(
    ("headings", "label"),
    [
        (("Eerste ronde",), "Round 1"),
        (("3e ronde", "Replay"), "Round 3"),
        (("Groepsfase", "Groep 13"), "Group 13"),
        (("Wedstrijden", "Kwalificatierondes", "Tweede kwalificatieronde"), "Qualifying round 2"),
        (("Voorrondes", "Eerste voorronde"), "Preliminary round 1"),
        (("Knock-outfase", "1/8 finales"), "Round of 16"),
        (("Finales", "Kwartfinales"), "Quarter-finals"),
        (("Halve finales",), "Semi-finals"),
        (("Finale", "Wedstrijd"), "Final"),
        (("Verliezersfinale",), "Third place"),
        (("Tussenronde",), None),
    ],
)
def test_round_headings(headings: tuple[str, ...], label: str | None) -> None:
    assert dutch_round_label(headings) == label


def test_a_dash_beside_a_link_splits_the_sides() -> None:
    (it,) = parse_dutch_cup(table(row(match=f"{AJAX}- {SPARTA}")))
    assert it.box is not None and (it.box.home, it.box.away) == ("AFC Ajax", "Sparta Rotterdam")


def test_an_abandoned_match_is_no_match() -> None:
    """2019-20: Fortuna Sittard v Feyenoord was abandoned for fog and its last 27 minutes played a week later."""
    found = parse_dutch_cup(box(score="1 – 1 (0 – 1) (definitief gestaakt, 63' *)") + box(date="28 januari 2020", score="1 – 2 (1 – 1, 0 – 1) n.v."))
    assert [(b.box.day, b.box.score) for b in found if b.box] == [(date(2020, 1, 28), (1, 2))]


def test_a_footballbox2_keeps_its_scorers() -> None:
    goals = {"goals1": "[[Jeffrey Arends (voetballer)|Arends]] {{goal|55}}<br/>[[Frank Hol|Hol]] {{goal|70}}", "goals2": "[[Bart Vriends|Vriends]] {{goal|80}}"}
    (it,) = parse_dutch_cup(box(score="2 – 1 (0 – 0)", goals1=goals["goals1"], goals2=goals["goals2"]))
    assert it.box is not None and it.box.goals is not None and [(g.home, g.minute) for g in it.box.goals] == [(True, 55), (True, 70), (False, 80)]

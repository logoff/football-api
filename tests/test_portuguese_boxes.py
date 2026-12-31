"""Portuguese Wikipedia's cup match boxes: `{{Footballbox collapsible}}` with English parameters and `{{Footballbox}}`
with Portuguese ones, read from the template's parameters, under headings read as English rounds
(taca-de-portugal-from-portuguese-wikipedia D1)."""

import json
from datetime import date
from html import escape

import pytest

from football_api.ingestion.wikipedia import BoxGoal, parse_portuguese_boxes, portuguese_round_label, portuguese_turn_label

MERELINENSE = "[[Merelinense FC|Merelinense]] (CP)"
PONTE = "(D) '''[[AD Ponte da Barca|Ponte da Barca]]'''"


def box(template: str = "Footballbox collapsible", english: bool = True, **params: str) -> str:
    """A footballbox as Parsoid renders it: the template's parameters in `data-mw`."""
    defaults = {"date": "{{Start date|2019|09|08|df=y}}", "team1": MERELINENSE, "team2": PONTE, "score": "2–1"} if english else {}
    values = defaults | params
    mw = {"parts": [{"template": {"target": {"wt": f"{template}\n"}, "params": {k: {"wt": v} for k, v in values.items()}, "i": 0}}]}
    return f'<div about="#mwt1" typeof="mw:Transclusion" data-mw="{escape(json.dumps(mw))}">box</div>'


def section(heading: str, *content: str) -> str:
    return f"<section><h2>{heading}</h2>{''.join(content)}</section>"


def test_a_box_with_its_clubs_date_and_score() -> None:
    (it,) = parse_portuguese_boxes(section("1.ª Eliminatória", box()), (2019, 2020))
    assert it.box is not None
    assert (it.box.home, it.box.away, it.box.day, it.box.score) == ("Merelinense FC", "AD Ponte da Barca", date(2019, 9, 8), (2, 1))
    assert it.names == ("Merelinense", "Ponte da Barca") and it.written == ("1.ª Eliminatória",)


def test_a_footballbox_with_portuguese_parameters() -> None:
    portuguese = box("Footballbox", english=False, data="{{Start date|2020|2|4|df=y}}", time1="[[Académico de Viseu FC|Académico de Viseu]] (II)",
                     placar="1–1", time2="(I) [[FC Porto|Porto]]", gols1="João Mário {{goal|71}}", gols2="[[José Luís Mendes Andrade|Zé Luís]] {{goal|59}}")
    (it,) = parse_portuguese_boxes(portuguese, (2019, 2020))
    assert it.box is not None
    assert (it.box.home, it.box.away, it.box.day, it.box.score) == ("Académico de Viseu FC", "FC Porto", date(2020, 2, 4), (1, 1))
    assert it.box.goals == (BoxGoal(True, "João Mário", 71, None, False, False, None), BoxGoal(False, "José Luís Mendes Andrade", 59, None, False, False, "José Luís Mendes Andrade"))


@pytest.mark.parametrize(
    ("value", "day"),
    [
        ("{{Start date|2019|09|08|df=y}}", date(2019, 9, 8)),
        ("10 {{Start date|2021|2||df=y}}", date(2021, 2, 10)),
        ("8 de setembro de 2019", date(2019, 9, 8)),
        ("8 Setembro 2019", date(2019, 9, 8)),
        ("[[8 de Dezembro]] de [[2019]]", date(2019, 12, 8)),
        ("24 November 2019", date(2019, 11, 24)),
        ("3 de março", date(2020, 3, 3)),  # no year: before July, the season's last
    ],
)
def test_the_date_forms(value: str, day: date) -> None:
    (it,) = parse_portuguese_boxes(box(date=value), (2019, 2020))
    assert it.box is not None and it.box.day == day


def test_a_date_that_doesnt_read_fails_and_none_is_undated() -> None:
    bad, undated = parse_portuguese_boxes(box(date="brevemente") + box(date=""), (2019, 2020))
    assert bad.box is None and bad.reason.startswith("date")
    assert undated.box is not None and undated.box.day is None


@pytest.mark.parametrize("score", ["2 - 1", "2 &ndash; 1", "2 – 1"])
def test_the_score_forms(score: str) -> None:
    (it,) = parse_portuguese_boxes(box(score=score), (2019, 2020))
    assert it.box is not None and it.box.score == (2, 1)


def test_extra_time_and_a_shootout() -> None:
    flagged, written = parse_portuguese_boxes(
        box(score="0–0", aet="y", penaltyscore="5–4") + box(score="1 &ndash; 1 ([[Prorrogação|prol.]])<br />(4 - 3 [[Penalti|g.p.]])"), (2019, 2020)
    )
    assert flagged.box is not None and flagged.box.extra_time and flagged.box.shootout == (5, 4)
    assert written.box is not None and written.box.extra_time and written.box.shootout == (4, 3)


def test_a_walkover_is_no_match_and_a_box_without_a_result_says_so() -> None:
    (none,) = parse_portuguese_boxes(box(score="[[Walkover|w/o]]") + box(score="?"), (2019, 2020))
    assert none.box is None and none.reason == "no result"


def test_an_unlinked_club_is_named_as_shown() -> None:
    (it,) = parse_portuguese_boxes(box(team1="GD Vilar (CD)"), (2019, 2020))
    assert it.box is not None and it.box.home == "GD Vilar" and it.unlinked == ("GD Vilar",)


def test_scorers_with_penalties_own_goals_and_several_minutes() -> None:
    scorers = box(goals1="[[Ricardo Horta|Horta]] {{goal|12||40|pen.}}", goals2="Silva {{goal|88|o.g.}}", score="2–1")
    (it,) = parse_portuguese_boxes(scorers, (2019, 2020))
    assert it.box is not None and it.box.goals == (
        BoxGoal(True, "Ricardo Horta", 12, None, False, False, "Ricardo Horta"),
        BoxGoal(True, "Ricardo Horta", 40, None, True, False, "Ricardo Horta"),
        BoxGoal(False, "Silva", 88, None, False, True, None),
    )


def test_scorers_that_dont_add_up_are_unknown() -> None:
    (it,) = parse_portuguese_boxes(box(goals1="Horta {{goal|12}}"), (2019, 2020))
    assert it.box is not None and it.box.goals is None


@pytest.mark.parametrize(
    ("headings", "label"),
    [
        (("1.ª Eliminatória",), "Round 1"),
        (("3ª eliminatória",), "Round 3"),
        (("III Eliminatória",), "Round 3"),
        (("Oitavos-de-Final",), "Round of 16"),
        (("Quartos de final", "1.ª mão"), "Quarter-finals"),
        (("Meias-Finais", "Jogos"), "Semi-finals"),
        (("Final",), "Final"),
        (("Equipas Participantes",), None),
    ],
)
def test_round_headings(headings: tuple[str, ...], label: str | None) -> None:
    assert portuguese_round_label(headings) == label


def test_a_box_round_names_a_round_only_when_it_is_one() -> None:
    assert portuguese_turn_label("Final") == "Final" and portuguese_turn_label("Serie A") is None


def test_a_division_before_an_unlinked_club_is_dropped() -> None:
    (it,) = parse_portuguese_boxes(box(team2="(D) Penedo Gordo"), (2019, 2020))
    assert it.box is not None and it.box.away == "Penedo Gordo" and it.unlinked == ("Penedo Gordo",)


def test_an_interlanguage_link_is_a_club_without_a_link_here() -> None:
    ill = "'''{{ill|en|Lusitano Futebol Clube de Vildemoinhos|Lusitano FCV|Lusitano Vildemoinhos}}'''"
    (it,) = parse_portuguese_boxes(box(team1=ill), (2019, 2020))
    assert it.box is not None and it.box.home == "Lusitano Vildemoinhos" and it.unlinked == ("Lusitano Vildemoinhos",)

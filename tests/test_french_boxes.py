"""French Wikipedia's cup match boxes: one `{{Feuille de match}}` per match, read from the template's parameters,
the clubs the first links in `équipe 1` and `équipe 2`, under headings read as English rounds
(coupe-de-france-from-french-wikipedia D1, D2)."""

import json
from datetime import date
from html import escape
from pathlib import Path

import pytest

from football_api.ingestion.seeds import SeasonSource
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia import BoxGoal, french_round_label, french_turn_label, parse_french_boxes
from football_api.ingestion.wikipedia_season import RevisionStore, read_season

NANTES = "'''[[Football Club de Nantes|FC Nantes]]''' ([[Championnat de France de football 2019-2020|L1]])"
LE_MANS = "[[Le Mans Football Club|Le Mans FC]] <small>([[Championnat de France de football de Ligue 2 2019-2020|L2]])</small>"


def box(**params: str) -> str:
    """A `{{Feuille de match}}` as Parsoid renders it: the template's parameters in `data-mw`."""
    values = {"date": "3 janvier 2020", "équipe 1": NANTES, "équipe 2": LE_MANS, "score": "2 - 1"} | params
    mw = {"parts": [{"template": {"target": {"wt": "Feuille de match\n"}, "params": {k: {"wt": v} for k, v in values.items()}, "i": 0}}]}
    return f'<div about="#mwt1" typeof="mw:Transclusion" data-mw="{escape(json.dumps(mw))}">box</div>'


def section(heading: str, *content: str) -> str:
    return f"<section><h2>{heading}</h2>{''.join(content)}</section>"


def test_a_box_with_its_clubs_date_and_score() -> None:
    (it,) = parse_french_boxes(section("Résultats", section("Trente-deuxièmes de finale", box())), (2019, 2020))
    assert it.box is not None
    assert (it.box.home, it.box.away, it.box.day, it.box.score) == ("Football Club de Nantes", "Le Mans Football Club", date(2020, 1, 3), (2, 1))
    assert it.names == ("FC Nantes", "Le Mans FC") and it.written == ("Résultats", "Trente-deuxièmes de finale")


@pytest.mark.parametrize(
    ("value", "day"),
    [
        ("Dimanche 18 septembre 1921", date(1921, 9, 18)),
        ("{{date|3|janvier|2020}}", date(2020, 1, 3)),
        ("{{Date|03/01/2020}}", date(2020, 1, 3)),
        ("{{date|7|2|2020|en football}}", date(2020, 2, 7)),
        ("Jeudi {{date|3 mars}}", date(2020, 3, 3)),  # no year: before July, the season's last
        ("Dimanche {{1er}} octobre", date(2019, 10, 1)),  # from July, the season's first
    ],
)
def test_the_date_forms(value: str, day: date) -> None:
    (it,) = parse_french_boxes(box(date=value), (2019, 2020))
    assert it.box is not None and it.box.day == day


def test_a_date_that_doesnt_read_fails_and_none_is_undated() -> None:
    bad, undated = parse_french_boxes(box(date="bientôt") + box(date=""), (2019, 2020))
    assert bad.box is None and bad.reason.startswith("date")
    assert undated.box is not None and undated.box.day is None


def test_scores_extra_time_shootouts_and_forfeits() -> None:
    aet, pens, awarded = parse_french_boxes(
        box(score="1 – 1 {{ap}}") + box(score="1&nbsp;–&nbsp;1 {{ap}}", **{"score tab": "4 - 3"})
        + box(score="Tapis vert<br />(2 - 1)") + box(score="Forfait"),
        (2019, 2020),
    )  # a walkover without a score isn't a match
    assert aet.box is not None and aet.box.extra_time and aet.box.shootout is None
    assert pens.box is not None and pens.box.shootout == (4, 3)
    assert awarded.box is not None and awarded.box.awarded and awarded.box.score == (2, 1)


def test_called_off_matches_are_left_out_and_unknown_results_say_so() -> None:
    # `Annulé` and a struck score are no match; `?` is a match the page gives no result for.
    (unknown,) = parse_french_boxes(box(score="{{Rouge|Annulé}}") + box(score="?") + box(score="<s>0 - 0</s>"), (2019, 2020))
    assert unknown.box is None and unknown.reason == "no result"


def test_scorers_with_penalties_own_goals_and_several_minutes() -> None:
    (it,) = parse_french_boxes(
        box(score="3 - 1", **{
            "buts 1": "[[Jimmy Briand|Briand]] {{but|12||40}}<br>[[Toma Bašić|Bašić]] {{but|90+4|pen}}",
            "buts 2": "[[Kader Bamba|Bamba]] {{but|55|csc}}",
        }),
        (2019, 2020),
    )
    assert it.box is not None and it.box.goals == (
        BoxGoal(True, "Jimmy Briand", 12, None, False, False, "Jimmy Briand"),
        BoxGoal(True, "Jimmy Briand", 40, None, False, False, "Jimmy Briand"),
        BoxGoal(True, "Toma Bašić", 90, 4, True, False, "Toma Bašić"),
        BoxGoal(False, "Kader Bamba", 55, None, False, True, "Kader Bamba"),
    )


def test_scorers_short_of_the_score_are_none() -> None:
    (it,) = parse_french_boxes(box(score="2 - 0", **{"buts 1": "[[Jimmy Briand|Briand]] {{but|53}}"}), (2019, 2020))
    assert it.box is not None and it.box.goals is None


def test_a_club_without_a_link_is_the_name_it_shows() -> None:
    (it,) = parse_french_boxes(box(**{"équipe 1": "Jura Dole (DH)", "équipe 2": "'''Metz (L2)'''"}), (2009, 2010))
    assert it.box is not None and (it.box.home, it.box.away) == ("Jura Dole", "Metz") and it.unlinked == ("Jura Dole", "Metz")


@pytest.mark.parametrize(
    ("headings", "label"),
    [
        (("Résultats", "Tours préliminaires", "Septième tour"), "Round 7"),
        (("Phase préliminaire", "8 e tour"), "Round 8"),
        (("Tours préliminaires", "1er tour"), "Round 1"),
        (("Résultat", "6e tour (seizièmes de finale)"), "Round of 32"),
        (("Phase finale", "Huitièmes de finale"), "Round of 16"),
        (("Quarts de finale", "Rencontres"), "Quarter-finals"),
        (("Demi-finales",), "Semi-finals"),
        (("Finale",), "Final"),
        (("Septième tour", "Outre-Mer"), "Round 7"),
        (("Tour préliminaire",), "Preliminary round"),
        (("Synthèse",), None),
    ],
)
def test_headings_read_as_english_rounds(headings: tuple[str, ...], label: str | None) -> None:
    assert french_round_label(headings) == label


def test_a_title_names_its_round() -> None:
    assert french_turn_label("{{1er}} tour (rejoué)") == "Round 1"
    assert french_turn_label("Coupe de France<br>1920-1921") is None


async def test_a_round_with_a_club_without_a_link_leaves_out_it_and_the_rounds_before(tmp_path: Path) -> None:
    """D2: Round 7 has a club the page doesn't link and `wikipedia_qids` doesn't give; Round 7 and the rounds
    before it are left out, and the season keeps Round 8 onwards. A box without a result is left out."""
    from test_wikipedia_season import FakeWikipedia

    lens = "'''[[Racing Club de Lens|RC Lens]]'''"
    fr = (
        section("Sixième tour", box(date="5 octobre 2019", **{"équipe 2": lens}))
        + section("Septième tour", box(date="26 octobre 2019", **{"équipe 2": "Jura Dole (R1)"}), box(date="26 octobre 2019", score="?"))
        + section("Huitième tour", box(date="16 novembre 2019", **{"équipe 2": lens}))
        + section("Finale", box(date="25 avril 2020"))
    )
    titles = {"[fr] Football Club de Nantes": "Q2087", "[fr] Le Mans Football Club": "Q1330", "[fr] Racing Club de Lens": "Q19489"}
    pages = {("Coupe de France de football 2019-2020", 1): fr}
    src = SeasonSource.model_validate({
        "label": "2019-20", "start_year": 2019, "wikipedia_layout": "boxes",
        "wikipedia_source": [{"title": "Coupe de France de football 2019-2020", "revision": 1, "wiki": "fr"}],
    })
    read = await read_season(src, RevisionStore(tmp_path, FakeWikipedia(pages, titles), TitleQids(titles)), {})
    assert [(m.round_label, m.day, m.home, m.away) for m in read.matches] == [
        ("Round 8", date(2019, 11, 16), "Q2087", "Q19489"),
        ("Final", date(2020, 4, 25), "Q2087", "Q1330"),
    ]

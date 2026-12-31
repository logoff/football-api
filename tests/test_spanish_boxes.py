"""Spanish Wikipedia's cup match boxes: one `{{Partidos}}` per match, read from the template's parameters,
the clubs the links in `local` and `visita`, under headings read as English rounds
(copa-del-rey-from-spanish-wikipedia D1, D2)."""

import json
from datetime import date
from html import escape
from pathlib import Path

import pytest

from football_api.ingestion.seeds import SeasonSource
from football_api.ingestion.title_qids import TitleQids
from football_api.ingestion.wikipedia import BoxGoal, parse_spanish_boxes, spanish_round_label
from football_api.ingestion.wikipedia_season import RevisionStore, read_season

VALENCIA, SEVILLA = "[[Valencia Club de Fútbol|Valencia C. F.]]", "[[Sevilla Fútbol Club|Sevilla F. C.]]"


def box(**params: str) -> str:
    """A `{{Partidos}}` as Parsoid renders it: the template's parameters in `data-mw`."""
    values = {"competición": "Ida", "local": VALENCIA, "visita": SEVILLA, "resultado": "2:1", "fecha": "{{fecha|07|10|1969}}"} | params
    mw = {"parts": [{"template": {"target": {"wt": "Partidos\n"}, "params": {k: {"wt": v} for k, v in values.items()}, "i": 0}}]}
    return f'<table about="#mwt1" typeof="mw:Transclusion" data-mw="{escape(json.dumps(mw))}"><tr><td>box</td></tr></table>'


def section(heading: str, *content: str) -> str:
    return f"<section><h2>{heading}</h2>{''.join(content)}</section>"


def test_a_box_with_its_clubs_date_and_score() -> None:
    (it,) = parse_spanish_boxes(section("Primera ronda", section("Partidos", box())), (1969, 1970))
    assert it.box is not None
    assert (it.box.home, it.box.away, it.box.day, it.box.score) == ("Valencia Club de Fútbol", "Sevilla Fútbol Club", date(1969, 10, 7), (2, 1))
    assert it.names == ("Valencia C. F.", "Sevilla F. C.") and it.written == ("Primera ronda", "Partidos") and it.turn == "Ida"


@pytest.mark.parametrize(
    ("fecha", "day"),
    [
        ("5 de septiembre de 1990", date(1990, 9, 5)),
        ("6 de enero de 2010, 22:00 ([[CEST]])", date(2010, 1, 6)),
        ("Domingo 21 de junio de 1970, 18:00", date(1970, 6, 21)),
        ("Jornada 2; 14 de junio de 1970", date(1970, 6, 14)),
        ("12 de abril", date(1970, 4, 12)),  # no year: before July, the season's last
        ("{{fecha|20|12|1969}}, 17:00", date(1969, 12, 20)),
    ],
)
def test_the_date_forms(fecha: str, day: date) -> None:
    (it,) = parse_spanish_boxes(box(fecha=fecha), (1969, 1970))
    assert it.box is not None and it.box.day == day


def test_a_date_given_with_the_leg() -> None:
    (it,) = parse_spanish_boxes(box(fecha="", **{"competición": "Ida, {{fecha|30|11|2016}}, 19:00"}), (2016, 2017))
    assert it.box is not None and it.box.day == date(2016, 11, 30)


def test_a_date_that_doesnt_read_fails_and_none_is_undated() -> None:
    bad, undated = parse_spanish_boxes(box(fecha="pronto") + box(fecha=""), (1969, 1970))
    assert bad.box is None and bad.reason.startswith("date")
    assert undated.box is not None and undated.box.day is None


def test_scores_extra_time_and_shootouts() -> None:
    page = (
        box(resultado="3:0''' (2:0)")
        + box(resultado="1 - 1", prórroga="sí", **{"resultado penalti": "4:5"})
        + box(resultado="2–1", prórroga="sí")
        + box(resultado="n/j")
        + box(resultado="''[[Exención (competiciones deportivas)|bye]]''")
    )
    halftime, shootout, extra, unplayed = parse_spanish_boxes(page, (1990, 1991))
    assert halftime.box is not None and halftime.box.score == (3, 0)
    assert shootout.box is not None and (shootout.box.score, shootout.box.shootout, shootout.box.extra_time) == ((1, 1), (4, 5), True)
    assert extra.box is not None and (extra.box.shootout, extra.box.extra_time) == (None, True)
    assert unplayed.box is None and unplayed.reason == "result 'n/j'"  # and the bye is no match at all


def test_scorers_with_penalties_own_goals_and_halves() -> None:
    page = box(
        resultado="3:2",
        goleslocal="[[Bruno Fornaroli|Fornaroli]] {{gol|14}} {{gol|45+2|pen.}}<br>Pérez {{gol|2T}}",
        golesvisita="Gastón {{gol|55|[[Autogol|a.g.]]}}<br>[[Tito Pérez|Tito]] {{gol|90'+3}}",
    )
    (it,) = parse_spanish_boxes(page, (2009, 2010))
    assert it.box is not None and it.box.goals == (
        BoxGoal(True, "Bruno Fornaroli", 14, None, False, False, "Bruno Fornaroli"),
        BoxGoal(True, "Bruno Fornaroli", 45, 2, True, False, "Bruno Fornaroli"),
        BoxGoal(True, "Pérez", None, None, False, False, None),
        BoxGoal(False, "Gastón", 55, None, False, True, None),
        BoxGoal(False, "Tito Pérez", 90, 3, False, False, "Tito Pérez"),
    )


def test_scorers_short_of_the_score_are_none() -> None:
    (it,) = parse_spanish_boxes(box(resultado="2:0", goleslocal="Olivas {{goal|15}}"), (1943, 1943))
    assert it.box is not None and it.box.goals is None


def test_a_club_without_a_link_is_the_name_it_shows() -> None:
    (it,) = parse_spanish_boxes(box(visita="C. D. Marino"), (1990, 1991))
    assert it.box is not None and (it.box.away, it.unlinked) == ("C. D. Marino", ("C. D. Marino",))


@pytest.mark.parametrize(
    ("headings", "label"),
    [
        (("Primera ronda", "Partidos"), "Round 1"),
        (("2.ª ronda",), "Round 2"),
        (("1ª Ronda",), "Round 1"),
        (("Quinta ronda", "Cuadro"), "Round 5"),
        (("Ronda previa",), "Preliminary round"),
        (("Dieciseisavos de final",), "Round of 32"),
        (("Octavos de final", "Valencia - Sevilla"), "Round of 16"),
        (("Fase final", "Cuartos de final", "Ida"), "Quarter-finals"),
        (("Semifinales",), "Semi-finals"),
        (("Fase final", "Final"), "Final"),
        (("Partidos",), None),
        (("Equipos clasificados",), None),
    ],
)
def test_headings_read_as_english_rounds(headings: tuple[str, ...], label: str | None) -> None:
    assert spanish_round_label(headings) == label


async def test_english_pages_give_only_the_rounds_the_spanish_page_lacks(tmp_path: Path) -> None:
    """D3: the Spanish page boxes round 1; the English page tables round 1 under other names and boxes the
    final, which the Spanish page leaves out. Round 1 comes from the Spanish boxes alone."""
    from test_wikipedia_season import FakeWikipedia, cup_table
    from test_wikipedia_season import box as en_box
    from test_wikipedia_season import section as en_section

    es = section("Primera ronda", box(fecha="{{fecha|07|10|1969}}"), box(local=SEVILLA, visita=VALENCIA, resultado="0:0", fecha="{{fecha|14|10|1969}}"))
    en = en_section("First round", cup_table(("Valencia CF", "2–1", "Sevilla FC", "7 October 1969"))) + en_section(
        "Final", en_box("1970-06-28", "Valencia CF", "Real Betis", "1–0")
    )
    titles = {"[es] Valencia Club de Fútbol": "Q10333", "[es] Sevilla Fútbol Club": "Q8812", "Valencia CF": "Q10333", "Sevilla FC": "Q8812", "Real Betis": "Q8723"}
    pages = {("Copa del Generalísimo de fútbol 1969-70", 1): es, ("1969–70 Copa del Generalísimo", 2): en}
    store = RevisionStore(tmp_path, FakeWikipedia(pages, titles), TitleQids(titles))
    src = SeasonSource.model_validate({
        "label": "1969-70", "start_year": 1969, "wikipedia_layout": "boxes", "wikipedia_tables": True,
        "wikipedia_source": [
            {"title": "Copa del Generalísimo de fútbol 1969-70", "revision": 1, "wiki": "es"},
            {"title": "1969–70 Copa del Generalísimo", "revision": 2},
        ],
    })
    read = await read_season(src, store, {})
    assert [(m.round_label, m.day, m.home, m.away) for m in read.matches] == [
        ("Round 1", date(1969, 10, 7), "Q10333", "Q8812"),
        ("Round 1", date(1969, 10, 14), "Q8812", "Q10333"),
        ("Final", date(1970, 6, 28), "Q10333", "Q8723"),
    ]


async def test_an_english_match_named_as_another_round_is_dropped_and_the_cutoff_bounds_english_only(tmp_path: Path) -> None:
    """D3: the Spanish page's `Ronda previa` is the English page's `First round`; the same match on the same day
    is read once. `wikipedia_from` drops the English rounds before it, never the Spanish ones."""
    from test_wikipedia_season import FakeWikipedia, cup_table
    from test_wikipedia_season import section as en_section

    es = section("Ronda previa", box(fecha="{{fecha|07|10|1962}}")) + section(
        "Final", box(visita="[[Real Betis Balompié|Betis]]", fecha="{{fecha|30|06|1963}}")
    )
    en = en_section(
        "Preliminary round", cup_table(("Real Betis", "1–0", "Sevilla FC", "1 October 1962"))
    ) + en_section("First round", cup_table(("Valencia CF", "2–1", "Sevilla FC", "7 October 1962")))
    titles = {"[es] Valencia Club de Fútbol": "Q10333", "[es] Sevilla Fútbol Club": "Q8812", "Valencia CF": "Q10333", "Sevilla FC": "Q8812", "Real Betis": "Q8723",
              "[es] Real Betis Balompié": "Q8723"}
    pages = {("Copa del Generalísimo de fútbol 1962-63", 1): es, ("1962–63 Copa del Generalísimo", 2): en}
    src = SeasonSource.model_validate({
        "label": "1962-63", "start_year": 1962, "wikipedia_layout": "boxes", "wikipedia_tables": True, "wikipedia_from": "First round",
        "wikipedia_source": [
            {"title": "Copa del Generalísimo de fútbol 1962-63", "revision": 1, "wiki": "es"},
            {"title": "1962–63 Copa del Generalísimo", "revision": 2},
        ],
    })
    read = await read_season(src, RevisionStore(tmp_path, FakeWikipedia(pages, titles), TitleQids(titles)), {})
    assert [(m.round_label, m.day, m.home, m.away) for m in read.matches] == [
        ("Preliminary round", date(1962, 10, 7), "Q10333", "Q8812"),
        ("Final", date(1963, 6, 30), "Q10333", "Q8723"),
    ]

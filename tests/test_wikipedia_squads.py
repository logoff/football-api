"""Wikipedia squads articles (ingestion spec: Wikipedia squad articles, Squad rows annotate entries,
Coaching entries from squad articles): parsing, section → team, row → entry."""

from datetime import date
from pathlib import Path

from football_api.domain.enums import CoachRole
from football_api.ingestion.wikipedia_squads import (
    Coach,
    EntryFacts,
    SquadRow,
    SquadSection,
    match_rows,
    match_strength,
    parse_squad_sections,
    row_item_names,
    section_team,
    shared_qids,
)

FIXTURE = Path(__file__).parent / "fixtures" / "wikipedia" / "squads.html"


def sections() -> list[SquadSection]:
    return parse_squad_sections(FIXTURE.read_text(encoding="utf-8"))


def test_sections_by_heading() -> None:
    assert [s.heading for s in sections()] == ["Alphaland", "Betaland", "Delta FC"]


def test_national_rows() -> None:
    alpha = sections()[0]
    assert alpha.rows == (
        SquadRow(1, "GK", "Carl Müller", "Carl Müller", date(1970, 1, 2), None),
        SquadRow(2, "DF", "Dan Example", "Dan Example (footballer, born 1971)", date(1971, 3, 4), None),
        SquadRow(3, "MF", "Eve Red", None, date(1972, 5, 6), None),  # a red link has no article
    )


def test_footnoted_header_and_row_without_shirt() -> None:
    beta = sections()[1]
    assert beta.rows == (SquadRow(None, "FW", "Hal Unlinked", None, date(1901, 7, 8), None),)


def test_two_head_coaches() -> None:
    assert sections()[0].coaches == (
        Coach("Ann Coach", "Ann Coach", CoachRole.HEAD_COACH),
        Coach("Bob Trainer", "Bob Trainer", CoachRole.HEAD_COACH),
    )


def test_foreign_coach_after_a_flag() -> None:
    assert sections()[1].coaches == (Coach("Gus Foreign", "Gus Foreign", CoachRole.HEAD_COACH),)


def test_club_split_in_two_tables_with_a_caretaker() -> None:
    delta = sections()[2]
    assert [(r.shirt, r.name, r.nation, r.dob) for r in delta.rows] == [(7, "Jo Kim", "ALP", None), (9, "Kai Lee", "BET", None)]
    assert delta.coaches == (Coach("Ivy Interim", "Ivy Interim", CoachRole.CARETAKER),)


def row(name: str, shirt: int | None = None, dob: date | None = None) -> SquadRow:
    return SquadRow(shirt, None, name, None, dob, None)


def test_match_strengths() -> None:
    # Equal folded names with an agreeing shirt: Matthaeus ≠ Matthäus once folded, so the date decides.
    assert match_strength(row("Carl Müller", 1), EntryFacts("Carl Muller", 1, None)) == 3
    assert match_strength(row("Lothar Matthäus", 8, date(1961, 3, 21)), EntryFacts("Lothar Matthaeus", 8, date(1961, 3, 21))) == 2
    assert match_strength(row("Kim Tae-ho", 31), EntryFacts("Kim Teaho", 31, None)) == 1
    assert match_strength(row("Kim Tae-ho", 30), EntryFacts("Kim Teaho", 31, None)) == 0
    # 1930: no shirt numbers on either side, the names decide.
    assert match_strength(row("Ángel Bossio"), EntryFacts("Angel Bossio", None, date(1905, 5, 5))) == 3
    # A date alone is not enough.
    assert match_strength(row("Someone Else", None, date(1990, 1, 1)), EntryFacts("Other Name", None, date(1990, 1, 1))) == 0


def test_rows_take_their_strongest_unique_entry() -> None:
    entries = [
        ("a", EntryFacts("Danilo", 2, date(1991, 7, 15))),
        ("b", EntryFacts("Danilo", 14, date(1991, 9, 9))),
        ("c", EntryFacts("Neuer Manuel", 1, date(1986, 3, 27))),
    ]
    rows = [row("Danilo", 14, date(1991, 9, 9)), row("Manuel Neuer", 1, date(1986, 3, 27)), row("Danilo")]
    matched = match_rows(rows, entries)
    assert matched == {"b": rows[0], "c": rows[1], "a": rows[2]}


def test_ambiguous_row_annotates_nothing() -> None:
    entries = [("a", EntryFacts("Silva", 5, None)), ("b", EntryFacts("Silva", 6, None))]
    assert match_rows([row("Silva")], entries) == {}


def linked(name: str, shirt: int, title: str) -> SquadRow:
    return SquadRow(shirt, "MF", name, title, None, None)


def test_shirt_and_a_name_of_the_rows_item() -> None:
    # pair-squad-rows-by-wikidata-names D1: 2018 Club World Cup, Kashima Antlers' no. 4.
    leo = linked("Léo Silva", 4, "Léo Silva")
    hugo = EntryFacts("Hugo Leonardo", 4, None)
    assert match_strength(leo, hugo) == 0
    assert match_strength(leo, hugo, ["Hugo Leonardo Silva Serejo", "Leo Silva"]) == 1
    assert match_strength(leo, EntryFacts("Hugo Leonardo", 5, None), ["Hugo Leonardo Silva Serejo"]) == 0
    names = {"Léo Silva": ["Hugo Leonardo Silva Serejo", "Leo Silva"]}
    assert match_rows([leo], [("hugo", hugo)], names) == {"hugo": leo}
    assert match_rows([leo], [("hugo", hugo)]) == {}  # an item the seed lacks


def test_swapped_shirts_stay_unmatched() -> None:
    # 2000 Al-Nassr: each Sharifi has the other's number in the two sources.
    rows = [linked("Hadi Sharify", 9, "Hadi Sharify"), linked("Mohammad Sharifi", 21, "Mohammad Sharifi")]
    entries = [("hadi", EntryFacts("Hadi Sharify", 21, None)), ("mohammad", EntryFacts("Mohammad Sharifi", 9, None))]
    names = {"Hadi Sharify": ["Hadi Sharify"], "Mohammad Sharifi": ["Mohammad Sharifi"]}
    assert match_rows(rows, entries, names) == {}


def test_row_item_names_skip_shared_items() -> None:
    qids = {"Léo Silva": "Q1530829", "Squads article": "Q9", "No names": "Q5"}
    names = {"Q1530829": ["Hugo Leonardo Silva Serejo"], "Q9": ["Squads"]}
    assert row_item_names(qids, {"Q9"}, names) == {"Léo Silva": ["Hugo Leonardo Silva Serejo"]}


def test_section_goes_to_the_team_matching_most_rows() -> None:
    section = SquadSection("Al-Hilal", (row("Abdullah Al-Mayouf", 1), row("André Carrillo", 19), row("Nobody", 99)), ())
    teams = {
        "hilal": [EntryFacts("Abdullah Almayouf Al Mayouf", 1, None), EntryFacts("Andre Carrillo", 19, None)],
        "other": [EntryFacts("Andre Carrillo", 7, None)],
    }
    assert section_team(section, teams, set()) == "hilal"
    assert section_team(section, teams, {"hilal"}) is None  # a team takes one section


def test_section_matching_too_few_rows_has_no_team() -> None:
    section = SquadSection("Mystery", tuple(row(f"Player {i}", i) for i in range(1, 5)), ())
    assert section_team(section, {"t": [EntryFacts("Player 1", 1, None)]}, set()) is None


def _one_section(coach_line: str) -> SquadSection:
    html = (
        '<html><body><section><h3 id="Epsilon">Epsilon</h3>'
        f"<p>{coach_line}</p>"
        '<table class="wikitable"><tbody><tr><th>No.</th><th>Pos.</th><th>Player</th></tr>'
        '<tr><td>1</td><td>GK</td><td><a href="./Kai_Keeper" title="Kai Keeper">Kai Keeper</a></td></tr>'
        "</tbody></table></section></body></html>"
    )
    [section] = parse_squad_sections(html)
    return section


def test_coach_replaced_during_the_tournament() -> None:
    """The 1998 World Cup articles: the replacement named in the note is a caretaker (replacement-coaches)."""
    section = _one_section(
        'Head coach: <a href="./Cha_Bum-kun" title="Cha Bum-kun">Cha Bum-kun</a> (fired after two matches, '
        'replaced by <a href="./Kim_Pyung-seok" title="Kim Pyung-seok">Kim Pyung-seok</a> for the final match)'
    )
    assert section.coaches == (
        Coach("Cha Bum-kun", "Cha Bum-kun", CoachRole.HEAD_COACH),
        Coach("Kim Pyung-seok", "Kim Pyung-seok", CoachRole.CARETAKER),
    )


def test_interim_coach_after_a_slash() -> None:
    """Auckland City 2025: `Paul Posa / Ivan Vicelich (interim)`."""
    section = _one_section(
        'Manager: <a href="./Paul_Posa" title="Paul Posa">Paul Posa</a> / '
        '<a href="./Ivan_Vicelich" title="Ivan Vicelich">Ivan Vicelich</a> (interim)'
        '<sup class="reference"><a href="#note-2">[note 2]</a></sup>'
    )
    assert section.coaches == (
        Coach("Paul Posa", "Paul Posa", CoachRole.HEAD_COACH),
        Coach("Ivan Vicelich", "Ivan Vicelich", CoachRole.CARETAKER),
    )


def test_coach_lines_naming_nobody() -> None:
    """Early Copa América articles: `n/i` (no information), `n/a`, and a committee (euro-and-copa-america-squads D4)."""
    for line in ("Head Coach: n/i", "Head coach: n/a", "Manager: unknown", "Head coach: Federal Technical Committee"):
        assert _one_section(line).coaches == (), line
    section = _one_section('Head coaches: <a href="./Ana_Bel" title="Ana Bel">Ana Bel</a> and Selection Committee')
    assert section.coaches == (Coach("Ana Bel", "Ana Bel", CoachRole.HEAD_COACH),)


def test_qid_linked_from_two_rows_is_no_players() -> None:
    """The 2000 Africa Cup of Nations article links four players of three teams to redirects back to
    itself (afcon-squads D2); the 2019 Club World Cup's links two Hienghène players, of one team, to
    one item (people-from-scorer-names D5)."""
    def sec(heading: str, *titles: str) -> SquadSection:
        return SquadSection(heading, tuple(SquadRow(None, "FW", t, t, None, None) for t in titles), ())

    sections = [sec("Gabon", "Eric Ondo", "Yves Nza-Boutamba", "Kai"), sec("Morocco", "Abderrafie Gassi"), sec("Togo", "Lea", "Lia")]
    qids = {"Eric Ondo": "Q286309", "Yves Nza-Boutamba": "Q286309", "Abderrafie Gassi": "Q286309", "Kai": "Q1", "Lea": "Q2", "Lia": "Q2"}
    assert shared_qids(sections, qids) == {"Q286309", "Q2"}
    # One title twice in one squad stays: the identity pass gives it to one person.
    assert shared_qids([sec("Togo", "Lea", "Lea")], qids) == set()


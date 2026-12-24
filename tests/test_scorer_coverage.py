"""A season's scorer coverage comes from its goals themselves (honest-scorer-coverage D1)."""

from datetime import date

from football_api.domain.enums import DecidedBy, ScorersCoverage, Side
from football_api.ingestion.openfootball.text_parser import ParsedGoal, ParsedMatch, ParsedScore
from football_api.sync import adds_up, scorers_coverage, short_matches


def _goal(side: Side = Side.HOME) -> ParsedGoal:
    return ParsedGoal(side, "A Player", 10, None, False, False)


def _match(
    home: int | None, away: int, goals: int, *, listed: bool = True, awarded: bool = False, pens: bool = False
) -> ParsedMatch:
    score = None
    if home is not None:
        decided = DecidedBy.PENALTIES if pens else DecidedBy.REGULAR
        score = ParsedScore(home, away, decided, 4 if pens else None, 3 if pens else None)
    return ParsedMatch(
        line_no=1, round_label="Final", day=date(2020, 1, 1), kickoff=None, utc_offset=None, home="A", away="B",
        score=score, goals=[_goal() for _ in range(goals)], goals_listed=listed, awarded=awarded,
    )


def test_a_match_adds_up_with_as_many_goals_as_its_score() -> None:
    assert adds_up(_match(2, 1, 3))
    assert not adds_up(_match(2, 1, 2))
    assert not adds_up(_match(2, 1, 0, listed=False))


def test_a_goalless_match_adds_up_without_a_list() -> None:
    assert adds_up(_match(0, 0, 0, listed=False))


def test_shoot_out_kicks_listed_as_goals_do_not_add_up() -> None:
    assert not adds_up(_match(3, 3, 13, pens=True))
    assert adds_up(_match(3, 3, 6, pens=True))


def test_no_goals_listed_anywhere_is_none() -> None:
    assert scorers_coverage([_match(1, 0, 0, listed=False), _match(0, 0, 0, listed=False)]) is ScorersCoverage.NONE


def test_every_match_adding_up_is_full() -> None:
    assert scorers_coverage([_match(1, 0, 1), _match(0, 0, 0, listed=False)]) is ScorersCoverage.FULL


def test_one_match_short_makes_the_season_partial() -> None:
    matches = [_match(1, 0, 1), _match(2, 2, 1)]
    assert scorers_coverage(matches) is ScorersCoverage.PARTIAL
    assert short_matches(matches) == [matches[1]]


def test_awarded_and_unplayed_matches_are_not_counted() -> None:
    matches = [_match(1, 0, 1), _match(3, 0, 0, listed=False, awarded=True), _match(None, 0, 0, listed=False)]
    assert scorers_coverage(matches) is ScorersCoverage.FULL

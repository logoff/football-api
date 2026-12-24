"""Pairing and comparison of stored goals with a match box's scorers (verify-match-goals D2, D3)."""

from football_api.goals_check import GoalItem, compare_match, compare_side, same_name, same_player


def test_names_of_one_player() -> None:
    assert same_name("Salem Al-Dawsari", "S. Al-Dawsari")
    assert same_name("Valeriy Porkujan", "Porkuyan")
    assert same_name("Hans Jeppsson", "Jeppson")
    assert same_name("Sepp Hügi", "Sepp HUEGI")
    assert same_name("Pity Martínez", "Martínez")
    assert not same_name("Mahdi Al-Dosari", "Al-Bishi")


def test_items_decide_over_names() -> None:
    # A nickname, linked to the same item.
    assert same_player(GoalItem("Pedro Miguel", (114, None), qid="Q1"), GoalItem("Ró-Ró", (114, None), qid="Q1"))
    # The same surname, two items: two players.
    assert not same_player(GoalItem("Martínez", (30, None), qid="Q1"), GoalItem("Martínez", (30, None), qid="Q2"))
    # One side without an item: the names decide.
    assert same_player(GoalItem("Gonzalo Martínez", (30, None), qid="Q1"), GoalItem("G. Martínez", (30, None)))


def test_agreeing_side_has_no_differences() -> None:
    stored = [GoalItem("Lionel Messi", (23, None), penalty=True), GoalItem("Lionel Messi", (108, None))]
    boxed = [GoalItem("Messi", (108, None)), GoalItem("Messi", (23, None), penalty=True)]
    assert compare_side(stored, boxed, penalties=True) == []


def test_minute_within_one_and_extra_time_as_added_time() -> None:
    assert compare_side([GoalItem("Žigić", (18, None))], [GoalItem("Žigić", (19, None))], penalties=True) == []
    assert compare_side([GoalItem("Kane", (98, None))], [GoalItem("Kane", (90, 8))], penalties=True) == []


def test_minute_difference() -> None:
    assert compare_side([GoalItem("Preguinho", (67, None))], [GoalItem("Preguinho", (57, None))], penalties=True) == [
        "Preguinho: 67' vs 57'"
    ]


def test_scorer_difference_pairs_by_minute() -> None:
    assert compare_side([GoalItem("Mahdi Al-Dosari", (24, None))], [GoalItem("Al-Bishi", (24, None))], penalties=True) == [
        "Mahdi Al-Dosari 24' vs Al-Bishi 24'"
    ]


def test_unpaired_goals_on_either_side() -> None:
    stored = [GoalItem("Caio", (120, 1)), GoalItem("Caio", (50, None))]
    boxed = [GoalItem("Caio", (50, None)), GoalItem("Shiotani", (70, None))]
    assert compare_side(stored, boxed, penalties=True) == ["Caio 120+1': only stored", "Shiotani 70': only in wikipedia"]


def test_penalty_compared_only_when_the_season_marks_penalties() -> None:
    stored, boxed = [GoalItem("Cristiano Ronaldo", (4, None))], [GoalItem("Cristiano Ronaldo", (4, None), penalty=True)]
    assert compare_side(stored, boxed, penalties=False) == []
    assert compare_side(stored, boxed, penalties=True) == ["Cristiano Ronaldo 4': not penalty vs penalty"]


def test_own_goal_difference() -> None:
    assert compare_side([GoalItem("Kolašinac", (5, None))], [GoalItem("Kolašinac", (5, None), own_goal=True)], penalties=True) == [
        "Kolašinac 5': not own goal vs own goal"
    ]


def test_match_compares_each_side() -> None:
    diffs = compare_match(([GoalItem("A", (1, None))], []), ([GoalItem("A", (1, None))], [GoalItem("B", (2, None))]), penalties=True)
    assert diffs == ([], ["B 2': only in wikipedia"])


def test_scorer_difference_carries_the_marks() -> None:
    stored, boxed = [GoalItem("Paul Pogba", (82, None))], [GoalItem("Behich", (81, None), own_goal=True)]
    assert compare_side(stored, boxed, penalties=True) == ["Paul Pogba 82' vs Behich 81' (o.g.)"]

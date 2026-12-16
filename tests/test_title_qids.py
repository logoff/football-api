"""`seeds/wikipedia_qids.yaml`: the QIDs of the titles pinned revisions link (pinned-wikipedia-qids D1, D2)."""

from collections.abc import Iterable
from pathlib import Path

import pytest
import yaml

from football_api.ingestion.title_qids import (
    MissingTitlesError,
    TitleQids,
    load_title_qids,
    parse_title_qids,
    write_title_qids,
)

SEED = Path(__file__).parent.parent / "seeds" / "wikipedia_qids.yaml"


class FakeLookup:
    def __init__(self, qids: dict[str, str]) -> None:
        self.qids_map, self.asked = qids, list[list[str]]()

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        wanted = list(titles)
        self.asked.append(wanted)
        return {t: self.qids_map[t] for t in wanted if t in self.qids_map}


def test_real_seed_reads_as_yaml_does() -> None:
    entries = parse_title_qids(SEED.read_text(encoding="utf-8"))
    assert entries == yaml.safe_load(SEED.read_text(encoding="utf-8"))
    assert entries["Limerick F.C."] == "Q1552212"  # before the article became a disambiguation page
    assert list(entries) == sorted(entries)


def test_dump_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "q.yaml"
    entries: dict[str, str | None] = {'Club "Quoted" F.C.': "Q7", "Échirolles": None, "Ölfus": "Q12"}
    write_title_qids(TitleQids(entries), path)
    assert load_title_qids(path).qids_of(entries) == entries
    assert yaml.safe_load(path.read_text(encoding="utf-8")) == entries


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ('"A": Q1\n"A": Q2\n', "'A' is listed twice"),
        ('"A": 12\n', "not a `\"Title\": Q123` line"),
        ("A: Q1\n", "not a `\"Title\": Q123` line"),
    ],
)
def test_malformed_seed_fails(text: str, error: str) -> None:
    with pytest.raises(ValueError, match=error):
        parse_title_qids(text)


def test_malformed_qid_fails() -> None:
    with pytest.raises(ValueError, match="malformed QID 'X1'"):
        TitleQids({"A": "X1"})


async def test_without_a_lookup_a_missing_title_fails() -> None:
    titles = TitleQids({"A": "Q1", "B": None})
    assert await titles.resolve("page (revision 1)", {"A", "B"}) == {"A": "Q1"}
    with pytest.raises(MissingTitlesError, match=r"page \(revision 1\): 2 linked title\(s\) not in seeds/wikipedia_qids.yaml: 'C', 'D'"):
        await titles.resolve("page (revision 1)", {"A", "C", "D"})


async def test_a_lookup_adds_missing_titles_and_never_changes_others() -> None:
    lookup = FakeLookup({"A": "Q99", "C": "Q3"})
    titles = TitleQids({"A": "Q1"}, lookup)
    assert await titles.resolve("page", {"A", "C", "D"}) == {"A": "Q1", "C": "Q3"}
    assert lookup.asked == [["C", "D"]]
    assert titles.added == {"C": "Q3", "D": None}
    assert titles.qids_of(["A", "C", "D"]) == {"A": "Q1", "C": "Q3", "D": None}

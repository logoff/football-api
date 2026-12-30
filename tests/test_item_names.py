"""`seeds/wikidata_names.yaml` and `just wikidata-names` (pair-squad-rows-by-wikidata-names D2, D4)."""

from collections.abc import Sequence
from datetime import date
from pathlib import Path

import httpx
import pytest
import yaml

from football_api.ingestion.item_names import dump_item_names, latin_names, load_item_names, parse_item_names, write_item_names
from football_api.ingestion.wikipedia_squads import EntryFacts, SquadRow, SquadSection
from football_api.wikidata_names import candidate_items, fetch_names

SEED = Path(__file__).parent.parent / "seeds" / "wikidata_names.yaml"


def test_real_seed_reads_as_yaml_does() -> None:
    entries = parse_item_names(SEED.read_text(encoding="utf-8"))
    assert {q: list(n) for q, n in entries.items()} == (yaml.safe_load(SEED.read_text(encoding="utf-8")) or {})
    assert "Hugo Leonardo Silva Serejo" in entries["Q1530829"]
    assert list(entries) == sorted(entries, key=lambda q: int(q[1:]))


def test_dump_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "n.yaml"
    entries = {"Q12": ["Ölfus \"Q\""], "Q7": [], "Q100": ["A", "B"]}
    write_item_names(entries, path)
    assert load_item_names(path) == {q: tuple(n) for q, n in entries.items()}
    assert list(load_item_names(path)) == ["Q7", "Q12", "Q100"]
    assert yaml.safe_load(path.read_text(encoding="utf-8")) == entries
    assert load_item_names(tmp_path / "absent.yaml") == {}


@pytest.mark.parametrize(
    "line",
    ['Q0: ["A"]', 'q12: ["A"]', 'Q12: "A"', "Q12: [1]", 'Q12: ["A"]\nQ12: ["B"]'],
)
def test_malformed_lines_fail(line: str) -> None:
    with pytest.raises(ValueError):
        parse_item_names(line)


def test_latin_names_one_per_folded_spelling() -> None:
    assert latin_names(["Léo Silva", "Leo Silva", "Лео Силва", "レオ・シルバ", "Hugo Leonardo Silva Serejo", "Léo Silva"]) == [
        "Hugo Leonardo Silva Serejo",
        "Leo Silva",
    ]
    assert dump_item_names({}).startswith("#")


def row(shirt: int, name: str, title: str | None) -> SquadRow:
    return SquadRow(shirt, "MF", name, title, None, None)


def test_candidates_are_unmatched_rows_with_an_unmatched_shirt() -> None:
    kashima = SquadSection(
        "Kashima Antlers",
        (row(1, "Kwoun Sun-tae", "Kwoun Sun-tae"), row(4, "Léo Silva", "Léo Silva"), row(9, "Nobody", "Nobody Article"), row(5, "Red", None)),
        (),
    )
    entries = {
        "kashima": [EntryFacts("Kwoun Suntae", 1, None), EntryFacts("Hugo Leonardo", 4, None), EntryFacts("Red Link", 5, date(1990, 1, 1))],
    }
    qids = {"Kwoun Sun-tae": "Q1", "Léo Silva": "Q1530829", "Nobody Article": "Q9"}
    # Kwoun matches today; no entry has shirt 9; the red-linked row 5 has no item.
    assert candidate_items([kashima], entries, qids) == {"Q1530829"}


async def test_fetch_names_batches_and_keeps_missing_items() -> None:
    asked: list[Sequence[str]] = []
    pauses: list[float] = []
    answers = iter([httpx.Response(429, headers={"Retry-After": "2"}), None, None])

    async def get(url: str, params: dict[str, str]) -> httpx.Response:
        ids = params["ids"].split("|")
        answer = next(answers)
        if answer is not None:
            return httpx.Response(answer.status_code, headers=answer.headers, request=httpx.Request("GET", url))
        asked.append(ids)
        entities = {
            q: {"missing": ""} if q == "Q2" else {"labels": {"en": {"value": f"Name {q}"}}, "aliases": {"pt": [{"value": f"Alias {q}"}]}}
            for q in ids
        }
        return httpx.Response(200, json={"entities": entities}, request=httpx.Request("GET", url))

    async def sleep(s: float) -> None:
        pauses.append(s)

    qids = [f"Q{n}" for n in range(1, 52)]
    names = await fetch_names(qids, get, "https://wikidata.test/w/api.php", sleep)
    assert [len(a) for a in asked] == [50, 1]
    assert names["Q1"] == ["Alias Q1", "Name Q1"]
    assert names["Q2"] == []
    assert pauses == [2.0, 1.0]

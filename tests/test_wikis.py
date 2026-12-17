from collections.abc import Iterable
from contextlib import AsyncExitStack

import pytest

from football_api.ingestion import wikis
from football_api.ingestion.seeds import WikipediaPin
from football_api.ingestion.wikis import Wikis, revision_url, split_key, title_key, wiki_url


def test_endpoints_move_to_the_wiki() -> None:
    assert wiki_url("https://en.wikipedia.org/w/api.php", "es") == "https://es.wikipedia.org/w/api.php"
    assert wiki_url("https://en.wikipedia.org/api/rest_v1", "en") == "https://en.wikipedia.org/api/rest_v1"
    assert wiki_url("http://localhost:9/api", "pt") == "http://localhost:9/api"  # a test server stays as it is


def test_revision_url_names_the_wiki() -> None:
    assert revision_url("pt", 5) == "https://pt.wikipedia.org/w/index.php?oldid=5"


@pytest.mark.parametrize(
    ("wiki", "title", "key"),
    [("en", "River Plate", "River Plate"), ("es", "River Plate", "[es] River Plate"), ("pt", "São Paulo FC", "[pt] São Paulo FC")],
)
def test_title_keys_round_trip(wiki: str, title: str, key: str) -> None:
    assert title_key(wiki, title) == key
    assert split_key(key) == (wiki, title)


def test_english_titles_with_a_colon_stay_english() -> None:
    assert split_key("es:Úbeda Club de Fútbol") == ("en", "es:Úbeda Club de Fútbol")  # an interwiki link on an English page
    assert split_key("Wikipedia:About") == ("en", "Wikipedia:About")
    assert split_key("1. FC Köln") == ("en", "1. FC Köln")


def test_pin_wiki_defaults_to_english_and_must_be_a_code() -> None:
    assert WikipediaPin(title="A", revision=1).wiki == "en"
    with pytest.raises(ValueError):
        WikipediaPin(title="A", revision=1, wiki="es.wikipedia.org")


class FakeClient:
    instances: list["FakeClient"] = []

    def __init__(self, rest: str, api: str) -> None:
        self.rest, self.api = rest, api
        FakeClient.instances.append(self)

    async def __aenter__(self) -> "FakeClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        host = self.api.split("/")[2]
        return {t: f"{host}/{t}" for t in titles}


async def test_one_client_per_wiki_and_lookups_on_each(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeClient.instances = []
    monkeypatch.setattr(wikis, "WikipediaClient", FakeClient)
    async with AsyncExitStack() as stack:
        w = Wikis(stack, "https://en.wikipedia.org/api/rest_v1", "https://en.wikipedia.org/w/api.php")
        found = await w.qids(["A", "[es] B", "[es] C", "es:E"])
        await w.qids(["[es] D"])
    assert found == {"A": "en.wikipedia.org/A", "[es] B": "es.wikipedia.org/B", "[es] C": "es.wikipedia.org/C", "es:E": "en.wikipedia.org/es:E"}
    assert [c.api for c in FakeClient.instances] == ["https://en.wikipedia.org/w/api.php", "https://es.wikipedia.org/w/api.php"]

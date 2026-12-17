"""Wikipedia in any language (local-wikipedia-sources D1, D2).

A pinned page names its wiki by language code, English by default. Everything keyed by a revision
is keyed by the wiki too, since revision IDs are per wiki, and a title another wiki links is kept in
the frozen title map as `[<wiki>] <title>`. English titles keep their bare keys: some are interwiki
links such as `es:Úbeda Club de Fútbol`, so the prefix is one no title can start with.
"""

import re
from collections import defaultdict
from collections.abc import Iterable
from contextlib import AsyncExitStack

from football_api.ingestion.wikipedia import WikipediaClient

DEFAULT = "en"
WIKI = re.compile(r"^[a-z]{2,3}$")
_KEY = re.compile(r"^\[(?P<wiki>[a-z]{2,3})\] (?P<title>.+)$")  # `[` is not allowed in a title


def wiki_url(base: str, wiki: str) -> str:
    """The English endpoint `base` on `wiki`: `https://en.wikipedia.org/…` → `https://es.wikipedia.org/…`.
    An endpoint that isn't English Wikipedia's (a test server) is used as it is."""
    return base if wiki == DEFAULT else base.replace("://en.wikipedia.org", f"://{wiki}.wikipedia.org", 1)


def revision_url(wiki: str, revision: int) -> str:
    return f"https://{wiki}.wikipedia.org/w/index.php?oldid={revision}"


def title_key(wiki: str, title: str) -> str:
    """The key of `title` on `wiki` in the frozen title map."""
    return title if wiki == DEFAULT else f"[{wiki}] {title}"


def split_key(key: str) -> tuple[str, str]:
    """The wiki and title a title-map key names."""
    m = _KEY.match(key)
    return (m["wiki"], m["title"]) if m else (DEFAULT, key)


class Wikis:
    """One `WikipediaClient` per wiki, each opened on first use inside `stack`: a run whose pins are
    all cached opens no connection."""

    def __init__(self, stack: AsyncExitStack, rest: str, api: str) -> None:
        self._stack, self._rest, self._api = stack, rest, api
        self._clients: dict[str, WikipediaClient] = {}

    async def client(self, wiki: str = DEFAULT) -> WikipediaClient:
        if wiki not in self._clients:
            client = WikipediaClient(rest=wiki_url(self._rest, wiki), api=wiki_url(self._api, wiki))
            self._clients[wiki] = await self._stack.enter_async_context(client)
        return self._clients[wiki]

    async def revision_html(self, title: str, revision: int, wiki: str = DEFAULT) -> str:
        return await (await self.client(wiki)).revision_html(title, revision)

    async def qids(self, titles: Iterable[str]) -> dict[str, str]:
        """Title-map key → QID, each title looked up on its own wiki."""
        by_wiki: dict[str, dict[str, str]] = defaultdict(dict)
        for key in titles:
            wiki, title = split_key(key)
            by_wiki[wiki][title] = key
        found: dict[str, str] = {}
        for wiki, keys in by_wiki.items():
            for title, qid in (await (await self.client(wiki)).qids(keys)).items():
                found[keys[title]] = qid
        return found

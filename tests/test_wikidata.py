import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from football_api.ingestion.wikidata import WikidataUnavailable, verify_qids


def _serve(body: bytes) -> Iterator[str]:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/sparql-results+json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/sparql"
    finally:
        server.shutdown()


@pytest.fixture
def garbled() -> Iterator[str]:
    yield from _serve(b'{"results": {"bindings": []}}\n{"results"')


@pytest.fixture
def answers() -> Iterator[str]:
    yield from _serve(b'{"results": {"bindings": [{"item": {"value": "http://www.wikidata.org/entity/Q1"}}]}}')


async def test_an_unreadable_answer_skips_the_check(garbled: str) -> None:
    """A garbled answer is an unavailable endpoint, not a failed sync."""
    with pytest.raises(WikidataUnavailable, match="unreadable"):
        await verify_qids(["Q1"], endpoint=garbled)


async def test_the_items_found(answers: str) -> None:
    assert await verify_qids(["Q1", "Q2"], endpoint=answers) == {"Q1"}

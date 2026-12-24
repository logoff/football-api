"""Conditional GETs, cache lifetime and HEAD for the REST API (public-launch-polish D1–D3).

A pure ASGI middleware: it buffers a `/v1` GET's `200` response to tag it, answers a matching
`If-None-Match` with `304`, and runs any `HEAD` as a `GET` whose body it drops.
"""

import hashlib
from collections.abc import MutableMapping
from typing import Any

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

CACHE_CONTROL = "public, max-age=300"  # D2: anonymous data that changes once a night
PREFIX = "/v1"


def etag_of(body: bytes) -> str:
    return '"' + hashlib.sha256(body).hexdigest()[:32] + '"'


def matches(if_none_match: str, etag: str) -> bool:
    """`If-None-Match` lists `etag`, compared weakly (RFC 9110 13.1.2), or is `*`."""
    tags = [t.strip() for t in if_none_match.split(",")]
    return any(t == "*" or t.removeprefix("W/") == etag for t in tags)


class HttpCacheMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # `GET /mcp` opens the MCP event stream, so its HEAD stays the MCP app's to answer.
        head = scope["method"] == "HEAD" and scope["path"] != "/mcp"
        if head:
            scope = {**scope, "method": "GET"}
        if scope["method"] == "GET" and scope["path"].startswith(PREFIX + "/"):
            await self._tagged(scope, receive, send, head=head)
        elif head:
            await self.app(scope, receive, _without_body(send))
        else:
            await self.app(scope, receive, send)

    async def _tagged(self, scope: Scope, receive: Receive, send: Send, *, head: bool) -> None:
        start: MutableMapping[str, Any] = {}
        chunks: list[bytes] = []

        async def buffer(message: Message) -> None:
            if message["type"] == "http.response.start":
                start.update(message)
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))
                if not message.get("more_body", False):
                    await finish()
            else:
                await send(message)

        async def finish() -> None:
            body = b"".join(chunks)
            headers = MutableHeaders(raw=list(start.get("headers", [])))
            status = start["status"]
            if status == 200:
                etag = etag_of(body)
                headers["etag"] = etag
                headers["cache-control"] = CACHE_CONTROL
                if matches(Headers(scope=scope).get("if-none-match", ""), etag):
                    status, body = 304, b""
                    for name in ("content-length", "content-type"):
                        if name in headers:
                            del headers[name]
            await send({"type": "http.response.start", "status": status, "headers": headers.raw})
            await send({"type": "http.response.body", "body": b"" if head else body})

        await self.app(scope, receive, buffer)


def _without_body(send: Send) -> Send:
    async def wrapped(message: Message) -> None:
        if message["type"] == "http.response.body":
            message = {**message, "body": b""}
        await send(message)

    return wrapped

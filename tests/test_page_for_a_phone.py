"""A module that compresses for a phone still gets its page read and completed by the app that holds it."""
import asyncio
import gzip

from vitruvius_hoard.software.runtime import Module

PAGE = b"<!doctype html><html><head><title>x</title></head><body><script src='/api/copilot/launcher.js'></script>" + b"text " * 500 + b"</body></html>"


async def compresses(scope, receive, send):
    packed = b"gzip" in dict(scope["headers"]).get(b"accept-encoding", b"")
    await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/html; charset=utf-8")] + ([(b"content-encoding", b"gzip")] if packed else [])})
    await send({"type": "http.response.body", "body": gzip.compress(PAGE) if packed else PAGE})


def test_a_page_asked_from_a_phone_comes_readable():
    module, sent = Module("design"), []
    module.app, module.state = compresses, "on"

    async def send(message):
        sent.append(message)

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    scope = {"type": "http", "method": "GET", "path": "/", "query_string": b"", "headers": [(b"accept-encoding", b"gzip"), (b"x-forwarded-for", b"10.0.0.9")]}
    asyncio.run(module(scope, receive, send))
    head, body = dict(sent[0]["headers"]), b"".join(m.get("body", b"") for m in sent[1:])
    assert b"content-encoding" not in head and b"'/design/api/copilot/launcher.js'" in body and int(head[b"content-length"]) == len(body)

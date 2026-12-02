"""Thin family transport for the Faustus copilot HTTP/stream contract."""
import asyncio
import json
import logging
import math
import re
import time
import urllib.request
from urllib.parse import unquote, urlsplit


def multipart_context(body, content_type, origin, *, fields=None):
    """Replace only a context field; keep uploaded bytes and MIME framing exact."""
    from email.message import Message
    from email.parser import BytesHeaderParser
    header = Message()
    header['Content-Type'] = content_type
    boundary = header.get_param('boundary')
    if header.get_content_type() != 'multipart/form-data' or not boundary:
        return body
    separators = list(re.finditer(rb'(?:^|\r\n)--' + re.escape(boundary.encode()) + rb'(?:--)?(?:\r\n|$)', body))
    replacements = []
    for start, end in zip(separators, separators[1:]):
        part = body[start.end():end.start()]
        split = part.find(b'\r\n\r\n')
        if split < 0:
            continue
        headers = BytesHeaderParser().parsebytes(part[:split] + b'\r\n\r\n')
        name = headers.get_param('name', header='Content-Disposition')
        if name == 'session' and fields is not None:
            fields[name] = part[split + 4:].decode('utf-8', errors='replace')
        if name not in ('context', 'hoard_context'):
            continue
        context = json.loads(part[split + 4:].decode('utf-8'))
        if isinstance(context, dict):
            if fields is not None:
                fields[name] = context
            context['origin'] = {**context.get('origin', {}), **origin}
            replacements.append((start.end() + split + 4, end.start(), json.dumps(context, ensure_ascii=False).encode('utf-8')))
    for start, end, replacement in reversed(replacements):
        body = body[:start] + replacement + body[end:]
    return body


ALLOWED_PREFIXES = ("/api/hoard-copilot/", "/api/chat/", "/api/session/", "/api/sessions/")
ALLOWED_EXACT = ("/api/chat_stream", "/api/session", "/api/sessions", "/api/upload")


def allowed_route(path):
    """True when ``path`` (what the browser asks the relay to forward) is one of the copilot operations.

    Dot segments are refused, plain or percent-encoded (``/api/chat/../settings``, ``/api/chat/%2e%2e/settings``): an
    upstream that resolves them would otherwise be reached outside the list with the server's token."""
    if not isinstance(path, str) or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return False
    parts = urlsplit(path)
    if parts.scheme or parts.netloc:
        return False
    decoded = unquote(unquote(parts.path))
    if "\\" in decoded or any(segment in (".", "..") for segment in decoded.split("/")):
        return False
    return parts.path.startswith(ALLOWED_PREFIXES) or parts.path in ALLOWED_EXACT


class CopilotClient:
    def __init__(self, hub_url, token):
        self.url = hub_url.rstrip("/") + "/api/link/copilot"
        self.token = token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def open(self, path, *, method="GET", body=None, raw_body=None, content_type=None, headers=None):
        envelope = {"path": path, "method": method, "headers": headers or {}}
        if isinstance(body, (bytes, bytearray)) and raw_body is None:
            raw_body, body = body, None
        if body is not None:
            envelope["body"] = body
        if raw_body is not None:
            import base64
            envelope['raw_body'] = base64.b64encode(raw_body).decode('ascii')
            envelope['content_type'] = content_type or 'application/octet-stream'
        request = urllib.request.Request(self.url, data=json.dumps(envelope, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"}, method="POST")
        return self.opener.open(request, timeout=900)

    def request(self, path, *, method="GET", body=None):
        with self.open(path, method=method, body=body) as response:
            return json.load(response)

    def events(self, session_id, *, cursor=None):
        from urllib.parse import quote
        path = "/api/chat/resume/" + quote(session_id, safe="")
        if cursor is not None:
            path += "?cursor=" + str(cursor)
        with self.open(path) as response:
            for line in response:
                yield line.decode("utf-8")


DESTINATION_HEADER = "X-Hoard-Copilot-Destination"


async def observe_removals(chunks, projects, project, *, diagnose=False):
    """Filter edit shapes on every delivery and record diagnostics on the original turn."""
    from starlette.concurrency import run_in_threadpool
    from ..app_projects import AppProjects

    first_report = diagnose
    async def record(recorder, *args):
        try:
            await run_in_threadpool(recorder, project, *args)
        except (LookupError, ValueError):
            pass  # The project may have been archived while the turn ran.
        except OSError:
            logging.getLogger(__name__).warning("Could not save panel data (storage_error)")

    async def inspect(line):
        nonlocal first_report
        if not line.startswith(b"data:"):
            return line
        try:
            event = json.loads(line[5:])
        except (ValueError, RecursionError):
            if re.search(rb'"type"\s*:\s*"panel_edit_shape"', line):
                return None
            return line
        if not isinstance(event, dict):
            return line
        kind = event.get("type")
        if kind == "panel_edit_shape":
            shape = AppProjects.validate_panel_edit_shape(event)
            if shape is None:
                return None
            clean = {"type": kind, **shape}
            if diagnose and project is not None:
                await record(projects.record_panel_edit_shape, clean)
            return b"data: " + json.dumps(clean, separators=(",", ":")).encode("ascii") + line[len(line.rstrip(b"\r\n")):]
        if project is not None and len(line) <= 512 * 1024:
            if kind == "tool_output":
                receipt = removal_receipt(event, project)
                if receipt is not None:
                    await record(projects.credit_assistant_removal, *receipt)
            elif kind == "panel_tools" and first_report:
                first_report = False
                await record(projects.record_panel_tools, event)
        return line

    # The producer emits one JSON object per data line. Wait for that line,
    # since a diagnostic may arrive split anywhere across transport chunks.
    pending = bytearray()
    discard_separator = False
    async for chunk in chunks:
        *lines, tail = chunk.split(b"\n")
        for part in lines:
            pending.extend(part)
            pending.append(10)
            line = bytes(pending)
            pending.clear()
            if discard_separator and line in (b"\n", b"\r\n"):
                discard_separator = False
                continue
            output = await inspect(line)
            discard_separator = output is None
            if output is not None:
                yield output
        pending.extend(tail)
    if pending:
        output = await inspect(bytes(pending))
        if output is not None:
            yield output


def removal_receipt(event, project):
    try:
        if (event.get("exit_code") != 0
                or not isinstance(event.get("call_id"), str) or not event["call_id"]
                or not re.fullmatch(r"mcp__[A-Za-z0-9_-]+__app_project_(update|patch|edit_source|canvas_edit|add_voice_assistant|refresh_voice_assistant)",
                                    event.get("tool", ""))):
            return None
        output = event["output"]
        receipt = json.loads(output) if isinstance(output, str) else output
        undo = (receipt.get("undo") or {}).get("arguments") or {}
        ts = receipt.get("updated_ts", undo.get("expected_updated_ts"))
        revision = receipt.get("revision")
        if (receipt.get("id", undo.get("id")) == project and receipt.get("changed") is not False
                and isinstance(revision, str) and re.fullmatch(r"[a-f0-9]{20}", revision)
                and type(ts) is float and math.isfinite(ts)):
            return revision, ts
    except (ValueError, TypeError, AttributeError, KeyError, RecursionError):
        return None
    return None


def panel_turn(fields):
    context = fields.get("hoard_context") or fields.get("context")
    project = context.get("project") if isinstance(context, dict) else None
    ident = project.get("external_project_id") if isinstance(project, dict) else None
    session = fields.get("session")
    if not isinstance(session, str) or not 0 < len(session) <= 160:
        return None
    project = ident if isinstance(ident, str) and re.fullmatch(r"[a-f0-9]{16}", ident) else None
    return session, project


def copilot_data_space_id(data_dir, *, create=False):
    """Read the identity of this profile. Only the panel setup may create it."""
    from pathlib import Path
    from uuid import uuid4

    space_file = Path(data_dir) / "copilot-space-id"
    if create:
        space_file.parent.mkdir(parents=True, exist_ok=True)
        try:
            with space_file.open("x", encoding="utf-8") as file:
                file.write(str(uuid4()))
        except FileExistsError:
            pass
    return space_file.read_text(encoding="utf-8").strip()


# A panel turn is admitted, builds its context and connects the origin app before Faustus sends headers.
RELAY_HEADER_TIMEOUT = 300
PANEL_LOAD_TIMEOUT = 10
PANEL_PATH = "/api/hoard-copilot/panel.js"
RUN_HEADER = "x-odysseus-run-id"
RESUME_PATH = "/api/chat/resume/"
STOP_PATH = "/api/chat/stop/"


async def relay_response(client, request, receive, *, stream, timeout):
    """Wait for a complete module or for the headers that open a proxied stream."""
    async with asyncio.timeout(timeout):
        if receive is None:
            return await client.send(request, stream=stream)

        async def watch_disconnect():
            while (await receive())["type"] != "http.disconnect":
                pass

        sending = asyncio.create_task(client.send(request, stream=stream))
        watching = asyncio.create_task(watch_disconnect())
        try:
            done, _ = await asyncio.wait((sending, watching), return_when=asyncio.FIRST_COMPLETED)
            if sending in done:
                return sending.result()
            watching.result()
            return None
        finally:
            watching.cancel()
            if not sending.done():
                sending.cancel()
            await asyncio.gather(sending, watching, return_exceptions=True)


def make_copilot_router(app_id, data_dir, *, faustus_urls=None, token=None, app_name=None):
    """Mount a thin local relay; all panel/chat/agent behavior stays in Faustus.

    FastAPI is optional for the library; only hosting apps import this factory.
    """
    import base64
    from fastapi import APIRouter, HTTPException, Request
    from fastapi.responses import Response, StreamingResponse
    from anyio import CancelScope
    import httpx
    from .config import LinkConfig

    config = LinkConfig.load()
    urls = faustus_urls or config.faustus_urls
    token = token if token is not None else config.faustus_token
    headers = {"Authorization": "Bearer " + token} if token else {}
    router = APIRouter(prefix="/api/copilot")
    router.hoard_copilot = app_id  # lets install_spa see that this app already has its relay
    space_id = copilot_data_space_id(data_dir, create=True)
    selected = None
    last_good = None
    runs = {}

    class RelayStream(StreamingResponse):
        def __init__(self, source, upstream, client, headers):
            super().__init__(source, status_code=upstream.status_code, headers=headers)
            self.upstream = upstream
            self.client = client

        async def __call__(self, scope, receive, send):
            try:
                await super().__call__(scope, receive, send)
            finally:
                with CancelScope(shield=True):
                    try:
                        await self.upstream.aclose()
                    finally:
                        await self.client.aclose()

    async def locate(*, recheck=False):
        from . import where

        nonlocal selected, last_good
        previous = selected
        if not recheck and previous and time.monotonic() < previous["until"]:
            return previous
        placement = await asyncio.to_thread(where.current, config.hub_url)
        candidates = list(dict.fromkeys(where.faustus_urls(urls, placement)))
        if last_good in candidates:
            candidates.remove(last_good)
            candidates.insert(0, last_good)

        async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
            async def probe(base, preferred):
                # Give the last good or configured first endpoint a short head start.
                if not preferred:
                    await asyncio.sleep(0.15)
                try:
                    response = await client.get(base + "/api/hoard-copilot/capabilities", headers=headers,
                                                timeout=3 if base.startswith("http://127.") else 8)
                    if response.status_code == 200:
                        capabilities = response.json()
                        if isinstance(capabilities, dict) and capabilities.get("contract_version"):
                            return base
                except (httpx.HTTPError, ValueError):
                    pass
                return None

            probes = [asyncio.create_task(probe(base, index == 0)) for index, base in enumerate(candidates)]
            try:
                for completed in asyncio.as_completed(probes):
                    base = await completed
                    if base is not None:
                        last_good = base
                        selected = {"url": base, "destination": where.faustus_destination(base, placement),
                                    "until": time.monotonic() + 20}
                        return selected
            finally:
                for task in probes:
                    task.cancel()
                await asyncio.gather(*probes, return_exceptions=True)

        if selected is previous:
            selected = None
        raise HTTPException(503, "Faustus copilot is unavailable on the configured endpoints",
                            headers={DESTINATION_HEADER: "unavailable"})

    def find_run(session, run=None):
        now = time.monotonic()
        if run:
            saved = runs.get((session, run))
            return saved if saved and saved["until"] > now else None
        return next((saved for (sid, _), saved in reversed(runs.items())
                     if sid == session and saved["until"] > now), None)

    def observe_run(target, upstream, media_type, turn, resume_session):
        if not upstream.is_success or media_type != "text/event-stream":
            return None
        run = upstream.headers.get(RUN_HEADER)
        session, project = turn or (resume_session, None)
        if not session or not run or len(run) > 160:
            return None
        saved = find_run(session, run)
        if saved:
            return saved["project"] if saved["target"]["url"] == target["url"] else None
        if upstream.headers.get("x-faustus-idempotent-replay"):
            project = None
        runs[session, run] = {"target": target, "project": project, "until": time.monotonic() + 1800}
        if len(runs) > 128:
            del runs[next(iter(runs))]
        return project

    async def relay(path, method="GET", body=None, content_type="application/json", extra_headers=None, *,
                    projects=None, turn=None, receive=None):
        nonlocal selected
        extra_headers = extra_headers or {}
        route = urlsplit(path).path
        resume = method == "GET" and route.startswith(RESUME_PATH)
        stop = method == "POST" and route.startswith(STOP_PATH)
        session = unquote(route.removeprefix(RESUME_PATH if resume else STOP_PATH)) if resume or stop else None
        saved = find_run(session, extra_headers.get(RUN_HEADER)) if session else None
        target = saved["target"] if saved else await locate()

        client = httpx.AsyncClient(timeout=None, trust_env=False)
        upstream = None
        panel_asset = route == PANEL_PATH
        try:
            request = client.build_request(method, target["url"] + path, content=body,
                                           headers={**headers, **extra_headers, "Content-Type": content_type})
            upstream = await relay_response(client, request, receive, stream=not panel_asset,
                                            timeout=PANEL_LOAD_TIMEOUT if panel_asset else RELAY_HEADER_TIMEOUT)
        except (httpx.HTTPError, TimeoutError) as exc:
            if selected is target:
                selected = None
            from . import where
            where.forget()
            if isinstance(exc, TimeoutError):
                detail = ("Faustus copilot did not load the conversation panel in time" if panel_asset
                          else "Faustus copilot did not send response headers in time")
                raise HTTPException(504, detail,
                                    headers={DESTINATION_HEADER: "connection_lost"}) from exc
            raise HTTPException(503, "Faustus copilot connection failed",
                                headers={DESTINATION_HEADER: "connection_lost"}) from exc
        finally:
            if upstream is None:
                await client.aclose()
        if upstream is None:
            return Response(status_code=499)

        media_type = upstream.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        project = observe_run(target, upstream, media_type, turn, session if resume else None)
        if projects is None:
            project = None
        filter_diagnostics = app_id == "vitruvius" and media_type == "text/event-stream" and (
            route == "/api/chat_stream" or resume
        )

        stream = upstream.aiter_bytes()
        if filter_diagnostics:
            # The report belongs to the stream that opens a new run, not to a resume or a replay.
            diagnose = method == "POST" and not upstream.headers.get("x-faustus-idempotent-replay")
            stream = observe_removals(stream, projects, project, diagnose=diagnose)
        forwarded = {key: value for key, value in upstream.headers.items() if key.lower() in (
            "content-type", RUN_HEADER, "x-faustus-idempotent-replay", "x-faustus-api-version")}
        forwarded[DESTINATION_HEADER] = target["destination"]
        return RelayStream(stream, upstream, client, forwarded)


    @router.get("/info")
    async def info(recheck: bool = False):
        """Identify this app. A plain read answers from memory with the destination last
        published by the relay or a recheck ("unknown" before any) and starts no check, so
        an agent reading the data space is never held by the network. The panel asks with
        ``recheck=1`` to see which Faustus answers now."""
        target = await locate(recheck=True) if recheck else selected
        return {"app_id": app_id, "app_name": app_name or app_id, "data_space_id": space_id,
                "panel_url": "/api/copilot/panel.js", "server": "/", "tool_server_id": app_id,
                "settings_url": target["url"] + "/studio/settings" if target else None,
                "destination": target["destination"] if target else "unknown"}

    @router.get("/panel.js")
    async def panel(request: Request):
        return await relay(PANEL_PATH, receive=request.receive)

    @router.post("/proxy")
    async def proxy(request: Request):
        try:
            envelope = await request.json()
            path = envelope.get("path", "")
            route = urlsplit(path).path
            if not allowed_route(path):
                raise ValueError("Unknown copilot operation")
            body = None
            fields = {}
            method = str(envelope.get("method", "GET")).upper()
            is_start = route == "/api/chat_stream" and method == "POST"
            if "raw_body" in envelope:
                body = base64.b64decode(envelope["raw_body"], validate=True)
                body = multipart_context(body, envelope.get('content_type', ''), {'app_id': app_id, 'data_space_id': space_id},
                                         fields=fields if is_start else None)
            elif "body" in envelope:
                payload = envelope["body"]
                if isinstance(payload, dict):
                    for field in ("context", "hoard_context"):
                        if isinstance(payload.get(field), dict):
                            payload[field]["origin"] = {**payload[field].get("origin", {}), "app_id": app_id, "data_space_id": space_id}
                    fields = payload
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            forwarded_headers = {name.lower(): value for name, value in (envelope.get("headers") or {}).items()
                                 if name.lower() in ("x-faustus-client-version", RUN_HEADER)}
            services = getattr(request.app.state, "services", None) if app_id == "vitruvius" else None
            projects = getattr(services, "app_projects", None)
            return await relay(path, method, body, envelope.get("content_type", "application/json"), forwarded_headers,
                               projects=projects, turn=panel_turn(fields) if is_start else None, receive=request.receive)
        except (ValueError, TypeError, AttributeError) as exc:
            raise HTTPException(400, "Invalid copilot transport request") from exc

    return router


def has_copilot(app):
    """True when ``app`` already serves ``/api/copilot/info`` (its own relay, or ``install_copilot`` ran), looking through
    included routers too (FastAPI keeps them as one route object)."""
    def walk(routes, prefix=""):
        for route in routes or []:
            path = getattr(route, "path", None)
            if path and prefix + path == "/api/copilot/info":
                return True
            inner = getattr(route, "original_router", None) or getattr(route, "router", None)
            if inner is not None and inner is not route:
                if getattr(inner, "hoard_copilot", None):
                    return True
                context = getattr(route, "include_context", None)
                extra = getattr(context, "prefix", "") or ""
                if walk(getattr(inner, "routes", None), prefix + extra):
                    return True
        return False
    return bool(getattr(getattr(app, "state", None), "hoard_copilot", None)) or walk(getattr(getattr(app, "router", None), "routes", None))


LAUNCHER_PATH = "/api/copilot/launcher.js"
# What an app's own session guard must let through for the copilot to start: the page loads the launcher before the
# session cookie exists. ``/info``, ``panel.js`` and ``/proxy`` stay behind the guard.
COPILOT_PUBLIC_PATHS = (LAUNCHER_PATH,)
# The anti-CSRF header the launcher sends with its own requests (``/info`` and ``/proxy``): an app that refuses
# state-changing requests without it needs no exception for the relay.
COPILOT_REQUEST_HEADER = ("X-Hoard-Request", "1")
_LAUNCHER_TAG = b'<script type="module" src="/api/copilot/launcher.js"></script>'


def inject_launcher(html):
    """``html`` (bytes) with the launcher script before ``</body>`` (or at the end); unchanged when already there."""
    if b"/api/copilot/launcher.js" in html:
        return html
    lower = html.lower()
    at = lower.rfind(b"</body>")
    if at < 0:
        return html + _LAUNCHER_TAG
    return html[:at] + _LAUNCHER_TAG + html[at:]


class CopilotInjectMiddleware:
    """Pure ASGI: add the launcher script to every HTML page the app serves (its SPA shell, server-rendered pages).

    Only GET/HEAD answers with ``Content-Type: text/html`` outside ``/api/`` are touched; the body is buffered (pages are
    small), ``Content-Length`` is fixed. Install it inside compression middleware
    so it receives HTML before encoding."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or scope.get("method") not in ("GET", "HEAD") or str(scope.get("path", "")).startswith("/api/"):
            await self.app(scope, receive, send)
            return
        state = {"start": None, "html": False, "chunks": []}

        async def wrapped(message):
            if message["type"] == "http.response.start":
                headers = {k.lower(): v for k, v in message.get("headers", [])}
                kind = headers.get(b"content-type", b"").lower()
                state["html"] = kind.startswith(b"text/html") and not headers.get(b"content-encoding")
                if not state["html"]:
                    await send(message)
                    return
                state["start"] = message
                return
            if message["type"] == "http.response.body" and state["html"]:
                state["chunks"].append(message.get("body", b""))
                if message.get("more_body"):
                    return
                body = inject_launcher(b"".join(state["chunks"]))
                start = state["start"]
                headers = [(k, v) for k, v in start.get("headers", []) if k.lower() not in (b"content-length", b"etag")]
                headers.append((b"content-length", str(len(body)).encode()))
                await send({**start, "headers": headers})
                await send({"type": "http.response.body", "body": body if scope.get("method") == "GET" else b""})
                return
            await send(message)

        await self.app(scope, receive, wrapped)


def install_copilot(app, app_id, data_dir, *, app_name=None, faustus_urls=None, token=None, inject=True, config_path=None):
    """Give a FastAPI Hoard the Faustus copilot: the relay (``/api/copilot/info``, ``panel.js``, ``proxy``), the launcher
    (``/api/copilot/launcher.js``) and, with ``inject``, the launcher added to every HTML page the app serves. Apps that
    already mount their own panel component pass ``inject=False``. Routes go before any SPA catch-all.

    The panel's conversation, model and tools live in Faustus; the app keeps no loop and no history. Faustus is found
    through ``faustus_urls`` (or ``HOARD_FAUSTUS_URL`` / the link config) and the token stays on the server."""
    import os
    from starlette.responses import Response
    from .config import LinkConfig
    from .copilot_launcher import LAUNCHER_JS
    from .app_bridge import BRIDGE_JS

    if faustus_urls is None or token is None:
        link = LinkConfig.load(path=config_path, app=app_id)
        env_url = os.environ.get(app_id.upper().replace("-", "_") + "_FAUSTUS_URL") or os.environ.get("HOARD_FAUSTUS_URL")
        if faustus_urls is None:
            faustus_urls = [env_url] if env_url else list(link.faustus_urls)
        if token is None:
            token = link.faustus_token
    router = make_copilot_router(app_id, data_dir, faustus_urls=faustus_urls, token=token, app_name=app_name)

    async def launcher():
        return Response(LAUNCHER_JS + "\n" + BRIDGE_JS, media_type="application/javascript", headers={"Cache-Control": "no-cache"})

    router.add_api_route("/launcher.js", launcher, methods=["GET"], include_in_schema=False)
    before = len(getattr(app.router, "routes", []))
    app.include_router(router)
    routes = getattr(app.router, "routes", None)
    if isinstance(routes, list) and len(routes) > before:
        ours = routes[before:]
        del routes[before:]
        routes[0:0] = ours
    app.state.hoard_copilot = app_id
    if inject:
        app.add_middleware(CopilotInjectMiddleware)
        # ASGI responses travel from the innermost middleware outward. Inject
        # before a previously registered compressor sees and encodes the HTML.
        app.user_middleware.append(app.user_middleware.pop(0))
    return {"app_id": app_id, "launcher": LAUNCHER_PATH, "inject": bool(inject)}

import asyncio
import os
import re
from base64 import b64encode
from contextlib import nullcontext
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from vitruvius_hoard.copilot_host import RELAY_OPTIONS
from vitruvius_hoard.hoard_link import copilot, where
from vitruvius_hoard.hoard_link.config import LinkConfig
from vitruvius_hoard.software import global_models
from vitruvius_hoard.software.runtime import Module


FIRST = "http://127.0.0.1:56081"
SECOND = "http://127.0.0.1:56082"


def make_design(monkeypatch, tmp_path, upstream, candidates=(FIRST,), **options):
    monkeypatch.setattr(LinkConfig, "load", classmethod(lambda cls, **kw: cls()))
    monkeypatch.setattr(where, "current", lambda *_: {})
    monkeypatch.setattr(global_models, "global_job", nullcontext)
    async_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient",
        lambda **kw: async_client(transport=httpx.MockTransport(upstream), **kw),
    )
    native = FastAPI()
    native.state.services = SimpleNamespace(app_projects=object())
    copilot.install_copilot(native, "vitruvius", tmp_path, faustus_urls=candidates, token="", inject=False,
                            **{**RELAY_OPTIONS, **options})
    design = Module("design")
    design.app = native
    design.state = "on"
    host = FastAPI()
    host.mount("/design", design)
    return host, design


def test_installed_design_launcher_keeps_rename_upstream_path(monkeypatch, tmp_path):
    async def upstream(request):
        if request.url.path.endswith("/capabilities"):
            return httpx.Response(200, json={"contract_version": "fixture"})
        if request.method == "GET":
            assert request.url.path == "/api/hoard-copilot/conversations/fixture"
            return httpx.Response(404)
        assert (request.method, request.url.path) == ("PATCH", "/api/session/fixture")
        return httpx.Response(200, json={"name": "Renamed"})

    host, _ = make_design(monkeypatch, tmp_path, upstream)
    with TestClient(host) as client:
        launcher = client.get("/design/api/copilot/launcher.js")
        assert launcher.status_code == 200
        route = re.search(r"relayFetch\((?:window\.)?location\.origin \+ '([^']+/session/)' \+ encoded", launcher.text)
        assert route
        response = client.post("/design/api/copilot/proxy", json={
            "path": route[1] + "fixture", "method": "PATCH", "raw_body": b64encode(b"name=Renamed").decode(), "content_type": "application/x-www-form-urlencoded;charset=UTF-8",
        })
        assert response.status_code == 200, (route[1], response.status_code, response.text)
        conversation = re.search(r"relayFetch\(window\.location\.origin \+ '([^']+/conversations/)' \+", launcher.text)
        assert conversation
        deleted = client.post("/design/api/copilot/proxy", json={"path": conversation[1] + "fixture"})
        assert deleted.status_code == 404


def test_installed_design_launcher_is_the_shared_one_with_upstream_chat_paths(monkeypatch, tmp_path):
    """The module prefix only reaches the launcher's own relay URLs: the chat, stop and resume paths the panel sends
    through the relay stay upstream paths, so the shared launcher recognises a send and a Stop under ``/design``."""
    from vitruvius_hoard.copilot_canvas_page import PAGE_JS
    from vitruvius_hoard.hoard_link.copilot_launcher import LAUNCHER_JS as SHARED

    async def upstream(request):
        return httpx.Response(200, json={"contract_version": "fixture"})

    host, _ = make_design(monkeypatch, tmp_path, upstream)
    with TestClient(host) as client:
        served = client.get("/design/api/copilot/launcher.js").text
    prefixed = lambda text: re.sub(r"(?<=[\"'`])/api/copilot/", "/design/api/copilot/", text)  # noqa: E731
    assert served.startswith(prefixed(SHARED) + "\n" + prefixed(PAGE_JS))
    for literal in ("path === '/api/chat_stream'", "'/api/chat/stop/' + encodeURIComponent(session)",
                    "/^\\/api\\/chat\\/stop\\/[^/]+$/", "/^\\/api\\/chat\\/resume\\/[^/]+$/", "const CHAT_PATH = '/api/chat_stream';"):
        assert literal in served, literal
    assert "/design/api/chat" not in served
    assert "fetch('/design/api/copilot/info?recheck=1'" in served and "fetch('/design/api/copilot/proxy'" in served


@pytest.mark.parametrize("with_run_header", [True, False])
def test_resume_and_stop_go_to_the_server_that_opened_the_run(monkeypatch, tmp_path, with_run_header):
    a_advertises = True
    targets = []

    async def upstream(request):
        port = request.url.port
        path = request.url.path
        if path.endswith("/capabilities"):
            if port == 56081 and not a_advertises:
                return httpx.Response(503)
            return httpx.Response(200, json={"contract_version": "fixture"})
        targets.append((port, path))
        if path.startswith("/api/chat/stop/"):
            return httpx.Response(200, json={"stopped": port == 56081})
        if port != 56081:
            return httpx.Response(404, json={"detail": "unknown run"})
        return httpx.Response(200, headers={
            "content-type": "text/event-stream", "x-odysseus-run-id": "run-1",
        }, content=b'data: {"type":"delta","delta":"fixture"}\n\n')

    turn = {"session": "session-1"}
    if with_run_header:
        turn["hoard_context"] = {"project": {"external_project_id": "0123456789abcdef"}}
    host, _ = make_design(monkeypatch, tmp_path, upstream, (FIRST, SECOND))
    with TestClient(host) as client:
        proxy = "/design/api/copilot/proxy"
        started = client.post(proxy, json={
            "path": "/api/chat_stream", "method": "POST",
            "body": turn,
        })
        assert started.headers["x-odysseus-run-id"] == "run-1"
        a_advertises = False
        moved = client.get("/design/api/copilot/info?recheck=1")
        assert moved.json()["settings_url"] == SECOND + "/studio/settings"
        resumed = client.post(proxy, json={
            "path": "/api/chat/resume/session-1?cursor=1", "method": "GET",
            "headers": {"X-Odysseus-Run-Id": "run-1"} if with_run_header else {},
        })
        stopped = client.post(proxy, json={
            "path": "/api/chat/stop/session-1", "method": "POST",
            "headers": {"X-Odysseus-Run-Id": "run-1"},
        })
        observed = (resumed.status_code, stopped.json()["stopped"])
        assert observed == (200, True), (observed, targets)



def test_cancelled_relay_does_not_block_design_stop(monkeypatch, tmp_path):
    async_client = httpx.AsyncClient

    async def exercise():
        entered = asyncio.Event()
        release = asyncio.Event()

        async def upstream(request):
            if request.url.path.endswith("/capabilities"):
                return httpx.Response(200, json={"contract_version": "fixture"})
            entered.set()
            await release.wait()
            raise httpx.ReadError("fake upstream finally closed", request=request)

        host, design = make_design(monkeypatch, tmp_path, upstream)
        design.context = design.app.router.lifespan_context(design.app)
        await design.context.__aenter__()
        async with async_client(transport=httpx.ASGITransport(app=host), base_url="http://fixture") as browser:
            waiting = asyncio.create_task(browser.post("/design/api/copilot/proxy", json={
                "path": "/api/chat_stream", "method": "POST", "body": {"session": "fixture"},
            }))
            try:
                await asyncio.wait_for(entered.wait(), 2)
                waiting.cancel()
                disabling = asyncio.create_task(design.set(False, False))
                await asyncio.wait({disabling}, timeout=0.25)
                state, active = design.state, design.active
            finally:
                release.set()
                results = await asyncio.gather(waiting, disabling, return_exceptions=True)
            assert not isinstance(results[1], BaseException), results[1]
            assert (state, active) == ("off", 0), (state, active)

    asyncio.run(exercise())



def test_relay_times_out_only_while_waiting_for_headers(monkeypatch, tmp_path):
    class SlowBody(httpx.AsyncByteStream):
        async def __aiter__(self):
            await asyncio.sleep(0.15)
            yield b"data: [DONE]\n\n"

    async def upstream(request):
        if request.url.path.endswith("/capabilities"):
            return httpx.Response(200, json={"contract_version": "fixture"})
        if b'slow-body' in request.content:
            return httpx.Response(200, headers={"content-type": "text/event-stream"}, stream=SlowBody())
        await asyncio.sleep(0.25)
        return httpx.Response(200, content=b"late")

    host, _ = make_design(monkeypatch, tmp_path, upstream, header_timeout=0.05)
    with TestClient(host) as client:
        response = client.post("/design/api/copilot/proxy", json={
            "path": "/api/chat_stream", "method": "POST", "body": {"session": "fixture"},
        })
        streaming = client.post("/design/api/copilot/proxy", json={
            "path": "/api/chat_stream", "method": "POST", "body": {"session": "slow-body"},
        })
    assert response.status_code == 504
    assert streaming.status_code == 200 and streaming.content == b"data: [DONE]\n\n"


def test_browser_disconnect_releases_relay_before_headers(monkeypatch, tmp_path):
    async def exercise():
        entered = asyncio.Event()
        disconnected = asyncio.Event()
        released = asyncio.Event()
        release_upstream = asyncio.Event()

        async def upstream(request):
            if request.url.path.endswith("/capabilities"):
                return httpx.Response(200, json={"contract_version": "fixture"})
            entered.set()
            try:
                await release_upstream.wait()
                return httpx.Response(200, content=b"late")
            finally:
                released.set()

        host, design = make_design(monkeypatch, tmp_path, upstream)
        body = b'{"path":"/api/chat_stream","method":"POST","body":{"session":"fixture"}}'
        messages = [{"type": "http.request", "body": body, "more_body": False}]
        sent = []

        async def receive():
            if messages:
                return messages.pop()
            await disconnected.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        request = asyncio.create_task(host({
            "type": "http", "method": "POST", "path": "/design/api/copilot/proxy",
            "root_path": "", "query_string": b"", "headers": [(b"content-type", b"application/json")],
            "scheme": "http", "server": ("fixture", 80), "client": ("fixture", 80),
        }, receive, send))
        try:
            await asyncio.wait_for(entered.wait(), 2)
            disconnected.set()
            await asyncio.wait({request}, timeout=0.25)
            assert request.done() and released.is_set() and design.active == 0
            assert not sent or sent[0]["status"] == 499
        finally:
            release_upstream.set()
            await request

    asyncio.run(exercise())


def test_late_conversation_cannot_send_from_the_previous_project():
    playwright = pytest.importorskip("playwright.sync_api")
    from vitruvius_hoard.copilot_canvas_page import LAUNCHER_JS

    root = "https://vitruvius.test.invalid"
    page_html = """<!doctype html><html lang="es"><body>
<button id="open">Abrir conversación</button>
<div id="slot" data-hoard-copilot-inline-slot></div>
<script>
  window.hoardCopilot = {context: () => ({project: {
    external_project_id: location.hash.slice(1)
  }})};
  document.querySelector('#open').onclick = () => dispatchEvent(new CustomEvent(
    'hoard:copilot-open', {detail: {container: document.querySelector('#slot')}}));
  const realFetch = window.fetch.bind(window);
  window.fetch = (input, init) => {
    if (JSON.parse(init?.body || 'null')?.path.endsWith('/session-b')) {
      return new Promise(resolve => { window.releaseProjectB = () => resolve(Response.json({})); });
    }
    return realFetch(input, init);
  };
</script>
<script type="module" src="/api/copilot/launcher.js"></script>
</body></html>"""
    panel_js = """customElements.define('faustus-chat', class extends HTMLElement {
  connectedCallback() { this.textContent = this.session || 'fresh'; }
  async loadHistory() {}
  async sendStub() {
    const context = await this.contextProvider();
    return this.fetch(location.origin + '/api/chat_stream', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({session: this.session, context, message: 'Test fixture'})
    });
  }
});"""
    envelopes = []

    def fixture(route):
        url = route.request.url
        if url == root + "/":
            return route.fulfill(content_type="text/html", body=page_html)
        if url == root + "/api/copilot/launcher.js":
            return route.fulfill(content_type="application/javascript", body=LAUNCHER_JS)
        if url == root + "/api/copilot/info?recheck=1":
            return route.fulfill(json={"app_id": "vitruvius", "data_space_id": "fixture",
                                       "panel_url": "/api/copilot/panel.js"})
        if url == root + "/api/copilot/panel.js":
            return route.fulfill(content_type="application/javascript", body=panel_js)
        if url == root + "/api/copilot/proxy":
            envelopes.append(route.request.post_data_json)
            return route.fulfill(json={})
        return route.abort()

    with playwright.sync_playwright() as pw:
        executable = os.environ.get("VITRUVIUS_TEST_BROWSER")
        browser_options = {"executable_path": executable} if executable else {"channel": "chrome"}
        try:
            browser = pw.chromium.launch(headless=True, **browser_options,
                args=["--mute-audio", "--disable-gpu", "--disable-background-networking"])
        except playwright.Error as exc:
            if not executable and "distribution 'chrome' is not found" in str(exc):
                pytest.skip("Install Chrome or set VITRUVIUS_TEST_BROWSER to Brave")
            raise
        try:
            page = browser.new_page(service_workers="block")
            page.route("**/*", fixture)
            page.add_init_script("""for (const project of ['a','b','c'])
                localStorage.setItem('hoard-copilot:fixture:project:' + project, 'session-' + project);""")
            page.goto(root + "/#a")
            page.locator("#open").evaluate("(button) => button.click()")
            chat = page.locator("faustus-chat")
            playwright.expect(chat).to_have_text("session-a")
            page.evaluate("location.hash = 'b'")
            page.wait_for_function("typeof releaseProjectB === 'function'")
            page.evaluate("location.hash = 'c'")
            playwright.expect(chat).to_have_text("session-c")
            page.evaluate("releaseProjectB()")
            page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
            chat.evaluate("element => element.sendStub().then(response => response.status)")
            sent = envelopes[-1]["body"]
            observed = sent["context"]["project"]["external_project_id"], sent["session"]
            assert observed == ("c", "session-c"), observed
        finally:
            browser.close()

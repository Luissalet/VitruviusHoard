"""The live canvas's page script over the shared launcher: what moved from the old launcher copy onto its hooks."""
import json
import os
import re
import shutil
import subprocess

import pytest

from test_copilot_conversation import HOST, INFO, PAGE, fake_app
from vitruvius_hoard.copilot_canvas_page import LAUNCHER_JS, PAGE_JS
from vitruvius_hoard.hoard_link.copilot_launcher import LAUNCHER_JS as SHARED_LAUNCHER_JS

browser_test = pytest.mark.skipif(os.getenv("VITRUVIUS_BROWSER_TESTS") != "1",
                                  reason="Set VITRUVIUS_BROWSER_TESTS=1 for the Chrome test")
PROJECT = "abcdef0123456789"


def test_the_served_launcher_is_the_shared_one_and_the_page_script_keeps_no_copy():
    assert LAUNCHER_JS == SHARED_LAUNCHER_JS + "\n" + PAGE_JS
    # No second panel, relay, button or route watcher of its own: only the launcher's opt-in extension points.
    for owned in ("createElement('faustus-chat')", "'/api/copilot/proxy'", "hoard-copilot-toggle", "__hoardCopilotLauncher",
                  "hoard:copilot-open", "panel_url"):
        assert owned not in PAGE_JS, owned
    hooks = re.search(r"const hooks = \{(.*?)\n  \};", PAGE_JS, re.S)[1]
    assert re.findall(r"^    (\w+)[:(,]", hooks, re.M) == ["mount", "slots", "onState", "renderUnavailable",
                                                          "onTurnStart", "onEvent", "onError", "fetch"]
    # The launcher's hooks replace the old reads of its markup: no title watcher, no tabindex of its own, no /info read.
    for retouch in ("header > strong", "tabIndex", ".hoard-copilot-unavailable", "/api/copilot/info"):
        assert retouch not in PAGE_JS, retouch
    assert "api.recheck()" in PAGE_JS and "change === 'mounting'" in PAGE_JS
    if shutil.which("node"):
        result = subprocess.run(["node", "--check", "--input-type=module"], input=LAUNCHER_JS, capture_output=True,
                                encoding="utf-8", timeout=60)
        assert result.returncode == 0, result.stderr


def serve(client, page_html=None, extra=None):
    def respond(route):
        request = route.request
        if page_html is not None and request.url == HOST + "/":
            return route.fulfill(status=200, content_type="text/html", body=page_html)
        if extra and extra(route):
            return None
        if not request.url.startswith(HOST + "/"):
            return route.abort()
        response = client.request(request.method, request.url, content=request.post_data_buffer, headers=request.headers)
        return route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)
    return respond


def chrome(instance):
    return instance.chromium.launch(channel="chrome", headless=True, args=[
        "--mute-audio", "--disable-gpu", "--disable-background-networking"])


@browser_test
def test_inline_and_floating_layout_hooks_and_first_destination(monkeypatch, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    client, _ = fake_app(monkeypatch, tmp_path)
    with playwright.sync_playwright() as instance:
        browser = chrome(instance)
        try:
            page = browser.new_page()
            page.route("**/*", serve(client))
            page.goto(HOST)
            assert sorted(page.evaluate("Object.keys(window.hoardCopilot)")) == sorted(
                ["context", "mount", "slots", "onState", "renderUnavailable", "onTurnStart", "onEvent", "onError", "fetch"])
            page.evaluate("""() => {
              window.destinations = [];
              addEventListener('hoard:copilot-destination', event => destinations.push(event.detail.destination));
              window.hoardCopilot.onDestination = value => destinations.push('hook:' + value);
            }""")
            page.get_by_role("button", name="Abrir conversación").click()
            aside = page.locator("#slot > aside.hoard-copilot")
            playwright.expect(aside).to_have_attribute("data-inline", "")
            assert aside.evaluate("node => node.tabIndex") == -1
            tools = aside.locator(".hoard-copilot-conversation-tools")
            playwright.expect(aside.locator(".hoard-copilot-conversation-tools > p[role=status]").first).to_have_text(
                "Faustus · PC")
            playwright.expect(tools).to_be_visible()
            playwright.expect(aside.get_by_text("Renombrar conversación")).to_be_visible()
            assert page.evaluate("destinations") == ["pc", "hook:pc"]
            # The tools sit between the header and the chat, the progress line after it, as before.
            order = aside.evaluate("node => [...node.children].map(child => child.className || child.tagName)")
            assert order == ["HEADER", "hoard-copilot-slot hoard-copilot-conversation-tools", "hoard-copilot-body",
                             "hoard-copilot-slot"]

            page.get_by_role("button", name="Cerrar Faustus").click()
            page.evaluate("document.querySelector('#slot').style.display = 'none'")
            page.locator(".hoard-copilot-toggle").click()
            floating = page.locator(".hoard-copilot-layer > aside.hoard-copilot")
            playwright.expect(floating).to_be_visible()
            assert floating.get_attribute("data-inline") is None
            playwright.expect(floating.locator(".hoard-copilot-conversation-tools")).to_be_hidden()
            assert page.evaluate("destinations") == ["pc", "hook:pc"]
        finally:
            browser.close()


@browser_test
def test_inline_loading_line_and_folded_failure_details(monkeypatch, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    client, state = fake_app(monkeypatch, tmp_path)
    held = {"info": [], "panel": []}
    hold = {"info": True, "panel": True}

    def extra(route):
        url = route.request.url
        for key, target in (("info", HOST + INFO), ("panel", HOST + "/api/copilot/panel.js")):
            if hold[key] and url == target:
                held[key].append(route)
                return True
        return False

    respond = serve(client, extra=extra)
    with playwright.sync_playwright() as instance:
        browser = chrome(instance)
        try:
            page = browser.new_page()
            page.route("**/*", respond)
            page.goto(HOST)
            page.get_by_role("button", name="Abrir conversación").click()
            page.wait_for_function("document.querySelector('.hoard-copilot-body') !== null")
            body = page.locator(".hoard-copilot-body")
            playwright.expect(page.get_by_text("Buscando Faustus…", exact=True)).to_be_visible()
            assert body.inner_text() == ""   # nothing in the body while the assistant is looked for
            while not held["info"]:
                page.wait_for_timeout(50)
            hold["info"] = False
            respond(held["info"].pop())
            playwright.expect(body.get_by_role("status")).to_have_text("Cargando conversación…")
            while not held["panel"]:
                page.wait_for_timeout(50)
            hold["panel"] = False
            state["panel_status"] = 503
            respond(held["panel"].pop())
            alert = body.get_by_role("alert")
            playwright.expect(alert).to_contain_text("Ningún Faustus responde ahora mismo. La aplicación sigue funcionando")
            details = alert.locator("details")
            playwright.expect(details.locator("summary")).to_have_text("Detalles técnicos")
            assert details.locator("small").count() == 1
            assert not details.evaluate("node => node.open")
            assert page.locator(".hoard-copilot-conversation-tools > p[role=status]").first.is_hidden()
            assert page.get_by_text("Renombrar conversación").is_hidden()
        finally:
            browser.close()


REJECT_PANEL = """
customElements.define('faustus-chat', class extends HTMLElement {
  session = 'session-fixture';
  connectedCallback() {
    if (this.shadowRoot) return;
    const root = this.attachShadow({mode: 'open'});
    const send = document.createElement('button');
    send.textContent = 'Enviar encargo';
    send.onclick = () => { void this.send(); };
    root.append(send);
  }
  async send() {
    this.dispatchEvent(new CustomEvent('faustus:turn-start'));
    const response = await this.fetch(location.origin + '/api/chat_stream', {
      method: 'POST', headers: {'content-type': 'application/json'},
      body: JSON.stringify({context: await this.contextProvider(), message: 'Arregla el formulario'}),
    });
    this.dataset.started = 'true';
    const reader = response.body.getReader();
    while (!(await reader.read()).done) { /* the run stays open until it is stopped */ }
    this.dataset.ended = 'true';
    this.dispatchEvent(new CustomEvent('faustus:turn-end', {detail: {}}));
  }
  emit(detail) { this.dispatchEvent(new CustomEvent('faustus:event', {detail})); }
  async loadHistory() {}
});
"""

REJECT_TRANSPORT = """
window.run = {stops: [], end: null};
window.messages = [];
addEventListener('hoard:copilot-conversation', event => messages.push(event.detail));
const nativeFetch = window.fetch.bind(window);
window.fetch = (input, init) => {
  const route = new URL(typeof input === 'string' ? input : input.url, location.href);
  if (route.pathname !== '/api/copilot/proxy') return nativeFetch(input, init);
  const envelope = JSON.parse(init.body);
  if (envelope.path === '/api/chat_stream') {
    const stream = new ReadableStream({start(controller) {
      window.run.end = () => { controller.enqueue(new TextEncoder().encode('data: [DONE]\\n\\n')); controller.close(); };
    }});
    return Promise.resolve(new Response(stream, {headers: {
      'Content-Type': 'text/event-stream', 'X-Odysseus-Run-Id': 'run-reject'}}));
  }
  if (envelope.path === '/api/chat/stop/session-fixture') {
    window.run.stops.push(envelope.headers['X-Odysseus-Run-Id'] || null);
    window.run.end();
    return Promise.resolve(Response.json({stopped: true}));
  }
  return nativeFetch(input, init);
};
"""


@browser_test
def test_three_rejected_edits_stop_the_run_and_close_the_turn(monkeypatch, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    client, state = fake_app(monkeypatch, tmp_path, panel_js=REJECT_PANEL)
    rejections, bindings = [], []

    def extra(route):
        url = route.request.url
        base = f"{HOST}/design/api/app-projects/{PROJECT}"
        if url.startswith(base + "/edit-rejections?turn="):
            route.fulfill(json={"rejections": rejections})
            return True
        if url == base + "/edit-turn":
            body = route.request.post_data_json
            bindings.append(body["active"])
            route.fulfill(json={"active": body["active"]})
            return True
        return False

    html = PAGE.replace("fixture-project", PROJECT)
    with playwright.sync_playwright() as instance:
        browser = chrome(instance)
        try:
            page = browser.new_page(service_workers="block")
            page.add_init_script(REJECT_TRANSPORT)
            page.route("**/*", serve(client, html, extra))
            page.goto(f"{HOST}/#/canvas/{PROJECT}")
            page.get_by_role("button", name="Abrir conversación").click()
            chat = page.locator("faustus-chat")
            chat.get_by_role("button", name="Enviar encargo").click()
            playwright.expect(chat).to_have_attribute("data-started", "true")
            assert bindings == [True]
            for attempt in range(1, 4):
                ident = f"{attempt:032x}"
                rejections.append({"id": ident, "tool": "app_project_patch", "file": "pages/index.html",
                                   "message": "old text not found", "consecutive": attempt})
                chat.evaluate("(element, detail) => element.emit(detail)", {
                    "type": "tool_output", "tool": "mcp__vitruvius__app_project_patch", "call_id": f"call-{attempt}",
                    "exit_code": 1, "output": json.dumps({"rejection_id": ident})})
                page.wait_for_function("n => messages.filter(m => m.id.includes(':rejection:')).length === n", arg=attempt)
            playwright.expect(chat).to_have_attribute("data-ended", "true", timeout=5000)
            assert page.evaluate("run.stops") == ["run-reject"]
            page.wait_for_function("messages.some(m => m.id.endsWith(':closure'))")
            parts = [message["id"].split(":", 2)[2] for message in page.evaluate("messages")]
            assert parts[0] == "request" and parts.count("rejection-limit") == 1 and parts.count("rejection-stopped") == 1
            texts = {message["id"].split(":", 2)[2]: message["text"] for message in page.evaluate("messages")}
            assert texts["rejection-stopped"] == "El turno se detuvo tras tres ediciones rechazadas."
            assert texts["rejection:" + "1".zfill(32)].startswith("El asistente intentó app_project_patch (pages/index.html)")
            assert texts["closure"].startswith("El turno se detuvo.")
            playwright.expect(page.locator("[data-copilot-turn-summary]")).to_have_text(texts["closure"])
            for _ in range(50):
                if len(bindings) == 2:
                    break
                page.wait_for_timeout(100)
            assert bindings == [True, False]
            assert page.get_by_text("No se pudo confirmar", exact=False).count() == 0
        finally:
            browser.close()

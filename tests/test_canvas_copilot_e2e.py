"""End to end: the live canvas with the assistant panel, against a running instance and a simulated assistant.

The app runs as its own process (another port, a temporary data folder, invented data); two small HTTP servers stand
in for the assistant: one configured on this computer and one the Hub places on a Spark (the same server answers the
Hub's placement). The panel module they serve is a minimal ``<faustus-chat>`` that sends turns through the page's
relay, reads the event stream, stops and resumes runs. Headless Chrome walks the canvas.

They run wherever there is a browser (``VITRUVIUS_BROWSER_TESTS=0`` leaves them out) and the built client is in ``vitruvius_hoard/static``."""
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BUILT_CLIENT = ROOT / "vitruvius_hoard" / "static" / "index.html"
TOKEN = "fixture-token"
SESSION = "e2e-session"
ACTOR = {"id": "assistant", "name": "Asistente de prueba"}
FILE = "pages/index.html"
# Taller than the field after it, so the element at the change's source position is a different size after the edit.
PHONE = '<label style="display:block;padding:40px 0">Teléfono <input name="phone"></label>'
PAGE = ('<h1>Registro de socios</h1>\n<form id="signup">\n<label>Nombre <input name="name"></label>\n'
        '<label>Empresa <input name="company"></label>\n' + PHONE + '\n'
        '<label>Código postal <input name="postal"></label>\n<button>Enviar</button>\n</form>\n')
EDIT_REQUEST = "Quita el campo de teléfono del formulario."
LONG_REQUEST = "Revisa el resto del formulario."
REMOVAL = "El asistente quitó el control phone (formulario signup) a petición."

pytestmark = [
    pytest.mark.skipif(os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1",
                       reason="Set VITRUVIUS_BROWSER_TESTS=1 to run the end-to-end canvas test"),
    pytest.mark.skipif(not BUILT_CLIENT.is_file(), reason="the canvas page needs the built client (npm run build)"),
]

# The simulated assistant's panel: a composer, Send and Stop, the turn's events dispatched as the real panel does, and a
# run left open on reload resumed from its saved id.
PANEL_JS = r"""
customElements.define('faustus-chat', class extends HTMLElement {
  connectedCallback() {
    if (this.shadowRoot) return;
    const root = this.attachShadow({mode: 'open'});
    this.input = document.createElement('textarea');
    this.input.setAttribute('aria-label', 'Mensaje');
    const send = document.createElement('button');
    send.textContent = 'Enviar';
    send.onclick = () => { void this.send(this.input.value); };
    const stop = document.createElement('button');
    stop.textContent = 'Detener';
    stop.onclick = () => { void this.stop(); };
    this.output = document.createElement('div');
    this.output.setAttribute('role', 'log');
    root.append(this.input, send, stop, this.output);
    this.dataset.state = 'idle';
  }
  get runKey() { return 'e2e-run:' + this.session; }
  async send(message) {
    if (!this.session) {
      this.session = 'e2e-session';
      this.dispatchEvent(new CustomEvent('faustus:session-change', {detail: {sessionId: this.session}}));
    }
    const context = await this.contextProvider();
    this.input.value = '';
    await this.run(signal => this.fetch(this.server + '/api/chat_stream', {
      method: 'POST', signal, headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({session: this.session, message, context}),
    }));
  }
  async run(open) {
    this.controller = new AbortController();
    this.dataset.state = 'running';
    this.dispatchEvent(new CustomEvent('faustus:turn-start'));
    let detail = {};
    try {
      const response = await open(this.controller.signal);
      const run = response.headers.get('X-Odysseus-Run-Id');
      if (run) { this.runId = run; localStorage.setItem(this.runKey, run); }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      for (;;) {
        const {value, done} = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, {stream: true});
        let at;
        while ((at = buffer.indexOf('\n\n')) >= 0) {
          const frame = buffer.slice(0, at);
          buffer = buffer.slice(at + 2);
          for (const line of frame.split('\n')) {
            if (!line.startsWith('data:')) continue;
            const data = line.slice(5).trim();
            if (data === '[DONE]') { localStorage.removeItem(this.runKey); continue; }
            const event = JSON.parse(data);
            if (event.type === 'turn_end') { detail = event; continue; }
            this.dispatchEvent(new CustomEvent(event.type === 'error' ? 'faustus:error' : 'faustus:event', {detail: event}));
            if (typeof event.delta === 'string') this.output.append(event.delta);
          }
        }
      }
    } catch (error) {
      if (error.name !== 'AbortError') this.dataset.failure = String(error.message || error);
    } finally {
      this.dataset.state = 'idle';
      this.dataset.ended = String(Number(this.dataset.ended || 0) + 1);
      this.dispatchEvent(new CustomEvent('faustus:turn-end', {detail}));
    }
  }
  async stop() {
    const response = await this.fetch(this.server + '/api/chat/stop/' + encodeURIComponent(this.session), {
      method: 'POST', headers: {'X-Odysseus-Run-Id': this.runId || ''},
    });
    this.dataset.stopped = String(response.ok && (await response.json()).stopped === true);
  }
  async loadHistory() {
    const run = this.session && localStorage.getItem(this.runKey);
    if (!run) return;
    this.runId = run;
    void this.run(signal => this.fetch(this.server + '/api/chat/resume/' + encodeURIComponent(this.session), {
      signal, headers: {'X-Odysseus-Run-Id': run},
    }));
  }
});
"""

# Records, inside the preview frame, the assistant's cursor and where the bridge would put it on its target (the
# element whose source attribute the canvas named), on every change.
CURSOR_RECORDER = r"""
if (window.top !== window) {
  window.__cursorLog = [];
  let sources = [];
  const atSource = () => sources.map(source => document.querySelector('[data-vsrc="' + CSS.escape(source) + '"]')).find(Boolean) || null;
  let first = null;
  addEventListener('message', event => {
    if (event.data?.type !== 'canvas/presence') return;
    sources = event.data.target?.sources || [event.data.target?.vsrc].filter(Boolean);
    first = atSource();
  });
  // The bridge's pointer rule for a target rectangle.
  const point = rect => {
    const clamp = (v, lo, hi) => Math.max(lo, Math.min(v, hi));
    const x = clamp((rect.left + rect.right) / 2, 4, innerWidth - 34);
    const y = clamp((rect.top + rect.bottom) / 2 - 9, 4, innerHeight - 38);
    const fitsRight = rect.right >= 0 && rect.right + 34 <= innerWidth;
    if (fitsRight && rect.right - rect.left < innerWidth / 2) return [rect.right + 4, y];
    if (rect.left >= 36 && rect.left < innerWidth) return [rect.left - 32, y];
    if (fitsRight) return [rect.right + 4, y];
    if (rect.top >= 40 && rect.top < innerHeight) return [x, rect.top - 36];
    if (rect.bottom >= 0 && rect.bottom + 38 <= innerHeight) return [x, rect.bottom + 4];
    return [x, y];
  };
  let last = '';
  setInterval(() => {
    const node = document.querySelector('[data-hoard-dock-layer]')?.shadowRoot?.querySelector('.cursor[data-actor="assistant"]');
    if (!node) return;
    node.__e2e ??= Math.random().toString(36).slice(2);
    const match = /translate\(([-\d.]+)px,\s*([-\d.]+)px\)/.exec(node.style.transform || '');
    const row = {
      node: node.__e2e, name: node.querySelector('.name span')?.textContent, opacity: node.style.opacity,
      x: match ? Math.round(+match[1]) : null, y: match ? Math.round(+match[2]) : null,
      revision: document.querySelector('meta[name="vitruvius-preview-revision"]')?.content,
      // The element the presence named, still in the page or not, and the element at that source position now.
      first: first?.tagName || null, firstConnected: Boolean(first?.isConnected),
      source: atSource()?.getAttribute('data-vsrc') || null,
      expected: atSource() ? point(atSource().getBoundingClientRect()).map(Math.round) : null,
    };
    const key = JSON.stringify(row);
    if (key !== last) { last = key; window.__cursorLog.push({...row, t: Date.now()}); }
  }, 30);
}
"""


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def call(url, *, method="GET", body=None, headers=None, timeout=60):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/json", "X-Hoard-Request": "1", **(headers or {})})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read() or b"null")


class Assistant:
    """One simulated assistant endpoint (and, for the placed one, the Hub's placement)."""

    def __init__(self, name, world):
        self.name, self.world = name, world
        self.available = True
        self.requests = []
        handler = self._handler()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.server.daemon_threads = True
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def chat_requests(self):
        return [(method, path) for method, path, _ in self.requests if "/api/chat" in path]

    def _handler(self):
        owner = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"

            def log_message(self, *args):
                pass

            def reply(self, status, payload, content_type="application/json"):
                body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def body(self):
                length = int(self.headers.get("Content-Length") or 0)
                return json.loads(self.rfile.read(length) or b"null") if length else None

            def do_GET(self):
                owner.requests.append(("GET", self.path, self.headers.get("X-Odysseus-Run-Id")))
                if self.path == "/api/placement":
                    return self.reply(200, owner.world.placement())
                if self.headers.get("Authorization") != "Bearer " + TOKEN:
                    return self.reply(401, {"error": "token"})
                if self.path == "/api/hoard-copilot/capabilities":
                    return self.reply(200 if owner.available else 503, {"contract_version": "1.0"})
                if self.path == "/api/hoard-copilot/panel.js":
                    return self.reply(200, PANEL_JS.encode(), "application/javascript")
                if self.path.startswith("/api/hoard-copilot/conversations/"):
                    return self.reply(200, {"session_id": SESSION, "name": "Registro"})
                if self.path == "/api/chat/resume/" + SESSION:
                    return owner.world.resume(owner, self)
                return self.reply(404, {"error": "unknown"})

            def do_POST(self):
                owner.requests.append(("POST", self.path, self.headers.get("X-Odysseus-Run-Id")))
                if self.headers.get("Authorization") != "Bearer " + TOKEN:
                    return self.reply(401, {"error": "token"})
                if self.path == "/api/chat_stream":
                    return owner.world.turn(owner, self, self.body())
                if self.path == "/api/chat/stop/" + SESSION:
                    stopped = owner.world.stop(self.headers.get("X-Odysseus-Run-Id"))
                    return self.reply(200, {"stopped": stopped})
                return self.reply(404, {"error": "unknown"})

        return Handler


class World:
    """The simulated assistant's runs: an edit turn that removes a form control and a long turn to stop."""

    def __init__(self, app_url, token_file):
        self.app_url, self.token_file = app_url, token_file
        self.spark = None
        self.stopped = threading.Event()
        self.long_run = None
        self.edit = {}

    def placement(self):
        return {"location": "sparks", "node": "Spark 3", "urls": {"faustus": self.spark.url}, "job": {"running": False}}

    @staticmethod
    def start_stream(handler, run):
        handler.send_response(200)
        handler.send_header("Content-Type", "text/event-stream")
        handler.send_header("Cache-Control", "no-cache")
        handler.send_header("X-Odysseus-Run-Id", run)
        handler.end_headers()

    @staticmethod
    def emit(handler, event):
        payload = event if isinstance(event, str) else json.dumps(event, ensure_ascii=False)
        handler.wfile.write(("data: " + payload + "\n\n").encode())
        handler.wfile.flush()

    def turn(self, endpoint, handler, body):
        message = body.get("message")
        project = body["context"]["project"]["external_project_id"]
        if message == EDIT_REQUEST:
            self.start_stream(handler, "run-edit")
            self.emit(handler, {"type": "panel_tools", "edit_tools": True, "reason": "ok", "candidates": 1})
            tool = "mcp__vitruvius__app_project_patch"
            self.emit(handler, {"type": "tool_start", "tool": tool, "call_id": "call-edit"})
            current = call(f"{self.app_url}/design/api/app-projects/{project}")
            token = Path(self.token_file).read_text(encoding="utf-8").strip()
            receipt = call(self.app_url + "/api/agent/call", method="POST", headers={"Authorization": "Bearer " + token},
                           body={"name": "app_project_patch", "arguments": {
                               "id": project, "expected_revision": current["revision"], "file": FILE,
                               "old": PHONE + "\n", "new": "", "remove_controls": [{"file": FILE, "form": "signup", "control": "phone"}],
                               "actor": ACTOR, "lang": "es"}})
            self.edit.update(receipt=receipt, endpoint=endpoint.name)
            self.emit(handler, {"type": "tool_output", "tool": tool, "call_id": "call-edit", "exit_code": 0,
                                "output": json.dumps(receipt)})
            self.emit(handler, {"type": "delta", "delta": "He quitado el campo de teléfono."})
            self.emit(handler, "[DONE]")
            return
        assert message == LONG_REQUEST, message
        self.long_run = {"endpoint": endpoint.name, "project": project}
        self.start_stream(handler, "run-long")
        self.emit(handler, {"type": "tool_start", "tool": "mcp__vitruvius__app_project_get", "call_id": "call-read"})
        self.hold(handler)

    def resume(self, endpoint, handler):
        if not self.long_run:
            return handler.reply(404, {"error": "no run"})
        self.long_run["resumed_on"] = endpoint.name
        self.start_stream(handler, "run-long")
        self.emit(handler, {"type": "delta", "delta": "Sigo revisando."})
        self.hold(handler)

    def hold(self, handler):
        """Keep the run open until it is stopped; a browser that leaves closes only this connection."""
        deadline = time.monotonic() + 90
        try:
            while not self.stopped.wait(0.3):
                if time.monotonic() > deadline:
                    return
                handler.wfile.write(b": keep-alive\n\n")
                handler.wfile.flush()
            self.emit(handler, {"type": "turn_end", "reason": "cancelled"})
            self.emit(handler, "[DONE]")
        except OSError:
            return

    def stop(self, run):
        if run != "run-long" or not self.long_run:
            return False
        self.stopped.set()
        return True


@pytest.fixture
def instance(tmp_path):
    base = Path(os.environ.get("VITRUVIUS_E2E_DIR") or tmp_path)
    data = base / "data"
    (data).mkdir(parents=True, exist_ok=True)
    # The design module on from the first start: no first-run library preparation.
    (data / "software-modules.json").write_text(json.dumps({"version": 1, "modules": {
        "design": {"enabled": True, "automatic": False}}}), encoding="utf-8")
    port = free_port()
    app_url = f"http://127.0.0.1:{port}"
    world = World(app_url, data / "mcp-token")
    pc, spark = Assistant("pc", world), Assistant("spark", world)
    world.spark = spark
    env = {key: value for key, value in os.environ.items() if not key.startswith(("HOARD_", "VITRUVIUS_"))}
    env.update(PORT_STRICT="1", HOARD_COPILOT="1", VITRUVIUS_FAUSTUS_URL=pc.url, HOARD_FAUSTUS_TOKEN=TOKEN,
               HOARD_HUB_URL=spark.url, HOARD_GPU_LEASE="0", VITRUVIUS_AUTOSTART="0", VITRUVIUS_EMBED="none",
               VITRUVIUS_EMBED_AUTO="0", PYTHONIOENCODING="utf-8")
    log = (base / "app.log").open("wb")
    process = subprocess.Popen([sys.executable, "-m", "vitruvius_hoard", "--port", str(port), "--data-dir", str(data),
                                "--no-browser"], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        deadline = time.monotonic() + 90
        while True:
            try:
                call(app_url + "/design/api/app-projects", timeout=5)
                break
            except (urllib.error.URLError, OSError, ValueError):
                if process.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("the app did not start: " + (base / "app.log").read_text(errors="replace")[-3000:])
                time.sleep(0.5)
        yield {"url": app_url, "world": world, "pc": pc, "spark": spark, "data": data, "base": base}
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        else:
            process.kill()
        process.wait(timeout=30)
        log.close()
        pc.close()
        spark.close()


@pytest.mark.parametrize("width,lang", [(1440, "en"), (390, "es")])
def test_local_image_frame_cancel_save_and_undo(instance, width, lang):
    from playwright.sync_api import expect, sync_playwright

    def label(es, en):
        return es if lang == "es" else en

    url = instance["url"]
    api = url + "/design/api/app-projects"
    project = call(api, method="POST", body={"name": "Print gallery", "template": "static-page",
        "lang": lang, "files": {FILE: '<main><img id="print" src="/assets/art.svg" width="220" height="144" alt="Proof"></main>',
            "assets/art.svg": '<svg xmlns="http://www.w3.org/2000/svg" width="240" height="120"><rect width="240" height="120" fill="navy"/></svg>'}})
    route = api + "/" + project["id"]
    call(route + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 900}, locale=lang)
            page.set_default_timeout(10000)
            page.goto(url + "/design/#/canvas/" + project["id"])
            if width == 390:  # a wider window opens in Select with the panel beside the page
                page.get_by_role("button", name="Inspector", exact=True).click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            art = frame.locator("#print")
            art.click()
            page.get_by_role("button", name=label("Imagen y encuadre", "Image and framing")).click()
            panel = page.locator(".image-editor")
            expect(panel.get_by_role("textbox")).to_have_value("Proof")
            panel.get_by_role("combobox", name=label("Ajuste", "Fit"), exact=True).select_option("cover")
            expect(panel.locator(".image-position img")).to_be_visible()
            panel.get_by_role("slider", name="Horizontal").press("End")
            expect(art).to_have_css("object-position", "100% 50%")
            panel.get_by_role("button", name=label("Cancelar", "Cancel")).click()
            expect(art).to_have_css("object-position", "50% 50%")
            expect(art).to_have_css("object-fit", "fill")
            assert call(route)["revision"] == project["revision"]
            upload = panel.locator("input[type=file]")
            upload.set_input_files({"name": "invalid.png", "mimeType": "image/png", "buffer": b"invalid"})
            expect(panel.get_by_role("alert")).to_be_visible()
            upload.set_input_files(ROOT / "client" / "public" / "icon-192.png")
            apply = panel.get_by_role("button", name=label("Aplicar imagen", "Apply image"))
            expect(panel.get_by_role("textbox")).to_have_value("")
            expect(apply).to_be_disabled()
            panel.get_by_role("textbox").fill('Logo & "key"')
            panel.get_by_role("combobox", name=label("Proporción", "Aspect ratio"), exact=True).select_option("16/9")
            panel.get_by_role("slider", name="Vertical").press("Home")
            expect(art).to_have_css("aspect-ratio", "16 / 9")
            assert panel.evaluate("e => e.scrollWidth <= e.clientWidth")
            apply.click()
            expect(art).to_have_attribute("alt", 'Logo & "key"', timeout=15000)
            expect(art).to_have_css("object-position", "50% 0%")
            assert art.evaluate("e => e.src.startsWith('data:image/png;base64,') && e.naturalWidth===192")
            assert len(call(route)["revisions"]) == 2
            page.get_by_role("button", name=label("Deshacer", "Undo"), exact=True).click()
            expect(art).to_have_attribute("alt", "Proof", timeout=15000)
            expect(art).to_have_attribute("src", "/assets/art.svg")
            assert call(route)["revision"] == project["revision"]
        finally:
            browser.close()


def test_canvas_text_edit_undo_redo_keeps_project_actions(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    html = ('<main style="padding:60px"><button id="route">Mirador Alto</button><output id="selected"></output>'
            '<script>const route = document.querySelector("#route"); let clicks = 0;'
            'route.onclick = () => document.querySelector("#selected").textContent = '
            'route.textContent + " " + ++clicks;</script></main>')
    project = call(api, method="POST", body={"name": "Routes", "template": "static-page", "files": {FILE: html}})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 940}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Navigate", exact=True).click()
            route = frame.locator("#route")
            output = frame.locator("#selected")

            def click_action(name):
                page.get_by_role("button", name=name, exact=True).click()

            route.click()
            expect(output).to_have_text("Mirador Alto 1")
            click_action("Select")
            box = route.bounding_box()
            page.mouse.dblclick(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            expect(frame.locator("input:visible, textarea:visible")).to_have_value("Mirador Alto")
            page.keyboard.press("Control+a")
            page.keyboard.insert_text("El Molino")
            page.keyboard.press("Enter")
            expect(route).to_have_text("El Molino", timeout=25000)
            click_action("Navigate")
            for action, label, count in [(None, "El Molino", 2), ("Undo", "Mirador Alto", 3), ("Redo", "El Molino", 4)]:
                if action:
                    click_action(action)
                expect(route).to_have_text(label, timeout=25000)
                route.click()
                expect(output).to_have_text(f"{label} {count}")
                assert call(path)["files"][FILE] == html.replace("Mirador Alto", label)
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})


@pytest.mark.parametrize("touch", [False, True])
def test_style_brush_previews_a_snapshot_and_pastes_once_across_targets(instance, touch):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    html = """<style>
main { padding:24px; display:grid; gap:28px; justify-items:start }
button { width:164px; color:navy; background:white; padding:6px; border:1px solid; font:16px/1.5 Arial }
#lake { width:190px; color:#fef4bd; background:#0b4e45; padding:12px 20px;
        border:2px solid #22867c; border-radius:24px; box-shadow:0 3px 4px #130a0633;
        font:italic 700 18px/22px Georgia; letter-spacing:1px }
</style>
<main><button id="lake">Lake</button>
<button id="coast">Coast</button>
<button id="hill">Hill</button>
<output></output></main>
<script>document.querySelector("#hill").onclick=()=>document.querySelector("output").textContent="Booked"</script>"""
    if touch:
        html = html.replace("</style>", "#hill { color: navy !important }\n</style>")
    project = call(api, method="POST", body={"name": "Tours", "template": "static-page", "files": {FILE: html}})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390 if touch else 1440, "height": 900}, has_touch=touch,
                                    locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            coast, hill = frame.locator("#coast"), frame.locator("#hill")

            def button(label):
                return page.get_by_role("button", name=label, exact=True)

            def select_piece(name, add=False):
                if touch:
                    page.get_by_role("tab", name="Elements").tap()
                    layers = page.locator(".canvas-layer-list")
                    if add:
                        page.get_by_role("checkbox", name="Select multiple layers").check()
                    layers.get_by_role("button", name=name, exact=True).tap()
                    page.get_by_role("tab", name="Design").tap()
                else:
                    frame.locator("#" + name.lower()).click(modifiers=["Shift"] if add else [])

            button("Inspector" if touch else "Select").click()
            select_piece("Lake")
            button("Copy style").click()
            brush = page.get_by_role("group", name="Style brush")
            expect(brush).to_contain_text("Lake")
            select_piece("Coast")
            brush.get_by_label("Type", exact=True).check()
            select_piece("Hill", add=True)
            if touch:
                expect(brush.get_by_role("status")).to_contain_text("!important. Uncheck Colors")
                expect(button("Hold to preview")).to_have_count(0)
                expect(button("Paste style × 2")).to_have_count(0)
                brush.get_by_label("Colors", exact=True).uncheck()
            expect(brush.get_by_role("status")).to_contain_text("0/2")
            trial = button("Hold to preview")
            trial.focus()
            page.keyboard.down("Space")
            overlay = frame.locator("vitruvius-inspector-layer[data-vitruvius-inspector-layer]")
            expect(overlay).to_have_css("display", "none")
            for target in (coast, hill):
                ink = "rgb(0, 0, 128)" if touch else "rgb(254, 244, 189)"
                surface = "rgb(255, 255, 255)" if touch else "rgb(11, 78, 69)"
                expect(target).to_have_css("color", ink)
                expect(target).to_have_css("background-color", surface)
                expect(target).to_have_css("font-style", "italic")
                expect(target).to_have_css("padding", "6px")
                expect(target).to_have_css("width", "164px")
            page.keyboard.up("Space")
            expect(overlay).to_have_css("display", "block")
            expect(coast).to_have_css("background-color", "rgb(255, 255, 255)")
            expect(hill).to_have_css("font-style", "normal")
            assert call(path)["revision"] == project["revision"]
            brush.get_by_label("Type", exact=True).uncheck()
            button("Paste style × 2").click()
            for target in (coast, hill):
                expect(target).to_have_attribute("style", re.compile("border-radius:24px"), timeout=20000)
                expect(target).to_have_css("background-color", surface)
                expect(target).to_have_css("color", ink)
                expect(target).to_have_css("font-style", "normal")
                expect(target).to_have_css("padding", "6px")
            assert [step["action"] for step in call(path)["history"]].count("edit") == 1
            expect(brush.get_by_role("status")).to_contain_text("2/2")
            button("Discard").click()
            expect(brush).to_be_hidden()
            if not touch:
                button("Navigate").click()
                hill.click()
                expect(frame.locator("output")).to_have_text("Booked")
                button("Undo").click()
                expect(hill).to_have_css("background-color", "rgb(255, 255, 255)", timeout=20000)
                assert call(path)["files"][FILE] == html
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})


def test_canvas_keeps_project_pins_separate_from_comment_pins(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    # The project's map marker and the first comment deliberately share both the ID and the container name.
    html = ('<main id="pins" style="padding:60px"><button type="button" data-pin="c1">'
            '<span id="distance">4,2 km</span></button>'
            '<details><summary data-pin="c1">Route</summary><p>Riverside</p></details></main>')
    project = call(api, method="POST", body={"name": "Route map", "template": "static-page", "files": {FILE: html}})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 940}, locale="en-GB")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            distance = frame.locator("#distance")
            expect(distance).to_have_text("4,2 km", timeout=25000)
            page.get_by_role("button", name="Select", exact=True).click()
            box = distance.bounding_box()
            page.mouse.dblclick(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            assert not errors
            expect(frame.locator("input:visible, textarea:visible")).to_have_value("4,2 km")
            page.keyboard.press("Control+a")
            page.keyboard.insert_text("4,8 km")
            page.keyboard.press("Enter")
            expect(distance).to_have_text("4,8 km", timeout=25000)
            assert call(path)["files"][FILE] == html.replace("4,2 km", "4,8 km")
            page.get_by_role("button", name="Undo", exact=True).click()
            expect(distance).to_have_text("4,2 km", timeout=25000)
            assert call(path)["revision"] == project["revision"]

            page.get_by_role("button", name="Comment", exact=True).click()
            distance.click()
            page.locator("textarea[name=note]").fill("Check this route")
            page.get_by_role("button", name="Save comment").click()
            pin = frame.locator("vitruvius-inspector-layer button[data-pin=c1]")
            pin.click()
            expect(page.locator("#preview-comment-c1")).to_be_focused()
            page.get_by_role("button", name="Navigate", exact=True).click()
            frame.locator("summary").click()
            expect(frame.locator("details p")).to_be_visible()
            assert not errors
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})


def test_gallery_veredas_edit_distance_and_take_an_itinerary(instance, tmp_path):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 920}, locale="en-GB", reduced_motion="reduce")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(instance["url"] + "/design/#/canvas?new=1")
            page.get_by_label("Find templates").fill("veredas")
            page.locator(".template-choice").filter(has_text="Veredas").first.click()
            page.get_by_role("button", name="Create and open canvas").click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            distance = frame.locator(".distance").first
            expect(distance).to_have_text("4,2 km", timeout=35000)
            assert frame.locator(".sheet img").evaluate("img => img.naturalWidth === 860")

            def edit_distance(old, new):
                page.get_by_role("button", name="Select", exact=True).click()
                distance.scroll_into_view_if_needed()
                box = distance.bounding_box()
                page.mouse.dblclick(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                expect(frame.locator("input:not([type=range]):visible, textarea:visible")).to_have_value(old)
                page.keyboard.press("Control+a")
                page.keyboard.insert_text(new)
                page.keyboard.press("Enter")
                expect(distance).to_have_text(new, timeout=25000)
                page.get_by_role("button", name="Navigate", exact=True).click()

            edit_distance("4,2 km", "4,8 km")
            scrub = frame.locator("[data-profile=north] input[type=range]")
            expect(scrub).to_have_attribute("aria-valuetext", "1,20 km · 917 m")
            marker = frame.locator("#position")
            start = marker.get_attribute("style")
            scrub.press("End")
            expect(scrub).to_have_attribute("aria-valuetext", "4,80 km · 820 m")
            assert marker.get_attribute("style") != start
            scrub.press("Home")
            expect(scrub).to_have_attribute("aria-valuetext", "0,00 km · 820 m")
            frame.locator("#zoom").click()
            frame.locator(".route").nth(1).click()
            expect(frame.locator(".pin.east")).to_be_visible()
            expect(frame.locator("#map-selection")).to_have_text("La Acequia")
            frame.locator("#add").click()
            expect(frame.locator("#total")).to_contain_text("3,1 km")
            frame.locator("#close").click()
            frame.locator("#zoom").click()
            frame.locator(".pin.north").click()
            expect(frame.locator(".route").first).to_have_attribute("aria-pressed", "true")
            expect(frame.locator("[data-profile=north]")).to_be_visible()
            frame.locator("#add").click()
            expect(frame.locator("#total")).to_have_text("7,9 km · 2 h 30 min · +314 m")
            frame.locator("#saved button").first.click()
            expect(frame.locator("#total")).to_contain_text("4,8 km")
            frame.locator("#restore").click()
            with page.expect_download() as save:
                frame.locator("#download").click()
            save.value.save_as(tmp_path / "itinerario.txt")
            text = (tmp_path / "itinerario.txt").read_text(encoding="utf-8")
            assert text.index("La Acequia") < text.index("Mirador Alto")
            assert "Total 7,9 km · 2 h 30 min · +314 m" in text
            frame.locator("#close").click()
            page.get_by_role("button", name="Undo", exact=True).click()
            expect(distance).to_have_text("4,2 km", timeout=25000)
            frame.locator("#notebook").click()
            expect(frame.locator("#total")).to_contain_text("7,3 km")
            frame.locator("#close").click()
            edit_distance("4,2 km", "Por medir")
            frame.locator("#notebook").click()
            expect(frame.locator("#download")).to_be_disabled()
            expect(frame.locator("#total")).to_have_text("—")
            frame.locator("#saved button").last.click()
            expect(frame.locator("#download")).to_be_enabled()
            assert not errors
        finally:
            browser.close()


def test_gallery_oficio_edit_price_basket_and_download(instance, tmp_path):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(instance["url"] + "/design/#/canvas?new=1")
            page.get_by_label("Find templates").fill("oficio")
            page.locator(".template-choice").filter(has_text="Oficio").first.click()
            page.get_by_role("button", name="Create and open canvas").click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            cup = frame.locator('[data-piece="cal"]')
            price = cup.locator(".price")
            expect(price).to_have_text("22 €", timeout=35000)
            assert frame.locator("img").evaluate_all("""async imgs => {
              await Promise.all(imgs.map(img => img.decode()));
              return imgs.length === 4 && imgs.every(img => img.naturalWidth);
            }""")

            def edit_price(old, new):
                page.get_by_role("button", name="Select", exact=True).click()
                # A retained selection can put an editor handle over this short span.
                price.scroll_into_view_if_needed()
                box = price.bounding_box()
                page.mouse.dblclick(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                expect(frame.locator("input:visible, textarea:visible")).to_have_value(old)
                page.keyboard.press("Control+a")
                page.keyboard.insert_text(new)
                page.keyboard.press("Enter")
                expect(price).to_have_text(new, timeout=25000)
                page.get_by_role("button", name="Navigate", exact=True).click()

            edit_price("22 €", "21,35 €")
            frame.locator("#order").select_option("high")
            expect(frame.locator("article h3").first).to_have_text("Plato Arcilla")
            cup.locator(".view").click()
            expect(frame.locator("#detail .cost")).to_have_text("21,35 €")
            frame.locator("#detail .add").click()
            frame.locator(".plus").click()
            expect(frame.locator("#total")).to_have_text("42,70 €")
            frame.locator(".more").click()
            frame.locator('[data-piece="arcilla"] .add').click()
            expect(frame.locator("#total")).to_have_text("80,70 €")
            frame.locator('[data-line="cal"] .remove').click()
            expect(frame.locator("#total")).to_have_text("38,00 €")
            frame.locator("#recover").click()
            expect(frame.locator("#cart")).to_have_text("Cesta (3)")
            expect(frame.locator("#items strong")).to_have_text(["Taza Cal", "Plato Arcilla"])
            with page.expect_download() as save:
                frame.locator("#download").click()
            save.value.save_as(tmp_path / "cesta.txt")
            summary = (tmp_path / "cesta.txt").read_text(encoding="utf-8")
            assert "2 × Taza Cal · 21,35 € = 42,70 €" in summary and "Total 80,70 €" in summary
            frame.locator(".more").click()
            page.get_by_role("button", name="Undo", exact=True).click()
            expect(price).to_have_text("22 €", timeout=25000)
            frame.locator("#basket").click()
            expect(frame.locator("#total")).to_have_text("82,00 €")
            frame.locator(".more").click()
            edit_price("22 €", "Por confirmar")
            expect(cup.locator(".add")).to_be_disabled()
            frame.locator("#basket").click()
            expect(frame.locator("#total")).to_have_text("—")
            expect(frame.locator("#download")).to_be_disabled()
            frame.locator('[data-line="cal"] .remove').click()
            expect(frame.locator("#total")).to_have_text("38,00 €")
            expect(frame.locator("#download")).to_be_enabled()
        finally:
            browser.close()


def test_gallery_compare_festival_create_and_plan(instance, tmp_path):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    before = call(api)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas?new=1")
            page.get_by_label("Find templates").fill("fase")
            page.locator(".template-choice").filter(has_text="Fase").first.click()
            compare = page.get_by_role("button", name="Compare styles")
            compare.click()
            dialog = page.get_by_role("dialog", name="Compare styles")
            dialog.get_by_label("Style B").select_option("nocturne")
            use = dialog.get_by_role("button", name="Use B, Nocturno")
            expect(use).to_be_enabled(timeout=65000)
            expect(dialog.locator("img")).to_have_count(2)
            page.keyboard.press("Escape")
            style = page.get_by_role("combobox", name="Template style", exact=True)
            expect(style).to_have_value("original")
            page.set_viewport_size({"width": 390, "height": 844})
            compare.click()
            dialog.get_by_role("button", name="Mobile").click()
            dialog.get_by_role("button", name="B, Nocturno", exact=True).click()
            expect(use).to_be_enabled(timeout=65000)
            assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
            assert "width=390" in dialog.locator("img:visible").get_attribute("src")
            use.click()
            expect(style).to_have_value("nocturne")
            assert call(api) == before
            page.set_viewport_size({"width": 1366, "height": 900})
            page.get_by_role("button", name="Create and open canvas").click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Navigate", exact=True).click()
            title = frame.locator("h1")
            expect(title).to_have_text("Fase", timeout=35000)
            expect(frame.locator("body")).to_have_css("background-color", "rgb(14, 7, 10)")
            assert frame.locator(".poster img").evaluate("img => img.naturalWidth > 0")
            frame.locator("#set-1-2 button").click()
            frame.locator("#set-1-1 button").click()
            frame.get_by_role("button", name="Mi ruta").click()
            expect(frame.locator("article:visible")).to_have_count(2)
            expect(frame.locator(".clash:visible")).to_have_count(2)
            with page.expect_download() as save:
                frame.locator("#download").click()
            save.value.save_as(tmp_path / "route.txt")
            route = (tmp_path / "route.txt").read_text(encoding="utf-8")
            assert route.index("18:30") < route.index("19:15") and "Isla Norte" not in route
            frame.locator("#set-1-1 button").click()
            expect(frame.locator(".clash:visible")).to_have_count(0)
            frame.locator("#set-1-2 button").click()
            expect(frame.locator("#download")).to_be_disabled()
            expect(frame.locator("#status")).to_contain_text("vacía")
            frame.get_by_role("button", name="Sábado").click()
            expect(frame.locator("article:visible")).to_have_count(4)
            page.get_by_role("button", name="Select", exact=True).click()
            title.dblclick(position={"x": 30, "y": 45})
            expect(frame.locator("input:visible, textarea:visible")).to_have_value("Fase")
            page.keyboard.press("Control+a")
            page.keyboard.insert_text("Órbita")
            page.keyboard.press("Enter")
            expect(title).to_have_text("Órbita", timeout=25000)
            page.get_by_role("button", name="Undo", exact=True).click()
            expect(title).to_have_text("Fase", timeout=25000)
        finally:
            browser.close()


@pytest.mark.parametrize("locale", ["es-ES", "en-GB"])
def test_gallery_confirmation_keeps_template_and_action_visible(instance, locale):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 320, "height": 740}, locale=locale)
            page.goto(instance["url"] + "/design/#/canvas?new=1")
            page.get_by_role("searchbox").first.fill("Punto de Entrega")
            page.locator(".template-choice").filter(has_text="Punto de Entrega").first.click()
            bar = page.locator(".canvas-start-confirm")
            expect(bar.locator("strong")).to_have_text("Punto de Entrega")
            for width in (320, 390, 768, 1366):
                page.set_viewport_size({"width": width, "height": 740})
                expect(bar.get_by_role("button")).to_be_in_viewport(ratio=1)
                assert bar.evaluate("""bar => [bar, ...bar.children].every(node => {
                    const r = node.getBoundingClientRect();
                    return node.scrollWidth <= node.clientWidth && r.left >= 0 && r.right <= innerWidth &&
                        r.top >= 0 && r.bottom <= innerHeight;
                })""")
        finally:
            browser.close()


def test_gallery_keeps_applied_styles_across_searches_and_drops_pending_requests(instance):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        try:
            page = browser.new_page(viewport={"width": 390, "height": 900}, locale="en-GB")
            page.goto(instance["url"] + "/design/#/canvas?new=1")
            query = page.get_by_label("Find templates")
            style = page.get_by_role("combobox", name="Template style", exact=True)
            colour = page.get_by_label("Hex colour")
            create = page.get_by_role("button", name="Create and open canvas")

            def pick(name, expected):
                query.fill(name)
                tile = page.locator(".template-choice").filter(has_text=name).first
                expect(tile.locator("source")).to_have_attribute("srcset", re.compile("style=" + expected))
                expect(tile.locator("img")).to_have_attribute("src", re.compile("style=" + expected))
                tile.click()
                expect(colour).to_be_visible()
                expect(style).to_have_value(expected)

            grid = page.locator(".template-choices")
            tiles = grid.locator(".template-choice")
            expect(tiles.nth(1)).to_be_visible()
            assert tiles.first.bounding_box()["width"] <= grid.bounding_box()["width"] / 2
            pick("Platea", "original")
            expect(tiles).to_have_count(1)
            assert tiles.first.bounding_box()["width"] == grid.bounding_box()["width"]
            page.set_viewport_size({"width": 760, "height": 900})
            assert tiles.first.bounding_box()["width"] == grid.bounding_box()["width"]
            assert tiles.first.locator("img").bounding_box()["width"] < tiles.first.bounding_box()["width"] / 2
            page.set_viewport_size({"width": 390, "height": 900})
            query.clear()
            expect(tiles.nth(1)).to_be_visible()
            assert tiles.first.bounding_box()["width"] <= grid.bounding_box()["width"] / 2
            colour.fill("#e83")
            colour.press("Enter")
            expect(style).to_have_value("color-ee8833-dark")
            pick("Pulso", "original")
            style.select_option("workshop")
            pick("Platea", "color-ee8833-dark")
            expect(colour).to_have_value("#ee8833")

            held = []
            page.route("**/app-template-catalog/platea?color=%23aabbcc", lambda r: held.append(r), times=1)
            colour.fill("#abc")
            with page.expect_request(lambda r: "color=%23aabbcc" in r.url):
                colour.press("Enter")
            expect(create).to_be_disabled()
            pick("Pulso", "workshop")
            pick("Platea", "color-ee8833-dark")
            expect(create).to_be_enabled()
            with page.expect_response(lambda r: "color=%23aabbcc" in r.url):
                held[0].continue_()
            expect(colour).to_have_value("#ee8833")
            expect(style).to_have_value("color-ee8833-dark")
            page.set_viewport_size({"width": 1366, "height": 900})
            create.click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            expect(frame.locator("#total")).to_have_text("96 €", timeout=35000)
            expect(frame.locator("html")).to_have_css("--vt-primary", "#ee8833")
        finally:
            browser.close()


def test_gallery_filters_by_group_loads_continuously_and_opens_on_double_click(instance):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-GB")
            page.goto(instance["url"] + "/design/#/canvas?new=1")
            tiles = page.locator(".template-choice")
            groups = page.get_by_role("group", name="Categories").get_by_role("button")
            expect(tiles.first).to_be_visible()
            assert groups.count() > 3
            expect(groups.first).to_have_attribute("aria-pressed", "true")
            total = int(groups.first.locator("small").inner_text())
            assert total > 24
            expect(tiles).to_have_count(24)
            page.get_by_role("button", name="Show more").click()
            expect(tiles).to_have_count(min(48, total))
            shop = page.get_by_role("button", name=re.compile("^Shop"))
            count = int(shop.locator("small").inner_text())
            shop.click()
            expect(tiles).to_have_count(min(count, 24))
            page.get_by_role("button", name=re.compile("^All")).click()
            tile = tiles.filter(has_text="Pulso").first
            page.get_by_label("Find templates").fill("Pulso")
            tile.click()
            panel = page.get_by_role("complementary", name="Chosen template")
            expect(panel.get_by_role("combobox", name="Template style", exact=True)).to_be_visible()
            expect(page.get_by_role("button", name="Create and open canvas")).to_be_in_viewport(ratio=1)
            page.get_by_label("Find templates").fill("")
            shop.click()
            expect(panel.get_by_role("combobox", name="Template style", exact=True)).to_be_visible()
            page.get_by_role("button", name=re.compile("^All")).click()
            page.get_by_label("Find templates").fill("Pulso")
            expect(tiles).to_have_count(1)
            tiles.first.dblclick()
            page.wait_for_url(re.compile(r"#/canvas/[0-9a-f]+$"), timeout=35000)
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            expect(frame.locator("#count")).to_be_visible(timeout=35000)
        finally:
            browser.close()


def test_description_colours_and_manual_choice_survive_tile_switch(instance):
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        try:
            page = browser.new_page(viewport={"width": 390, "height": 920}, locale="en-GB")
            page.goto(instance["url"] + "/design/#/canvas?new=1")
            page.get_by_role("button", name="Describe what I want").click()
            field = page.get_by_role("textbox", name="Description")
            suggest = page.get_by_role("button", name="Choose from the description")
            create = page.get_by_role("button", name="Create and open canvas")
            style = page.get_by_role("combobox", name="Template style", exact=True)
            tiles = page.locator(".template-choice")
            chips = page.get_by_role("group", name="Colours from the description").get_by_role("button")
            field.fill("A drum machine in light mode with brand colour #69FbD3, without tables or dialogs")
            suggest.click()
            expect(style).to_have_value("color-69fbd3-light")
            expect(page.get_by_role("textbox", name="Hex colour")).to_have_value("#69fbd3")
            expect(tiles.first).to_contain_text("#007959")
            tile_image = tiles.first.locator("img")
            tile_image.scroll_into_view_if_needed()
            tile_image.evaluate("img => img.decode()")
            assert "color-69fbd3-light" in tile_image.evaluate("img => img.currentSrc")
            page.locator(".template-colour-sample").last.click()
            tiles.nth(1).click()
            tiles.first.click()
            expect(style).to_have_value("color-69fbd3-dark")
            expect(chips).to_have_count(1)
            expect(chips.first).to_have_attribute("aria-pressed", "true")

            field.fill("A drum machine in dark mode with brand colors #09f and #c21")
            expect(tiles).to_have_count(0)
            suggest.click()
            expect(style).to_have_value("nocturne")
            expect(chips).to_have_text(["#0099ff", "#cc2211"])
            held = []
            page.route("**/app-template-catalog/pulso?color=*", lambda route: held.append(route), times=1)
            chips.first.click()
            expect(create).to_be_disabled()
            style.select_option("workshop")
            held[0].continue_()
            expect(create).to_be_enabled()
            expect(style).to_have_value("workshop")
            chips.last.click()
            expect(style).to_have_value("color-cc2211-light")
            create.click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            expect(frame.locator("#count")).to_have_text("18 golpes", timeout=35000)
            expect(frame.locator("html")).to_have_css("--vt-primary", "#cc2211")
        finally:
            browser.close()


def test_comparing_brand_colours_keeps_drafts_out_of_project_and_ignores_late_results(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    before = call(url + "/design/api/app-projects")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas?new=1")
            page.get_by_role("button", name="Describe what I want").click()
            page.get_by_role("textbox", name="Description").fill(
                "A drum machine in dark mode with brand colors #09f and #c21")
            page.get_by_role("button", name="Choose from the description").click()
            style = page.get_by_role("combobox", name="Template style", exact=True)
            compare = page.get_by_role("button", name="Compare colours")
            dialog = page.get_by_role("dialog", name="Compare colours")
            held = []
            page.route("**/app-template-catalog/pulso?color=*&compare_color=*", lambda r: held.append(r), times=1)
            with page.expect_request(lambda r: "compare_color=" in r.url):
                compare.click()
            expect(dialog.get_by_label("Colour A")).to_have_value("#0099ff")
            other = dialog.get_by_label("Colour B")
            expect(other).to_have_value("#cc2211")
            other.fill("#09F")
            expect(dialog.get_by_role("status")).to_contain_text("two different")
            expect(dialog.locator(".template-pair")).to_have_count(0)
            other.fill("#69fbd3")
            use = dialog.get_by_role("button", name="Use B, Dark, #69fbd3")
            expect(use).to_be_enabled(timeout=65000)
            with page.expect_response(lambda r: "compare_color=%23cc2211" in r.url):
                held[0].continue_()
            expect(use).to_be_enabled()
            expect(dialog.locator(".template-accent-info").last).to_contain_text("#69fbd3")
            page.keyboard.press("Escape")
            expect(style).to_have_value("nocturne")
            expect(page.locator(".template-colour-sample")).to_have_count(0)
            page.set_viewport_size({"width": 320, "height": 844})
            compare.click()
            expect(other).to_have_value("#cc2211")
            dialog.get_by_role("button", name="Light", exact=True).click()
            dialog.get_by_role("button", name="Mobile").click()
            dialog.get_by_role("button", name="B, Light, #cc2211", exact=True).click()
            use = dialog.get_by_role("button", name="Use B, Light, #cc2211")
            expect(use).to_be_enabled(timeout=65000)
            assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
            expect(use).to_be_in_viewport(ratio=1)
            y = other.bounding_box()["y"]
            other.fill("#c2")
            expect(dialog.locator(".template-pair")).to_have_count(0)
            assert abs(other.bounding_box()["y"] - y) < 1
            other.fill("#c21")
            expect(use).to_be_enabled(timeout=65000)
            src = dialog.locator("img:visible").get_attribute("src")
            assert "width=390" in src and "style=color-cc2211-light" in src
            use.click()
            expect(style).to_have_value("color-cc2211-light")
            expect(page.get_by_role("textbox", name="Hex colour")).to_have_value("#cc2211")
            expect(page.locator(".template-colour-sample")).to_have_count(2)
            assert call(url + "/design/api/app-projects") == before
            page.get_by_role("button", name="Create and open canvas").click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            expect(frame.locator("#count")).to_have_text("18 golpes", timeout=35000)
            expect(frame.locator("html")).to_have_css("--vt-primary", "#cc2211")
        finally:
            browser.close()


def test_brand_colour_from_reference_compare_and_create(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    before = call(api)
    reference = call(url + "/design/api/references", method="POST",
                     body={"html": "<title>Ochre</title><style>body{background:#ff9900}</style>",
                           "video": False, "analyze": False})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas?new=1")
            page.get_by_label("Find templates").fill("fase")
            page.locator(".template-choice").filter(has_text="Fase").first.click()
            control = page.locator(".template-colour")
            field = control.get_by_label("Hex colour")
            apply = control.get_by_role("button", name="Use colour")
            style = page.get_by_role("combobox", name="Template style", exact=True)
            field.fill("abc;")
            expect(apply).to_be_disabled()
            expect(style).to_have_value("original")
            control.get_by_role("button", name="References", exact=True).click()
            control.get_by_label("Find references").fill("Ochre")
            control.get_by_role("button", name="Ochre").click()
            expect(field).to_have_value(reference["palette"][0].lower())
            swatch = control.get_by_role("button", name="#ff9900", exact=True)
            assert swatch.bounding_box()["height"] >= 32
            field.fill("abc")
            swatch.click()
            expect(field).to_have_value("#ff9900")
            apply.click()
            expect(style).to_have_value("color-ff9900-dark")
            control.get_by_role("button", name="Light, #ff9900").click()
            expect(style).to_have_value("color-ff9900-light")
            expect(control).to_contain_text("Adjusted accent")
            assert control.evaluate("e => e.scrollWidth <= e.clientWidth")
            page.get_by_role("button", name="Compare styles").click()
            dialog = page.get_by_role("dialog", name="Compare styles")
            expect(dialog.get_by_label("Style B")).to_have_value("color-ff9900-dark")
            dialog.get_by_role("button", name="Mobile").click()
            dialog.get_by_role("button", name="B, Dark, #ff9900", exact=True).click()
            use = dialog.get_by_role("button", name="Use B, Dark, #ff9900")
            expect(use).to_be_enabled(timeout=65000)
            assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
            use.click()
            expect(style).to_have_value("color-ff9900-dark")
            assert before == call(api)
            page.set_viewport_size({"width": 1366, "height": 900})
            field.fill("#abc")
            field.press("Enter")
            expect(style).to_have_value("color-aabbcc-dark")
            expect(style.locator("option[value='color-ff9900-light']")).to_have_count(0)
            page.get_by_role("button", name="Create and open canvas").click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            expect(frame.locator("h1")).to_have_text("Fase", timeout=35000)
            expect(frame.locator("html")).to_have_css("--vt-primary", "#aabbcc")
            assert frame.locator(".poster img").evaluate("img => img.naturalWidth > 0")
        finally:
            browser.close()


def test_cover_compare_create_edit_and_undo(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    before = call(api)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas?new=1")
            page.get_by_role("button", name="Illustrated cover").click()
            preview = page.frame_locator(".cover-frame iframe")
            expect(preview.locator("h1")).to_have_text("Low tide", timeout=15000)
            page.get_by_role("button", name="Compare another version").click()
            page.get_by_label("Landscape").select_option("peaks")
            page.get_by_label("Cover language").select_option("es")
            expect(preview.locator("h1")).to_have_text("Luz alpina")
            page.get_by_label("Variation").fill("0")
            expect(page.get_by_role("button", name="Create option B")).to_be_disabled()
            page.get_by_label("Variation").fill("36")
            page.get_by_label("Title", exact=True).fill("Nieve & sol")
            expect(preview.locator("main")).to_have_attribute("data-seed", "36")
            page.get_by_role("button", name="Option A", exact=True).click()
            expect(preview.locator("h1")).to_have_text("Low tide")
            page.get_by_role("button", name="Option B", exact=True).click()
            page.get_by_role("button", name="Mobile", exact=True).click()
            expect(preview.locator("h1")).to_have_text("Nieve & sol")
            assert preview.locator("img").evaluate("e => innerWidth === 390 && e.naturalWidth === 900")
            assert call(api) == before
            page.get_by_role("button", name="Create option B").click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Navigate", exact=True).click()
            title = frame.locator("h1")
            expect(title).to_have_text("Nieve & sol", timeout=25000)
            expect(frame.locator("main")).to_have_attribute("data-seed", "36")
            frame.locator("summary").click()
            expect(frame.locator("details p").first).to_be_visible()
            frame.locator("summary").click()
            page.get_by_role("button", name="Select", exact=True).click()
            title.dblclick(position={"x": 30, "y": 35})
            expect(frame.locator("input:visible, textarea:visible")).to_have_value("Nieve & sol")
            page.keyboard.press("Control+a")
            page.keyboard.insert_text("Deshielo")
            page.keyboard.press("Enter")
            expect(title).to_have_text("Deshielo", timeout=15000)
            page.get_by_role("button", name="Undo", exact=True).click()
            expect(title).to_have_text("Nieve & sol", timeout=15000)
        finally:
            browser.close()


def test_export_from_canvas_and_check_a_download_without_upload(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-projects", method="POST",
                   body={"name": "Field notes", "template": "static-page"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 320, "height": 740}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Project", exact=True).click()
            page.get_by_role("button", name="Export", exact=True).click()
            dialog = page.get_by_role("dialog", name="Export application")
            dialog.get_by_role("button", name="Export application").click()
            with page.expect_download() as grab:
                dialog.get_by_role("link", name="Download ZIP").click()
            path = instance["base"] / "delivery.zip"
            grab.value.save_as(path)
            dialog.get_by_role("button", name="Export again").click()
            expect(dialog).to_contain_text("Identical to the previous ZIP")
            local = dialog.locator("input[type=file]")
            local.set_input_files(path)
            expect(dialog).to_contain_text("matches byte for byte")
            damaged = bytearray(path.read_bytes())
            damaged[20] ^= 1
            local.set_input_files({"name": "damaged.zip", "mimeType": "application/zip", "buffer": bytes(damaged)})
            expect(dialog).to_contain_text("digest differs")
            assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth && e.getBoundingClientRect().right <= innerWidth")
            dialog.get_by_role("checkbox").check()
            expect(dialog.get_by_role("link", name="Download ZIP")).to_have_count(0)
            dialog.get_by_role("button", name="Close", exact=True).click()
            page.goto(url + "/design/#/projects/" + project["id"])
            page.get_by_role("tab", name="Export", exact=True).click()
            expect(page.locator(".project-export input[type=checkbox]")).not_to_be_checked()
            page.get_by_role("tab", name="Files", exact=True).click()
            page.get_by_label("Editable source", exact=True).fill("<h1>Draft</h1>")
            page.get_by_role("tab", name="Export", exact=True).click()
            expect(page.locator(".project-export")).to_contain_text("Unsaved edits")
        finally:
            browser.close()


def test_palette_rejects_an_overridden_root_in_the_live_preview(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    files = {"layout.html": ('<!doctype html><html style="--fg:#8199ab"><head>'
                             '<link rel="stylesheet" href="/assets/style.css"></head><body>{{content}}</body></html>'),
             "assets/style.css": ":root{--bg:#fcf5ee;--fg:#141414;--primary:#456b3d}body{color:var(--fg)}",
             FILE: "<h1>Lights</h1>"}
    project = call(api, method="POST", body={"name": "Lights", "template": "static-page", "files": files})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 875}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Palette", exact=True).click()
            panel = page.locator("#canvas-palette")
            panel.get_by_role("button", name="Civic").click()
            expect(panel.get_by_role("alert")).to_contain_text("Cannot preview")
            expect(panel.get_by_role("button", name="Apply palette")).to_be_disabled()
            expect(page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator("body")).to_have_css(
                "color", "rgb(129, 153, 171)")
            assert panel.evaluate("el => el.scrollWidth <= el.clientWidth && el.getBoundingClientRect().right <= innerWidth")
            panel.get_by_role("button", name="Cancel", exact=True).click()
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


@pytest.mark.parametrize("template,width", [("estancia", 320), ("pulso", 1440)])
def test_start_settings_comparison_session_undo_and_reset(instance, template, width):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/" + template + "/projects",
                   method="POST", body={"name": "Taller", "lang": "es"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        try:
            page = browser.new_page(viewport={"width": width, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            node = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator
            meta = node('meta[name="vitruvius-preview-revision"]')
            expect(meta).to_have_attribute("content", project["revision"], timeout=30000)
            if template == "pulso":
                node("#pattern").select_option("2")
                node(".mute").last.click()
                node("#swing").press("End")
            else:
                node("#plan").click()
                node("#grid").click()
                node("#remove").click()
                page.get_by_role("button", name="Project", exact=True).click()
            button = page.get_by_role("button", name="Starting state")
            dialog = page.get_by_role("dialog", name="Starting state")
            use = dialog.get_by_role("button", name="Use current session")
            button.click()
            expect(use).to_be_enabled(timeout=10000)
            expect(dialog.locator(".defaults-pair").get_by_role("img")).to_have_count(2)
            assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
            first = call(path + "/start-settings")
            assert first["changed"] and first["uses_example"]
            page.keyboard.press("Escape")
            expect(dialog).to_be_hidden()
            assert call(path)["revision"] == project["revision"]

            button.click()
            with page.expect_response(lambda r: r.url.endswith("/start-settings") and r.request.method == "POST") as action:
                use.click()
            new = action.value.json()
            assert new["revision"] != project["revision"]
            expect(meta).to_have_attribute("content", new["revision"], timeout=20000)
            history = page.get_by_label("Canvas history")
            history.get_by_role("button", name="Undo").click()
            expect(meta).to_have_attribute("content", project["revision"], timeout=20000)
            history.get_by_role("button", name="Redo").click()
            expect(meta).to_have_attribute("content", new["revision"], timeout=20000)
            button.click()
            expect(use).to_be_disabled(timeout=10000)
            saved = call(path + "/start-settings")
            assert not saved["changed"] and saved["saved_settings"] == first["start_settings"]
            assert not saved["uses_example"]
            dialog.get_by_role("button", name="Restore example").click()
            expect(meta).to_have_attribute("content", project["revision"], timeout=20000)
            expect(node("#count")).to_have_text("18 golpes" if template == "pulso" else "6 / 18")
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})


@pytest.mark.parametrize("width", [320, 1440])
def test_platea_programme_editor_seats_prices_history_and_conflict(instance, width):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/platea/projects", method="POST",
                   body={"name": "Sala", "lang": "es"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 940}, locale="en-GB", has_touch=width == 320)
            page.goto(url + "/design/#/canvas/" + project["id"])
            node = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator
            page.get_by_role("button", name="Navigate", exact=True).click()
            expect(node("#total")).to_have_text("96 €", timeout=35000)
            node("#A2").click()
            expect(node("#total")).to_have_text("144 €")
            if width == 320:
                page.get_by_role("button", name="Project", exact=True).click()
            button = page.get_by_role("button", name="Shows and prices")
            dialog = page.get_by_role("dialog", name="Shows and prices")

            def action(name):
                return dialog.get_by_role("button", name=name, exact=True)

            save = action("Save programme")
            name = dialog.get_by_label("Name and time")
            price = dialog.get_by_label("A–C")
            button.click()
            expect(save).to_be_disabled()
            expect(action("A2")).to_have_attribute("aria-pressed", "false")
            if width == 320:
                action("A2").tap()
            else:
                action("A1").press("ArrowRight")
                expect(action("A2")).to_be_focused()
                page.keyboard.press("Space")
                page.set_viewport_size({"width": 320, "height": 920})
            expect(action("A2")).to_have_attribute("aria-pressed", "true")
            expect(dialog).to_be_visible()
            assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
            page.set_viewport_size({"width": width, "height": 940})
            action("Cancel").click()
            expect(node("#total")).to_have_text("144 €")
            assert call(path)["revision"] == project["revision"]

            button.click()
            price.fill("14.5")
            expect(save).to_be_disabled()
            price.fill("33")
            action("Add show").click()
            name.fill("Vie 12 jun · 19:30")
            expect(save).to_be_disabled()
            name.fill("Matinal · 12:00")
            action("Move to first").click()
            action("Fill row B").click()
            action("Remove show").click()
            action("Undo edit").click()
            expect(name).to_have_value("Matinal · 12:00")
            expect(action("B10")).to_have_attribute("aria-pressed", "true")
            dialog.locator("summary").click()
            expect(dialog.locator("details")).to_contain_text("New 1, Matinal")
            expect(dialog.locator("details")).to_contain_text("1 → 2, Vie 12 jun")
            expect(dialog.locator("details")).to_contain_text("Occupied, B1 B2")
            expect(dialog.locator("details")).not_to_contain_text("Freed")
            assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
            save.click()
            expect(node("#total")).to_have_text("66 €", timeout=25000)
            expect(node("#B10")).to_be_disabled()
            saved = call(path + "/start-settings")
            assert saved["start_settings"]["performances"][0]["taken"].split() == [f"B{i}" for i in range(1, 11)]
            history = page.get_by_label("Canvas history")
            history.get_by_role("button", name="Undo").click()
            expect(node("#total")).to_have_text("96 €", timeout=25000)
            history.get_by_role("button", name="Redo").click()
            expect(node("#total")).to_have_text("66 €", timeout=25000)

            button.click()
            action("Load example").click()
            expect(price).to_have_value("48")
            assert call(path)["revision"] == saved["revision"]
            if width == 1440:
                price.fill("15")
                call(path + "/start-settings", method="POST",
                     body={"expected_revision": saved["revision"], "start_settings": {}})
                save.click()
                expect(dialog.get_by_role("alert")).to_be_in_viewport()
                expect(action("Discard draft and reload")).to_be_in_viewport()
                expect(price).to_have_value("15")
                action("Discard draft and reload").click()
                expect(price).to_have_value("48")
                expect(save).to_be_disabled()
                action("Cancel").click()
            else:
                save.click()
            expect(node("#total")).to_have_text("96 €", timeout=25000)
            assert call(path)["revision"] == project["revision"]

            if width == 1440:  # the phone menu is still open
                page.get_by_role("button", name="Project", exact=True).click()
            page.get_by_role("button", name="Stop preview", exact=True).click()
            expect(page.get_by_role("button", name="Open preview", exact=True)).to_be_visible(timeout=25000)
            expect(button).to_have_count(1)
            button.click()
            expect(price).to_have_value("48")
            action("Cancel").click()
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})


@pytest.mark.parametrize("width", [320, 1440])
def test_platea_groups_separate_shows_and_canvas_title_in_svg(instance, tmp_path, width):
    from xml.etree import ElementTree

    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/platea/projects", method="POST",
                   body={"name": "Sala", "lang": "es"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 940}, locale="en-GB", has_touch=width == 320)
            page.goto(url + "/design/#/canvas/" + project["id"])
            node = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator
            page.get_by_role("button", name="Navigate", exact=True).click()
            expect(node("#total")).to_have_text("96 €", timeout=35000)
            assert node("main").evaluate("el => el.ownerDocument.documentElement.scrollWidth <= el.ownerDocument.defaultView.innerWidth")

            def download():
                with page.expect_download(timeout=12000) as action:
                    node("#save").click()
                destination = tmp_path / action.value.suggested_filename
                action.value.save_as(destination)
                return destination.read_bytes()

            expect(node("#A1")).to_be_disabled()
            expect(node("#C5")).to_have_attribute("aria-pressed", "true")
            original = download()
            text = " ".join(ElementTree.fromstring(original).itertext())
            assert "C5" in text and "96 €" in text and "Sin validez como entrada" in text
            node("#clear").click()
            expect(node("#save")).to_be_disabled()
            if width == 320:
                node("#A4").tap()
            else:
                node("#A4").press("Space")
            expect(node("#total")).to_have_text("48 €")
            node("#A4").press("ArrowRight")
            expect(node("#A8")).to_be_focused()
            page.keyboard.press("Space")
            node("#group").select_option("6")
            node("#zone").select_option("0")
            node("#find").click()
            expect(node("#status")).to_contain_text("No hay suficientes")
            expect(node("#A8")).to_have_attribute("aria-pressed", "true")
            node("#zone").select_option("1")
            node("#find").click()
            expect(node("#total")).to_have_text("210 €")
            expect(node(".seat[aria-pressed=true]")).to_have_count(6)
            node("#A2").click()
            expect(node("#status")).to_contain_text("Máximo de seis")
            node("#shows button").nth(1).click()
            expect(node("#total")).to_have_text("0 €")
            expect(node("#undo")).to_be_disabled()
            node("#C1").click()
            node("#shows button").first.click()
            expect(node("#total")).to_have_text("210 €")
            node("#undo").click()
            expect(node("#A8")).to_have_attribute("aria-pressed", "true")
            node("#redo").click()
            selected = download()
            assert "210 €" in " ".join(ElementTree.fromstring(selected).itertext())
            assert call(path)["revision"] == project["revision"]
            if width == 1440:
                page.get_by_role("button", name="Select", exact=True).click()
                title = node("h1")
                title.dblclick(position={"x": 60, "y": 40})
                expect(node("textarea:visible")).to_have_value("Eclipse")
                page.keyboard.press("Control+a")
                page.keyboard.insert_text("Luz & sombra")
                page.keyboard.press("Enter")
                expect(title).to_have_text("Luz & sombra", timeout=25000)
                assert node(".poster").evaluate("el => el.scrollHeight <= el.clientHeight + 1")
                page.get_by_role("button", name="Navigate", exact=True).click()
                assert download() == selected.replace(b"Eclipse", b"Luz &amp; sombra")
                page.get_by_role("button", name="Undo", exact=True).click()
                expect(title).to_have_text("Eclipse", timeout=25000)
                assert download() == selected
        finally:
            browser.close()


@pytest.mark.parametrize("width", [320, 1440])
def test_pulso_play_edit_wav_open_and_history(instance, tmp_path, width):
    import io
    import wave
    from array import array

    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/pulso/projects", method="POST",
                   body={"name": "Ritmos", "lang": "es"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        try:
            page = browser.new_page(viewport={"width": width, "height": 940}, locale="en-GB", has_touch=width == 320)
            errors = []
            page.on("pageerror", lambda error: errors.append(error))
            page.goto(url + "/design/#/canvas/" + project["id"])
            node = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator
            page.get_by_role("button", name="Navigate", exact=True).click()
            expect(node("#count")).to_have_text("18 golpes", timeout=30000)
            assert node("main").evaluate("el => el.ownerDocument.documentElement.scrollWidth <= el.ownerDocument.defaultView.innerWidth")

            def download():
                with page.expect_download(timeout=12000) as action:
                    node("#save").click()
                destination = tmp_path / action.value.suggested_filename
                action.value.save_as(destination)
                return destination.read_bytes()

            def upload(data):
                node("#source").set_input_files({"name": "beat.wav", "mimeType": "audio/wav", "buffer": data})

            original = download()
            node("#pattern").select_option("1")
            expect(node("#bpm")).to_have_value("84")
            node("#bpm").fill("181")
            node("#bpm").press("Tab")
            expect(node("#bpm")).to_have_value("84")
            node("#bpm").fill("120")
            node("#bpm").press("Tab")
            node("#swing").press("End")
            expect(node("#percent")).to_have_text("60 %")
            node("#play").click()
            expect(node("#cursor")).to_be_visible()
            expect(node(".pad[data-current]")).to_have_count(4)
            before = node("#peaks").get_attribute("d")
            node(".mute").nth(1).click()
            assert node("#peaks").get_attribute("d") != before
            node("#accent").click()
            step = node(".pad").nth(1)
            if width == 320:
                step.tap()
            else:
                node(".pad").first.press("ArrowRight")
                expect(step).to_be_focused()
                step.press("Space")
            expect(step).to_have_attribute("data-accent", "")
            expect(node("#pattern")).to_have_value("custom")
            node("#play").click()
            expect(node("#cursor")).to_be_hidden()
            node("details summary").click()
            edited = json.loads(node("#settings").input_value())
            assert edited["mute"] == "0100" and edited["rows"][0][1] == "2"
            saved = download()
            assert saved == download() and saved != original
            with wave.open(io.BytesIO(saved)) as audio:
                assert (audio.getframerate(), audio.getsampwidth(), audio.getnchannels()) == (44100, 2, 1)
                assert audio.getnframes() == 88200
                samples = array("h", audio.readframes(88200))
                assert max(samples) > 10000 and min(samples) < -10000
            node("#clear").click()
            expect(node("#play")).to_be_disabled()
            with wave.open(io.BytesIO(download())) as audio:
                assert not any(audio.readframes(88200))
            for bad in (saved[:100], saved.replace(b'"mute":"0100"', b'"mute":"X100"'), saved + b"0" * 400000):
                upload(bad)
                expect(node("#status")).to_contain_text("Elige un WAV")
                expect(node("#count")).to_have_text("0 golpes")
                node("#accent").click()
            upload(saved)
            expect(node("#status")).to_contain_text("Patrón recuperado")
            assert saved == download()
            node("#undo").click()
            expect(node("#count")).to_have_text("0 golpes")
            node("#redo").click()
            assert saved == download()
            upload(original)
            expect(node("#pattern")).to_have_value("0")
            assert original == download()
            assert not errors
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})


@pytest.mark.parametrize("width", [320, 1440])
def test_estancia_move_turn_save_reopen_and_undo(instance, tmp_path, width):
    from xml.etree import ElementTree

    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/estancia/projects", method="POST",
                   body={"name": "Casa", "lang": "es"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 940}, locale="en-GB", has_touch=width == 320)
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Navigate", exact=True).click()
            node = frame.locator
            scene = node("#scene")
            expect(node("#scene [data-index]")).to_have_count(6, timeout=30000)
            assert scene.evaluate("el => el.ownerDocument.documentElement.scrollWidth <= el.ownerDocument.defaultView.innerWidth")

            def download():
                with page.expect_download(timeout=12000) as action:
                    node("#save").click()
                destination = tmp_path / action.value.suggested_filename
                action.value.save_as(destination)
                return destination.read_bytes()

            def upload(data):
                node("#source").set_input_files({"name": "room.svg", "mimeType": "image/svg+xml", "buffer": data})

            node("#plan").click()
            table = node('#scene [data-index="2"] rect[fill="transparent"]')
            table.scroll_into_view_if_needed()
            box = table.bounding_box()
            x, y = box["x"] + box["width"]/2, box["y"] + box["height"]/2
            if width == 320:
                touch = page.context.new_cdp_session(page)
                for n in range(7):
                    event = "touchStart" if n == 0 else "touchEnd" if n == 6 else "touchMove"
                    point = {"x": x + n*box["width"]/15, "y": y + n*box["height"]/5}
                    touch.send("Input.dispatchTouchEvent", {"type": event, "touchPoints": [] if n == 6 else [point]})
                touch.detach()
            else:
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(x + box["width"]/3, y + box["height"], steps=5)
                page.mouse.up()
            expect(node("#pieces")).to_have_value("2")
            expect(node("#x")).to_have_value("240")
            expect(node("#y")).to_have_value("230")
            scene.press("ArrowRight")
            expect(node("#x")).to_have_value("250")
            node("#undo").click()
            expect(node("#x")).to_have_value("240")
            node("#redo").click()
            node("#turn").click()
            expect(node("#size")).to_have_text("60 × 120 cm")
            node("#y").fill("60")
            node("#y").press("Tab")
            expect(node("#status")).to_contain_text("No cabe")
            expect(node("#y")).to_have_value("230")
            node("#width").fill("360")
            node("#width").press("Tab")
            expect(node("#width")).to_have_value("500")
            node("#grid").click()
            node("#volume").click()
            frame.get_by_role("button", name="Océano").click()
            svg = download()
            assert download() == svg
            root = ElementTree.fromstring(svg)
            data = json.loads(root.find("{http://www.w3.org/2000/svg}metadata").text)
            assert data["room"]["items"][2] == {"kind": 2, "x": 250, "y": 230, "r": 1, "finish": 3}
            assert data["grid"] and not data["plan"]
            assert b"data-index" not in svg
            node("#clear").click()
            expect(node("#scene [data-index]")).to_have_count(0)
            expect(node("#turn")).to_be_disabled()
            node("#width").fill("360")
            node("#width").press("Tab")
            expect(node("#area")).to_contain_text("14,4 m²")
            frame.get_by_role("button", name="Añadir Sofá").click()
            expect(node("#pieces")).to_have_value("0")
            node("#remove").click()
            expect(node("#pieces")).to_be_disabled()
            upload(svg)
            expect(node("#status")).to_contain_text("Distribución cargada")
            assert download() == svg
            for invalid in (svg.replace(b'"kind":2', b'"kind":99'), svg.replace(b'"y":230', b'"y":60')):
                upload(invalid)
                expect(node("#status")).to_contain_text("Elige un SVG")
                assert download() == svg
            assert call(path)["revision"] == project["revision"]
            if width == 1440:
                page.get_by_role("button", name="Select", exact=True).click()
                title = node("h1")
                title.dblclick()
                expect(node("textarea:visible")).to_have_value("Salón de lectura")
                page.keyboard.press("Control+a")
                page.keyboard.insert_text("Sala azul")
                page.keyboard.press("Enter")
                expect(title).to_have_text("Sala azul", timeout=25000)
                page.get_by_role("button", name="Navigate", exact=True).click()
                assert "Sala azul" in call(path)["files"][FILE]
                assert download() == svg.replace("Salón de lectura".encode(), b"Sala azul")
                page.get_by_role("button", name="Undo", exact=True).click()
                expect(title).to_have_text("Salón de lectura", timeout=25000)
                assert download() == svg
        finally:
            browser.close()


@pytest.mark.parametrize("width", [320, 1440])
def test_pliego_reopens_its_svg_and_preserves_history_and_the_source_defaults(instance, tmp_path, width):
    from xml.etree import ElementTree

    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/pliego/projects", method="POST",
                   body={"name": "Pliego", "lang": "es"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 900}, locale="en-GB", has_touch=width == 320)
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            title = frame.locator("#headline")
            expect(title).to_have_value("Resonancia", timeout=25000)

            def choice(name):
                return frame.locator(f'[data-value="{name}"]')

            def download(fmt):
                frame.locator("#format").select_option(fmt)
                with page.expect_download(timeout=12000) as action:
                    frame.locator("#save").click()
                destination = tmp_path / action.value.suggested_filename
                action.value.save_as(destination)
                return destination.read_bytes()

            if width == 1440:
                page.get_by_role("button", name="Select", exact=True).click()
                heading = frame.locator(".examples h3").first
                heading.scroll_into_view_if_needed()
                box = heading.bounding_box()
                page.mouse.dblclick(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                expect(frame.locator("textarea:visible")).to_have_value("Resonancia")
                page.keyboard.press("Control+a")
                page.keyboard.insert_text("Armonía")
                page.keyboard.press("Enter")
                expect(title).to_have_value("Armonía", timeout=20000)
                page.get_by_role("button", name="Navigate", exact=True).click()
                assert "Armonía" in call(path)["files"][FILE]
                page.get_by_role("button", name="Undo", exact=True).click()
                expect(title).to_have_value("Resonancia", timeout=20000)
            before = call(path)["revision"]
            frame.locator(".examples button").nth(2).click()
            expect(title).to_have_value("Modular")
            frame.locator("#undo").click()
            expect(title).to_have_value("Resonancia")
            frame.locator("#redo").click()
            expect(title).to_have_value("Modular")
            choice("oleaje").click()
            choice("noche").click()
            frame.locator("#density").fill("9")
            frame.locator("#version").fill("99")
            frame.locator("#next").click()
            expect(frame.locator("#version")).to_have_value("1")
            frame.locator("#shape").select_option("square")
            title.fill("Luz & sombra")
            frame.locator("#caption").fill("Edición <azul>")
            svg = download("SVG")
            assert ElementTree.fromstring(svg).attrib["viewBox"] == "0 0 800 800"
            assert b"Luz &amp; sombra" in svg and b"&lt;azul&gt;" in svg
            png = download("PNG")
            assert png.startswith(b"\x89PNG") and png[16:24] == (1600).to_bytes(4, "big") * 2
            frame.locator("#restore").click()
            expect(title).to_have_value("Resonancia")
            upload = frame.locator("#source")
            upload.set_input_files({"name": "edition.svg", "mimeType": "image/svg+xml", "buffer": svg})
            expect(title).to_have_value("Luz & sombra")
            assert download("SVG") == svg
            assert download("PNG") == png
            bad = svg.replace(b"oleaje", b"missing")
            upload.set_input_files({"name": "other.svg", "mimeType": "image/svg+xml", "buffer": bad})
            expect(frame.locator("#status")).to_contain_text("Elige un SVG")
            assert download("SVG") == svg
            assert call(path)["revision"] == before
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})


def test_cuenca_uses_the_edited_measurement_for_the_terrain_totals_and_csv(instance, tmp_path):
    import csv

    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/cuenca/projects", method="POST",
                   body={"name": "Reservoirs", "style": "original"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 940}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Navigate", exact=True).click()
            level = frame.locator("#level")
            terrain = frame.locator("#terrain")
            expect(level).to_have_text("68,4 %", timeout=35000)
            expect(frame.locator("#rain")).to_have_text("186 mm")
            frame.locator("#station").select_option("0")
            expect(level).to_have_text("72 %")
            original = terrain.evaluate("el => el.toDataURL()")
            rotate = frame.locator("#rotate")
            rotate.click()
            assert terrain.evaluate("el => el.toDataURL()") != original
            for _ in range(3):
                rotate.click()
            assert terrain.evaluate("el => el.toDataURL()") == original
            cell = frame.locator("tbody tr").first.locator("[data-rain] span").last

            def change(old, new):
                page.get_by_role("button", name="Select", exact=True).click()
                cell.scroll_into_view_if_needed()
                box = cell.bounding_box()
                page.mouse.dblclick(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
                expect(frame.locator("input:visible, textarea:visible")).to_have_value(old)
                page.keyboard.press("Control+a")
                page.keyboard.insert_text(new)
                page.keyboard.press("Enter")
                expect(cell).to_have_text(new, timeout=25000)
                page.get_by_role("button", name="Navigate", exact=True).click()

            change("72 %", "80 %")
            expect(level).to_have_text("80 %")
            expect(frame.locator("#stored")).to_have_text("200 hm³")
            assert terrain.evaluate("el => el.toDataURL()") != original
            with page.expect_download() as save:
                frame.locator("#download").click()
            save.value.save_as(tmp_path / "cuenca.csv")
            with (tmp_path / "cuenca.csv").open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream, delimiter=";"))
            assert len(rows) == 7 and rows[-1] == ["Arroyo Blanco", "06:00", "Junio", "250", "80", "200", "26"]
            change("80 %", "108 %")
            expect(frame.locator("#error")).to_be_visible()
            expect(frame.locator("#download")).to_be_disabled()
            undo = page.get_by_role("button", name="Undo", exact=True)
            undo.click()
            expect(level).to_have_text("80 %", timeout=25000)
            expect(frame.locator("#download")).to_be_enabled()
            undo.click()
            expect(level).to_have_text("72 %", timeout=25000)
            assert terrain.evaluate("el => el.toDataURL()") == original
            page.set_viewport_size({"width": 390, "height": 920})
            frame.locator("#when").select_option("0")
            expect(level).to_have_text("48 %")
            expect(frame.locator("#stored")).to_have_text("120 hm³")
            assert frame.locator(".scroll").evaluate("el => el.scrollWidth <= el.clientWidth")
        finally:
            browser.close()
            call(path + "/preview", method="POST", body={"operation": "stop"})


def test_typeface_switches_on_a_narrow_dashboard(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/cuenca/projects", method="POST",
                   body={"name": "Reservoirs", "style": "original"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 320, "height": 920}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            title = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator("h1")
            expect(title).to_have_text("Nivel de embalses", timeout=35000)
            button = lambda name: page.get_by_role("button", name=name, exact=True)
            button("Typefaces").click()
            panel = page.locator("#canvas-typefaces")
            button("Mix fonts").click()
            saved_body = panel.get_by_role("combobox", name="Body", exact=True)
            expect(saved_body.locator("option:checked")).to_have_text("Barlow, Saved body")
            saved_body.select_option("barlow")
            expect(button("Apply fonts")).to_be_enabled()
            expect(panel.locator(".typeface-status")).to_contain_text("Barlow in the ZIP")
            button("Show pairs").click()
            for name in ("Magazine", "Book", "Index", "System", "Studio"):
                panel.get_by_role("button", name=name, exact=True).click()
                expect(button("Apply fonts")).to_be_enabled(timeout=15000)
                expect(panel.locator(".typeface-status")).to_contain_text("Heading lines")
                assert title.evaluate("e => document.documentElement.scrollWidth <= innerWidth")
                assert panel.evaluate("e => e.scrollWidth <= e.clientWidth && e.getBoundingClientRect().right <= innerWidth")
            panel.get_by_role("button", name="Cancel", exact=True).click()
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_typeface_recovers_a_missing_preview_reply_and_stops_retrying(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/oficio/projects", method="POST",
                   body={"name": "Stoneware", "style": "original"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 940}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            title = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator("h1")
            initial = title.evaluate("e => getComputedStyle(e).fontFamily")
            button = lambda name: page.get_by_role("button", name=name, exact=True)
            button("Typefaces").click()
            # Lose one acknowledgement after Chrome has already applied the actual font.
            page.evaluate("""() => {
              window.lost = 0;
              window.addEventListener("message", e => {
                if (e.data?.type === "canvas/palette/result" && e.data.request && e.data.result.applied &&
                    e.data.result.after && !window.lost++) e.stopImmediatePropagation();
              }, true);
            }""")
            button("Magazine").click()
            expect(title).to_have_css("font-family", '"VT Instrument Serif", Georgia, serif')
            expect(button("Apply fonts")).to_be_disabled()
            expect(button("Apply fonts")).to_be_enabled(timeout=16000)
            assert page.evaluate("window.lost") == 2
            expect(page.locator(".typeface-status")).to_contain_text("Heading lines")
            button("Show saved").click()
            expect(title).to_have_css("font-family", initial)
            # Losing both handshakes must leave the saved fonts visible, with a manual retry.
            page.evaluate("""() => {
              window.waiting = 0;
              window.addEventListener("message", e => {
                if (e.data?.type === "canvas/state/result" && window.waiting++ < 2)
                  e.stopImmediatePropagation();
              }, true);
            }""")
            button("Show preview").click()
            expect(button("Retry preview")).to_be_visible(timeout=12000)
            expect(button("Apply fonts")).to_be_disabled()
            expect(title).to_have_css("font-family", initial)
            assert page.evaluate("window.waiting") == 2
            button("Retry preview").click()
            expect(button("Apply fonts")).to_be_enabled()
            button("Show saved").click()
            page.evaluate("window.lost = 0")
            button("Show preview").click()
            expect(title).to_have_css("font-family", '"VT Instrument Serif", Georgia, serif')
            page.locator("#canvas-typefaces").get_by_role("button", name="Cancel", exact=True).click()
            expect(title).to_have_css("font-family", initial)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


@pytest.mark.parametrize("width", [320, 1440])
def test_typeface_mix_swap_compare_apply_reload_and_undo(instance, width):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/oficio/projects", method="POST",
                   body={"name": "Objects", "style": "original"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 940}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            title, body = frame.locator("h1"), frame.locator("body")
            initial = title.evaluate("e => getComputedStyle(e).fontFamily")
            initial_body = body.evaluate("e => getComputedStyle(e).fontFamily")
            button = lambda name: page.get_by_role("button", name=name, exact=True)
            panel = page.locator("#canvas-typefaces")
            button("Typefaces").click()
            button("Mix fonts").click()
            heading = panel.get_by_role("combobox", name="Headings", exact=True)
            text = panel.get_by_role("combobox", name="Body", exact=True)
            expect(heading).to_have_value("heading")
            expect(text).to_have_value("body")
            assert panel.evaluate("e => e.scrollWidth <= e.clientWidth && e.getBoundingClientRect().right <= innerWidth")
            swap = button("Swap fonts")
            swap.click()
            expect(title).to_have_css("font-family", initial_body)
            expect(body).to_have_css("font-family", initial)
            swap.click()
            expect(button("Apply fonts")).to_be_disabled()
            expect(title).to_have_css("font-family", initial)
            heading.select_option("barlow")
            expect(title).to_have_css("font-family", '"VT Barlow", system-ui, sans-serif')
            expect(body).to_have_css("font-family", initial_body)
            text.select_option("instrument")
            expect(body).to_have_css("font-family", '"VT Instrument Serif", Georgia, serif')
            expect(button("Apply fonts")).to_be_enabled()
            button("Show saved").click()
            expect(button("Apply fonts")).to_be_disabled()
            expect(title).to_have_css("font-family", initial)
            expect(body).to_have_css("font-family", initial_body)
            assert call(path)["revision"] == project["revision"]
            button("Show preview").click()
            expect(title).to_have_css("font-family", '"VT Barlow", system-ui, sans-serif')
            expect(panel.locator(".typeface-status")).to_contain_text("Barlow / Instrument Serif")
            button("Apply fonts").click()
            expect(panel).to_have_count(0)
            expect(button("Undo")).to_be_enabled(timeout=30000)
            expect(body).to_have_css("font-family", '"VT Instrument Serif", Georgia, serif', timeout=20000)
            assert call(path + "/typefaces")["current_mix"] == "mix:barlow:instrument"
            button("Typefaces").click()
            button("Mix fonts").click()
            expect(heading).to_have_value("barlow")
            expect(text).to_have_value("instrument")
            expect(button("Apply fonts")).to_be_disabled()
            swap.click()
            button("Show pairs").click()
            expect(button("Magazine")).to_have_attribute("aria-pressed", "true")
            panel.get_by_role("button", name="Cancel", exact=True).click()
            button("Undo").click()
            expect(title).to_have_css("font-family", initial, timeout=30000)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_typeface_preview_switch_cancel_apply_and_undo(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    project = call(url + "/design/api/app-template-catalog/oficio/projects", method="POST",
                   body={"name": "Stoneware", "style": "original"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 940}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Navigate", exact=True).click()
            title = frame.locator("h1")
            frame.locator("summary").click()
            initial = title.evaluate("e => getComputedStyle(e).fontFamily")
            button = lambda name: page.get_by_role("button", name=name, exact=True)
            button("Typefaces").click()
            panel = page.locator("#canvas-typefaces")
            button("Magazine").click()
            apply = button("Apply fonts")
            expect(apply).to_be_enabled(timeout=15000)
            expect(title).to_have_css("font-family", '"VT Instrument Serif", Georgia, serif')
            expect(frame.locator("body")).to_have_css("font-family", '"VT Barlow", system-ui, sans-serif')
            expect(panel.locator(".typeface-status")).to_contain_text("Heading")
            button("Show saved").click()
            expect(title).to_have_css("font-family", initial)
            expect(apply).to_be_disabled()
            button("Show preview").click()
            expect(apply).to_be_enabled()
            button("Palette").click()
            expect(title).to_have_css("font-family", initial)
            button("Typefaces").click()
            button("Studio").click()
            expect(apply).to_be_enabled()
            panel.get_by_role("button", name="Cancel", exact=True).click()
            expect(title).to_have_css("font-family", initial)
            assert call(path)["revision"] == project["revision"]
            button("Typefaces").click()
            button("Magazine").click()
            apply.click()
            expect(panel).to_have_count(0)
            expect(button("Undo")).to_be_enabled(timeout=30000)
            expect(title).to_have_css("font-family", '"VT Instrument Serif", Georgia, serif', timeout=20000)
            expect(frame.locator("details")).to_have_attribute("open", "")
            assert call(path)["revision"] != project["revision"]
            button("Undo").click()
            expect(title).to_have_css("font-family", initial, timeout=30000)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_palette_from_colour_and_image_survives_switches_and_undo(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    reference = call(url + "/design/api/references", method="POST",
                     body={"html": "<title>Islet</title><style>body{background:#087667}</style>",
                           "video": False, "analyze": False})
    project = call(url + "/design/api/app-template-catalog/veredas/projects", method="POST",
                   body={"name": "Coast", "style": "original"})
    path = url + "/design/api/app-projects/" + project["id"]
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            title = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator("h1")
            expect(title).to_have_text("Senderos del valle", timeout=35000)
            button = lambda name: page.get_by_role("button", name=name, exact=True)
            panel = page.locator("#canvas-palette")
            button("Palette").click()
            button("Light").click()
            button("Orchard").click()
            button("Custom").click()
            button("Dark").click()
            button("Custom").click()
            expect(button("Light")).to_have_attribute("aria-pressed", "true")
            expect(button("Orchard")).to_have_attribute("aria-pressed", "true")
            button("Custom").click()
            field = panel.get_by_label("Hex colour")
            panel.get_by_role("button", name="Gallery", exact=True).click()
            panel.get_by_label("Find references").fill("Islet")
            panel.get_by_role("button", name="Islet", exact=True).click()
            expect(field).to_have_value(reference["palette"][0].lower())
            expect(panel.locator(".palette-result b")).to_have_text("#087667")
            field.fill("#abc")
            field.fill("#123456")
            expect(panel.locator(".palette-result b")).to_have_text("#123456")
            apply = button("Apply palette")
            expect(apply).to_be_enabled(timeout=15000)
            field.fill("#qw")
            expect(apply).to_be_disabled()
            panel.locator("input[type=file]").set_input_files(ROOT / "vitruvius_hoard/showcase/assets/coast.jpg")
            swatch = panel.locator(".palette-picks button").nth(1)
            swatch.click()
            seed = swatch.get_attribute("aria-label")
            expect(field).to_have_value(seed)
            button("Dark").click()
            expect(apply).to_be_enabled(timeout=15000)
            assert panel.evaluate("e => e.scrollWidth <= e.clientWidth && e.getBoundingClientRect().right <= innerWidth")
            expected = call(path + "/palette/sample", method="POST", body={"color": seed})["options"][1]
            expect(panel.locator(".palette-result b")).to_have_text(expected["values"]["--vt-primary"])
            button("Show saved").click()
            expect(apply).to_be_disabled()
            button("Show preview").click()
            apply.click()
            expect(panel).to_have_count(0)
            expect(button("Undo")).to_be_enabled(timeout=30000)
            assert call(path + "/palette")["current"]["values"] == expected["values"]
            button("Undo").click()
            expect(button("Undo")).to_be_disabled(timeout=30000)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_palette_preview_cancel_compare_apply_and_undo(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    project = call(api, method="POST", body={"name": "Field notes", "template": "static-page",
                                              "cover": {"scene": "peaks", "seed": 12}})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 940}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Navigate", exact=True).click()
            body = frame.locator("body")
            frame.locator("summary").click()
            initial = body.evaluate("e => getComputedStyle(e).backgroundColor")
            button = lambda name: page.get_by_role("button", name=name, exact=True)
            button("Palette").click()
            button("Dark").click()
            button("Nocturne").click()
            apply = button("Apply palette")
            expect(apply).to_be_enabled(timeout=15000)
            expect(body).to_have_css("background-color", "rgb(14, 7, 10)")
            button("Show saved").click()
            expect(body).to_have_css("background-color", initial)
            expect(apply).to_be_disabled()
            button("Show preview").click()
            expect(body).to_have_css("background-color", "rgb(14, 7, 10)")
            page.locator("#canvas-palette").get_by_role("button", name="Cancel", exact=True).click()
            expect(body).to_have_css("background-color", initial)
            assert call(path)["revision"] == project["revision"]
            button("Palette").click()
            button("Dark").click()
            button("Nocturne").click()
            apply.click()
            expect(page.locator("#canvas-palette")).to_have_count(0)
            expect(button("Undo")).to_be_enabled(timeout=30000)
            expect(body).to_have_css("background-color", "rgb(14, 7, 10)", timeout=15000)
            expect(frame.locator("details")).to_have_attribute("open", "")
            assert call(path)["revision"] != project["revision"]
            button("Undo").click()
            expect(body).to_have_css("background-color", initial, timeout=30000)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_fluid_type_direct_pick_checks_priority_before_preview_and_save(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    source = ('<h2 id="lock">Panel fijo</h2><p id="mobile">Only on mobile</p>'
              '<p id="inline" style="font-size:36px!important">Inline lock</p>'
              '<p id="plain">Plain text</p>')
    css = ('#lock{font-size:54px!important}p{font-size:20px}'
           '@media(max-width:540px){#mobile{font:42px Arial!important}}')
    project = call(api, method="POST", body={"name": "Labels", "template": "static-page",
        "files": {FILE: source, "assets/style.css": css}})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1400, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Navigate", exact=True).click()
            page.get_by_role("button", name="Check sizes").click()
            page.get_by_role("button", name="Pick on canvas").click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            panel = page.locator(".type-editor")
            apply = panel.get_by_role("button", name="Apply size")
            for selector in ("#lock", "#mobile", "#inline", "#plain"):
                text = frame.locator(selector)
                previous = text.evaluate("el => getComputedStyle(el).fontSize")
                text.click()
                page.get_by_role("button", name="Fluid type").click()
                panel.get_by_label("At 320 px").fill("26")
                panel.get_by_label("At 1440 px").fill("26")
                if selector != "#plain":
                    expect(panel.get_by_role("alert")).to_contain_text("CSS")
                    expect(apply).to_be_disabled()
                    expect(text).to_have_css("font-size", previous)
                else:
                    expect(apply).to_be_enabled()
                    expect(text).to_have_css("font-size", "26px")
                panel.get_by_role("button", name="Cancel", exact=True).click()
                expect(text).to_have_css("font-size", previous)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_balance_heading_preview_guard_cancel_save_compare_and_undo(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    project = call(api, method="POST", body={"name": "Atlas", "template": "static-page",
        "files": {FILE: '<main><h1 id="cover">La memoria del agua</h1></main>',
                  "assets/style.css": "body{margin:0;padding:16px} h1{font:700 40px/1.1 Arial;letter-spacing:-.03em}"}})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Check sizes").click()
            page.get_by_role("button", name="Check 4 widths").click()
            locate = page.get_by_role("button", name="Adjust heading")
            locate.click(timeout=90000)
            cover = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator("#cover")
            panel = page.locator(".type-editor")
            launch = page.get_by_role("button", name="Balance lines", exact=True)
            apply = panel.get_by_role("button", name="Apply balance")
            cancel = panel.get_by_role("button", name="Cancel", exact=True)
            # Live content can change without a new revision.
            cover.evaluate("e => e.textContent = 'Other content'")
            launch.click()
            expect(panel.get_by_role("alert")).to_be_visible()
            expect(apply).to_be_disabled()
            expect(cover).to_have_css("text-wrap-style", "auto")
            cancel.click()
            cover.evaluate("e => e.textContent = 'La memoria del agua'")
            launch.click()
            expect(panel.locator(".type-lines")).to_contain_text("32%")
            expect(panel.locator(".type-lines")).to_contain_text("72%")
            expect(cover).to_have_css("text-wrap-style", "balance")
            expect(cover).to_have_css("font-size", "40px")
            panel.get_by_role("button", name="Show original").click()
            expect(cover).to_have_css("text-wrap-style", "auto")
            expect(apply).to_be_disabled()
            panel.get_by_role("button", name="Show preview").click()
            panel.locator(".size-widths button").last.click()
            expect(panel).to_contain_text("1 line, 40 px")
            expect(apply).to_be_enabled()
            cancel.click()
            expect(cover).to_have_css("text-wrap-style", "auto")
            assert call(path)["revision"] == project["revision"]
            launch.click()
            expect(apply).to_be_enabled()
            cover.evaluate("e => e.style.setProperty('text-wrap-style','auto','important')")
            apply.click()
            expect(panel.get_by_role("alert")).to_be_visible()
            expect(apply).to_be_disabled()
            assert call(path)["revision"] == project["revision"]
            cancel.click()
            cover.evaluate("e => e.style.removeProperty('text-wrap-style')")
            launch.click()
            apply.click()
            expect(locate).to_be_disabled(timeout=30000)
            expect(cover).to_have_css("text-wrap-style", "balance")
            assert "text-wrap-style" in call(path)["files"][FILE]
            page.get_by_role("button", name="Check again", exact=True).click()
            expect(page.locator(".size-shot")).to_have_count(2, timeout=90000)
            page.locator(".size-audit .size-widths button").first.click()
            expect(page.get_by_role("button", name="Compare screenshots")).to_contain_text("Balance 32 → 72%")
            expect(launch).to_have_count(0)
            page.get_by_role("button", name="Undo", exact=True).click()
            expect(locate).to_be_disabled(timeout=30000)
            expect(cover).to_have_css("text-wrap-style", "auto")
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_fluid_heading_try_original_cancel_save_and_undo(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    project = call(api, method="POST", body={"name": "Posters", "template": "static-page",
        "files": {FILE: '<h1 id="cover" style="font:700 96px/1.3 Arial">Street atlas</h1>',
                  "assets/style.css": "body{margin:0;padding:5vw}"}})
    path = f"{api}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Check sizes").click()
            page.get_by_role("button", name="Check 4 widths").click()
            locate = page.get_by_role("button", name="Adjust heading")
            locate.click(timeout=90000)
            cover = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator("#cover")
            panel = page.locator(".type-editor")
            launch = page.get_by_role("button", name="Fluid type")
            launch.click()
            small = panel.get_by_label("At 320 px")
            large = panel.get_by_label("At 1440 px")
            suggested = small.input_value()
            assert 20 <= int(suggested) < 96 and large.input_value() == "96"
            small.fill("32")
            large.fill("76")
            panel.locator(".size-widths button").first.click()
            expect(cover).to_have_css("font-size", "32px")
            panel.get_by_role("button", name="Show original").click()
            expect(cover).to_have_css("font-size", "96px")
            panel.get_by_role("button", name="Show preview").click()
            panel.locator(".size-widths button").last.click()
            expect(cover).to_have_css("font-size", "76px")
            large.fill("18")
            expect(panel.get_by_role("button", name="Apply size")).to_be_disabled()
            expect(cover).to_have_css("font-size", "96px")
            panel.get_by_role("button", name="Cancel", exact=True).click()
            assert call(path)["revision"] == project["revision"]
            launch.click()
            panel.get_by_role("button", name="Apply size").click()
            expect(locate).to_be_disabled(timeout=30000)
            launch.click()
            expect(small).to_have_value(suggested)
            expect(large).to_have_value("96")
            panel.get_by_role("button", name="Cancel", exact=True).click()
            page.get_by_role("button", name="Check again", exact=True).click()
            expect(page.locator(".size-shot")).to_have_count(2, timeout=90000)
            for button in page.locator(".size-audit .size-widths button").all():
                button.click()
                expect(page.locator(".size-headings")).to_contain_text("1 line")
            page.locator(".size-audit .size-widths button").first.click()
            compare = page.get_by_role("button", name="Compare screenshots")
            expect(compare).to_contain_text("→ 1 line")
            assert compare.evaluate("el => el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight")
            page.get_by_role("button", name="Undo", exact=True).click()
            expect(locate).to_be_disabled(timeout=30000)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_check_text_contrast_preview_cancel_apply_compare_and_undo(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    source = ('<p id="lead" style="color:#aaa;background:white;font:16px Arial">Book a visit</p>'
              '<p style="background:linear-gradient(white,ivory);color:#aaa">Gallery</p>'
              '<p style="opacity:.5;color:#bbb">Hours</p>'
              '<div style="overflow:hidden"><details><summary style="color:black;background:white">More</summary>'
              '<p style="color:#aaa;background:white">Hidden text</p></details></div>'
              '<p style="color:black;background:white">Visible text</p>')
    project = call(route, method="POST", body={"name": "Studio", "template": "static-page", "files": {FILE: source}})
    path = f"{route}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Check sizes").click()
            page.get_by_role("button", name="Check 4 widths").click()
            locate = page.get_by_role("button", name="Locate p#lead")
            locate.click(timeout=90000)
            expect(page.locator(".contrast-finding")).to_have_count(1)
            expect(page.locator(".contrast-findings")).to_contain_text("2 not evaluated")
            lead = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator("#lead")
            choice = page.locator(".contrast-choice")
            new_color = choice.locator(".contrast-swatch").last.evaluate("e => getComputedStyle(e).color")
            original = "rgb(170, 170, 170)"
            assert new_color != original
            preview = choice.get_by_role("button", name="Preview colour")
            preview.click()
            expect(lead).to_have_css("color", new_color)
            choice.get_by_role("button", name="Cancel", exact=True).click()
            expect(lead).to_have_css("color", original)
            assert call(path)["revision"] == project["revision"]
            preview.click()
            choice.get_by_role("button", name="Apply colour").click()
            expect(locate).to_be_disabled(timeout=30000)
            expect(lead).to_have_css("color", new_color, timeout=30000)
            page.get_by_role("button", name="Check again", exact=True).click()
            expect(page.locator(".size-shot")).to_have_count(2, timeout=90000)
            expect(page.locator(".contrast-finding")).to_have_count(0)
            expect(page.get_by_role("button", name="Compare screenshots")).to_contain_text("1 → 0")
            page.get_by_role("button", name="Undo", exact=True).click()
            expect(lead).to_have_css("color", original, timeout=30000)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_compare_capture_regions_and_return_to_slider(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    project = call(route, method="POST", body={"name": "Editions", "template": "static-page",
        "files": {"layout.html": """<!doctype html><html lang="en"><head><title>Editions</title>
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>body{margin:0;padding:16px} h1,footer{font: bold 24px/36px Arial;margin:0}
            footer{margin-top:1600px}</style></head>
            <body>{{content}}<footer></footer>
            <script>document.querySelector("footer").textContent = document.querySelector("h1").textContent</script>
            </body></html>""", FILE: "<main><h1>Edition 01</h1></main>"}})
    path = f"{route}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Check sizes").click()
            page.get_by_role("button", name="Check 4 widths").click()
            expect(page.locator(".size-shot")).to_have_count(1, timeout=65000)
            page.get_by_role("button", name="Select", exact=True).click()
            frame = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])")
            title = frame.locator("h1")
            title.dblclick(position={"x": 40, "y": 17})
            expect(frame.locator("input:visible, textarea:visible")).to_have_value("Edition 01")
            page.keyboard.press("Control+a")
            page.keyboard.insert_text("Edition 88")
            page.keyboard.press("Enter")
            expect(title).to_have_text("Edition 88", timeout=25000)
            page.get_by_role("button", name="Check sizes").click()
            page.get_by_role("button", name="Check again", exact=True).click()
            expect(page.locator(".size-shot")).to_have_count(2, timeout=65000)
            page.get_by_role("button", name="Compare screenshots").click()
            dialog = page.get_by_role("dialog", name="Compare screenshots")
            toggle = dialog.get_by_role("button", name="Highlight changes")
            toggle.click()
            expect(dialog.locator(".size-regions")).to_contain_text("Region 1/2")
            expect(dialog.locator(".size-detail svg")).to_have_count(2)
            expect(dialog.locator(".size-mask")).to_be_visible()
            assert dialog.locator(".size-mask").evaluate("async img => {await img.decode(); return img.naturalWidth === 390}")
            dialog.get_by_role("button", name="Next region").click()
            expect(dialog.locator(".size-regions")).to_contain_text("Region 2/2")
            page.wait_for_function("document.querySelector('.size-comparison-scroll').scrollTop > 600")
            page.set_viewport_size({"width": 320, "height": 640})
            dialog.get_by_role("button", name="100%").click()
            assert dialog.evaluate("e => e.scrollWidth <= e.clientWidth")
            dialog.get_by_role("button", name="Previous region").click()
            page.wait_for_function("document.querySelector('.size-comparison-scroll').scrollTop === 0")
            toggle.click()
            expect(dialog.get_by_role("slider")).to_have_value("50")
            page.keyboard.press("Escape")
            expect(dialog).not_to_be_visible()
            assert len(call(path)["revisions"]) == 2
        finally:
            browser.close()


def test_repeatability_fresh_storage_per_width_and_visual_comparison(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    project = call(route, method="POST", body={"name": "First visit", "template": "static-page",
        "files": {"layout.html": """<!doctype html><html lang="en"><head><title>Visits</title>
            <meta name="viewport" content="width=device-width, initial-scale=1"></head>
            <body>{{content}}<script>
            if (sessionStorage.visit || localStorage.visit || document.cookie.includes('visit=1')) {
              document.querySelector("h1").textContent = "Returning";
            }
            sessionStorage.visit = localStorage.visit = "1";
            document.cookie = "visit=1";
            </script></body></html>""", FILE: "<main><h1>First visit</h1></main>"}})
    path = f"{route}/{project['id']}"
    call(path + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Check sizes").click()
            check = page.get_by_role("button", name="Check repeatability")
            with page.expect_response(path + "/render", timeout=90000) as receipt:
                check.click()
                expect(page.get_by_role("button", name="Comparing loads…")).to_be_disabled()
            result = receipt.value.json()
            assert result["repeatability"]["identical"] and result["app_project"]["isolated"]
            assert all(item["headings"][0]["text"] == "First visit" for item in result["layout"])
            expect(page.locator(".size-repeat")).to_contain_text("Identical captures, 4/4")
            expect(page.locator(".size-shot")).to_have_count(2)
            page.get_by_role("button", name="Compare screenshots").click()
            dialog = page.get_by_role("dialog", name="Compare screenshots")
            expect(dialog).to_contain_text("Identical pixels")
            dialog.get_by_role("button", name="Load 1").click()
            expect(dialog.get_by_role("slider")).to_have_value("100")
            page.keyboard.press("Escape")
            page.get_by_role("button", name="Check again", exact=True).click()
            expect(page.locator(".size-repeat")).to_have_count(0, timeout=60000)
            expect(page.locator(".size-shot")).to_have_count(2)
            assert call(path)["revision"] == project["revision"]
        finally:
            browser.close()


def test_check_sizes_preview_cancel_apply_and_compare(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    project = call(route, method="POST", body={"name": "Field notes", "template": "static-page",
        "files": {FILE: '<h1 id="cover" style="width:620px;min-width:620px">Field notes</h1>'}})
    call(f"{route}/{project['id']}/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1366, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Check sizes").click()
            page.get_by_role("button", name="Check 4 widths").click()
            issue = page.get_by_role("button", name="Locate h1#cover", exact=False)
            issue.click(timeout=65000)
            cover = page.frame_locator(".canvas-stage iframe:not([aria-hidden=true])").locator("#cover")
            expect(page.locator(".size-target")).to_contain_text("Field notes")
            assert cover.evaluate("e => innerWidth") == 320
            fit = page.get_by_role("button", name="Fit width")
            fit.click()
            expect(cover).to_have_css("max-width", "100%")
            page.get_by_role("button", name="Cancel", exact=True).click()
            expect(cover).to_have_css("max-width", "none")
            fit.click()
            page.get_by_role("button", name="Apply ≤ 480 px").click()
            expect(cover).to_have_attribute("data-canvas-adapt", "fit-480", timeout=15000)
            expect(issue).to_be_disabled()
            page.get_by_role("button", name="Check again", exact=True).click()
            expect(page.locator(".size-shot")).to_have_count(2, timeout=65000)
            expect(page.locator(".size-issues")).to_have_count(0)
            page.get_by_role("button", name="Compare screenshots").click()
            dialog = page.get_by_role("dialog", name="Compare screenshots")
            expect(dialog).to_be_visible()
            dialog.get_by_role("slider").press("Home")
            expect(dialog.get_by_role("slider")).to_have_value("0")
            page.keyboard.press("Escape")
            expect(dialog).not_to_be_visible()
            expect(page.locator(".size-target")).to_contain_text("Field notes")
            expect(page.get_by_role("button", name="Select", exact=True)).to_have_attribute("aria-pressed", "true")
            for width in (320, 390, 480, 768, 1024, 1440):
                page.get_by_label("Preview width", exact=True).select_option(str(width))
                assert cover.evaluate("e => innerWidth") == width
                assert cover.evaluate("e => document.documentElement.scrollWidth") == width
                if width > 480:
                    expect(cover).to_have_css("width", "620px")
        finally:
            browser.close()


def test_mobile_colour_selection_and_return_to_application(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    project = call(route, method="POST", body={"name": "Sample controls", "template": "custom", "lang": "en",
        "files": {FILE: '<main style="--brand: #26509a"><button id="sample" type="button" '
                        'onclick="this.textContent=\'Saved\'">Save</button></main>'}})
    call(f"{route}/{project['id']}/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Inspector", exact=True).click()
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            sample = frame.locator("#sample")
            sample.click()
            chip = page.get_by_role("group", name="Project colours").get_by_role("button", name="brand")
            chip.click()
            expect(chip).to_have_attribute("aria-pressed", "true")
            expect(sample).to_have_css("background-color", "rgb(38, 80, 154)")
            page.get_by_role("button", name="Navigate", exact=True).click()
            expect(page.locator(".canvas-workspace")).to_have_attribute("data-tools-open", "false")
            sample.click()
            expect(sample).to_have_text("Saved")
            saved = call(f"{route}/{project['id']}")
            assert "var(--brand)" in saved["files"][FILE]
            assert len(saved["revisions"]) == 2
        finally:
            browser.close()


@pytest.mark.parametrize("touch", [False, True], ids=["mouse", "touch"])
def test_material_inspector_shows_mixed_selection_and_restores_each_surface(instance, touch):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    project = call(route, method="POST", body={"name": "Sample surfaces", "template": "custom", "lang": "en",
        "files": {FILE: '<style>#second{border:3px solid navy!important;box-shadow:none!important;backdrop-filter:none!important}</style>'
                        '<main><button id="first" style="background:teal!important">One</button>'
                        '<button id="second" style="background:orange">Two</button></main>'}})
    call(f"{route}/{project['id']}/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390 if touch else 1440, "height": 844}, has_touch=touch,
                                    locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            first, second = frame.locator("#first"), frame.locator("#second")
            if touch:  # a wider window opens in Select with the panel beside the page
                page.get_by_role("button", name="Inspector", exact=True).click()
            if touch:
                page.get_by_role("tab", name="Elements").tap()
                layers = page.locator(".canvas-layer-list")
                layers.get_by_role("button", name="One", exact=True).tap()
                page.get_by_role("tab", name="Design").tap()
            else:
                first.click()
            presets = page.get_by_role("group", name="Selection material")
            glass, paper = presets.get_by_role("button", name="Frosted"), presets.get_by_role("button", name="Paper")
            glass.click()
            expect(glass).to_have_attribute("aria-pressed", "true")
            if touch:
                page.get_by_role("tab", name="Elements").tap()
                page.get_by_role("checkbox", name="Select multiple layers").tap()
                layers.get_by_role("button", name="Two", exact=True).tap()
                expect(layers.get_by_role("button", pressed=True)).to_have_count(2)
                page.get_by_role("tab", name="Design").tap()
            else:
                second.click(modifiers=["Shift"])
            expect(glass).to_have_attribute("aria-pressed", "mixed")
            paper.click()
            expect(paper).to_have_attribute("aria-pressed", "true")
            expect(first).to_have_css("background-color", "rgb(0, 128, 128)")
            expect(second).to_have_css("background-color", "rgb(255, 165, 0)")
            expect(first).not_to_have_css("box-shadow", "none")
            observation = page.locator(".canvas-material-observation")
            expect(observation).to_contain_text("Two")
            expect(second).to_have_css("box-shadow", "none")
            page.get_by_role("button", name="Remove material").click()
            expect(observation).to_be_hidden()
            expect(first).to_have_css("background-color", "rgb(0, 128, 128)")
            expect(second).to_have_css("background-color", "rgb(255, 165, 0)")
            expect(paper).to_have_attribute("aria-pressed", "false")
            assert [step["action"] for step in call(f"{route}/{project['id']}")["history"]].count("edit") == 3
        finally:
            browser.close()


@pytest.mark.parametrize("touch", [False, True], ids=["mouse", "touch"])
def test_rectangle_selects_whole_siblings_and_shares_one_edit(instance, touch):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    source = ('<main style="min-width:calc(100vw + 12px);min-height:360px;padding:45px;display:flex;align-items:flex-start;gap:20px">'
              '<section id="card" style="padding:8px"><button id="child">Child</button></section>'
              '<button id="second">Second</button><button id="third">Third</button></main>')
    project = call(api, method="POST", body={"name": "Sample pieces", "template": "custom", "lang": "en",
                                            "files": {FILE: source}})
    project_api = api + "/" + project["id"]
    call(project_api + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390 if touch else 1440, "height": 844}, has_touch=touch,
                                    locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Select", exact=True).click()
            area = page.get_by_role("button", name="Rectangle select")
            activate = area.tap if touch else area.click
            activate()
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            card, second = frame.locator("#card").bounding_box(), frame.locator("#second").bounding_box()
            start = {"x": second["x"] + second["width"] + 2, "y": card["y"] + card["height"] + 2}
            end = {"x": card["x"] - 2, "y": min(card["y"], second["y"]) - 2}
            if touch:
                session = page.context.new_cdp_session(page)
                session.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [start]})
                session.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [end]})
            else:
                page.mouse.move(**start)
                page.mouse.down()
                page.mouse.move(**end, steps=4)
            expect(page.locator(".canvas-selection-rectangle")).to_be_visible()
            if touch:
                # A remote edit can reveal a partially visible neighbour while the finger stays down.
                scrolled = frame.locator("body").evaluate("() => { scrollBy({left:5,behavior:'instant'}); return scrollX }")
                assert scrolled >= 5
                session.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
            else:
                page.mouse.up()
            expect(area).to_have_attribute("aria-pressed", "false")
            activate()
            expect(area).to_have_attribute("aria-pressed", "true")
            page.keyboard.press("Escape")
            expect(area).to_have_attribute("aria-pressed", "false")
            if touch:  # a wider window opens in Select with the panel beside the page
                page.get_by_role("button", name="Inspector", exact=True).click()
            expect(page.get_by_text("2 elements", exact=True)).to_be_visible()
            assert call(project_api)["revision"] == project["revision"]
            page.get_by_role("group", name="Selection material").get_by_role("button", name="Paper").click()
            for selector in ("#card", "#second"):
                expect(frame.locator(selector)).to_have_attribute("style", re.compile("--canvas-material:paper"))
            for selector in ("#child", "#third"):
                assert not frame.locator(selector).evaluate("el => el.style.getPropertyValue('--canvas-material')")
            assert [step["action"] for step in call(project_api)["history"]].count("edit") == 1
            if touch:
                page.get_by_role("button", name="Back to canvas").tap()
            activate()
            card = frame.locator("#card").bounding_box()
            page.mouse.move(card["x"] + 3, card["y"] + 3)
            page.mouse.down()
            page.mouse.move(card["x"] + 9, card["y"] + 9)
            page.mouse.up()
            expect(page.get_by_text("The area contains no complete pieces.")).to_be_visible()
        finally:
            browser.close()


def test_duplicating_a_page_sibling_retains_a_live_form(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    api = url + "/design/api/app-projects"
    source = ('<form id="form"><textarea id="draft"></textarea><input type="checkbox">'
              '<output>0</output></form><script>draft.oninput = () => '
              'document.querySelector("output").value = draft.value.length</script>')
    project = call(api, method="POST", body={"name": "Sample form", "template": "custom", "files": {FILE: source}})
    project_url = f"{api}/{project['id']}"
    call(project_url + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Navigate", exact=True).click()
            draft = frame.locator("#draft")
            checkbox = frame.get_by_role("checkbox")
            checkbox.check()
            draft.fill("Card stock")
            draft.evaluate("el => { window.savedDraft = el; el.setSelectionRange(2, 7, 'backward'); }")
            insert = {"op": "insert", "component": "button", "to": "#form", "placement": "after"}
            endpoint = project_url + "/canvas/operations"
            original = call(endpoint, method="POST", body={"operations": [insert]})
            expect(frame.locator("#form ~ button")).to_have_count(1)
            call(endpoint, method="POST", body={"operations": [{"op": "duplicate"}], "targets": original["targets"]})
            expect(frame.locator("#form ~ button")).to_have_count(2)
            assert draft.evaluate("el => el === window.savedDraft && el === document.activeElement")
            assert draft.evaluate("el => [el.selectionStart, el.selectionEnd, el.selectionDirection]") == [2, 7, "backward"]
            expect(checkbox).to_be_checked()
            expect(frame.locator("output")).to_have_text("10")
            page.keyboard.type("X")
            expect(draft).to_have_value("CaXock")
            expect(frame.locator("output")).to_have_text("6")
        finally:
            browser.close()


def test_palette_inserts_before_and_after_a_selected_field(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    project = call(route, method="POST", body={"name": "Sample controls", "template": "custom",
        "files": {FILE: '<main><section><label for="draft">Draft</label><input id="draft"></section></main>'}})
    call(f"{route}/{project['id']}/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844}, has_touch=True, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            draft = frame.locator("#draft")
            draft.fill("Keep this draft")
            page.get_by_role("button", name="Inspector", exact=True).click()
            draft.click()
            page.get_by_role("button", name="Insert component", exact=True).click()
            group = page.get_by_role("group", name="Insert relative to selection")
            expect(group.get_by_role("button", name="Inside")).to_be_disabled()
            for position, selector in [("Before", "button + #draft"), ("After", "#draft + button")]:
                group.get_by_role("button", name=position).tap()
                expect(frame.locator(".piece-drop-label")).to_have_text(position + " · Draft")
                expect(frame.locator(".piece-drop")).to_be_visible()
                page.locator(".piece-tile").filter(has_text="Button").first.tap()
                expect(frame.locator(selector)).to_have_count(1)
                expect(frame.locator(".piece-drop")).to_be_hidden()
                expect(draft).to_have_value("Keep this draft")
                if position == "Before":
                    draft.click()
            saved = call(f"{route}/{project['id']}")
            assert [step["action"] for step in saved["history"]].count("edit") == 2
        finally:
            browser.close()


@pytest.mark.parametrize("width,lang", [(1440, "en"), (390, "es")])
def test_spacing_inspector_preserves_other_edges_during_a_shared_edit(instance, width, lang):
    from playwright.sync_api import expect, sync_playwright

    def label(spanish, english):
        return spanish if lang == "es" else english

    url = instance["url"]
    route = url + "/design/api/app-projects"
    source = ('<main><button id="sample" style="padding:8px 18px 12px 24px;'
              'margin:6px 16px 2px -4px">Paper sample</button></main>')
    project = call(route, method="POST", body={"name": "Paper samples", "template": "custom", "lang": lang, "files": {FILE: source}})
    base = route + "/" + project["id"]
    call(base + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 844 if width == 390 else 900}, locale=lang)
            page.goto(url + "/design/#/canvas/" + project["id"])
            if width == 390:  # a wider window opens in Select with the panel beside the page
                page.get_by_role("button", name="Inspector", exact=True).click()
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            piece = frame.locator("#sample")
            expect(piece).to_have_css("margin-left", "-4px")
            piece.click()
            expect(page.locator(".piece-heading")).to_contain_text("Paper sample")
            page.get_by_role("button", name=label("Texto y espaciado", "Type and spacing")).click()
            sides = page.get_by_role("group", name=label("Lados del espaciado", "Spacing sides"))
            mixed = page.get_by_role("slider", name=label("Relleno interior", "Padding"), exact=True)
            expect(mixed).to_have_attribute("aria-valuetext", label("Varios", "Mixed"))
            sides.get_by_role("button", name=label("Izquierdo", "Left")).click()
            margin = page.get_by_role("slider", name=label("Margen, Izquierdo", "Margin, Left"))
            expect(margin).to_have_value("-4")
            padding = page.get_by_role("slider", name=label("Relleno interior, Izquierdo", "Padding, Left"))
            expect(padding).to_have_value("24")
            padding.scroll_into_view_if_needed()
            box = padding.bounding_box()
            page.mouse.move(box["x"] + box["width"] * .52, box["y"] + box["height"] / 2)
            page.mouse.down()
            chosen = padding.input_value() + "px"
            assert chosen != "24px"
            expect(piece).to_have_css("padding-left", chosen)
            call(base + "/canvas/operations", method="POST", body={"targets": ["#sample"], "operations": [
                {"op": "style", "styles": {"padding-right": "41px"}}]})
            expect(piece).to_have_css("padding-right", "41px")
            expect(piece).to_have_css("padding-left", chosen)
            page.mouse.up()
            expect(piece).to_have_css("padding-left", chosen)
            expect(piece).to_have_css("padding-top", "8px")
            expect(piece).to_have_css("padding-bottom", "12px")
            margin.focus()
            page.keyboard.down("ArrowLeft")
            expect(piece).to_have_css("margin-left", "-5px")
            page.keyboard.press("Escape")
            page.keyboard.up("ArrowLeft")
            expect(piece).to_have_css("margin-left", "-4px")
            expect(margin).to_have_value("-4")
            with page.expect_response(lambda response: response.url == base + "/canvas/operations") as saved:
                margin.press("ArrowLeft")
            assert saved.value.json()["changed"]
            expect(piece).to_have_css("margin-left", "-5px")
            if width == 390:
                page.get_by_role("button", name=label("Volver al lienzo", "Back to canvas")).click()
            undo = page.get_by_role("button", name=label("Deshacer", "Undo"), exact=True)
            undo.click()
            expect(piece).to_have_css("margin-left", "-4px")
            expect(piece).to_have_css("padding-left", chosen)
            undo.click()
            expect(piece).to_have_css("padding-left", "24px")
            expect(piece).to_have_css("padding-right", "41px")
            edits = [step for step in call(base)["history"] if step["action"] == "edit"]
            assert len(edits) == 3
            redo = page.get_by_role("button", name=label("Rehacer", "Redo"), exact=True).first
            redo.click()
            expect(piece).to_have_css("padding-left", chosen)
            expect(redo).to_be_enabled()
            redo.press("Control+Shift+z")
            expect(piece).to_have_css("margin-left", "-5px")
            expect(piece).to_have_css("padding-right", "41px")
            expect(redo).to_be_disabled()
        finally:
            browser.close()


@pytest.mark.parametrize("width,lang", [(1440, "en"), (390, "es")])
def test_gradient_inspector_edits_authored_stops_and_recovers_them_from_history(instance, width, lang):
    from playwright.sync_api import expect, sync_playwright

    es = lang == "es"
    def label(spanish, english):
        return spanish if es else english

    url = instance["url"]
    route = url + "/design/api/app-projects"
    source = ('<main style="--bs-accent-base:#463a7a;--bs-amber-025:#ffeaca"><button id="sample" '
              'style="background-color:#243447;background-image:linear-gradient(90deg, '
              'rgba(0, 100, 200, 0.6) 15%, rgb(200, 80, 40) 85%)">Ink sample</button></main>')
    project = call(route, method="POST", body={"name": "Print samples", "template": "custom", "lang": lang, "files": {FILE: source}})
    base = f"{route}/{project['id']}"
    call(base + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": width, "height": 844 if es else 900}, locale=lang)
            page.goto(url + "/design/#/canvas/" + project["id"])
            if width == 390:  # a wider window opens in Select with the panel beside the page
                page.get_by_role("button", name="Inspector", exact=True).click()
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            piece = frame.locator("#sample")
            piece.click()
            colours = page.get_by_role("group", name=label("Colores del proyecto", "Project colours"))
            expect(colours.get_by_role("button", name=label("Acento", "Accent"), exact=True)).to_be_visible()
            expect(colours.get_by_role("button", name=label("Ámbar claro", "Light amber"), exact=True)).to_be_visible()
            editor = page.get_by_role("group", name=label("Degradado", "Gradient"), exact=True)
            end = editor.get_by_label(label("Final del degradado", "Gradient end"))
            expect(end).to_have_value("#c85028")
            angle = editor.get_by_role("slider")
            expect(angle).to_have_value("90")
            angle.press("ArrowRight")
            expect(piece).to_have_css("background-image", re.compile(r"91deg.*0\.6\) 15%.*85%"))
            end.fill("#559988")
            expect(piece).to_have_css("background-image", re.compile(r"91deg.*rgb\(85, 153, 136\) 85%"))
            editor.get_by_role("button", name=label("Quitar degradado", "Remove gradient")).click()
            expect(piece).to_have_css("background-image", "none")
            expect(piece).to_have_css("background-color", "rgb(36, 52, 71)")
            page.get_by_role("button", name=label("Deshacer", "Undo"), exact=True).first.click()
            expect(end).to_have_value("#559988")
            expect(angle).to_have_value("91")
            assert "91deg" in call(base)["files"][FILE]
        finally:
            browser.close()


def test_resize_can_restore_a_concurrent_measure_without_reverting_other_styles(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    project = call(route, method="POST", body={"name": "Shared controls", "template": "custom", "lang": "en",
        "files": {FILE: '<main><button id="sample" style="box-sizing:border-box;height:56px">Save</button></main>'}})
    base = f"{route}/{project['id']}"
    call(base + "/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Select", exact=True).click()
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            piece = frame.locator("#sample")
            piece.click()
            handle = frame.locator('.canvas-handle[data-property="height"]:not([hidden])')
            expect(handle).to_be_visible()
            box = handle.bounding_box()
            x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
            page.mouse.move(x, y)
            page.mouse.down()
            page.mouse.move(x, y + 24, steps=4)
            expect(piece).to_have_css("height", "80px")
            call(base + "/canvas/operations", method="POST", body={"targets": ["#sample"], "operations": [
                {"op": "style", "styles": {"height": "148px", "color": "#275298"}}]})
            expect(piece).to_have_css("color", "rgb(39, 82, 152)")
            page.mouse.up()
            notice = page.locator(".canvas-size-overlap")
            expect(notice).to_contain_text("80 px")
            notice.get_by_role("button", name="Restore 148px").click()
            expect(piece).to_have_css("height", "148px")
            expect(notice).to_be_hidden()
            expect(piece).to_have_css("color", "rgb(39, 82, 152)")
            saved = call(base)["files"][FILE]
            assert "148px" in saved and "#275298" in saved
        finally:
            browser.close()


def test_primary_handle_nests_and_history_works_from_both_documents(instance):
    from playwright.sync_api import expect, sync_playwright

    route = instance["url"] + "/design/api/app-projects"
    source = ('<style>section{margin:12px;padding:12px;min-height:84px;border:1px solid;background:#fff}</style>'
              '<main style="padding:16px"><section id="draft"><button id="piece">Stitch</button></section>'
              '<section id="stored"><p>Samples</p><strong>12</strong></section></main>')
    project = call(route, method="POST", body={"name": "Sample drawer", "template": "custom", "files": {FILE: source}})
    call(f"{route}/{project['id']}/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-GB")
            page.add_init_script("""window.addEventListener('message', event => {
                if (event.data?.type === 'dock/select') window.testSelectedTag = event.data.selection[0]?.tag;
            })""")
            page.goto(instance["url"] + "/design/#/canvas/" + project["id"])
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            page.get_by_role("button", name="Select", exact=True).click()
            card = frame.locator("#stored")
            box = card.bounding_box()
            y = box["y"] + box["height"] / 2
            page.mouse.click(box["x"] - 14, y)
            page.wait_for_function("window.testSelectedTag === 'main'")
            page.mouse.click(box["x"] - 3, y)
            page.wait_for_function("window.testSelectedTag === 'section'")
            frame.locator("#piece").click()
            grip = frame.get_by_role("button", name="Drag to place")
            expect(grip).to_be_visible()
            start = grip.bounding_box()
            target = frame.locator("#stored p").bounding_box()
            page.mouse.move(start["x"] + start["width"]/2, start["y"] + start["height"]/2)
            page.mouse.down()
            page.mouse.move(target["x"] + target["width"]/2, target["y"] + target["height"]/2, steps=8)
            expect(frame.locator(".piece-drop-label")).to_have_text("Inside · Samples")
            expect(frame.locator(".piece-drop-container")).to_be_visible()
            expect(frame.locator(".piece-drop")).to_be_visible()
            page.mouse.up()
            expect(frame.locator("#stored > #piece")).to_have_count(1)
            undo = page.get_by_role("button", name="Undo", exact=True).first
            redo = page.get_by_role("button", name="Redo", exact=True).first
            expect(undo).to_be_enabled()
            undo.press("Control+z")
            expect(frame.locator("#draft > #piece")).to_have_count(1)
            redo.click()
            expect(frame.locator("#stored > #piece")).to_have_count(1)
            frame.locator("#piece").press("Control+z")
            expect(frame.locator("#draft > #piece")).to_have_count(1)
            frame.locator("#piece").press("Control+Shift+z")
            expect(frame.locator("#stored > #piece")).to_have_count(1)
            page.reload()
            expect(frame.locator("#stored > #piece")).to_have_count(1)
            receipt = call(f"{route}/{project['id']}")
            assert sum(step["action"] == "edit" for step in receipt["history"]) == 1
        finally:
            browser.close()


def test_choose_a_layer_destination_with_the_keyboard(instance):
    from playwright.sync_api import expect, sync_playwright

    url = instance["url"]
    route = url + "/design/api/app-projects"
    project = call(route, method="POST", body={"name": "Sample layers", "template": "custom",
        "files": {FILE: '<main><section id="from" aria-label="Inbox"><button id="sample">Piece</button></section>'
                        '<section id="to" aria-label="Archive"><button id="other">Stored</button></section></main>'}})
    call(f"{route}/{project['id']}/preview", method="POST", body={"operation": "start"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844}, locale="en-GB")
            page.goto(url + "/design/#/canvas/" + project["id"])
            page.get_by_role("button", name="Inspector", exact=True).click()
            page.get_by_role("tab", name="Elements").click()
            layers = page.locator(".canvas-layer-list")
            source = layers.get_by_role("button", name="Piece", exact=True)
            source.focus()
            source.press("Enter")
            expect(source).to_have_attribute("aria-pressed", "true")
            expect(source).to_be_focused()
            move = page.get_by_role("button", name="Move to another layer…")
            move.click()
            position = page.get_by_label("Place selection")
            position.press("Escape")
            expect(move).to_be_focused()
            move.press("Enter")
            expect(source).to_be_disabled()
            target = layers.get_by_role("button", name="Stored", exact=True)
            expect(target).to_be_disabled()
            position.select_option("after")
            frame = page.frame_locator(".canvas-workspace iframe:not([aria-hidden=true])")
            target.focus()
            expect(frame.locator(".piece-drop-label")).to_have_text("After · Stored")
            expect(frame.locator(".piece-drop")).to_be_visible()
            target.press("Enter")
            expect(frame.locator("#to > #other + #sample")).to_have_count(1)
            expect(frame.locator(".piece-drop")).to_be_hidden()
            saved = call(f"{route}/{project['id']}")
            assert [step["action"] for step in saved["history"]].count("edit") == 1
        finally:
            browser.close()


def test_canvas_assistant_end_to_end(instance):
    from playwright.sync_api import expect, sync_playwright

    url, world, pc, spark = instance["url"], instance["world"], instance["pc"], instance["spark"]
    pc.available = False  # the configured endpoint is off: the placed Spark answers
    created = call(url + "/design/api/app-projects?ui_lang=es", method="POST", body={
        "name": "Registro de socios", "template": "custom", "lang": "es", "files": {FILE: PAGE}})
    project = created["id"]
    errors = []

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu", "--mute-audio"])
        try:
            context = browser.new_context(locale="es-ES", viewport={"width": 1440, "height": 900}, service_workers="block")
            context.add_init_script("localStorage.setItem('vitruvius-lang', 'es')")
            context.add_init_script(CURSOR_RECORDER)
            # The conversation is the tab in view until the preview opens, so the panel is there from the start.
            context.add_init_script("""if (window.top === window) {
              window.__e2e = {turns: [], destinations: []};
              addEventListener('hoard:copilot-destination', event => __e2e.destinations.push(event.detail.destination));
              let host;
              Object.defineProperty(window, 'hoardCopilot', {get: () => host, set: value => {
                host = Object.assign(value, {onDestination: value => __e2e.destinations.push('hook:' + value),
                                             onTurn: fields => { __e2e.turns.push(fields.message); }});
              }});
            }""")
            call(f"{url}/design/api/app-projects/{project}/agent-edits", method="POST", body={"mode": "direct"})   # proposed edits have their own tests
            page = context.new_page()
            hub = "/api/family/hub/"      # there is no Hub here: its tray does not answer
            page.on("console", lambda message: message.type == "error" and hub not in message.location["url"] and errors.append(f"{message.text} {message.location['url']}"))
            page.on("pageerror", lambda error: errors.append(str(error)))

            # 1. The project opens in the canvas; the preview carries the bridge's two metas.
            page.goto(f"{url}/design/#/canvas/{project}", wait_until="domcontentloaded")
            frame_element = page.locator(".canvas-workspace iframe:not([aria-hidden='true'])")
            expect(frame_element).to_be_visible(timeout=30000)
            preview = frame_element.element_handle().content_frame()
            preview.locator("form#signup input[name=phone]").wait_for(timeout=30000)
            metas = preview.evaluate("""() => Object.fromEntries(['hoard-bridge-namespace', 'hoard-bridge-source-attribute']
                .map(name => [name, document.querySelector(`meta[name="${name}"]`)?.content ?? null]))""")
            assert metas == {"hoard-bridge-namespace": "vitruvius", "hoard-bridge-source-attribute": "data-vsrc"}
            assert preview.locator("[data-vsrc]").count() > 0

            # 2. The assistant panel shows which assistant answers (and the page's own hooks hear it).
            page.get_by_role("tab", name="Conversación").click()      # the panel opens with the tab
            panel = page.locator("#canvas-conversation .hoard-copilot")
            # Both simulated endpoints listen on this computer, so the relay names either «PC» (a placed address on the
            # loopback is this computer); which one answered is checked on the endpoints themselves below.
            destination = panel.locator(".hoard-copilot-conversation-tools > p[role=status]").first
            expect(destination).to_have_text("Faustus · PC", timeout=15000)
            chat = panel.locator("faustus-chat")
            expect(chat.get_by_role("textbox", name="Mensaje")).to_be_visible(timeout=15000)

            # 3. A turn whose simulated flow removes a form control.
            chat.get_by_role("textbox", name="Mensaje").fill(EDIT_REQUEST)
            chat.get_by_role("button", name="Enviar").click()
            expect(chat).to_have_attribute("data-ended", "1", timeout=60000)
            receipt = world.edit["receipt"]
            assert page.evaluate("window.__e2e") == {"turns": [EDIT_REQUEST], "destinations": ["pc", "hook:pc"]}
            assert world.edit["endpoint"] == "spark"
            expect(preview.locator("input[name=phone]")).to_have_count(0, timeout=15000)
            history = page.locator("#canvas-history-entries")
            more = page.get_by_role("button", name="Ver el historial completo")
            if more.count():  # only offered once the history is longer than its recent part
                more.click()
            expect(history.get_by_text(REMOVAL, exact=True)).to_be_visible(timeout=10000)
            saved = call(f"{url}/design/api/app-projects/{project}")
            step = next(step for step in saved["history"] if step.get("revision") == receipt["revision"])
            assert step["author"].get("via") == "copilot", step["author"]
            tools = call(f"{url}/design/api/app-projects/{project}/panel-tools")
            assert [{key: row[key] for key in ("edit_tools", "reason", "candidates")} for row in tools["turns"]] == [
                {"edit_tools": True, "reason": "ok", "candidates": 1}]

            # 4. The assistant's cursor, with its name, went to the element with the source attribute, stayed through
            # the live refresh and moved to its target there. The cursor glides to the new position, so wait (bounded)
            # until its latest recorded position on the new revision is the expected one before reading the log.
            try:
                preview.wait_for_function("""revision => {
                  const last = (window.__cursorLog || []).at(-1);
                  return Boolean(last && last.revision === revision && last.expected && last.x !== null
                    && Math.abs(last.x - last.expected[0]) <= 2 && Math.abs(last.y - last.expected[1]) <= 2);
                }""", arg=receipt["revision"], timeout=10000)
            except Exception:  # noqa: BLE001 - the assertions below report the log the cursor left
                pass
            log = preview.evaluate("window.__cursorLog")
            (instance["base"] / "cursor.json").write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")
            assert log, "the assistant cursor never appeared in the preview"
            shown = [row for row in log if row["opacity"] == "1" and row["x"] is not None]
            assert shown and {row["name"] for row in shown} == {ACTOR["name"]}
            assert len({row["node"] for row in log}) == 1, "the cursor was recreated instead of kept"
            before = [row for row in shown if row["revision"] == created["revision"]]
            after = [row for row in shown if row["revision"] == receipt["revision"]]
            # Before the refresh it points at the element the change starts at: the field being removed.
            assert before and before[-1]["source"] == FILE + ":5:1", log
            assert (before[-1]["x"], before[-1]["y"]) == tuple(before[-1]["expected"]), log
            assert after, ("the cursor did not survive the live refresh", log)
            settled = after[-1]
            # After it, the next field holds that source position (and a different height): the cursor moved onto it.
            assert settled["source"] == FILE + ":5:1" and settled["expected"], log
            assert settled["y"] != before[-1]["y"], log
            assert abs(settled["x"] - settled["expected"][0]) <= 2 and abs(settled["y"] - settled["expected"][1]) <= 2, log

            # 5. Stop in the middle of a turn and resume with the page reloaded: the same assistant answers.
            chat.get_by_role("textbox", name="Mensaje").fill(LONG_REQUEST)
            chat.get_by_role("button", name="Enviar").click()
            expect(chat).to_have_attribute("data-state", "running")
            deadline = time.monotonic() + 15
            while not world.long_run and time.monotonic() < deadline:
                time.sleep(0.1)
            assert world.long_run["endpoint"] == "spark"
            spark.available, pc.available = False, True  # a new check now picks the configured endpoint
            page.reload(wait_until="domcontentloaded")
            page.get_by_role("tab", name="Conversación").click()      # the panel opens with the tab
            chat = page.locator("#canvas-conversation faustus-chat")
            expect(chat).to_have_attribute("data-state", "running", timeout=20000)
            deadline = time.monotonic() + 15
            while "resumed_on" not in world.long_run and time.monotonic() < deadline:
                time.sleep(0.1)
            assert world.long_run.get("resumed_on") == "spark"
            status = page.locator("#canvas-conversation .hoard-copilot-conversation-tools > p[role=status]").first
            expect(status).to_have_text("Faustus · PC", timeout=10000)
            chat.get_by_role("button", name="Detener").click()
            expect(chat).to_have_attribute("data-stopped", "true", timeout=15000)
            expect(chat).to_have_attribute("data-state", "idle", timeout=15000)
            expect(page.get_by_text("No se pudo confirmar que el trabajo se haya detenido.", exact=False)).to_have_count(0)
            assert ("POST", "/api/chat/stop/" + SESSION) in spark.chat_requests()
            assert pc.chat_requests() == [], pc.requests

            # 6. The page of the modules opens the shared launcher.
            root = context.new_page()
            root.on("console", lambda message: message.type == "error" and hub not in message.location["url"] and errors.append(f"root: {message.text} {message.location['url']}"))
            root.on("pageerror", lambda error: errors.append("root: " + str(error)))
            root.goto(url + "/modules", wait_until="domcontentloaded")
            root.locator(".hoard-copilot-toggle").click()
            aside = root.locator("aside.hoard-copilot")
            expect(aside.locator("faustus-chat")).to_be_attached(timeout=15000)
            expect(aside.locator(".hoard-copilot-conversation-tools")).to_have_count(0)
            from hoard_link.copilot_launcher import LAUNCHER_JS
            served = root.evaluate("async () => (await fetch('/api/copilot/launcher.js')).text()")
            assert served.startswith(LAUNCHER_JS)
            root.close()
        except BaseException:
            # What the run saw, next to the app's log, for the person reading the failure.
            try:
                (instance["base"] / "diagnostics.json").write_text(json.dumps({
                    "errors": errors, "pc": pc.requests, "spark": spark.requests, "long_run": world.long_run,
                    "edit": world.edit, "frames": [(frame.url, frame.is_detached()) for frame in page.frames],
                    "conversation": page.locator("#canvas-conversation").inner_html(timeout=2000),
                }, indent=1, ensure_ascii=False), encoding="utf-8")
            except Exception:  # noqa: BLE001 - diagnostics must not hide the failure
                pass
            raise
        finally:
            browser.close()

    # 7. No errors in the browser console.
    assert errors == []

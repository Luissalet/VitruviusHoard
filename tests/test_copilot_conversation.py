"""The Canvas route and launcher use the selected Faustus and rename an existing session."""
import asyncio
import base64
import os
import time
from urllib.parse import parse_qs

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient
import httpx
import pytest

from hoard_link import copilot as shared_copilot, where as shared_where
from vitruvius_hoard.copilot_host import RELAY_OPTIONS
from vitruvius_hoard.hoard_link import copilot, fam_open, where
from vitruvius_hoard.hoard_link.service import install_error_handlers


PC = "http://127.0.0.1:7000"
SPARK = "https://spark3.test.invalid"
HOST = "https://vitruvius.test.invalid"
SESSION = "session-fixture"
CONVERSATION = "/api/hoard-copilot/conversations/" + SESSION
RENAME = "/api/session/" + SESSION
HEADER = "X-Hoard-Copilot-Destination"
# The panel asks which Faustus answers now; a plain read answers from memory.
INFO = "/api/copilot/info?recheck=1"

PANEL = """
customElements.define('faustus-chat', class extends HTMLElement {
  session = 'session-fixture';
  connectedCallback() { this.refreshConversations(); }
  async refreshConversations() {
    const response = await this.fetch(location.origin + '/api/hoard-copilot/conversations/' + this.session);
    if (response.ok) this.textContent = (await response.json()).name;
  }
  async loadHistory() {}
});
"""
PAGE = """
<!doctype html><html lang="es"><meta charset="utf-8"><body>
<button id="open">Abrir conversación</button><div id="slot" data-hoard-copilot-inline-slot></div>
<script>
  window.hoardCopilot = { context: () => ({ project: { external_project_id: 'fixture-project' } }) };
  document.querySelector('#open').onclick = event => window.dispatchEvent(new CustomEvent('hoard:copilot-open',
    { detail: { container: document.querySelector('#slot'), trigger: event.currentTarget } }));
</script>
<script type="module" src="/api/copilot/launcher.js"></script>
</body></html>
"""


def fake_app(monkeypatch, tmp_path, modules=(copilot, where), *, panel_js=PANEL, **options):
    relay, placement = modules
    state = {"online": {PC, SPARK}, "name": "Título inicial", "rename_status": 200, "patches": [],
             "delays": {}, "probes": [], "cancelled": [], "history": [],
             "panel_delay": 0, "panel_status": 200}
    document = {"location": "sparks", "node": "Spark 3", "urls": {"faustus": SPARK}, "job": {"running": False}}
    monkeypatch.setattr(placement, "current", lambda hub=None: document)

    async def upstream(request):
        base = str(request.url).removesuffix(request.url.path)
        assert base in {PC, SPARK}
        assert request.headers["authorization"] == "Bearer fixture-token"
        path = request.url.path
        capabilities = request.method == "GET" and path == "/api/hoard-copilot/capabilities"
        if capabilities:
            state["probes"].append(base)
            try:
                await asyncio.sleep(state["delays"].get(base, 0))
            except asyncio.CancelledError:
                state["cancelled"].append(base)
                raise
        if base not in state["online"]:
            raise httpx.ConnectError("Offline", request=request)
        if capabilities:
            return httpx.Response(200, json={"contract_version": "1.0"})
        if request.method == "GET" and path == "/api/hoard-copilot/panel.js":
            await asyncio.sleep(state["panel_delay"])
            return httpx.Response(state["panel_status"], text=panel_js,
                                  headers={"content-type": "application/javascript"})
        if request.method == "POST" and path == "/api/chat_stream":
            return httpx.Response(200, json={"ok": True})
        if request.method == "POST" and path == "/api/chat/stop/" + SESSION:
            return httpx.Response(200, json={"stopped": True})
        if request.method == "GET" and path == CONVERSATION:
            return httpx.Response(200, json={"session_id": SESSION, "name": state["name"]})
        if request.method == "PATCH" and path == RENAME:
            assert request.headers["content-type"].startswith("application/x-www-form-urlencoded")
            name = parse_qs(request.content.decode())["name"][0]
            state["patches"].append((base, name))
            if state["rename_status"] != 200:
                return httpx.Response(state["rename_status"])
            state["name"] = name
            return httpx.Response(200, json={"id": SESSION, "name": name})
        pytest.fail(f"Unexpected request to the fake Faustus: {request.method} {path}")

    real_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(upstream), **kwargs))
    app = FastAPI()
    install_error_handlers(app)
    relay.install_copilot(app, "vitruvius", tmp_path, faustus_urls=[PC], token="fixture-token", inject=False,
                          **{**RELAY_OPTIONS, **options})

    @app.get("/")
    def page():
        return HTMLResponse(PAGE)

    @app.get("/design/api/app-projects/{project_id}")
    def history(project_id: str):
        return {"id": project_id, "history": state["history"]}

    return TestClient(app, base_url=HOST), state


def test_canvas_launcher_guides_the_assistant_to_finish_after_an_accepted_edit(monkeypatch, tmp_path):
    client, _ = fake_app(monkeypatch, tmp_path)
    launcher = client.get("/api/copilot/launcher.js")
    assert launcher.status_code == 200
    assert (
        "Tras una edición aceptada, el Lienzo ya muestra el resultado, así que termina el turno "
        "con una línea que diga qué cambió y omite las capturas y lecturas de ficheros para verificarlo."
    ) in launcher.text
    assert (
        "After an accepted edit, the Canvas already shows the result, so finish the turn with one "
        "line describing what changed and skip screenshots and file reads for verification."
    ) in launcher.text


def test_canvas_launcher_prefers_the_simple_form_for_one_patch(monkeypatch, tmp_path):
    client, _ = fake_app(monkeypatch, tmp_path)
    launcher = client.get("/api/copilot/launcher.js")
    assert launcher.status_code == 200
    assert "envía file, old y new como cadenas de primer nivel" in launcher.text
    assert "send file, old and new as top-level strings" in launcher.text


def test_canvas_launcher_guides_the_assistant_to_recover_from_a_literal_mismatch(monkeypatch, tmp_path):
    client, _ = fake_app(monkeypatch, tmp_path)
    launcher = client.get("/api/copilot/launcher.js")
    assert launcher.status_code == 200
    assert (
        "Si un parche falla porque el texto no coincide, vuelve a leer el fichero y usa el texto "
        "exacto o reescribe el fichero entero con app_project_update."
    ) in launcher.text
    assert (
        "If a patch fails because the text does not match, read the file again and use the exact "
        "text or rewrite the whole file with app_project_update."
    ) in launcher.text


@pytest.mark.parametrize("modules", [(copilot, where), (shared_copilot, shared_where)])
def test_destination_tracks_the_endpoint_that_answers(monkeypatch, tmp_path, modules):
    client, state = fake_app(monkeypatch, tmp_path, modules)
    assert client.get(INFO).json()["destination"] == "pc"

    proxy = "/api/copilot/proxy"
    state["online"] = {SPARK}
    failed = client.post(proxy, json={"path": CONVERSATION})
    assert failed.status_code == 503 and failed.headers[HEADER] == "connection_lost"
    response = client.get(INFO)
    assert response.json()["destination"] == "spark:3"
    assert response.json()["settings_url"] == SPARK + "/studio/settings"
    assert client.post(proxy, json={"path": CONVERSATION}).headers[HEADER] == "spark:3"

    state["online"] = set()
    unavailable = client.get(INFO)
    assert unavailable.status_code == 503
    assert unavailable.headers[HEADER] == "unavailable"
    failed = client.post(proxy, json={"path": CONVERSATION})
    assert failed.status_code == 503 and failed.headers[HEADER] == "unavailable"


@pytest.mark.parametrize("modules", [(copilot, where), (shared_copilot, shared_where)])
def test_fast_destination_wins_and_is_preferred_on_recheck(monkeypatch, tmp_path, modules):
    client, state = fake_app(monkeypatch, tmp_path, modules)
    state["delays"][PC] = 3
    assert client.get(INFO).json()["destination"] == "spark:3"
    assert state["probes"] == [PC, SPARK]
    assert state["cancelled"] == [PC]

    state["probes"].clear()
    state["delays"].clear()
    assert client.get(INFO).json()["destination"] == "spark:3"
    assert state["probes"] == [SPARK]


def plain_info(client):
    started = time.monotonic()
    response = client.get("/api/copilot/info")
    return response, time.monotonic() - started


def count_placements(monkeypatch):
    calls = []
    original = where.current
    monkeypatch.setattr(where, "current", lambda hub=None: calls.append(hub) or original(hub))
    return calls


def test_a_cold_plain_read_answers_from_memory_and_checks_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(fam_open, "installed_script", lambda: None)
    client, state = fake_app(monkeypatch, tmp_path)
    placements = count_placements(monkeypatch)
    space = (tmp_path / "copilot-space-id").read_text(encoding="utf-8").strip()
    state["online"] = set()
    state["delays"] = {PC: 2, SPARK: 2}
    for _ in range(5):
        response, elapsed = plain_info(client)
        assert response.status_code == 200 and elapsed < 0.5
        assert response.json() == {
            "app_id": "vitruvius", "app_name": "vitruvius", "data_space_id": space,
            "panel_url": "/api/copilot/panel.js", "server": "/", "tool_server_id": "vitruvius",
            "settings_url": None, "destination": "unknown"}
    assert placements == [] and state["probes"] == []


def test_a_plain_read_reports_the_last_published_destination(monkeypatch, tmp_path):
    client, state = fake_app(monkeypatch, tmp_path)
    placements = count_placements(monkeypatch)
    assert client.get(INFO).json()["destination"] == "pc"  # the panel's recheck publishes
    checks = (len(placements), list(state["probes"]))
    state["delays"] = {PC: 2, SPARK: 2}
    response, elapsed = plain_info(client)
    assert elapsed < 0.5 and response.json()["destination"] == "pc"
    assert response.json()["settings_url"] == PC + "/studio/settings"
    assert (len(placements), state["probes"]) == checks
    state["online"], state["delays"] = {SPARK}, {}
    assert client.post("/api/copilot/proxy", json={"path": CONVERSATION}).status_code == 503  # PC lost
    assert client.post("/api/copilot/proxy", json={"path": CONVERSATION}).headers[HEADER] == "spark:3"
    assert plain_info(client)[0].json()["destination"] == "spark:3"  # the relay published Spark 3
    state["online"] = set()
    assert client.get(INFO).status_code == 503
    response, elapsed = plain_info(client)
    assert response.status_code == 200 and elapsed < 0.5
    assert response.json()["destination"] == "unknown" and response.json()["settings_url"] is None


def test_relay_passes_the_native_rename_form(monkeypatch, tmp_path):
    client, state = fake_app(monkeypatch, tmp_path)
    envelope = {"path": RENAME, "method": "PATCH", "content_type": "application/x-www-form-urlencoded",
                "raw_body": base64.b64encode(b"name=Apuntes+del+estudio").decode("ascii")}
    response = client.post("/api/copilot/proxy", json=envelope)
    assert response.json() == {"id": SESSION, "name": "Apuntes del estudio"}
    assert state["patches"] == [(PC, "Apuntes del estudio")]
    assert client.post("/api/copilot/proxy", json={"path": CONVERSATION}).json()["name"] == "Apuntes del estudio"


@pytest.mark.skipif(os.getenv("VITRUVIUS_BROWSER_TESTS") != "1", reason="Set VITRUVIUS_BROWSER_TESTS=1 for the Chrome test")
def test_inline_conversation_retries_a_failed_module_import(monkeypatch, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    client, state = fake_app(monkeypatch, tmp_path, panel_js="""
        customElements.define('faustus-chat', class extends HTMLElement {
          connectedCallback() { this.attachShadow({mode: 'open'}).append(document.createElement('textarea')); }
        });
    """)
    state["panel_status"] = 503

    def respond(route):
        request = route.request
        if not request.url.startswith(HOST + "/"):
            return route.abort()
        response = client.request(request.method, request.url, content=request.post_data_buffer,
                                  headers=request.headers)
        route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu", "--mute-audio"])
        try:
            page = browser.new_page(viewport={"width": 390, "height": 850})
            page.route("**/*", respond)
            page.goto(HOST)
            page.locator("#open").click()
            retry = page.get_by_role("button", name="Reintentar")
            playwright.expect(retry).to_be_visible()
            state["panel_status"] = 200
            retry.click()
            playwright.expect(page.locator("faustus-chat textarea")).to_be_visible()
        finally:
            browser.close()


def test_panel_module_has_a_short_header_deadline(monkeypatch, tmp_path):
    client, state = fake_app(monkeypatch, tmp_path, panel_timeout=0.02)
    state["panel_delay"] = 0.15
    response = client.get("/api/copilot/panel.js")
    assert response.status_code == 504
    state["panel_delay"] = 0
    assert client.get("/api/copilot/panel.js").status_code == 200


@pytest.mark.skipif(os.getenv("VITRUVIUS_BROWSER_TESTS") != "1", reason="Set VITRUVIUS_BROWSER_TESTS=1 for the Chrome test")
def test_inline_conversation_renames_and_handles_unavailable_faustus(monkeypatch, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    client, state = fake_app(monkeypatch, tmp_path)

    pending_info = []
    hold_info = True

    def respond(route):
        request = route.request
        if hold_info and request.url == HOST + INFO:
            pending_info.append(route)
            return
        if not request.url.startswith(HOST + "/"):
            return route.abort()
        response = client.request(request.method, request.url, content=request.post_data_buffer,
                                  headers=request.headers)
        return route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu", "--mute-audio"])
        try:
            page = browser.new_page(viewport={"width": 390, "height": 850})
            page.route("**/*", respond)
            state["online"] = set()
            page.goto(HOST)
            with page.expect_request(HOST + INFO):
                page.get_by_role("button", name="Abrir conversación").click()
            playwright.expect(page.get_by_text("Buscando Faustus…", exact=True)).to_be_visible()
            assert len(pending_info) == 1
            hold_info = False
            respond(pending_info.pop())
            playwright.expect(page.get_by_role("alert")).to_contain_text("Ningún Faustus responde")
            state["online"] = {PC, SPARK}
            page.get_by_role("button", name="Reintentar").click()
            playwright.expect(page.get_by_text("Faustus · PC")).to_be_visible()
            chat = page.locator("faustus-chat")
            playwright.expect(chat).to_have_text("Título inicial")
            mounted = chat.element_handle()

            close = page.get_by_role("button", name="Cerrar Faustus")
            opener = page.get_by_role("button", name="Abrir conversación")
            close.click()
            state["online"].clear()
            with page.expect_response(HOST + INFO) as reopened:
                opener.click()
            assert reopened.value.status == 503
            playwright.expect(page.get_by_text("Ningún Faustus responde.", exact=True)).to_be_visible()

            close.click()
            state["online"] = {SPARK}
            opener.click()
            playwright.expect(page.get_by_text("Faustus · Spark 3")).to_be_visible()
            assert mounted.evaluate("(element) => element === document.querySelector('faustus-chat')")
            assert state["patches"] == []

            page.get_by_text("Renombrar conversación").click()
            page.get_by_label("Nuevo nombre").fill("Notas del encargo")
            state["rename_status"] = 404
            page.get_by_role("button", name="Guardar").click()
            playwright.expect(page.get_by_text("Este Faustus no permite renombrar conversaciones.")).to_be_visible()
            assert state["name"] == "Título inicial"

            state["rename_status"] = 200
            page.get_by_role("button", name="Guardar").click()
            playwright.expect(page.get_by_text("Nombre guardado.")).to_be_visible()
            playwright.expect(page.locator("faustus-chat")).to_have_text("Notas del encargo")
            assert state["patches"] == [(SPARK, "Notas del encargo")] * 2
        finally:
            browser.close()


STOP_PANEL = """
customElements.define('faustus-chat', class extends HTMLElement {
  session = 'session-fixture';
  connectedCallback() {
    const root = this.attachShadow({mode: 'open'});
    root.innerHTML = '<textarea aria-label="Mensaje"></textarea><button>Enviar</button><button>Detener</button>';
    const [input, send, stop] = root.children;
    send.onclick = async () => {
      input.disabled = true;
      const response = await this.fetch(location.origin + '/api/chat_stream', {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message: input.value}),
      });
      this.dispatchEvent(new CustomEvent('faustus:turn-start', {detail: {sessionId: this.session}}));
      const text = await response.text();
      if (!text.includes('data: [DONE]')) return;
      input.disabled = false;
      this.dispatchEvent(new CustomEvent('faustus:turn-end', {detail: {
        sessionId: this.session, reason: text.includes('"type":"error"') ? 'error' : 'done',
      }}));
    };
    stop.onclick = async () => {
      // The embed leaves the observer running when the backend rejects a stop.
      try {
        await this.fetch(location.origin + '/api/chat/stop/' + this.session, {method: 'POST'});
      } catch {}
    };
  }
  async loadHistory() {}
});
"""

STOP_TRANSPORT = """
window.recovery = {turns: 0, cancelled: 0, stop: null, end: null};
const nativeFetch = window.fetch.bind(window);
window.fetch = (input, init) => {
  const route = new URL(typeof input === 'string' ? input : input.url, location.href);
  if (route.pathname !== '/api/copilot/proxy') return nativeFetch(input, init);
  const envelope = JSON.parse(init.body);
  if (envelope.path === '/api/chat_stream') {
    window.recovery.turns++;
    const stream = new ReadableStream({
      start(controller) {
        window.recovery.end = () => {
          controller.enqueue(new TextEncoder().encode('data: [DONE]\\n\\n'));
          controller.close();
        };
      },
      cancel() { window.recovery.cancelled++; },
    });
    return Promise.resolve(new Response(stream, {headers: {'Content-Type':'text/event-stream; charset=utf-8'}}));
  }
  if (envelope.path === '/api/chat/stop/session-fixture') {
    if (window.recovery.stop === 'offline') return Promise.reject(new TypeError('Failed to fetch'));
    if (window.recovery.stop === 'busy') {
      return Promise.resolve(Response.json({stopped:false, reason:'no_run_id_supplied'}));
    }
    if (window.recovery.stop === 'unavailable') {
      return Promise.resolve(Response.json({error:'Faustus copilot is unavailable on the configured endpoints'},
        {status:503, headers:{'X-Hoard-Copilot-Destination':'unavailable'}}));
    }
    window.recovery.end();
    return Promise.resolve(Response.json({stopped:true}));
  }
  return nativeFetch(input, init);
};
"""


@pytest.mark.skipif(os.getenv("VITRUVIUS_BROWSER_TESTS") != "1", reason="Set VITRUVIUS_BROWSER_TESTS=1 for the Chrome test")
@pytest.mark.parametrize("outcome", ["unavailable", "offline", "busy", "stopped"])
def test_failed_stop_releases_the_composer(monkeypatch, tmp_path, outcome):
    playwright = pytest.importorskip("playwright.sync_api")
    client, _ = fake_app(monkeypatch, tmp_path, panel_js=STOP_PANEL)

    def respond(route):
        request = route.request
        if not request.url.startswith(HOST + "/"):
            return route.abort()
        response = client.request(request.method, request.url, content=request.post_data_buffer, headers=request.headers)
        return route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu", "--mute-audio"])
        try:
            page = browser.new_page(service_workers="block")
            page.add_init_script(STOP_TRANSPORT)
            page.route("**/*", respond)
            page.goto(HOST)
            page.get_by_role("button", name="Abrir conversación").click()
            chat = page.locator("faustus-chat")
            composer = chat.get_by_role("textbox", name="Mensaje")
            composer.fill("Cambia el título")
            chat.get_by_role("button", name="Enviar").click()
            playwright.expect(composer).to_be_disabled()
            page.wait_for_function("window.recovery.turns === 1")
            page.evaluate("(value) => window.recovery.stop = value", outcome)
            chat.get_by_role("button", name="Detener").click()
            playwright.expect(composer).to_be_enabled(timeout=2500)
            assert chat.evaluate("element => element.session") == SESSION
            notice = page.get_by_text("No se pudo confirmar que el trabajo se haya detenido.", exact=False)
            if outcome == "stopped":
                playwright.expect(notice).to_have_count(0)
            else:
                playwright.expect(notice).to_be_visible()
                page.wait_for_function("window.recovery.cancelled === 1")
            composer.fill("Prueba siguiente")
            chat.get_by_role("button", name="Enviar").click()
            page.wait_for_function("window.recovery.turns === 2")
            playwright.expect(notice).not_to_be_visible()
        finally:
            browser.close()


TURN_PANEL = """
customElements.define('faustus-chat', class extends HTMLElement {
  connectedCallback() {
    const root = this.attachShadow({mode: 'open'});
    this.status = document.createElement('p');
    this.status.setAttribute('role', 'status');
    const submit = document.createElement('button');
    submit.textContent = 'Send test turn';
    submit.onclick = async () => {
      this.status.textContent = this.locale === 'es' ? 'Preparando el trabajo…' : 'Preparing the work…';
      this.dispatchEvent(new CustomEvent('faustus:turn-start'));
      const response = await this.fetch(location.origin + '/api/chat_stream', {
        method: 'POST', headers: {'content-type': 'application/json'},
        body: JSON.stringify({context: await this.contextProvider(), message: 'Change the button'}),
      });
      this.dataset.ready = String(response.ok);
    };
    root.append(this.status, submit);
  }
  emit(detail) { this.dispatchEvent(new CustomEvent('faustus:event', {detail})); }
  finish() {
    this.status.textContent = '';
    this.dispatchEvent(new CustomEvent('faustus:turn-end'));
  }
});
"""


@pytest.mark.skipif(os.getenv("VITRUVIUS_BROWSER_TESTS") != "1", reason="Set VITRUVIUS_BROWSER_TESTS=1 for the Chrome test")
@pytest.mark.parametrize("locale", ["es", "en"])
def test_inline_conversation_tracks_tools_and_visible_reply(monkeypatch, tmp_path, locale):
    playwright = pytest.importorskip("playwright.sync_api")
    client, _ = fake_app(monkeypatch, tmp_path, panel_js=TURN_PANEL)
    preparing, applying, waiting, writing = {
        "es": ("Preparando el trabajo…", "Herramienta en curso…",
               "Paso terminado. El agente sigue trabajando…", "Respondiendo…"),
        "en": ("Preparing the work…", "Running a tool…",
               "Step finished. The agent is still working…", "Replying…"),
    }[locale]

    def respond(route):
        request = route.request
        if not request.url.startswith(HOST + "/"):
            return route.abort()
        response = client.request(request.method, request.url, content=request.post_data_buffer,
                                  headers=request.headers)
        return route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch(channel="chrome", headless=True, args=[
            "--headless=new", "--disable-gpu", "--mute-audio", "--disable-background-networking",
        ])
        try:
            page = browser.new_page()
            page.route("**/*", respond)
            page.add_init_script("""
              window.messages = new Map();
              addEventListener('hoard:copilot-conversation', event => messages.set(event.detail.id, event.detail));
            """)
            page.goto(HOST)
            page.locator("html").evaluate("(element, lang) => { element.lang = lang; }", locale)
            page.get_by_role("button", name="Abrir conversación").click()
            chat = page.locator("faustus-chat")
            chat.get_by_role("button", name="Send test turn").click()
            playwright.expect(chat).to_have_attribute("data-ready", "true")
            playwright.expect(page.get_by_text(preparing, exact=True)).to_be_visible()

            def emit(kind, **data):
                chat.evaluate("(element, detail) => element.emit(detail)", dict(type=kind, **data))

            emit("tool_start", tool="app_project_patch")
            started = page.get_by_text(applying, exact=True).is_visible()
            emit("tool_output", tool="app_project_patch", exit_code=0)
            finished = page.get_by_text(waiting, exact=True).is_visible()
            stale = page.get_by_text(preparing, exact=True).is_visible()
            emit("delta", delta="PRIVATE", thinking=True)
            emit("delta", delta="Initial ", thinking=False)
            emit("delta", delta="answer", thinking=False)
            responding = page.get_by_text(writing, exact=True).is_visible()
            initial = page.evaluate("[...messages.values()].filter(row => row.role === 'assistant')")
            emit("response_replace", text="Final answer.")
            final = page.evaluate("[...messages.values()].filter(row => row.role === 'assistant')")
            chat.evaluate("element => element.finish()")
            assert not page.get_by_text(writing, exact=True).is_visible()
            assert (started, finished, stale, responding) == (True, True, False, True), (started, finished, stale, responding, final)
            assert len(initial) == len(final) == 1
            assert initial[0]["text"] == "Initial answer"
            assert final[0]["text"] == "Final answer." and final[0]["id"] == initial[0]["id"]
            assert final[0]["projectId"] == "fixture-project"
        finally:
            browser.close()


TURN_PROJECT = "abcdef0123456789"
CLOSURE_PANEL = """
customElements.define('faustus-chat', class extends HTMLElement {
  connectedCallback() {
    if (this.shadowRoot) return;
    const root = this.attachShadow({mode: 'open'});
    const send = document.createElement('button');
    send.textContent = 'Enviar encargo';
    send.onclick = async () => {
      this.controller = new AbortController();
      this.dispatchEvent(new CustomEvent('faustus:turn-start'));
      await this.fetch(location.origin + '/api/chat_stream', {
        method: 'POST', signal: this.controller.signal, headers: {'content-type': 'application/json'},
        body: JSON.stringify({context: await this.contextProvider(), message: 'Change the title and colour'}),
      });
      this.dataset.started = 'true';
    };
    const stop = document.createElement('button');
    stop.textContent = 'Detener';
    stop.onclick = async () => {
      const result = await this.fetch(location.origin + '/api/chat/stop/session-fixture', {method: 'POST'});
      this.dataset.stopped = String((await result.json()).stopped);
      this.controller.abort();
    };
    root.append(send, stop);
  }
  emit(type, detail) { this.dispatchEvent(new CustomEvent(type, {detail})); }
});
"""


@pytest.mark.skipif(os.getenv("VITRUVIUS_BROWSER_TESTS") != "1", reason="Set VITRUVIUS_BROWSER_TESTS=1 for the Chrome test")
@pytest.mark.parametrize("cut,locale,heading", [
    ("time", "es", "El turno alcanzó el límite de tiempo."),
    ("rounds", "en", "The turn reached the round limit."),
    ("stop", "es", "El turno se detuvo."),
    ("normal", "es", None),
])
def test_canvas_closes_a_cut_turn_from_saved_history(monkeypatch, tmp_path, cut, locale, heading):
    playwright = pytest.importorskip("playwright.sync_api")
    client, state = fake_app(monkeypatch, tmp_path, panel_js=CLOSURE_PANEL)
    older = {"id": "previous", "revision": "old", "author": {"kind": "agent"}, "files": ["old.html"]}
    state["history"].append(older)


    def respond(route):
        request = route.request
        if request.url == HOST + "/":
            return route.fulfill(status=200, content_type="text/html", body=PAGE.replace("fixture-project", TURN_PROJECT))
        if not request.url.startswith(HOST + "/"):
            return route.abort()
        response = client.request(request.method, request.url, content=request.post_data_buffer, headers=request.headers)
        return route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch(channel="chrome", headless=True, args=[
            "--headless=new", "--mute-audio", "--disable-gpu", "--disable-background-networking",
        ])
        try:
            page = browser.new_page()
            page.route("**/*", respond)
            page.add_init_script("""
              window.closures = [];
              addEventListener('hoard:copilot-conversation', ({detail}) => {
                if (detail.id.endsWith(':closure')) closures.push(detail);
              });
            """)
            page.goto(f"{HOST}/#/canvas/{TURN_PROJECT}")
            page.locator("html").evaluate("(node, lang) => { node.lang = lang; }", locale)
            page.get_by_role("button", name="Abrir conversación").click()
            chat = page.locator("faustus-chat")
            chat.get_by_role("button", name="Enviar encargo").click()
            playwright.expect(chat).to_have_attribute("data-started", "true")
            state["history"] += [
                {"id": "saved", "revision": "new", "author": {"kind": "agent"}, "files": ["pages/index.html"]},
                {"id": "person", "revision": "person", "author": {"kind": "person"}, "files": ["not-the-agent.html"]},
            ]

            def emit(type_, **detail):
                chat.evaluate("(element, args) => element.emit(...args)", [type_, detail])

            emit("faustus:event", type="tool_start", tool="app_project_patch")
            emit("faustus:event", type="tool_output", tool="app_project_patch", call_id="saved", exit_code=0)
            emit("faustus:event", type="tool_start", tool="app_project_canvas_edit")
            if cut == "stop":
                chat.get_by_role("button", name="Detener", exact=True).click()
                playwright.expect(chat).to_have_attribute("data-stopped", "true")
            elif cut == "time":
                emit("faustus:event", type="harness_check", status="advisory", reason="turn_wall_clock_ceiling")
            elif cut == "rounds":
                emit("faustus:event", type="delta", delta="The title was updated.")
                emit("faustus:event", type="rounds_exhausted", rounds=3)
            else:
                emit("faustus:event", type="delta", delta="Aquí está la respuesta.", thinking=False)
            emit("faustus:turn-end", reason="done")
            if heading is None:
                assert page.evaluate("closures") == []
                return
            summary = page.locator("[data-copilot-turn-summary]")
            playwright.expect(summary).to_be_visible(timeout=5000)
            text = summary.inner_text()
            assert heading in text and "pages/index.html" in text
            assert "old.html" not in text and "not-the-agent.html" not in text
            assert ("1 paso" if locale == "es" else "1 step") in text
            assert ("Sin confirmar" if locale == "es" else "Unconfirmed") in text
            messages = page.evaluate("closures")
            assert len(messages) == 1
            assert messages[0]["projectId"] == TURN_PROJECT and messages[0]["text"] == text
            if cut == "time":
                page.evaluate("history.pushState({}, '', '#/canvas/0123456789abcdef')")
                playwright.expect(summary).to_be_hidden(timeout=3000)
        finally:
            browser.close()


@pytest.mark.skipif(os.getenv("VITRUVIUS_BROWSER_TESTS") != "1", reason="Set VITRUVIUS_BROWSER_TESTS=1 for the Chrome test")
def test_turn_source_context_requires_an_exact_read_only_when_the_page_is_not_included(monkeypatch, tmp_path):
    playwright = pytest.importorskip("playwright.sync_api")
    client, _ = fake_app(monkeypatch, tmp_path)
    html = PAGE.replace("fixture-project", TURN_PROJECT).replace(
        '<div id="slot"', '<main class="canvas-workspace"><iframe src="/preview"></iframe></main><div id="slot"')
    source = "<h1>Current preview</h1>"
    current = {"id": TURN_PROJECT, "path": "pages/index.html", "revision": "saved", "bytes": len(source),
               "source": source}
    requests = []

    def respond(route):
        request = route.request
        if request.url == HOST + "/":
            return route.fulfill(status=200, content_type="text/html", body=html)
        if request.url == HOST + "/preview":
            return route.fulfill(status=200, content_type="text/html", body=source)
        if request.url.startswith(f"{HOST}/design/api/app-projects/{TURN_PROJECT}/turn-source?"):
            requests.append(request.url)
            return route.fulfill(json=current)
        if not request.url.startswith(HOST + "/"):
            return route.abort()
        response = client.request(request.method, request.url, content=request.post_data_buffer, headers=request.headers)
        return route.fulfill(status=response.status_code, headers=dict(response.headers), body=response.content)

    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        try:
            page = browser.new_page()
            page.route("**/*", respond)
            page.goto(f"{HOST}/#/canvas/{TURN_PROJECT}")
            page.get_by_role("button", name="Abrir conversación").click()
            chat = page.locator("faustus-chat")
            playwright.expect(chat).to_have_text("Título inicial")
            page.evaluate("""() => {
              const frame = document.querySelector('.canvas-workspace iframe');
              window.dispatchEvent(new MessageEvent('message', {
                origin: location.origin, source: frame.contentWindow,
                data: {hoardDock: 1, type: 'dock/inspector-ready', source_path: 'pages/index.html', revision: 'served'}
              }));
            }""")
            before = chat.evaluate("async element => (await element.contextProvider()).view.source_editing")
            assert before["current"] == current
            assert "La página no va incluida" not in before["instruction"]

            del current["source"]
            current["bytes"] = 65_537
            for locale, expected in [
                ("es", "La página no va incluida: léela con app_project_get y file_paths antes de editar."),
                ("en", "The page is not included: read it with app_project_get and file_paths before editing."),
            ]:
                page.locator("html").evaluate("(node, lang) => { node.lang = lang; }", locale)
                context = chat.evaluate("async element => (await element.contextProvider()).view.source_editing")
                assert context["current"] == current
                assert expected in context["instruction"]
            assert len(requests) == 3
            assert all("revision=" not in url for url in requests)
            # Save while a request is open and let the first response carry the old snapshot.
            saved = {**current, "revision": "new-saved", "source": "<h1>Saved while reading</h1>"}
            page.evaluate("""() => {
              const frame = document.querySelector('.canvas-workspace iframe');
              const announce = revision => window.dispatchEvent(new MessageEvent('message', {
                origin: location.origin, source: frame.contentWindow,
                data: {hoardDock: 1, type: 'dock/inspector-ready', source_path: 'pages/index.html', revision}
              }));
              const originalFetch = window.fetch.bind(window);
              window.pendingSource = [];
              window.fetch = (url, options) => {
                if (!String(url).includes('/turn-source?')) return originalFetch(url, options);
                return new Promise(resolve => pendingSource.push({
                  signal: options.signal,
                  reply: data => resolve(Response.json(data)),
                }));
              };
              window.announceSaved = announce;
              announce('served');
              window.readingContext = document.querySelector('faustus-chat').contextProvider();
            }""")
            page.wait_for_function("pendingSource.length === 1")
            page.evaluate("""stale => {
              announceSaved('new-saved');
              pendingSource[0].reply(stale);
            }""", {**saved, "revision": "served", "source": source})
            page.wait_for_function("pendingSource.length === 2", timeout=1500)
            retried = chat.evaluate("""async (element, current) => {
              pendingSource[1].reply(current);
              return {current: (await readingContext).view.source_editing.current,
                      sharedDeadline: pendingSource[0].signal === pendingSource[1].signal};
            }""", saved)
            assert retried == {"current": saved, "sharedDeadline": True}
        finally:
            browser.close()

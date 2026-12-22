"""Removal receipts keep their author even alongside a panel turn."""
import asyncio
import base64
import json
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest


FILE = "pages/index.html"
BUILT_CLIENT = Path(__file__).resolve().parents[1] / "vitruvius_hoard" / "static" / "index.html"
CONTROLS = {
    name: f'<label>{name}<input name="{name}"></label>'
    for name in ("company", "phone", "postal")
}
FORM = '<form id="signup"><input name="name">' + "".join(CONTROLS.values()) + '</form>'


def remove(client, project, revision, control, *, caller="", actor=None):
    arguments = {
        "id": project, "expected_revision": revision,
        "replacements": [{"file": FILE, "old": CONTROLS[control], "new": ""}],
        "remove_controls": [{"file": FILE, "form": "signup", "control": control}],
    }
    if actor:
        arguments["actor"] = actor
    reply = client.post("/api/agent/call", headers={
        "Authorization": f"Bearer {client.svc.token}", "X-Agent-Id": caller,
    }, json={"name": "app_project_patch", "arguments": arguments})
    assert reply.status_code == 200, reply.text
    return reply.json()


def forward(route, client):
    request = route.request
    url = urlsplit(request.url)
    if url.netloc != "127.0.0.1":
        route.abort()
        return
    path = url.path.removeprefix("/design")
    reply = client.request(request.method, path + ("?" + url.query if url.query else ""),
                           headers=request.headers, content=request.post_data_buffer)
    route.fulfill(status=reply.status_code, headers=dict(reply.headers), body=reply.content)


class SegmentedStream(httpx.AsyncByteStream):
    def __init__(self, content):
        self.content = content

    async def __aiter__(self):
        midpoint = len(self.content) // 2
        yield self.content[:midpoint]
        yield self.content[midpoint:]


def event_for(receipt, *, exit_code=0):
    data = {"type": "tool_output", "tool": "mcp__fixture__app_project_patch",
            "call_id": "saved", "exit_code": exit_code, "output": json.dumps(receipt)}
    return ("data: " + json.dumps(data) + "\n\n").encode()


def stream(content, *, run="panel-run", replay=False):
    headers = {"Content-Type": "text/event-stream", "X-Odysseus-Run-Id": run}
    if replay:
        headers["X-Faustus-Idempotent-Replay"] = "1"
    return httpx.Response(200, headers=headers, stream=SegmentedStream(content))


@pytest.fixture
def upstream(monkeypatch):
    from vitruvius_hoard.hoard_link import where

    handler = {}
    monkeypatch.setattr(where, "current", lambda *args: {"location": "pc"})

    async def transport(request):
        if request.url.path == "/api/hoard-copilot/capabilities":
            return httpx.Response(200, json={"contract_version": "1.0"})
        if request.url.path == "/api/hoard-copilot/panel.js":   # the canvas opens its Conversation on its own
            return httpx.Response(404)
        return await handler["turn"](request)

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: real(transport=httpx.MockTransport(transport), **kwargs))
    return handler


def turn_body(project, session="panel-session"):
    return {"session": session, "message": "Remove the phone field.",
            "hoard_context": {"project": {"external_project_id": project}}}


@pytest.mark.parametrize(("lang", "agent", "assistant", "anonymous"), [
    ("es", "Equipo externo quitó el control company (formulario signup) a petición.",
     "El asistente quitó el control phone (formulario signup) a petición.",
     "El agente quitó el control postal (formulario signup) a petición."),
    ("en", "Equipo externo removed control company (form signup) as requested.",
     "The assistant removed control phone (form signup) as requested.",
     "The agent removed control postal (form signup) as requested."),
], ids=["es", "en"])
def test_canvas_history_attributes_each_removal(client, upstream, lang, agent, assistant, anonymous):
    playwright = pytest.importorskip("playwright.sync_api")
    # The canvas page is the built client; the build output is not versioned,
    # so a fresh worktree serves no page and the history button never appears.
    if not BUILT_CLIENT.is_file():
        pytest.skip("the canvas page needs the built client (npm run build); this checkout has none")
    created = client.svc.app_projects.create("Test registration", files={FILE: "<h1>Registration</h1>" + FORM})
    project = created["id"]
    external = remove(client, project, created["revision"], "company",
                      caller="external-editor", actor={"name": "Equipo externo"})
    def write_on_upstream():
        panel = remove(client, project, external["revision"], "phone")
        # A separate external write is present by the time the panel receipt arrives.
        concurrent = remove(client, project, panel["revision"], "postal")
        return panel, concurrent

    received = {}

    async def turn(request):
        assert request.url.path == "/api/chat_stream"
        assert project.encode() in request.content and b"panel-session" in request.content
        received["panel"], received["concurrent"] = await asyncio.to_thread(write_on_upstream)
        received["bytes"] = event_for(received["panel"])
        return stream(received["bytes"])

    upstream["turn"] = turn
    envelope = {"path": "/api/chat_stream", "method": "POST", "body": turn_body(project)}
    if lang == "en":
        form = turn_body(project)
        request = httpx.Request("POST", "http://fixture.invalid", files={
            key: (None, json.dumps(value) if isinstance(value, dict) else value) for key, value in form.items()
        })
        del envelope["body"]
        envelope.update(raw_body=base64.b64encode(request.read()).decode(),
                        content_type=request.headers["content-type"])
    response = client.post("/api/copilot/proxy", json=envelope)
    assert response.status_code == 200, response.text
    assert response.content == received["bytes"]
    panel, concurrent = received["panel"], received["concurrent"]

    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch(channel="chrome", headless=True, args=[
            "--headless=new", "--disable-gpu", "--mute-audio", "--disable-background-networking",
        ])
        try:
            context = browser.new_context(locale=lang, service_workers="block")
            context.add_init_script("localStorage.setItem('vitruvius-lang', " + json.dumps(lang) + ")")
            context.route("**/*", lambda route: forward(route, client))
            page = context.new_page()
            page.goto(f"http://127.0.0.1/design/#/canvas/{project}", wait_until="domcontentloaded")
            history = page.locator("#canvas-history-entries")
            expand = "Ver el historial completo" if lang == "es" else "Show full history"

            def open_history():      # the canvas opens on Design once the preview is up; the history is in Conversation
                design, conversation = ("Diseño", "Conversación") if lang == "es" else ("Design", "Conversation")
                playwright.expect(page.get_by_role("tab", name=design)).to_have_attribute("aria-selected", "true", timeout=15000)
                page.get_by_role("tab", name=conversation).click()
                page.get_by_role("button", name=expand).click(timeout=5000)

            open_history()
            playwright.expect(history.get_by_text(agent, exact=True)).to_be_visible(timeout=3000)
            playwright.expect(history.get_by_text(anonymous, exact=True)).to_be_visible()
            playwright.expect(history.get_by_text(assistant, exact=True)).to_be_visible(timeout=5000)
            playwright.expect(history.get_by_text(anonymous, exact=True)).to_be_visible()

            page.reload(wait_until="domcontentloaded")
            open_history()
            playwright.expect(history.get_by_text(agent, exact=True)).to_be_visible()
            playwright.expect(history.get_by_text(assistant, exact=True)).to_be_visible()
            playwright.expect(history.get_by_text(anonymous, exact=True)).to_be_visible()
        finally:
            browser.close()

    saved = client.svc.app_projects.get(project)
    changed_steps = saved["history"][-3:]
    assert [step["revision"] for step in changed_steps] == [external["revision"], panel["revision"], concurrent["revision"]]
    assert [step["author"].get("via") for step in changed_steps] == [None, "copilot", None]
    assert saved["updated_ts"] == concurrent["updated_ts"]


def test_ordinary_removal_receipt_cannot_claim_panel_attribution(client):
    created = client.svc.app_projects.create("External removal", files={FILE: "<h1>Registration</h1>" + FORM})
    project = created["id"]
    receipt = remove(client, project, created["revision"], "company", caller="external-editor")
    posted = client.post(f"/api/app-projects/{project}/canvas/assistant-removal", json={
        "revision": receipt["revision"], "updated_ts": receipt["updated_ts"],
    })
    step = client.svc.app_projects.get(project)["history"][-1]
    assert step["author"] == {"kind": "agent", "id": "external-editor", "name": "external-editor"}
    assert posted.status_code in (404, 405)


def test_relay_attributes_only_bound_run_on_resume(client, upstream):
    created = client.svc.app_projects.create("Resume source", files={FILE: "<h1>Registration</h1>" + FORM})
    project = created["id"]
    external = remove(client, project, created["revision"], "company", caller="external-editor")
    state = {}

    async def turn(request):
        if request.url.path == "/api/chat_stream":
            if state.get("replay"):
                return stream(event_for(external), run="unseen", replay=True)
            return stream(b'data: {"type":"queue_status"}\n\n')
        return stream(state["event"], run=state.get("run", "panel-run"))

    upstream["turn"] = turn
    start = {"path": "/api/chat_stream", "method": "POST", "body": turn_body(project)}
    state["replay"] = True
    assert client.post("/api/copilot/proxy", json=start).status_code == 200
    assert "via" not in client.svc.app_projects.get(project)["history"][-1]["author"]

    state["replay"] = False
    assert client.post("/api/copilot/proxy", json=start).status_code == 200
    result = remove(client, project, external["revision"], "phone")
    state["event"] = event_for(result)
    resume = {"path": "/api/chat/resume/panel-session", "method": "GET"}
    wrong_session = dict(resume, path="/api/chat/resume/different-session")
    assert client.post("/api/copilot/proxy", json=wrong_session).content == state["event"]
    state["run"] = "different-run"
    assert client.post("/api/copilot/proxy", json=resume).content == state["event"]
    state["run"] = "panel-run"
    state["event"] = event_for(result, exit_code=1)
    assert client.post("/api/copilot/proxy", json=resume).content == state["event"]
    assert "via" not in client.svc.app_projects.get(project)["history"][-1]["author"]
    another = client.svc.app_projects.create("Other registration", files={FILE: "<h1>Registration</h1>" + FORM})
    other_receipt = remove(client, another["id"], another["revision"], "company")
    state["event"] = event_for(other_receipt)
    assert client.post("/api/copilot/proxy", json=resume).content == state["event"]
    assert "via" not in client.svc.app_projects.get(another["id"])["history"][-1]["author"]
    state["event"] = event_for(dict(result, updated_ts=external["updated_ts"]))
    assert client.post("/api/copilot/proxy", json=resume).content == state["event"]
    assert "via" not in client.svc.app_projects.get(project)["history"][-1]["author"]
    state["event"] = event_for(result)
    assert client.post("/api/copilot/proxy", json=resume).content == state["event"]
    assert client.svc.app_projects.get(project)["history"][-1]["author"]["via"] == "copilot"


def panel_tools(**fields):
    return ("data: " + json.dumps({"type": "panel_tools", **fields}) + "\n\n").encode()


def test_relay_keeps_the_first_round_tool_report_of_a_panel_turn(client, upstream):
    project = client.svc.app_projects.create("Report source", files={FILE: FORM})["id"]
    other = client.svc.app_projects.create("Other source", files={FILE: FORM})["id"]
    state = {"event": panel_tools(edit_tools=False, reason="data_space_unanswered", candidates=1)}

    async def turn(request):
        return stream(state["event"] + b'data: {"delta":"Hecho."}\n\n', run=state.get("run", "panel-run"))

    upstream["turn"] = turn
    start = {"path": "/api/chat_stream", "method": "POST", "body": turn_body(project)}
    assert client.post("/api/copilot/proxy", json=start).status_code == 200
    reply = client.get(f"/api/app-projects/{project}/panel-tools")
    assert reply.status_code == 200, reply.text
    rows = reply.json()["turns"]
    assert [{key: row[key] for key in ("edit_tools", "reason", "candidates")} for row in rows] == [
        {"edit_tools": False, "reason": "data_space_unanswered", "candidates": 1}]
    assert set(rows[0]) == {"time", "turn", "edit_tools", "reason", "candidates"}

    # A resume replays the stream: it is not a second report.
    resume = {"path": "/api/chat/resume/panel-session", "method": "GET"}
    assert client.post("/api/copilot/proxy", json=resume).status_code == 200
    # Malformed reports are ignored; names or paths never get in.
    for bad in (panel_tools(edit_tools="no", reason="ok", candidates=1),
                panel_tools(edit_tools=True, reason="C:/Users/someone", candidates=1),
                panel_tools(edit_tools=True, reason="ok", candidates=1000)):
        state["event"], state["run"] = bad, "run-" + str(len(bad))
        assert client.post("/api/copilot/proxy", json=start).status_code == 200
    state["event"], state["run"] = panel_tools(edit_tools=True, reason="ok", candidates=1), "good-run"
    assert client.post("/api/copilot/proxy", json=start).status_code == 200
    rows = client.get(f"/api/app-projects/{project}/panel-tools").json()["turns"]
    assert [row["reason"] for row in rows] == ["data_space_unanswered", "ok"]
    assert client.get(f"/api/app-projects/{other}/panel-tools").json() == {"turns": []}


def test_the_tool_report_keeps_only_the_latest_turns(client):
    projects = client.svc.app_projects
    project = projects.create("Bounded report", files={FILE: FORM})["id"]
    for index in range(projects._PANEL_TOOLS_KEEP + 5):
        projects.record_panel_tools(project, {"edit_tools": True, "reason": "ok", "candidates": index})
    rows = projects.panel_tools(project)["turns"]
    assert len(rows) == projects._PANEL_TOOLS_KEEP
    assert rows[-1]["candidates"] == projects._PANEL_TOOLS_KEEP + 4


def test_an_idempotent_replay_of_the_start_is_not_a_second_report(client, upstream):
    project = client.svc.app_projects.create("Replay report", files={FILE: FORM})["id"]
    state = {"replay": False}
    report = panel_tools(edit_tools=True, reason="ok", candidates=1)

    async def turn(request):
        return stream(report, run="panel-run", replay=state["replay"])

    upstream["turn"] = turn
    start = {"path": "/api/chat_stream", "method": "POST", "body": turn_body(project)}
    assert client.post("/api/copilot/proxy", json=start).status_code == 200
    state["replay"] = True
    assert client.post("/api/copilot/proxy", json=start).status_code == 200
    assert len(client.get(f"/api/app-projects/{project}/panel-tools").json()["turns"]) == 1


def test_the_report_file_is_replaced_without_leaving_temporaries(client):
    projects = client.svc.app_projects
    project = projects.create("Clean report", files={FILE: FORM})["id"]
    root = projects._directory(project)
    for index in range(3):
        projects.record_panel_tools(project, {"edit_tools": False, "reason": "data_space_unanswered", "candidates": index})
    assert sorted(path.name for path in root.iterdir() if "panel-tools" in path.name) == ["panel-tools.jsonl"]


def test_panel_shape_relay_keeps_multiple_reports_without_values(client, upstream):
    project = client.svc.app_projects.create("Shape source", files={FILE: FORM})["id"]
    other = client.svc.app_projects.create("Other source", files={FILE: FORM})["id"]
    report = {
        "type": "panel_edit_shape", "transport": "native", "finish_reason": "tool_calls",
        "tools_sent": 8, "context_tokens": 4096, "round": 1, "cut": "none", "stage": "application",
        "fields": [{
            "old": {"raw": 5, "parsed": 5, "argument_form": "top_level_string"},
            "new": {"raw": 9, "parsed": 9, "argument_form": "top_level_string"},
        }],
    }
    private = dict(report, path="private.html", id="private-id")
    private["fields"] = [{
        "old": dict(report["fields"][0]["old"], text="private value"),
        "new": report["fields"][0]["new"], "file": "private.html",
    }]
    second = dict(report, cut="end_of_stream", stage="parser", round=2, transport="text", fields=[{
        "old": {"raw": 5, "parsed": None, "argument_form": "nested_json"},
        "new": {"raw": None, "parsed": None},
    }])
    legacy = dict(report, round=3, fields=[{"old": {"raw": 5, "parsed": 5}, "new": {"raw": 9, "parsed": 9}}])
    forged = dict(legacy, fields=[{
        "old": dict(legacy["fields"][0]["old"], argument_form="private value"),
        "new": legacy["fields"][0]["new"],
    }])
    bad = dict(report, finish_reason="private path", context_tokens="whatever")
    ordinary = panel_tools(edit_tools=True, reason="ok", candidates=1) + b'data: {"delta":"Done."}\n\n'
    state = {"replay": False}

    async def turn(request):
        def encode(event):
            return ("data: " + json.dumps(event) + "\r\n\r\n").encode()

        return stream(encode(private) + encode(bad) + ordinary + encode(second) + encode(forged),
                      run="shape-run", replay=state["replay"])

    upstream["turn"] = turn
    start = {"path": "/api/chat_stream", "method": "POST", "body": turn_body(project)}
    url = f"/api/app-projects/{project}/panel-tools"
    response = client.post("/api/copilot/proxy", json=start)
    assert response.status_code == 200 and ordinary in response.content
    events = [json.loads(line[5:]) for line in response.content.splitlines() if line.startswith(b"data:")]
    assert [row for row in events if row.get("type") == "panel_edit_shape"] == [report, second, legacy]
    assert b"private" not in response.content
    reply = client.get(url)
    assert reply.status_code == 200 and len(reply.json()["turns"]) == 1
    rows = reply.json()["edit_shapes"]
    assert [{key: value for key, value in row.items() if key != "time"} for row in rows] == [
        {key: value for key, value in record.items() if key != "type"} for record in (report, second, legacy)
    ]
    state["replay"] = True
    assert client.post("/api/copilot/proxy", json=start).content == response.content
    resume = {"path": "/api/chat/resume/panel-session", "method": "GET"}
    assert client.post("/api/copilot/proxy", json=resume).content == response.content
    resume["path"] = "/api/chat/resume/unknown-session"
    assert client.post("/api/copilot/proxy", json=resume).content == response.content
    assert client.get(url).json() == reply.json()
    assert client.get(f"/api/app-projects/{other}/panel-tools").json() == {"turns": []}



def test_panel_shape_storage_error_is_logged_without_project_data(caplog):
    from vitruvius_hoard.copilot_canvas import observe_removals

    secret = "private-project-id"

    class BrokenStore:
        def record_panel_edit_shape(self, project, report):
            raise OSError(5, "Failed", f"R:/fixture/{project}/panel-edit-shapes.jsonl")

    report = {"type": "panel_edit_shape", "transport": "text", "finish_reason": "stop",
              "tools_sent": 0, "context_tokens": 4096, "round": 1, "cut": "reserved_marker",
              "stage": "parser", "fields": []}

    async def stream_error():
        # Split an unterminated SSE line before the type field is complete.
        yield b'data: {"private": "fixture secret", "type": "panel_'
        yield json.dumps(report).split('"panel_', 1)[1].encode()

    async def read():
        return b"".join([part async for part in observe_removals(
            stream_error(), BrokenStore(), secret, diagnose=True
        )])

    assert json.loads(asyncio.run(read())[5:]) == report
    assert "storage_error" in caplog.text
    assert secret not in caplog.text and "R:/fixture" not in caplog.text


def test_panel_edit_shapes_keep_the_latest_32_rows(client):
    projects = client.svc.app_projects
    project = projects.create("Bounded shape", files={FILE: FORM})["id"]
    shape = {
        "transport": "text", "finish_reason": "length", "tools_sent": 0, "context_tokens": 1810,
        "round": 1, "cut": "end_of_stream", "stage": "parser", "fields": [],
    }
    for round_num in range(1, projects._PANEL_TOOLS_KEEP + 7):
        assert projects.record_panel_edit_shape(project, dict(shape, round=round_num))
    rows = client.get(f"/api/app-projects/{project}/panel-tools").json()["edit_shapes"]
    assert [row["round"] for row in rows] == list(range(7, projects._PANEL_TOOLS_KEEP + 7))
    root = projects._directory(project)
    assert [path.name for path in root.glob("*panel-edit-shapes*")] == ["panel-edit-shapes.jsonl"]

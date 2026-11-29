"""Removal receipts keep their author even alongside a panel turn."""
import json
from urllib.parse import urlsplit

import pytest


FILE = "pages/index.html"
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


@pytest.mark.parametrize(("lang", "agent", "assistant", "anonymous"), [
    ("es", "Equipo externo quitó el control company (formulario signup) a petición.",
     "El asistente quitó el control phone (formulario signup) a petición.",
     "El agente quitó el control postal (formulario signup) a petición."),
    ("en", "Equipo externo removed control company (form signup) as requested.",
     "The assistant removed control phone (form signup) as requested.",
     "The agent removed control postal (form signup) as requested."),
], ids=["es", "en"])
def test_canvas_history_attributes_each_removal(client, lang, agent, assistant, anonymous):
    playwright = pytest.importorskip("playwright.sync_api")
    created = client.svc.app_projects.create("Test registration", files={FILE: "<h1>Registration</h1>" + FORM})
    project = created["id"]
    external = remove(client, project, created["revision"], "company",
                      caller="external-editor", actor={"name": "Equipo externo"})
    panel = remove(client, project, external["revision"], "phone")
    concurrent = remove(client, project, panel["revision"], "postal")
    assert all(receipt["id"] == project for receipt in (external, panel, concurrent))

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
            page.get_by_role("button", name=expand).click(timeout=5000)
            playwright.expect(history.get_by_text(agent, exact=True)).to_be_visible(timeout=3000)
            playwright.expect(history.get_by_text(anonymous, exact=True)).to_be_visible()
            playwright.expect(history.get_by_text(anonymous.replace("postal", "phone"), exact=True)).to_be_visible()

            def report(receipt, exit_code=0):
                page.evaluate("""detail => window.dispatchEvent(new CustomEvent('hoard:copilot-change', { detail }))""", {
                    "type": "tool_output", "tool": "mcp__canvas__app_project_patch",
                    "exit_code": exit_code, "output": json.dumps(receipt),
                })

            report(concurrent, exit_code=1)
            report(dict(concurrent, updated_ts=panel["updated_ts"]))
            report(panel)
            playwright.expect(history.get_by_text(assistant, exact=True)).to_be_visible(timeout=5000)
            playwright.expect(history.get_by_text(anonymous, exact=True)).to_be_visible()

            page.reload(wait_until="domcontentloaded")
            page.get_by_role("button", name=expand).click(timeout=5000)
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

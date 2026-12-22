"""Saved diagram links cross the family boundary without exporting the editor source."""
import re
from urllib.parse import parse_qs, quote, urlsplit

import pytest

from vitruvius_hoard import family_memory
from vitruvius_hoard.diagrams import document_tools as tools

ROOT = "/api/diagrams/documents"
NODE = "revisión #2/✓"


@pytest.fixture
def saved(client):
    content = {"diagram": {"type": "flowchart", "title": "Huerto", "nodes": [
        {"id": NODE, "label": "Trasplante", "details": "Private notes"},
    ]}, "source": "Private source"}
    result = client.post(ROOT, json={"content": content})
    assert result.status_code == 201
    return result.json()


def test_link_shape_and_reopen_after_rename_and_removal(client, saved, monkeypatch):
    calls = []

    def call(app, tool, args, *, timeout):
        assert (app, tool) == ("atlas", "atlas_family_reference_save")
        calls.append(args)
        return {"ok": True, "result": {"ok": True}}

    monkeypatch.setattr(tools.family, "call", call)
    doc = saved["id"]
    uri = f"hoard://vitruvius/diagram/{doc}"
    path = f"{ROOT}/{doc}"
    assert client.get(path).json()["uri"] == uri
    link = {"id": doc, "revision": 1, "project_id": "garden"}
    result = client.post(path + "/link", json=link).json()
    assert result == {"ok": True, "uri": uri, "project_uri": "hoard://atlas/project/garden"}
    assert calls == [{"project_id": "garden", "uri": uri, "title": "Huerto"}]
    address = client.post(path + "/link", json={**link, "node_id": NODE}).json()["uri"]
    assert address == calls[-1]["uri"] == uri + "#node:" + quote(NODE, safe="")
    assert calls[-1]["title"] == "Huerto · Trasplante"
    content = saved["content"]
    content["diagram"]["nodes"][0]["label"] = "Nueva etiqueta"
    assert client.post(ROOT, json={"id": doc, "content": content, "base_revision": 1}).status_code == 201
    for params in ({"uri": address}, {"uri": uri, "locator": "node:" + NODE}):
        opened = client.get("/api/open", params=params).json()
        assert opened["locator_found"] and opened["id"] == doc
        assert parse_qs(urlsplit(opened["path"][1:]).query) == {"document": [doc], "from": ["hoard"], "node": [NODE]}
    content["diagram"]["nodes"] = []
    assert client.post(ROOT, json={"id": doc, "content": content, "base_revision": 2}).status_code == 201
    missing = client.get("/api/open", params={"uri": address}).json()
    assert missing["ok"] and not missing["locator_found"] and "node=" in missing["path"]
    assert client.post(path + "/link", json={**link, "revision": 3, "node_id": NODE}).status_code == 404
    assert client.post(path + "/link", json=link).status_code == 409
    assert client.post(path + "/publish", json={"id": doc, "revision": 1}).status_code == 409
    assert len(calls) == 2


def test_publish_diagram_only_includes_labels_and_retries_by_revision(client, saved, monkeypatch):
    sent = []

    def remember(item, *, idempotency_key, timeout_s):
        sent.append((item, idempotency_key))
        return {"ok": False, "queued": True}

    monkeypatch.setattr(family_memory.fam_know, "remember", remember)
    doc = saved["id"]
    path = f"{ROOT}/{doc}/publish"
    for _ in range(2):
        result = client.post(path, json={"id": doc}).json()
        assert result == {"ok": False, "queued": True, "uri": saved["uri"]}
    assert sent[0] == sent[1]
    assert sent[0][0] == {"uri": saved["uri"], "title": "Huerto", "kind": "diagram", "by_app": "vitruvius",
                          "text": "flowchart\nTrasplante"}
    for revision, label in enumerate(["Riego", "Trasplante"], start=1):
        content = saved["content"]
        content["diagram"]["nodes"][0]["label"] = label
        assert client.post(ROOT, json={"id": doc, "content": content, "base_revision": revision}).status_code == 201
        client.post(path, json={"id": doc})
    assert sent[0][0] == sent[-1][0] and sent[0][1] != sent[-1][1]


def test_atlas_project_picker_and_failed_link(client, saved, monkeypatch):
    def call(app, tool, args, *, timeout):
        if tool == "atlas_projects":
            assert args == {"state": "active"}
            return {"ok": True, "result": {"ok": True, "projects": [{"id": "p", "name": "Garden", "path": "local"}]}}
        return {"ok": True, "result": {"ok": False}}

    monkeypatch.setattr(tools.family, "call", call)
    assert client.get("/api/diagrams/atlas-projects").json() == {"ok": True, "projects": [{"id": "p", "name": "Garden"}]}
    doc = saved["id"]
    args = {"id": doc, "project_id": "p"}
    assert not client.post(f"{ROOT}/{doc}/link", json=args).json()["ok"]
    assert client.post(f"{ROOT}/other/link", json=args).status_code == 400
    assert client.get("/api/open", params={"uri": "hoard://vitruvius/diagram/0123456789ab"}).status_code == 404
    monkeypatch.setattr(tools.family, "call", lambda *a, **k: {"ok": False})
    assert client.get("/api/diagrams/atlas-projects").json() == {"ok": False, "projects": []}


def test_linked_shape_is_visible_before_any_interaction(tmp_path, monkeypatch):
    import os
    import socket
    import threading
    import time
    from pathlib import Path

    if os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1":
        pytest.skip("Set VITRUVIUS_BROWSER_TESTS=1 and build the web client")
    import uvicorn
    from playwright.sync_api import sync_playwright
    from vitruvius_hoard.software.host import create_app

    assert (Path(__file__).resolve().parents[1] / "vitruvius_hoard/static/index.html").is_file()
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    monkeypatch.setenv("VITRUVIUS_PORT", str(port))
    monkeypatch.setenv("VITRUVIUS_PROFILE_DIR", str(tmp_path))
    monkeypatch.setenv("HOARD_EVENTS", "0")
    monkeypatch.setenv("HOARD_HUB_URL", "http://127.0.0.1:1")
    (tmp_path / "software-modules.json").write_text(
        '{"version":1,"modules":{"design":{"enabled":true,"automatic":false}}}', encoding="utf-8")
    row = tools.DocumentStore(tmp_path / "design").save({
        "diagram": {"type": "flowchart", "nodes": [{"id": NODE, "label": "Trasplante"}]},
        "view": {"nodes": {NODE: {"x": 1450, "y": 1100}}},
    })
    address = f"hoard://vitruvius/diagram/{row['id']}#node:{quote(NODE, safe='')}"
    url = f"http://127.0.0.1:{port}/design/#/open?uri={quote(address, safe='')}"
    server = uvicorn.Server(uvicorn.Config(create_app(), log_level="error"))
    thread = threading.Thread(target=lambda: server.run(sockets=[listener]), daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 20
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(.02)
        assert server.started
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for width in (1440, 390):
                page = browser.new_page(viewport={"width": width, "height": 920}, reduced_motion="reduce")
                response = page.goto(url)
                entry = Path(__file__).resolve().parents[1] / "vitruvius_hoard/static/index.html"
                built = re.findall(r'src="([^"]+\.js)"', entry.read_text(encoding="utf-8"))
                assert built and all(script in response.text() for script in built)      # the client of this checkout, whatever the host adds to its head
                page.locator('button[aria-label="Faustus"]').first.wait_for(state="visible", timeout=6000)
                page.wait_for_function("""id => {
                  const node = document.querySelector('[data-editor-node][aria-pressed=true]');
                  if (!node || node.dataset.editorNode !== id) return false;
                  const r = node.getBoundingClientRect();
                  const hit = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
                  return hit?.closest('[data-editor-node]') === node;
                }""", arg=NODE, timeout=6000)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.close()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        listener.close()

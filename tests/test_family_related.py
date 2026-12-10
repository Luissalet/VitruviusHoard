"""«Related across the family» in the project view: the routes under the design module, the question the server
builds (saved name or title only, never the project's files), the scope it imposes and the element in the page.

The family memory is never reached: ``fam_know.recall`` and the hub's app list are replaced by invented answers. All
data is invented."""
from __future__ import annotations

import json

import pytest

from vitruvius_hoard.api import family_related as fr
from vitruvius_hoard.hoard_link import fam_related

PERSONAL = {"sphere": "personal", "project": None, "world": None}
WORK = {"sphere": "work", "project": "Atalaya", "world": None}
SECRET = "Contenido-secreto-del-fichero"


def hit(uri, title, scope, snippet="", score=0.5):
    return {"uri": uri, "kind": uri.split("/")[3], "title": title, "scope": scope, "by_app": uri.split("/")[2],
            "snippet": snippet, "score": score, "locator": None, "source": {}}


@pytest.fixture
def memory(monkeypatch):
    asked: list[dict] = []
    hits = [hit("hoard://links/link/7", "Guía de paletas para viveros", PERSONAL, "Paletas verdes para un vivero", 0.9),
            hit("hoard://kafka/document/41", "Presupuesto del vivero", PERSONAL, "Vivero Las Encinas", 0.8),
            hit("hoard://vitruvius/document/abc", "Documento propio", PERSONAL, "No debe aparecer", 0.7),
            hit("hoard://babel/document/def", "Documentación de una API", PERSONAL, "Tampoco", 0.7),
            hit("hoard://talos/digest/9", "Reunión de trabajo", WORK, "Otro ámbito", 0.95)]

    def recall(query, *, scope=None, **kwargs):
        asked.append({"query": query, "scope": scope, **kwargs})
        return {"ok": True, "result": {"hits": hits}}

    monkeypatch.setattr(fam_related._know, "recall", recall)
    monkeypatch.setattr(fam_related, "_apps", lambda timeout: {"links": {"name": "Links's Hoard", "url": "http://127.0.0.1:9"}})
    fam_related.forget()
    yield asked
    fam_related.forget()


def new_project(client, name="Vivero Las Encinas", description="Catálogo de plantas autóctonas del vivero Las Encinas"):
    project = client.post("/api/app-projects", json={"name": name, "description": description}).json()
    files = dict(client.get(f"/api/app-projects/{project['id']}").json()["files"])
    # a page with words that must never reach the memory
    files["pages/index.html"] = files["pages/index.html"].replace("</h1>", f"</h1><p>{SECRET} Zarzaparrilla</p>", 1)
    saved = client.put(f"/api/app-projects/{project['id']}", json={"files": files, "expected_revision": project["revision"]})
    assert saved.is_success, saved.text
    assert SECRET in saved.json()["files"]["pages/index.html"]
    return project["id"]


def test_the_routes_are_ahead_of_the_single_page_app(client):
    script = client.get("/api/family/related.js")
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]
    assert "customElements.define" in script.text and "hoard-related" in script.text
    # the routers come first in ROUTERS, ahead of every other router and of the page's catch-all
    from vitruvius_hoard.api import ROUTERS
    assert ROUTERS[0] is fr.router
    # JSON from this route for an unknown project (the project store's own message), not the page
    missing = client.get("/api/app-projects/nope/related")
    assert missing.status_code == 404 and missing.headers["content-type"].startswith("application/json")
    assert client.get("/api/app-projects/nope/related/open", params={"uri": "hoard://links/link/7"}).status_code == 404
    # a path the single page app would answer with its page if the route were missing
    assert "<html" not in client.get("/api/family/related.js").text.lower()[:200]


def test_the_server_builds_the_question_from_the_project_and_imposes_the_scope(client, memory):
    pid = new_project(client)
    answer = client.get(f"/api/app-projects/{pid}/related", params={
        "uri": "hoard://kafka/document/41", "title": "Otro título", "text": "Texto que manda la página", "scope": "work"})
    assert answer.status_code == 200 and answer.headers["cache-control"] == "no-store"
    body = answer.json()
    assert body["ok"] is True
    asked = memory[-1]
    assert asked["scope"] == {"sphere": "personal"}
    assert asked["query"].startswith("Vivero Las Encinas")
    assert asked["query"] == "Vivero Las Encinas"
    # the page's words and the project's files never reach the memory
    for word in ("Otro", "página", SECRET.lower(), "zarzaparrilla", "<h1", "html"):
        assert word.lower() not in asked["query"].lower(), word
    assert len(asked["query"]) <= fam_related.MAX_QUERY_CHARS
    # other apps only (not this app nor the modules it hosts), one scope, grouped by app with the hub's names
    assert [item["uri"] for item in body["items"]] == ["hoard://links/link/7", "hoard://kafka/document/41"]
    assert [row["app"] for row in body["apps"]] == ["links", "kafka"] and body["apps"][0]["name"] == "Links's Hoard"
    # a JSON scope from the page is ignored as well
    client.get(f"/api/app-projects/{pid}/related", params={"scope": json.dumps(WORK)})
    fam_related.forget()
    client.get(f"/api/app-projects/{pid}/related", params={"scope": json.dumps(WORK)})
    assert all(entry["scope"] == {"sphere": "personal"} for entry in memory)


def test_question_reads_the_name_without_opening_the_project_snapshot(client, monkeypatch):
    pid = new_project(client, description="Encargo: una web sobria para el vivero " * 40)
    def unexpected_snapshot(*args):
        pytest.fail("A title-only query must not load project files")

    monkeypatch.setattr(client.svc.app_projects, "_read_snapshot", unexpected_snapshot)
    question = fr.project_question(client.svc, pid)
    assert question["uri"] == f"hoard://vitruvius/project/{pid}" and question["title"] == "Vivero Las Encinas"
    assert "text" not in question
    assert question["scope"] == {"sphere": "personal"}


def test_archived_and_unknown_projects_are_not_asked_about(client, memory):
    pid = new_project(client)
    project = client.get(f"/api/app-projects/{pid}").json()
    archived = client.post(f"/api/app-projects/{pid}/archive", json={
        "operation": "archive", "confirm": True, "expected_revision": project["revision"],
        "expected_updated_ts": project["updated_ts"]})
    assert archived.is_success, archived.text
    assert client.get(f"/api/app-projects/{pid}/related").status_code == 404
    assert client.get(f"/api/app-projects/{pid}/related/open", params={"uri": "hoard://links/link/7"}).status_code == 404
    assert memory == []


def test_a_memory_that_is_down_answers_quietly(client, monkeypatch):
    pid = new_project(client)
    monkeypatch.setattr(fam_related._know, "recall", lambda *a, **k: {"ok": False, "kind": "hub_down"})
    fam_related.forget()
    body = client.get(f"/api/app-projects/{pid}/related").json()
    assert body["ok"] is False and body["reason"] == "memory_unavailable" and body["items"] == []
    fam_related.forget()


def test_open_relays_the_hub(client, monkeypatch):
    pid = new_project(client)
    seen = {}
    monkeypatch.setattr(fam_related, "open_target", lambda uri, locator=None, **k: seen.update(uri=uri, locator=locator)
                        or {"ok": True, "url": "http://127.0.0.1:9/#/link/7", "app": "links", "state": "", "exact": True})
    body = client.get(f"/api/app-projects/{pid}/related/open", params={"uri": "hoard://links/link/7", "locator": "p2"}).json()
    assert body["ok"] and body["exact"] and seen == {"uri": "hoard://links/link/7", "locator": "p2"}


def test_document_relations_use_the_imported_address_and_only_the_title(client, memory):
    db = client.svc.db
    db.execute("INSERT INTO sources(id) VALUES (?)", ("fixture",))
    db.execute("INSERT INTO documents(source_id, path, title) VALUES (?, ?, ?)", ("fixture", "notes.md", "Vivero anterior"))
    document_id = db.execute("INSERT INTO documents(source_id, path, title) VALUES (?, ?, ?)",
                             ("fixture", "notes.md", "Vivero Las Encinas")).lastrowid
    db.execute("INSERT INTO chunks(document_id, ordinal, text) VALUES (?, ?, ?)", (document_id, 0, SECRET))
    item = client.get("/api/library/item", params={"kind": "document", "id": document_id}).json()
    assert client.get("/api/open", params={"uri": item["uri"]}).json()["id"] == document_id

    answer = client.get(f"/api/library/documents/{document_id}/related", params={"title": "Leaked", "text": SECRET}).json()
    assert answer["ok"] and memory[-1]["query"] == "Vivero Las Encinas"
    assert client.get(f"/api/library/documents/{document_id}/related").json()["cached"]
    assert len(memory) == 1

    db.execute("UPDATE documents SET title = '' WHERE id = ?", (document_id,))
    answer = client.get(f"/api/library/documents/{document_id}/related").json()
    assert answer["reason"] == "declined" and len(memory) == 1


@pytest.mark.parametrize("target", ["javascript:alert(1)", "//example.invalid", "https://example.invalid", "http://localhost@example.invalid"])
def test_open_does_not_return_non_local_targets(client, monkeypatch, target):
    pid = new_project(client)
    monkeypatch.setattr(fam_related, "open_target", lambda *args: {"ok": True, "url": target})
    response = client.get(f"/api/app-projects/{pid}/related/open", params={"uri": "hoard://links/link/7"})
    assert response.json() == {"ok": False, "reason": "unavailable"}

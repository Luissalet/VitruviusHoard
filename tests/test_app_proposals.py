import json

import pytest

from vitruvius_hoard.app_proposals import project_uri

PAGE = """<main>
  <h1 id="t">Taller de cerámica</h1>
  <p id="p">Cursos de tarde.</p>
  <ul><li id="a">Torno</li><li id="b">Esmalte</li></ul>
  <button id="go" style="color:#fff;border-radius:999px">Reservar</button>
</main>
"""


@pytest.fixture
def project(client):
    svc = client.app.state.services
    made = svc.app_projects.create("Taller", template="custom", files={"pages/index.html": PAGE, "assets/app.css": ".x{color:red}\n"}, lang="es")
    return svc, made["id"], made["revision"]


def call(client, name, arguments, **body):
    token = client.app.state.services.token
    r = client.post("/api/agent/call", json={"name": name, "arguments": arguments, **body}, headers={"Authorization": f"Bearer {token}", "X-Agent-Session": "s1", "X-Agent-Id": "faustus"})
    assert r.status_code == 200, r.text
    return r.json()


def test_an_agent_proposes_and_the_person_keeps_half(client, project):
    svc, pid, revision = project
    uri = project_uri(pid)
    opened = call(client, "proposal_open", {"uri": uri, "request": "Menos redondo y más claro"})
    one = call(client, "app_project_canvas_operate", {"id": pid, "expected_revision": revision, "targets": ["#go"], "operations": [{"op": "style", "styles": {"border-radius": "6px"}}]})
    assert one["proposal"]["applied"] is False and "undo" not in one
    # The second call still names the revision the agent read; the third reads what it has proposed so far.
    call(client, "app_project_patch", {"id": pid, "expected_revision": revision, "file": "pages/index.html", "old": "Taller de cerámica", "new": "Taller de barro"})
    call(client, "app_project_canvas_operate", {"id": pid, "expected_revision": revision, "targets": ["#b"], "operations": [{"op": "delete"}]})
    seen = call(client, "app_project_get", {"id": pid, "include_files": True, "include_all_files": True})
    assert "Taller de barro" in json.dumps(seen, ensure_ascii=False)
    call(client, "proposal_ready", {"proposal": opened["id"], "summary": "Tres cambios"})
    assert svc.app_projects.get(pid)["revision"] == revision                       # nothing has touched the project

    shown = client.get(f"/api/app-projects/{pid}/proposals").json()
    changes = shown["proposals"][0]["changes"]
    by = {c["place"]["kind"] + ":" + c["label"]: c for c in changes}
    button = by["tag:Botón «Reservar»: esquinas"]
    assert button["details"] == [{"property": "border-radius", "before": "999px", "after": "6px", "name": "esquinas"}]
    assert button["place"]["at"].startswith("pages/index.html:5:") and button["place"]["attrs"]["style"].endswith("border-radius:6px;")
    text = next(c for c in changes if c["place"]["kind"] == "text")
    gone = next(c for c in changes if c["label"].startswith("Quitar"))
    assert (text["before"], text["after"]) == ("Taller de cerámica", "Taller de barro") and gone["place"]["gone"]

    done = client.post(f"/api/family/proposals/{opened['id']}/decide", json={"keep": [button["n"], text["n"]], "discard": [gone["n"]]}).json()
    assert len(done["kept"]) == 2 and done["failed"] == [] and done["proposal"]["status"] == "closed"
    now = svc.app_projects.get(pid)
    source = now["files"]["pages/index.html"]
    assert "border-radius:6px" in source and "Taller de barro" in source and "Esmalte" in source
    assert now["history"][-1]["author"]["agent"] == "faustus"

    client.post(f"/api/family/proposals/{opened['id']}/undo", json={"changes": [button["n"]]})
    source = svc.app_projects.get(pid)["files"]["pages/index.html"]
    assert "border-radius:999px" in source and "Taller de barro" in source


def test_a_page_that_goes_or_comes_does_so_for_real_and_back(client, project):
    svc, pid, revision = project
    files = svc.app_projects.update(pid, {"pages/visitas.html": "<main><h1>Visitas</h1></main>\n"}, revision)["files"]
    waiting = lambda: client.get(f"/api/family/proposals?uri={project_uri(pid)}").json()["proposals"][0]["id"]  # noqa: E731

    def turn(verb, body=None):
        done = client.post(f"/api/family/proposals/{ident}/{verb}", json=body or {}).json()
        assert done["ok"] and not done.get("failed") and not done.get("conflicts"), done
        return svc.app_projects.get(pid)["files"]
    call(client, "app_site_page", {"id": pid, "action": "remove", "page": "/visitas"}, mode="propose")
    ident = waiting()
    assert "pages/visitas.html" in svc.app_projects.get(pid)["files"]
    ns = [c["n"] for c in client.get(f"/api/family/proposals/{ident}").json()["changes"]]
    assert "pages/visitas.html" not in turn("decide", {"keep": ns})
    assert turn("undo") == files
    client.post(f"/api/family/proposals/{ident}/withdraw", json={})
    call(client, "app_project_update", {"id": pid, "expected_revision": revision, "files": {"notas.md": "# Ñ\n"}}, mode="propose")
    ident = waiting()
    assert "notas.md" in turn("decide", {"keep": "all"})
    assert turn("undo") == files


def test_what_the_person_edits_meanwhile_is_not_stepped_on(client, project):
    svc, pid, revision = project
    call(client, "app_project_patch", {"id": pid, "expected_revision": revision, "file": "pages/index.html", "old": "Cursos de tarde.", "new": "Cursos de mañana."}, mode="propose")
    call(client, "app_project_patch", {"id": pid, "expected_revision": revision, "file": "pages/index.html", "old": ">Torno<", "new": ">Torno alto<"}, mode="propose")
    svc.app_projects.update(pid, {"pages/index.html": PAGE.replace("Cursos de tarde.", "Cursos de sábado.").replace("<main>", "<main>\n<hr>")}, revision, author={"kind": "person"})
    shown = client.get(f"/api/app-projects/{pid}/proposals").json()["proposals"]
    assert len(shown) == 1
    states = {c["label"]: (c["status"], c["stale_reason"]) for c in shown[0]["changes"]}
    assert sorted(states.values()) == [("pending", None), ("stale", "changed")]
    client.post(f"/api/family/proposals/{shown[0]['id']}/decide", json={"keep": "all"})
    source = svc.app_projects.get(pid)["files"]["pages/index.html"]
    assert "Torno alto" in source and "Cursos de sábado." in source and "<hr>" in source


def test_a_new_style_goes_with_the_element_that_uses_it(client, project):
    svc, pid, revision = project
    opened = call(client, "proposal_open", {"uri": project_uri(pid), "request": "Nota"})
    call(client, "app_project_update", {"id": pid, "expected_revision": revision, "files": {
        "assets/app.css": ".x{color:red}\n.aviso{color:#225}\n", "pages/index.html": PAGE.replace("<ul>", '<p class="aviso">Plazas libres</p>\n  <ul>')}})
    changes = client.get(f"/api/app-projects/{pid}/proposals").json()["proposals"][0]["changes"]
    style = next(c for c in changes if c["file"] == "assets/app.css")
    note = next(c for c in changes if c["file"] == "pages/index.html")
    assert style["support"] and note["depends_on"] == [style["id"]] and style["place"]["selectors"] == [".aviso"]
    out = client.post(f"/api/family/proposals/{opened['id']}/decide", json={"discard": [note["n"]]}).json()
    assert out["proposal"]["counts"]["pending"] == 0                            # the style nobody uses went too
    assert svc.app_projects.get(pid)["revision"] == revision


def test_the_canvas_turn_saves_what_it_changes_and_proposes_when_the_project_asks_for_it(client, project):
    svc, pid, revision = project
    assert svc.app_projects.agent_edits(pid) == "direct"                    # no screen decides proposals: nothing may wait unseen
    client.post(f"/api/app-projects/{pid}/agent-edits", json={"mode": "propose"})
    args = {"id": pid, "expected_revision": revision, "file": "pages/index.html", "old": "Reservar", "new": "Reserva"}
    client.post(f"/api/app-projects/{pid}/edit-turn", json={"turn": "00000000-0000-4000-8000-000000000001", "lang": "es", "active": True})
    assert call(client, "app_project_patch", args)["proposal"]["applied"] is False
    assert client.get(f"/api/app-projects/{pid}/proposals").json()["proposals"][0]["status"] == "open"
    client.post(f"/api/app-projects/{pid}/edit-turn", json={"turn": "00000000-0000-4000-8000-000000000001", "lang": "es", "active": False})
    assert client.get(f"/api/app-projects/{pid}/proposals").json()["proposals"][0]["status"] == "ready"
    client.post(f"/api/app-projects/{pid}/agent-edits", json={"mode": "direct"})
    client.post(f"/api/app-projects/{pid}/edit-turn", json={"turn": "00000000-0000-4000-8000-000000000002", "lang": "es", "active": True})
    assert "proposal" not in call(client, "app_project_patch", args)
    assert "Reserva<" in svc.app_projects.get(pid)["files"]["pages/index.html"]


def test_the_reason_of_a_discarded_change_reaches_the_next_agent(client, project):
    svc, pid, revision = project
    patch = {"id": pid, "expected_revision": revision, "file": "pages/index.html", "old": "Cursos de tarde.", "new": "¡Los mejores cursos!"}
    first = call(client, "app_project_patch", patch, mode="propose")
    assert "discarded_before" not in first and "discarded_before" not in call(client, "app_project_get", {"id": pid})
    made = first["proposal"]["id"]
    client.post(f"/api/family/proposals/{made}/decide", json={"discard": "all", "why": "Sin exclamaciones"})
    said = call(client, "app_project_get", {"id": pid})["discarded_before"]
    assert [row["why"] for row in said] == ["Sin exclamaciones"] and "Cursos de tarde" in said[0]["change"]
    again = call(client, "app_project_patch", {**patch, "new": "Cursos de tarde y de mañana."}, mode="propose")
    assert again["discarded_before"] == said


def test_the_family_theme_comes_as_one_change_per_sheet(client):
    css = "body{background:#fff;color:#222}h1{font:40px Georgia,serif}.card{border:1px solid #ddd;border-radius:18px}.btn{background:#355c9d;color:#fff}.muted{color:#777}"
    made = client.post("/api/app-projects", json={"name": "Taller", "template": "custom", "lang": "es", "files": {
        "layout.html": "<!doctype html><html><head><title>{{name}}</title><link rel=\"stylesheet\" href=\"/assets/style.css\"></head><body>{{content}}</body></html>",
        "pages/index.html": "<main><h1>Taller</h1><button class=\"btn\">Abrir</button></main>", "assets/style.css": css}}).json()
    answer = call(client, "design_house_apply", {"id": made["id"], "expected_revision": made["revision"], "lang": "es"}, mode="propose")
    assert answer.get("proposal")
    shown = client.get(f"/api/app-projects/{made['id']}/proposals?lang=es").json()
    changes = shown["proposals"][0]["changes"]
    sheet = [c for c in changes if c["file"] == "assets/style.css"]
    assert [c["label"] for c in sheet] == ["Vestir style.css con el tema de la familia"] and sheet[0]["place"]["selectors"] == ["body"]
    needed = {c["file"] for c in changes if c["id"] in sheet[0]["depends_on"]}
    assert {"assets/hoard-theme.css", "layout.html"} <= needed
    assert [c["file"] for c in changes if not (c["support"] and c["needed_by"])] == ["assets/style.css"]       # one thing to decide
    assert "--hoard-base" in shown["files"]["assets/hoard-theme.css"] and "@font-face" not in shown["files"]["assets/hoard-theme.css"]
    english = client.get(f"/api/app-projects/{made['id']}/proposals?lang=en").json()["proposals"][0]["changes"]
    assert "Dress style.css in the family theme" in [c["label"] for c in english]


def test_the_person_asks_for_the_theme_and_it_waits_on_the_canvas(client):
    made = client.post("/api/app-projects", json={"name": "Taller", "template": "custom", "lang": "es", "files": {
        "layout.html": "<!doctype html><html><head><title>{{name}}</title><link rel=\"stylesheet\" href=\"/assets/style.css\"></head><body>{{content}}</body></html>",
        "pages/index.html": "<main><h1>Taller</h1></main>", "assets/style.css": "body{background:#fff}h1{font:40px serif}p{color:#777}a{color:#355c9d}"}}).json()
    ask = {"project_id": made["id"], "lang": "es", "mode": "propose"}
    first = client.post("/api/house/apply", json=ask).json()
    assert first["changed"] and first["proposal"] and client.get(f"/api/app-projects/{made['id']}").json()["revision"] == made["revision"]
    assert client.post("/api/house/apply", json=ask).json()["proposal"] == first["proposal"]                    # asked twice, one proposal
    done = client.post(f"/api/family/proposals/{first['proposal']}/decide", json={"keep": "all"}).json()
    now = client.get(f"/api/app-projects/{made['id']}").json()
    assert done["failed"] == [] and "--hoard-base" in now["files"]["assets/style.css"]
    steps = now["history"]
    assert now["revisions"] == [made["revision"], now["revision"]]
    assert len(steps) == 2 and {"layout.html", "assets/style.css", "assets/hoard-theme.css"} <= set(steps[-1]["files"])      # one decision, one step
    svc = client.app.state.services
    back = svc.app_projects.undo(made["id"], now["revision"], now["updated_ts"], steps[-1]["undo_revision"])
    assert back["files"] == client.get(f"/api/app-projects/{made['id']}?revision={made['revision']}").json()["files"] and back["revision"] == made["revision"]
    svc.app_projects.undo(made["id"], back["revision"], back["updated_ts"], now["revision"], redo=True)
    assert client.post("/api/house/apply", json=ask).json()["changed"] is False

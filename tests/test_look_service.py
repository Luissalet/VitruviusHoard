import time

from vitruvius_hoard.agent_tools import TOOLS
from vitruvius_hoard.look import service


def _fake(self_out):
    def look(**kw):
        (kw["out"] / "1440-dark.jpg").write_bytes(b"jpg")
        from vitruvius_hoard.look import report
        self_out.append(kw)
        return report([{"width": 1440, "height": 900, "scheme": "dark", "shot": str(kw["out"] / "1440-dark.jpg"),
                        "hits": [{"rule": "pill", "sel": "span.tag", "text": "Activo", "box": [1, 2, 60, 22], "got": {"radius": 11, "height": 22}}]}], lang=kw["lang"])
    return look


def test_reports_are_kept_and_read_in_the_language_asked(client):
    svc = client.app.state.services
    calls = []
    svc.app_browser.look = _fake(calls)
    body = client.post("/api/look", json={"url": "http://127.0.0.1:9/", "widths": [1440], "lang": "es"}).json()
    assert body["findings"][0]["title"] == "Píldora" and body["source"] == "http://127.0.0.1:9/"
    assert calls[0]["schemes"] == ["dark"] and calls[0]["limits_"] == {"profile": "hoard"} and body["profile"] == "hoard"
    again = client.get(f"/api/look/{body['id']}", params={"lang": "en"}).json()
    assert again["findings"][0]["title"] == "Pill" and "radius 11" in again["findings"][0]["sites"][0]["measured"]
    assert client.get(f"/api/look/{body['id']}/1440-dark.jpg").content == b"jpg"
    assert client.get("/api/look", params={"source": "http://127.0.0.1:9/"}).json()["looks"][0]["id"] == body["id"]
    assert client.get("/api/look/rules", params={"lang": "es"}).json()["profiles"]["hoard"]["type"]


def test_a_public_page_goes_through_the_guarded_browser(client):
    svc = client.app.state.services
    assert client.post("/api/look", json={"url": "http://10.0.0.8/"}).status_code == 400
    assert client.post("/api/look", json={}).status_code == 400
    assert service.latest(svc) == []
    names = {t.name for t in TOOLS}
    assert {"design_look_check", "design_look_reports"} <= names


def test_the_family_is_reviewed_app_by_app_and_says_what_repeats(client, monkeypatch):
    from vitruvius_hoard.look import family, report
    svc = client.app.state.services
    hub = {"apps": [{"id": "atlas", "name": "Atlas", "url": "http://127.0.0.1:5001", "state": "running"}, {"id": "ledger", "name": "Ledger", "url": "http://127.0.0.1:5002", "state": "running"},
                    {"id": "kafka", "name": "Kafka", "url": "http://127.0.0.1:5003", "state": "stopped"}, {"id": "books", "alias_of": "ledger", "url": "http://127.0.0.1:5002", "state": "running"}]}
    monkeypatch.setattr(family.link, "fetch", lambda url, **kw: (200, hub) if url.endswith("/api/apps") else (404, None))
    seen, sites = [], [{"rule": "pill", "sel": "main#a-1 span.tag", "text": "Activo", "box": [1, 2, 60, 22], "got": {"radius": 11, "height": 22}}]

    def look(**kw):
        seen.append((kw["target"], tuple(kw["click"])))
        (kw["out"] / "1440-dark.jpg").write_bytes(b"jpg")
        rep = report([{"width": 1440, "height": 900, "scheme": "dark", "shot": str(kw["out"] / "1440-dark.jpg"), "hits": list(sites)}], lang=kw["lang"])
        return {**rep, "sections": [{"title": "Cuentas", "url": kw["target"] + "/#/accounts"}, {"title": "Notas", "click": "Notas"}]}
    svc.app_browser.look = look

    def done(body):
        assert client.post("/api/look/family", json=body).status_code == 200
        for _ in range(200):
            state = client.get("/api/look/family", params={"lang": "es"}).json()
            if not state["running"]:
                return state
            time.sleep(.02)
        raise AssertionError("still running")

    state = done({"sections": 2})
    rows = {a["id"]: a for a in state["apps"]}
    assert list(rows) == ["atlas", "ledger", "kafka"] and state["hub"] and not state["error"]
    assert [r["title"] for r in rows["atlas"]["looks"]] == ["", "Cuentas", "Notas"] and rows["atlas"]["faults"] == 3
    assert ("http://127.0.0.1:5001", ("Notas",)) in seen and ("http://127.0.0.1:5001/#/accounts", ()) in seen
    assert rows["kafka"].get("score") is None and not rows["kafka"]["open"]
    assert client.get(rows["atlas"]["shot"].removeprefix("/design")).content == b"jpg"
    assert [(f["sel"], f["apps"], f["title"]) for f in state["repeated"]] == [("span.tag", ["atlas", "ledger"], "Píldora")]
    # One application again: the new score sits beside the earlier one, and nothing is shared any more.
    was, sites[:] = rows["atlas"]["score"], []
    state = done({"apps": ["Atlas"]})
    atlas = next(a for a in state["apps"] if a["id"] == "atlas")
    assert atlas["score"] == 0 and atlas["before"]["score"] == was and state["repeated"] == []
    assert len(service.latest(svc, 60)) == 5 and all(r["family"] for r in service.latest(svc, 60))  # the sections of the earlier review are gone
    # What it names is never trimmed, and an application that does not open keeps what it had.
    monkeypatch.setattr(service, "KEEP", 0)
    service._trim(service._root(svc))
    assert service.get(svc, atlas["looks"][0]["id"]) and service.get(svc, atlas["before"]["id"])
    svc.app_browser.look = lambda **kw: {"error": "refused"}
    atlas = next(a for a in done({"apps": ["atlas"]})["apps"] if a["id"] == "atlas")
    assert atlas["error"] == "refused" and atlas["score"] == 0
    assert client.post("/api/look/family", json={"apps": ["nobody"], "lang": "es"}).json()["error"].startswith("El Hub no tiene")
    # One that is closed is opened through the Hub first; when it cannot be, the row says why.
    asked = []
    monkeypatch.setattr(family.link, "_post", lambda path, body, timeout, **kw: asked.append(path) or (409, {"ok": False, "error": "no port"}))
    kafka = next(a for a in done({"apps": ["kafka"]})["apps"] if a["id"] == "kafka")
    assert asked[0] == "/api/apps/kafka/start" and kafka["error"] == "no port" and kafka.get("score") is None
    svc.app_browser.look = look
    monkeypatch.setattr(family.link, "_post", lambda path, body, timeout, **kw: (200, {"ok": True}))
    assert next(a for a in done({"apps": ["kafka"]})["apps"] if a["id"] == "kafka")["score"] is not None
    monkeypatch.setattr(family.link, "fetch", lambda url, **kw: (None, None))
    assert client.get("/api/look/family").json()["hub"] is False and client.post("/api/look/family", json={}).status_code == 400


def test_the_sections_of_a_menu_are_found_without_touching_what_makes_things():
    from playwright.sync_api import sync_playwright
    from vitruvius_hoard.look.check import SECTIONS
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.route("http://app.test/**", lambda r: r.fulfill(body=BODY, content_type="text/html"))
        page.goto("http://app.test/")
        links = page.evaluate(SECTIONS)
        page.evaluate("document.querySelector('aside').remove()")
        buttons = page.evaluate(SECTIONS)
        browser.close()
    assert [r["title"] for r in links] == ["Notas", "Ajustes"] and links[0]["url"] == "http://app.test/#/notes"
    assert buttons == [{"title": "Cuentas", "click": "Cuentas"}]


BODY = """<!doctype html><aside><a href="#/notes">Notas</a><a href="/settings">Ajustes</a><a href="/api/export">Exportar</a><a href="/a.zip">Copia</a><a href="https://elsewhere.test/">Fuera</a></aside>
<nav><button class="tab" aria-current="page">Hoy</button><button class="tab">Cuentas</button><button class="tab">Nueva cuenta</button><button class="other">Buscar</button></nav>"""


def test_the_preview_opened_to_measure_closes_and_the_open_one_stays(client):
    svc = client.app.state.services
    calls = []
    svc.app_browser.look = _fake(calls)
    made = svc.app_projects.create("Taller", template="custom", files={"pages/index.html": "<main><h1>Taller</h1></main>"}, lang="es")
    assert client.post("/api/look", json={"project_id": made["id"]}).status_code == 200 and calls
    assert svc.app_projects.status(made["id"])["state"] != "running"
    svc.app_projects.preview(made["id"])
    assert client.post("/api/look", json={"project_id": made["id"]}).status_code == 200
    assert svc.app_projects.status(made["id"])["state"] == "running"
    svc.app_projects.stop(made["id"])

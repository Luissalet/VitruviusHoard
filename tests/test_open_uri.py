"""Open by URI for the design module: the central memory's names (SHA-256 of each item's identity, as its importer
builds them) resolve back to the local row, a passage locator to its chunk, and the manifest's ``x-family.open`` is
valid under the Hub's own rules. All data is invented; the memory and the Hub are never contacted."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import pytest

from vitruvius_hoard.open_uri import DesignResolver, OpenError

ROOT = Path(__file__).resolve().parents[1]
HUB = ROOT.parent / "Hoard Hub"


def name(kind, *identity, app="vitruvius"):
    """The importer's name: sha256 of the compact, key-sorted JSON of the identity list."""
    encoded = json.dumps(list(identity), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"hoard://{app}/{kind}/{hashlib.sha256(encoded.encode('utf-8')).hexdigest()}"


def seed(db):
    db.execute("INSERT INTO sources(id, url, license, category, note) VALUES ('guía-color', 'https://example.invalid/color', 'MIT', 'color', 'Notas de prueba')")
    db.execute("INSERT INTO sources(id, url) VALUES ('tipos', 'https://example.invalid/tipos')")
    docs = {}
    for path in ("Paletas/año.md", "Paletas/año.md", "tipos.md"):          # the same path twice: second occurrence
        source = "tipos" if path == "tipos.md" else "guía-color"
        cur = db.execute("INSERT INTO documents(source_id, path, title) VALUES (?, ?, ?)", (source, path, f"Título {path}"))
        docs.setdefault((source, path), []).append(cur.lastrowid)
    first, second = docs[("guía-color", "Paletas/año.md")]
    for ordinal, heading, text in ((0, "", "Intro sin título"), (1, "Contraste", "Primer bloque"), (1, "Contraste", "Segundo bloque"),
                                   (2, "Verde ñandú", "Bloque final")):
        db.execute("INSERT INTO chunks(document_id, ordinal, heading, text) VALUES (?, ?, ?, ?)", (second, ordinal, heading, text))
    db.execute("INSERT INTO documents(source_id, path) VALUES ('desconocida', 'huérfano.md')")      # no known source: never named
    db.execute("INSERT INTO styles(source_id, name, slug, description) VALUES ('guía-color', 'Brutal', 'brutal', 'Estilo de prueba')")
    db.execute("INSERT INTO styles(source_id, name, slug) VALUES ('guía-color', 'Brutal bis', 'brutal')")
    db.execute("INSERT INTO palettes(source_id, name, product_type, colors) VALUES ('guía-color', 'Vivero', 'tienda', '[{\"hex\": \"#2f6b3a\", \"role\": \"primary\"}]')")
    db.execute("INSERT INTO font_pairings(source_id, heading, body, mono, category) VALUES ('tipos', 'Fraunces', 'Inter', '', 'serif')")
    db.execute("INSERT INTO rules(source_id, area, title, text, check_id) VALUES ('guía-color', 'color', 'Contraste mínimo', 'Texto de la regla', NULL)")
    return first, second


def ids(db, sql):
    return [r[0] for r in db.query(sql)]


@pytest.fixture
def seeded(services):
    first, second = seed(services.db)
    return services, first, second


def test_every_kind_resolves_to_its_row(seeded):
    svc, first, second = seeded
    r = DesignResolver(svc.db)
    assert r.resolve(name("source", "guía-color"))["id"] == "guía-color"
    assert r.resolve(name("document", "guía-color", "Paletas/año.md", 1))["id"] == first
    assert r.resolve(name("document", "guía-color", "Paletas/año.md", 2))["id"] == second
    styles = ids(svc.db, "SELECT id FROM styles ORDER BY id")
    assert r.resolve(name("style", "guía-color", "brutal", 1))["id"] == styles[0]
    assert r.resolve(name("style", "guía-color", "brutal", 2))["id"] == styles[1]
    assert r.resolve(name("palette", "guía-color", "tienda", "Vivero", 1))["path"].startswith("#/library/item?kind=palette&id=")
    assert r.resolve(name("font-pairing", "tipos", "Fraunces", "Inter", "", "serif", 1))["kind"] == "font-pairing"
    rule = r.resolve(name("rule", "guía-color", "color", None, "Contraste mínimo", 1))
    assert rule["id"] == ids(svc.db, "SELECT id FROM rules")[0] and rule["path"] == f"#/library/item?kind=rule&id={rule['id']}"


def test_a_locator_marks_the_chunk_the_importer_numbered(seeded):
    svc, _, second = seeded
    r = DesignResolver(svc.db)
    chunks = ids(svc.db, f"SELECT id FROM chunks WHERE document_id = {second} ORDER BY ordinal, id")
    uri = name("document", "guía-color", "Paletas/año.md", 2)
    for locator, expected in (("section:0:1:", chunks[0]), ("section:1:1:Contraste", chunks[1]), ("section:1:2:Contraste", chunks[2]),
                              ("section:2:1:Verde ñandú", chunks[3])):
        out = r.resolve(uri, locator)
        assert out["chunk"] == expected and out["locator_found"] is True
        assert out["path"] == f"#/library/item?kind=document&id={second}&chunk={expected}"
    assert r.resolve(uri + "#" + quote("section:1:2:Contraste"))["chunk"] == chunks[2]          # a fragment is the locator
    missing = r.resolve(uri, "section:9:1:Nada")
    assert missing["chunk"] is None and missing["locator_found"] is False and "chunk=" not in missing["path"]


def test_unknown_names_and_other_apps_are_refused(seeded):
    svc, _, _ = seeded
    r = DesignResolver(svc.db)
    for uri, status in ((name("document", "desconocida", "huérfano.md", 1), 404), (name("source", "nada"), 404),
                        ("hoard://vitruvius/document/abc", 404), ("hoard://vitruvius/chart/" + "0" * 64, 404),
                        ("hoard://babel/document/" + "0" * 64, 400), ("no es una uri", 400)):
        with pytest.raises(OpenError) as info:
            r.resolve(uri)
        assert info.value.status == status, uri


def test_a_new_item_is_found_after_a_miss_rebuilds_the_map(seeded):
    svc, _, _ = seeded
    now = [0.0]
    r = DesignResolver(svc.db, clock=lambda: now[0])
    assert r.resolve(name("source", "tipos"))["id"] == "tipos" and r.index.builds == 1
    svc.db.execute("INSERT INTO sources(id) VALUES ('nueva')")
    with pytest.raises(OpenError):
        r.resolve(name("source", "nueva"))                     # too soon to rebuild
    now[0] = 5.0
    assert r.resolve(name("source", "nueva"))["id"] == "nueva" and r.index.builds == 2


def test_the_routes_answer_under_the_design_module(client):
    first, second = seed(client.svc.db)
    chunk = ids(client.svc.db, f"SELECT id FROM chunks WHERE document_id = {second} ORDER BY ordinal, id")[2]
    body = client.get("/api/open", params={"uri": name("document", "guía-color", "Paletas/año.md", 2), "locator": "section:1:2:Contraste"}).json()
    assert body["ok"] and body["path"] == f"#/library/item?kind=document&id={second}&chunk={chunk}"
    missing = client.get("/api/open", params={"uri": name("source", "nada")})
    assert missing.status_code == 404 and missing.json()["code"] == "not_found"
    assert client.get("/api/open", params={"uri": "hoard://kafka/document/1"}).status_code == 400
    item = client.get("/api/library/item", params={"kind": "document", "id": second}).json()
    assert item["path"] == "Paletas/año.md" and [c["heading"] for c in item["chunks"]] == ["", "Contraste", "Contraste", "Verde ñandú"]
    source = client.get("/api/library/item", params={"kind": "source", "id": "guía-color"}).json()
    assert source["source"]["license"] == "MIT"
    palette = client.get("/api/library/item", params={"kind": "palette", "id": ids(client.svc.db, "SELECT id FROM palettes")[0]}).json()
    assert palette["item"]["colors"][0]["hex"] == "#2f6b3a"
    assert client.get("/api/library/item", params={"kind": "rule", "id": "999"}).status_code == 404
    assert client.get("/api/library/item", params={"kind": "chart", "id": "1"}).status_code == 400
    project = client.post("/api/app-projects", json={"name": "Vivero", "description": "Prueba"}).json()
    assert client.get("/api/open", params={"uri": f"hoard://vitruvius/project/{project['id']}"}).json()["path"] == f"#/projects/{project['id']}?from=hoard"
    assert client.get("/api/open", params={"uri": "hoard://vitruvius/project/no-existe"}).status_code == 404


def test_the_interface_has_the_open_and_item_routes():
    app = (ROOT / "client/src/App.jsx").read_text(encoding="utf-8")
    page = (ROOT / "client/src/pages/OpenItem.jsx").read_text(encoding="utf-8")
    library = (ROOT / "client/src/pages/Library.jsx").read_text(encoding="utf-8")
    assert 'path: "open"' in app and "window.location.replace(res.path)" in page
    assert '{param === "item" && <LibraryItem />}' in library and 'id={"chunk-" + c.id}' in page


def manifest_open():
    return json.loads((ROOT / "faustus-plugin.json").read_text(encoding="utf-8"))["x-family"]["open"]


HUB_CHECK = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
from hoard_link.hub.open_uri import check_manifest, resolve
family, cases = json.loads(sys.stdin.read())
apps = [{"id": "vitruvius", "name": "Vitruvius's Hoard", "url": "http://127.0.0.1:5191", "state": "running", "launchable": True, "family": family},
        {"id": "babel", "name": "Babel", "url": "http://127.0.0.1:5191/compat/babel", "state": "running", "launchable": True,
         "family": {"standalone": False, "absorbed_by": {"id": "vitruvius", "module": "babel", "standalone": False}}}]
print(json.dumps({"check": check_manifest(family), "resolved": [resolve(u, l, apps) for u, l in cases]}))
'''


def test_the_manifest_is_valid_and_resolves_under_the_hubs_own_rules():
    python = HUB / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
    if not (HUB / "hoard_link/hub/open_uri.py").is_file() or not python.is_file():
        pytest.skip("the Hub's repository is not next to this one")
    doc = name("document", "guía-color", "Paletas/año.md", 2)
    entry = name("document", "e1", app="babel")
    cases = [[doc, "section:1:2:Contraste"], [doc, None], [name("rule", "x", "color", None, "t", 1), None], ["hoard://vitruvius/project/p1", None],
             [entry, "symbol:pkg.mod.func:line:12"], [name("library", "lib1", app="babel"), None], ["hoard://vitruvius/chart/1", None],
             ["hoard://vitruvius/library/lib1", None], ["hoard://vitruvius/docset/set1", None],
             ["hoard://vitruvius/diagram/0123456789ab", "node:revisar #1"], ["hoard://vitruvius/diagram/0123456789ab", None]]
    out = subprocess.run([str(python), "-I", "-c", HUB_CHECK, str(HUB)], input=json.dumps([{"open": manifest_open()}, cases]),
                         capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    result = json.loads(out.stdout)
    assert result["check"]["errors"] == [] and len(result["check"]["patterns"]) == len(manifest_open()) == 16
    r = result["resolved"]
    base = "http://127.0.0.1:5191"
    assert r[0]["url"] == f"{base}/design/#/open?uri={quote(doc, safe='')}&locator={quote('section:1:2:Contraste', safe='')}" and r[0]["locator_used"]
    assert r[1]["url"] == f"{base}/design/#/open?uri={quote(doc, safe='')}" and r[1]["exact"]
    assert r[2]["exact"] and "/design/#/open?uri=" in r[2]["url"]
    assert r[3]["url"] == f"{base}/design/#/projects/p1?from=hoard"
    assert r[4]["url"].startswith(f"{base}/babel/#/open?uri=") and r[4]["app"] == "vitruvius" and r[4]["hosted_in"] == "vitruvius"
    assert r[5]["url"] == f"{base}/babel/#/open?uri={quote(name('library', 'lib1', app='babel'), safe='')}"
    assert r[6]["exact"] is False and r[6]["reason"] == "no_match"
    diagram = quote(cases[9][0], safe="")
    assert r[9]["locator_used"] and r[9]["url"] == f"{base}/design/#/open?uri={diagram}&locator=node%3Arevisar%20%231"
    assert r[10]["exact"] and r[10]["url"] == f"{base}/design/#/open?uri={diagram}"
    for resolved, uri in zip(r[7:9], ("hoard://vitruvius/library/lib1", "hoard://vitruvius/docset/set1")):
        assert resolved["exact"] and resolved["url"] == f"{base}/babel/#/open?uri={quote(uri, safe='')}"


def test_the_manifest_follows_the_contract_without_the_hub():
    """The same rules, read here: own URIs (or the hosted module's), paths inside the app, the locator entry first."""
    entries = manifest_open()
    for e in entries:
        assert set(e) <= {"uri", "path", "locator"} and e["uri"].split("/")[2] in ("vitruvius", "babel")
        assert e["path"][0] in "/#?" and "//" not in e["path"] and " " not in e["path"]
        assert e["path"].startswith(("/design/#/", "/babel/#/"))
    order = [e["uri"] for e in entries]
    assert order.index("hoard://vitruvius/document/{id}") < order.index("hoard://vitruvius/document/{id}", order.index("hoard://vitruvius/document/{id}") + 1)
    assert entries[order.index("hoard://vitruvius/document/{id}")].get("locator") == "section:{section}"

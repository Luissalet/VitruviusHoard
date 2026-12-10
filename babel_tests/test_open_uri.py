"""Open by URI for the API docs module: ``hoard://babel/<kind>/<sha256 of the identity>`` (the central memory's names)
resolve back to the entry, library or docset, and the answer is the interface's hash route. All data is invented."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from babels_hoard.api import create_app
from vitruvius_hoard.open_uri import BabelResolver, OpenError

PORT = 18813
ROOT = Path(__file__).resolve().parents[1]


def name(kind, *identity):
    encoded = json.dumps(list(identity), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"hoard://babel/{kind}/{hashlib.sha256(encoded.encode('utf-8')).hexdigest()}"


def seed(conn):
    now = "2026-12-09T10:00:00Z"
    rows = [("lib-py", "python", "paquete_ñ", "1.2.0", "env:e1", "e1"), ("lib-md", "markdown", "Notas", "1", "folder:/tmp/notas", None),
            ("lib-ds", "docset", "css", "", "devdocs", None)]
    conn.executemany("INSERT INTO libraries(id, ecosystem, name, version, source, env_id, status, created_at) VALUES (?,?,?,?,?,?,'done',?)",
                     [(*r, now) for r in rows])
    conn.executemany("INSERT INTO entries(id, library_id, name, qualname, kind, source_line) VALUES (?,?,?,?,?,?)", [
        ("py:paquete_ñ.mod.función", "lib-py", "función", "paquete_ñ.mod.función", "function", 12),
        ("md:Notas/guía.md#intro", "lib-md", "Intro", "Notas/guía.md#intro", "section", None)])
    conn.execute("INSERT INTO docsets(slug, name, version, library_id, installed_at) VALUES ('css', 'CSS', NULL, 'lib-ds', ?)", (now,))
    conn.commit()


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path, None, port=PORT)
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as c:
        seed(app.state.database.conn())
        c.app_ = app
        yield c


def test_entries_resolve_with_their_locator(client):
    body = client.get("/api/open", params={"uri": name("document", "py:paquete_ñ.mod.función"),
                                           "locator": "symbol:paquete_ñ.mod.función:line:12"}).json()
    assert body["ok"] and body["kind"] == "document" and body["id"] == "py:paquete_ñ.mod.función" and body["locator_found"] is True
    assert body["path"].startswith("#/search?entry=py%3Apaquete_%C3%B1.mod.funci%C3%B3n&qualname=")
    assert "&kind=function&library=paquete_%C3%B1%401.2.0&env=e1&line=12" in body["path"]
    other = client.get("/api/open", params={"uri": name("document", "py:paquete_ñ.mod.función"), "locator": "symbol:otra"}).json()
    assert other["locator_found"] is False
    section = client.get("/api/open", params={"uri": name("document", "md:Notas/guía.md#intro")}).json()
    assert "kind=section" in section["path"] and "line=" not in section["path"]


def test_libraries_and_docsets_resolve_to_the_row_of_their_page(client):
    open_ = lambda uri: client.get("/api/open", params={"uri": uri}).json()["path"]
    assert open_(name("library", "lib-py")) == "#/libraries?open=library%3Alib-py"
    assert open_(name("library", "lib-md")) == "#/docsets?open=library%3Alib-md"
    assert open_(name("library", "lib-ds")) == "#/docsets?open=docset%3Acss"
    assert open_(name("docset", "css", None, "lib-ds")) == "#/docsets?open=docset%3Acss"
    for kind, identity in (("library", ("lib-py",)), ("docset", ("css", None, "lib-ds"))):
        canonical = name(kind, *identity)
        assert open_(canonical.replace("hoard://babel/", "hoard://vitruvius/")) == open_(canonical)


def test_unknown_names_and_other_apps_are_refused(client):
    r = client.get("/api/open", params={"uri": name("document", "no-existe")})
    assert r.status_code == 404 and r.json()["error"] == "not_found"
    assert client.get("/api/open", params={"uri": "hoard://babel/chart/" + "0" * 64}).status_code == 404
    assert client.get("/api/open", params={"uri": "hoard://vitruvius/document/" + "0" * 64}).status_code == 400
    assert client.get("/api/open", params={"uri": "x" * 3000}).status_code == 400


def test_the_resolver_reads_in_batches_and_rebuilds_after_a_miss(client):
    conn_ = client.app_.state.database.conn
    now = [0.0]
    r = BabelResolver(conn_, clock=lambda: now[0])
    assert r.resolve(name("library", "lib-py"))["id"] == "lib-py"
    conn_().execute("INSERT INTO entries(id, library_id, name, qualname, kind) VALUES ('nuevo', 'lib-py', 'n', 'paquete_ñ.n', 'function')")
    conn_().commit()
    with pytest.raises(OpenError):
        r.resolve(name("document", "nuevo"))
    now[0] = 3.0
    assert r.resolve(name("document", "nuevo"))["id"] == "nuevo"


def test_the_interface_handles_the_routes():
    src = ROOT / "babel_client/src"
    app = (src / "App.tsx").read_text(encoding="utf-8")
    assert 'route.path === "open"' in app and "useOpenHighlight(" in app
    assert 'route.params.get("entry")' in (src / "SearchPage.tsx").read_text(encoding="utf-8")
    assert "data-open-id={`library:${lib.id}`}" in (src / "LibrariesPage.tsx").read_text(encoding="utf-8")
    docsets = (src / "DocsetsPage.tsx").read_text(encoding="utf-8")
    assert "data-open-id={`docset:${d.slug}`}" in docsets and "data-open-id={`library:${f.id}`}" in docsets
    assert '.split("?")[0]' in (src / "hooks.ts").read_text(encoding="utf-8")

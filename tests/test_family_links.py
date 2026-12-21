"""Family links in the design module: the routes (resolve, open, describe, the browser script) are mounted in the
design app, so the page reaches them under /design, ahead of the single-page-app catch-all; the page links the
hoard:// addresses of project briefs and library notes. The hub is never reached: ``open_target`` and ``open_in_app``
are replaced by invented answers."""
from __future__ import annotations

from pathlib import Path

from vitruvius_hoard.hoard_link import fam_open

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT / "client" / "src"


def test_routes_are_mounted_ahead_of_the_spa(client):
    paths = [getattr(route, "path", "") for route in client.app.router.routes]
    for path in ("/api/family/open", "/api/family/open/describe", "/api/family/uri-links.js"):
        assert path in paths
    catch_all = [i for i, p in enumerate(paths) if "{" in p and p.rstrip("/").endswith(":path}") and not p.startswith("/api/")]
    if catch_all:
        assert paths.index("/api/family/open") < catch_all[0]


def test_script_resolve_and_open(client, monkeypatch):
    monkeypatch.setattr(fam_open, "open_target", lambda uri, locator=None, **kw: {
        "ok": True, "url": "http://127.0.0.1:1/item", "uri": uri, "locator": locator, "action": "open"})
    monkeypatch.setattr(fam_open, "open_in_app", lambda uri, locator=None, **kw: {
        "ok": True, "opened": True, "status": 200, "uri": uri})
    js = client.get("/api/family/uri-links.js")
    assert js.status_code == 200 and "javascript" in js.headers["content-type"] and "enhance" in js.text
    assert client.get("/api/family/open", params={"uri": "not-an-address"}).status_code == 400
    body = client.get("/api/family/open", params={"uri": "hoard://links/link/7", "locator": "p:1"}).json()
    assert body["ok"] is True and body["locator"] == "p:1"
    assert client.post("/api/family/open", json={"uri": "hoard://links/link/7"}).json()["opened"] is True


def test_the_page_links_briefs_and_library_notes_through_the_module():
    links = (CLIENT / "familyLinks.js").read_text(encoding="utf-8")
    assert '"/design/api/family/uri-links.js"' in links and '"/design/api/family/open"' in links
    projects = (CLIENT / "pages" / "Projects.jsx").read_text(encoding="utf-8")
    assert 'data-testid="project-description"' in projects and "<LinkedText" in projects
    item = (CLIENT / "pages" / "OpenItem.jsx").read_text(encoding="utf-8")
    assert item.count("<LinkedText") >= 4

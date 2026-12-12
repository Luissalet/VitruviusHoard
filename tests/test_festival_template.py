"""An original editable programme served by the regular catalogue and canvas tools."""
import json
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree

import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.template_catalog.catalog import content, ORIGINALS

API = "/api/app-template-catalog"


def test_compare_preview_urls_then_create_chosen_variant_without_drift(client, services):
    before = client.get("/api/app-projects").json()
    found = call_tool(services, "app_template_catalog_search", {"q": "festival de música", "origin": "original"})
    assert found["templates"][0]["id"] == "fase"
    result = call_tool(services, "app_template_catalog_get", {"id": "fase"})
    assert result == client.get(API + "/fase").json()
    for option in result["styles"]:
        for attr, size in (("thumbnail", "1180"), ("thumbnail_mobile", "390")):
            url = urlsplit(option[attr])
            assert url.path == "/design/api/app-template-catalog/fase/thumbnail"
            query = parse_qs(url.query)
            assert query["style"] == [option["id"]]
            assert query.get("width", ["1180"]) == [size]
    assert client.get("/api/app-projects").json() == before
    args = {"style": "nocturne", "include_files": True, "name": "Fase", "lang": "es", "description": ""}
    app = client.post(API + "/fase/projects", json=args)
    assert app.status_code == 201, app.text[:200]
    a = app.json()
    b = call_tool(services, "app_template_catalog_create", {"id": "fase", **args})
    assert a["id"] != b["id"] and a["revision"] == b["revision"] and a["files"] == b["files"]
    assert json.loads(a["files"]["project.json"])["catalog_template"]["style"] == "nocturne"
    source = content(None, ORIGINALS["fase"][0], "nocturne")
    assert all(a["files"][name] == value for name, value in source.items())
    assert len(ElementTree.fromstring(source["assets/onda.svg"])[0]) == 144
    assert source["pages/index.html"].count('<article ') == 8
    assert client.post(API + "/fase/projects", json={"style": "missing"}).status_code == 400


@pytest.mark.parametrize("style", ["original", "ledger-ink", "field-notes", "clinic-calm", "nocturne",
                                   "workshop", "orchard", "harbor", "civic"])
def test_festival_rebuild_uses_the_style_ink_and_same_editable_lineup(style):
    record = ORIGINALS["fase"][0]
    files = content(None, record, style)
    assert files == content(None, record, style)
    base = content(None, record, "original")
    assert files["pages/index.html"] == base["pages/index.html"]
    assert files["assets/festival.js"] == base["assets/festival.js"]
    ink = ElementTree.fromstring(files["assets/onda.svg"])[0].get("stroke")
    assert ink in files["assets/starter-tokens.css"]
    if style != "original":
        assert files["assets/onda.svg"] != base["assets/onda.svg"]

"""Oficio is one self-contained project across the gallery, agent and editor."""
import json
from xml.etree import ElementTree

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.template_catalog.catalog import ORIGINALS, content, load_record, record_path


def test_catalogue_discards_old_oficio_thumbnails_and_scores(tmp_path):
    record = ORIGINALS["oficio"][0]
    path = record_path(tmp_path, "oficio")
    path.parent.mkdir(parents=True)
    stale = dict(record, description="Anterior", thumbnail_key="old", thumbnail_mobile_key="mobile",
                 quality={"score": 6}, provenance={**record["provenance"], "version": "1"})
    path.write_text(json.dumps(stale), encoding="utf-8")
    assert load_record(tmp_path, "oficio") == record
    current = dict(record, thumbnail_key="new", thumbnail_mobile_key="new-mobile", quality={"score": 8})
    path.write_text(json.dumps(current), encoding="utf-8")
    assert load_record(tmp_path, "oficio") == current


def test_local_stoneware_stays_identical_when_changing_style():
    record = ORIGINALS["oficio"][0]
    original = content(None, record, "original")
    assert original == content(None, record, "original")
    night = content(None, record, "nocturne")
    assert {key for key, value in original.items() if night[key] != value} == {"assets/starter-tokens.css"}
    for piece in ("mesa", "cal", "pizarra", "arcilla"):
        name = f"assets/{piece}.svg"
        assert name in original["pages/index.html"]
        svg = ElementTree.fromstring(original[name])
        assert svg.tag == "{http://www.w3.org/2000/svg}svg"
        assert not svg.findall(".//{*}image")
        assert not svg.findall(".//{*}script")


def test_create_edit_and_restore_shop_via_api_and_agent(client, services):
    found = call_tool(services, "app_template_catalog_search", {"q": "oficio", "origin": "original"})
    assert found["templates"][0]["id"] == "oficio"
    options = {"name": "Oficio", "style": "nocturne", "include_files": True, "lang": "es", "description": ""}
    response = client.post("/api/app-template-catalog/oficio/projects", json=options)
    assert response.status_code == 201, response.text[:200]
    a = response.json()
    b = call_tool(services, "app_template_catalog_create", {"id": "oficio", **options})
    assert a["id"] != b["id"] and a["revision"] == b["revision"] and a["files"] == b["files"]
    patch = call_tool(services, "app_project_patch", {
        "id": b["id"], "expected_revision": b["revision"],
        "file": "pages/index.html", "old": "22 €", "new": "21,35 €",
    })
    assert "21,35 €" in services.app_projects.get(b["id"])["files"]["pages/index.html"]
    restored = call_tool(services, patch["undo"]["tool"], patch["undo"]["arguments"])
    assert restored["files"] == a["files"]

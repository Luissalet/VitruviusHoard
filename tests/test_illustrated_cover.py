import base64
from hashlib import sha256
from types import SimpleNamespace
import xml.etree.ElementTree as ET

import pytest

from vitruvius_hoard.agent_tools import call_tool, tool_catalog
from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.software.host import catalog


@pytest.mark.parametrize("scene", ["coast", "peaks"])
@pytest.mark.parametrize("lang", ["es", "en"])
def test_preview_matches_saved_cover_and_repeated_creation(client, scene, lang):
    api = "/api/app-projects"
    before = client.get(api).json()
    args = {"cover": {"scene": scene, "seed": 37}, "lang": lang, "include_html": True,
            "name": 'Río "A" & {{description}}', "description": '</p><script>alert(1)</script>'}
    preview = client.post(api + "/cover-preview", json=args).json()
    assert client.get(api).json() == before
    assert "<script>" not in preview["html"]
    assert '<h1>Río &quot;A&quot; &amp; {{description}}</h1>' in preview["html"]
    assert f'<html lang="{lang}">' in preview["html"]
    first = client.post(api, json=preview["create"]).json()
    second = client.post(api, json=preview["create"]).json()
    assert first["id"] != second["id"] and first["files"] == second["files"]
    assert first["revision"] == second["revision"]
    files = first["files"]
    svg = files["assets/cover.svg"].encode()
    assert sha256(svg).hexdigest() == preview["art_sha256"]
    assert base64.b64encode(svg).decode() in preview["html"]
    assert files["assets/style.css"] in preview["html"]
    assert '<h1>{{name}}</h1>' in files["pages/index.html"]
    assert ET.fromstring(svg).attrib["viewBox"] == "0 0 900 1080"
    assert b"<script" not in svg and b"href=" not in svg
    changed = client.post(api, json={**preview["create"], "cover": {"scene": scene, "seed": 38}}).json()
    assert changed["files"]["assets/cover.svg"] != files["assets/cover.svg"]


def test_reproducible_art_and_editable_copy_through_tools(tmp_path):
    services = SimpleNamespace(app_projects=AppProjects(tmp_path, host_port=9))
    draft = call_tool(services, "app_cover_preview", {})
    assert "html" not in draft
    translated = call_tool(services, "app_cover_preview", {"lang": "es"})
    assert draft["art_sha256"] == translated["art_sha256"]
    assert translated["create"]["name"] == "Marea baja"
    assert draft["art_sha256"] != call_tool(services, "app_cover_preview", {"cover": {"scene": "peaks"}})["art_sha256"]
    project = call_tool(services, "app_project_create", translated["create"])
    edit = call_tool(services, "app_project_edit_template_data", {
        "id": project["id"], "expected_revision": project["revision"], "name": "Salinas", "description": "Un paseo."})
    assert [row["path"] for row in edit["changed_files"]] == ["project.json"]
    restored = call_tool(services, edit["undo"]["tool"], edit["undo"]["arguments"])
    assert restored["revision"] == project["revision"]


@pytest.mark.parametrize("cover", [{"seed": seed} for seed in [0, -1, 10000, 1.5, True, "2"]]
                         + [{"scene": "urban"}, {"sead": 2}])
def test_bad_options_rejected_in_both_paths(client, cover):
    api = "/api/app-projects"
    before = client.get(api).json()
    assert client.post(api + "/cover-preview", json={"cover": cover}).is_error
    assert client.post(api, json={"name": "X", "template": "static-page", "cover": cover}).is_error
    assert client.get(api).json() == before


def test_cover_does_not_replace_another_starter_or_custom_source(client):
    api = "/api/app-projects"
    before = client.get(api).json()
    for params in [{"template": "work-board"}, {"template": "static-page", "files": {"layout.html": "..."}}]:
        response = client.post(api, json={"name": "Canvas", "cover": {}, **params})
        assert response.status_code == 400
    assert client.get(api).json() == before


def test_cold_catalog_matches_cover_tools():
    for name in ("app_cover_preview", "app_project_create"):
        native = next(row for row in tool_catalog() if row["name"] == name)
        packaged = next(row for row in catalog() if row["name"] == name)
        assert native == {key: value for key, value in packaged.items() if key != "module"}

"""Pliego carries the print studio and its editable examples into every project."""
from zipfile import ZipFile

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.template_catalog.catalog import ORIGINALS, content
from vitruvius_hoard.template_catalog.styles import VARIANTS


def test_pliego_keeps_its_prints_independent_of_editor_themes():
    record = ORIGINALS["pliego"][0]
    assert record["origin"] == "original" and record["kind"] == "application"
    files = content(None, record, "original")
    assert files["pages/index.html"].count("data-pattern=") == 3
    assert files["pages/index.html"].count("Resonancia") == 1
    assert "pliego-v1" in files["assets/printmaker.js"]
    for style in VARIANTS:
        variant = content(None, record, style)
        assert set(files) == set(variant)
        assert all(files[path] == variant[path] for path in files if path != "assets/starter-tokens.css")


def test_pliego_api_and_mcp_edit_the_same_print_and_package_the_editor(client, services):
    def tool(name, /, **args):
        return call_tool(services, name, args)

    search = tool("app_template_catalog_search", q="arte generativo", origin="original")
    assert search["templates"][0]["id"] == "pliego"
    args = {"name": "Sala de conciertos", "lang": "es", "description": "", "style": "nocturne", "include_files": True}
    created = client.post("/api/app-template-catalog/pliego/projects", json=args)
    assert created.status_code == 201
    original = created.json()
    project = tool("app_template_catalog_create", id="pliego", **args)
    assert original["id"] != project["id"] and original["revision"] == project["revision"]
    assert original["files"] == project["files"]
    patch = tool("app_project_patch", id=project["id"], expected_revision=project["revision"],
                 file="pages/index.html", old="Resonancia", new="Armonía")
    archive = tool("app_project_export", id=project["id"])
    assert archive["verified"] and archive["revision"] == patch["revision"]
    with ZipFile(archive["path"]) as saved:
        assert saved.read("pages/index.html").decode() == original["files"]["pages/index.html"].replace("Resonancia", "Armonía")
        for path in ("assets/printmaker.js", "assets/pliego.js", "assets/pliego.css"):
            assert saved.read(path).decode() == original["files"][path]
    restored = tool(patch["undo"]["tool"], **patch["undo"]["arguments"])
    assert restored["files"] == original["files"]

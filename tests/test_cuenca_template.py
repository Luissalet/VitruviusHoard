"""Cuenca uses the same editable source data in the gallery, Canvas and standalone app."""
from zipfile import ZipFile

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.template_catalog.catalog import ORIGINALS, content
from vitruvius_hoard.template_catalog.styles import VARIANTS


def test_cuenca_keeps_measurements_and_drawing_code_across_styles():
    record = ORIGINALS["cuenca"][0]
    assert record["provenance"]["version"] == "2"
    assert {"tabla", "gráfica", "series de gráfica seleccionables"} <= set(record["features"])
    files = content(None, record, "original")
    assert files["pages/index.html"].count("data-rain=") == 36
    assert files["pages/index.html"].count('class="site"') == 6
    for style in VARIANTS:
        variant = content(None, record, style)
        assert set(files) == set(variant)
        assert all(files[path] == variant[path] for path in files if path != "assets/starter-tokens.css")


def test_dashboard_search_create_edit_export_undo(client, services):
    def tool(name, /, **args):
        return call_tool(services, name, args)

    search = tool("app_template_catalog_search", q="embalses", origin="original")
    assert search["templates"][0]["id"] == "cuenca"
    args = {"name": "Cuenca", "lang": "es", "description": "", "style": "nocturne", "include_files": True}
    created = client.post("/api/app-template-catalog/cuenca/projects", json=args)
    assert created.status_code == 201
    original = created.json()
    project = tool("app_template_catalog_create", id="cuenca", **args)
    assert original["id"] != project["id"] and original["revision"] == project["revision"]
    assert original["files"] == project["files"]
    patch = tool("app_project_patch", id=project["id"], expected_revision=project["revision"],
                 file="pages/index.html", old="72 %", new="80 %")
    archive = tool("app_project_export", id=project["id"])
    assert archive["verified"] and archive["revision"] == patch["revision"]
    with ZipFile(archive["path"]) as saved:
        assert saved.read("pages/index.html").decode() == original["files"]["pages/index.html"].replace("72 %", "80 %")
        for path in ("assets/cuenca.css", "assets/basin.js", "assets/cuenca.js"):
            assert saved.read(path).decode() == original["files"][path]
    restored = tool(patch["undo"]["tool"], **patch["undo"]["arguments"])
    assert restored["files"] == original["files"]

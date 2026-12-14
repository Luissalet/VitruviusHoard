"""An original planner uses the same measured scene in projects and self-contained ZIPs."""
import json
import os
from zipfile import ZipFile

import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.template_catalog.catalog import ORIGINALS, content, document
from vitruvius_hoard.template_catalog.styles import VARIANTS


def test_estancia_shares_one_projection_engine_across_themes():
    record = ORIGINALS["estancia"][0]
    assert record["origin"] == "original" and record["kind"] == "application"
    original = content(None, record, "original")
    assert original["pages/index.html"].count("Salón de lectura") == 1
    assert "estancia-v1" in original["assets/estancia.js"]
    assert '<script defer src=' not in document(original)
    for style in VARIANTS:
        variant = content(None, record, style)
        assert set(variant) == set(original)
        assert all(variant[path] == original[path] for path in original if path != "assets/starter-tokens.css")


@pytest.mark.skipif(os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1", reason="Uses headless Chrome")
def test_estancia_saved_distribution_as_a_project_default_and_invalid_fallback():
    from playwright.sync_api import expect, sync_playwright

    record = ORIGINALS["estancia"][0]
    html = document(content(None, record, "original"))
    settings = {"room": {"w": 360, "d": 400, "rug": False,
                         "items": [{"kind": 0, "x": 20, "y": 10, "r": 1, "finish": 3}]},
                "plan": True, "grid": True}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            for width in (360, 250):
                settings["room"]["w"] = width
                page = browser.new_page(viewport={"width": 390, "height": 900})
                page.set_content(html.replace('id="estancia-v1">{}</script>',
                                              'id="estancia-v1">' + json.dumps(settings) + '</script>'))
                if width == 360:
                    expect(page.locator("#grid")).to_have_attribute("aria-pressed", "true")
                    expect(page.locator("#plan")).to_have_attribute("aria-pressed", "true")
                    expect(page.locator("#size")).to_have_text("90 × 220 cm")
                    page.locator("#clear").click()
                    page.locator("#reset").click()
                    expect(page.locator("#scene [data-index]")).to_have_count(1)
                    expect(page.locator("#x")).to_have_value("20")
                else:
                    expect(page.locator("#status")).to_contain_text("Distribución inicial no válida")
                    expect(page.locator("#scene [data-index]")).to_have_count(6)
                    expect(page.locator("#width")).to_have_value("500")
                page.close()
        finally:
            browser.close()


def test_estancia_search_create_and_edit_restore_in_the_canvas_package(client, services):
    def tool(name, /, **args):
        return call_tool(services, name, args)

    for query in ("interiorismo", "room planner", "muebles"):
        results = tool("app_template_catalog_search", q=query, origin="original")
        assert results["templates"][0]["id"] == "estancia"
    args = {"name": "Casa", "lang": "es", "description": "", "style": "nocturne", "include_files": True}
    created = client.post("/api/app-template-catalog/estancia/projects", json=args)
    assert created.status_code == 201, created.text[:180]
    project = tool("app_template_catalog_create", id="estancia", **args)
    assert project["id"] != created.json()["id"] and project["revision"] == created.json()["revision"]
    assert project["files"] == created.json()["files"]
    patch = tool("app_project_patch", id=project["id"], expected_revision=project["revision"],
                 file="pages/index.html", old="Salón de lectura", new="Sala azul")
    archive = tool("app_project_export", id=project["id"])
    assert archive["verified"] and archive["revision"] == patch["revision"]
    with ZipFile(archive["path"]) as saved:
        assert "Sala azul" in saved.read("pages/index.html").decode()
        for path in ("assets/estancia.js", "assets/room-art.js", "assets/estancia.css"):
            assert saved.read(path).decode() == project["files"][path]
    restored = tool(patch["undo"]["tool"], **patch["undo"]["arguments"])
    assert restored["files"] == project["files"]

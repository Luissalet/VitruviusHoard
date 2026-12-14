"""The original theatre seating application, from a brief to a standalone diagram."""
import json
import os
from zipfile import ZipFile

import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.template_catalog.catalog import ORIGINALS, content, document
from vitruvius_hoard.template_catalog.platea import SHOWS
from vitruvius_hoard.template_catalog.styles import VARIANTS


def test_platea_recommendation_price_edit_zip_and_recovery(client, services):
    def tool(name, /, **args):
        return call_tool(services, name, args)

    for query in ("seat map", "Platea", "selector de butacas", "seating chart"):
        assert tool("app_template_catalog_search", q=query, origin="original")["templates"][0]["id"] == "platea"
    for text in ("Plano de butacas para buscar asientos juntos", "A theatre seat map for choosing seats together"):
        best = tool("app_template_catalog_recommend", description=text)["recommendations"][0]
        assert best["id"] == "platea"
        assert best["feature_coverage"] == {"matched": 1, "requested": 1}
    without = tool("app_template_catalog_recommend", description="Teatro sin selector de butacas")
    assert "selector de butacas" in without["excluded_features"]
    assert all(r["id"] != "platea" for r in without["recommendations"])

    args = {"name": "Sala de ensayo", "style": "color-ee6644-light", "lang": "es", "include_files": True}
    created = client.post("/api/app-template-catalog/platea/projects", json=args)
    assert created.status_code == 201
    project = tool("app_template_catalog_create", id="platea", **args)
    assert created.json()["id"] != project["id"] and created.json()["revision"] == project["revision"]
    assert created.json()["files"] == project["files"]
    settings = json.dumps({**SHOWS, "prices": [65, 50, 16]}, ensure_ascii=False)
    edit = tool("app_project_patch", id=project["id"], expected_revision=project["revision"], file="layout.html",
                old=json.dumps(SHOWS, ensure_ascii=False, indent=2), new=settings)
    archive = tool("app_project_export", id=project["id"])
    assert archive["verified"] and archive["revision"] == edit["revision"]
    with ZipFile(archive["path"]) as saved:
        assert settings in saved.read("layout.html").decode()
        for path in ("assets/platea.js", "assets/platea.css", "assets/starter-tokens.css", "pages/index.html"):
            assert saved.read(path).decode() == project["files"][path]
    assert tool(edit["undo"]["tool"], **edit["undo"]["arguments"])["files"] == project["files"]


def test_platea_styles_preserve_the_artwork_and_seat_positions():
    record = ORIGINALS["platea"][0]
    original = content(None, record, "original")
    assert original["pages/index.html"].count('class="seat"') == 80
    assert "<script defer src=" not in document(original)
    for style in VARIANTS:
        variant = content(None, record, style)
        assert all(variant[path] == original[path] for path in original if path != "assets/starter-tokens.css")


@pytest.mark.skipif(os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1", reason="Uses headless Chrome")
def test_platea_separate_aisles_sold_out_shows_and_invalid_data():
    from playwright.sync_api import expect, sync_playwright

    html = document(content(None, ORIGINALS["platea"][0], "original"))
    seats = {row + str(n) for row in "ABCDEFGH" for n in range(1, 11)}
    free = {"B2", "B3", "C8", "C9", "E10", "F1", "H5", "H6"}
    custom = {"prices": [45, 28, 12], "performances": [
        {"label": "Tarde", "taken": " ".join(sorted(seats - free))},
        {"label": "Noche", "taken": " ".join(sorted(seats))},
    ]}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            for data in (custom, {**custom, "prices": [20, 10, -1]}, {**custom, "performances": []},
                         {**custom, "performances": [{"label": "Otra", "taken": "B11"}]}):
                page = browser.new_page(viewport={"width": 900, "height": 900})
                page.set_content(html.replace(json.dumps(SHOWS, ensure_ascii=False, indent=2), json.dumps(data)))
                if data == custom:
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.locator("h1").evaluate("node => node.textContent = 'La casa de las mareas'")
                    assert page.locator(".poster").evaluate("el => el.scrollHeight <= el.clientHeight + 1")
                    expect(page.locator("#status")).to_contain_text("Propuesta 1 de 1")
                    expect(page.locator("#total")).to_have_text("24 €")
                    expect(page.locator("#H5")).to_have_attribute("aria-pressed", "true")
                    page.locator("#zone").select_option("0")
                    page.locator("#find").click()
                    expect(page.locator("#status")).to_contain_text("No hay suficientes")
                    expect(page.locator("#total")).to_have_text("24 €")
                    page.locator("#shows button").last.click()
                    expect(page.locator("#free")).to_have_text("Agotada")
                    expect(page.locator("#find")).to_be_disabled()
                    expect(page.locator("#save")).to_be_disabled()
                    expect(page.locator(".seat:enabled")).to_have_count(0)
                else:
                    expect(page.locator("#status")).to_contain_text("Revisa las funciones")
                    expect(page.locator("main button:enabled")).to_have_count(0)
                page.close()
        finally:
            browser.close()

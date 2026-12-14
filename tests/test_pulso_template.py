"""An original drum machine shares one renderer across the gallery, projects and ZIPs."""
import json
import os
from zipfile import ZipFile

import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.template_catalog.catalog import ORIGINALS, content, document
from vitruvius_hoard.template_catalog.styles import VARIANTS


SONG = {"bpm": 120, "swing": 60, "mute": "0100", "rows": ["0" * 15 + "2", "1" * 16, "0" * 16, "0" * 16]}
DEFAULT = 'id="pulso-v1">{}</script>'


def setting(song):
    return 'id="pulso-v1">' + json.dumps(song, separators=(",", ":")) + "</script>"


def test_pulso_native_search_custom_pattern_export_and_restore(client, services):
    def tool(name, /, **args):
        return call_tool(services, name, args)

    for query in ("drum machine", "caja de ritmos", "percussion", "step sequencer"):
        results = tool("app_template_catalog_search", q=query, origin="original")
        assert results["templates"][0]["id"] == "pulso"
    args = {"name": "Ritmos", "lang": "es", "description": "", "style": "nocturne", "include_files": True}
    created = client.post("/api/app-template-catalog/pulso/projects", json=args)
    assert created.status_code == 201, created.text[:180]
    project = tool("app_template_catalog_create", id="pulso", **args)
    assert project["id"] != created.json()["id"] and project["revision"] == created.json()["revision"]
    assert project["files"] == created.json()["files"]
    patch = tool("app_project_patch", id=project["id"], expected_revision=project["revision"],
                 file="layout.html", old=DEFAULT, new=setting(SONG))
    archive = tool("app_project_export", id=project["id"])
    assert archive["verified"] and archive["revision"] == patch["revision"]
    with ZipFile(archive["path"]) as saved:
        assert setting(SONG) in saved.read("layout.html").decode()
        for path in ("assets/pulso.js", "assets/percussion.js", "assets/pulso.css"):
            assert saved.read(path).decode() == project["files"][path]
    restored = tool(patch["undo"]["tool"], **patch["undo"]["arguments"])
    assert restored["files"] == project["files"]


def test_pulso_theme_variants_retain_the_synth_and_controls():
    record = ORIGINALS["pulso"][0]
    original = content(None, record, "original")
    assert original["pages/index.html"].count('class="pad"') == 64
    assert DEFAULT in original["layout.html"]
    assert '<script defer src=' not in document(original)
    for style in VARIANTS:
        variant = content(None, record, style)
        assert set(variant) == set(original)
        assert all(variant[path] == original[path] for path in original if path != "assets/starter-tokens.css")


@pytest.mark.skipif(os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1", reason="Uses headless Chrome")
def test_pulso_validates_initial_data_and_carries_last_note_over_the_bar():
    from playwright.sync_api import expect, sync_playwright

    html = document(content(None, ORIGINALS["pulso"][0], "original"))
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True, args=["--mute-audio"])
        try:
            for song in (SONG, {**SONG, "swing": 61}, [], {**SONG, "rows": ["2"] * 4}):
                page = browser.new_page(viewport={"width": 320, "height": 900})
                page.set_content(html.replace(DEFAULT, setting(song)))
                if song == SONG:
                    expect(page.locator("#count")).to_have_text("1 golpe")
                    expect(page.locator("#duration")).to_have_text("2,00 s")
                    assert json.loads(page.locator("#settings").input_value()) == song
                    assert page.evaluate("""song => {
                      const a = Percussion.mix(song);
                      const b = Percussion.mix({...song, swing: 0});
                      return a.length === 88200 && a.some(v => v) && a.slice(0, 1000).some(v => v)
                        && a.slice(25000, 85995).every(v => v === 0)
                        && b.slice(83000, 85995).some(v => v);
                    }""", song)
                else:
                    expect(page.locator("#status")).to_contain_text("Patrón inicial no válido")
                    expect(page.locator("#pattern")).to_have_value("0")
                page.close()
        finally:
            browser.close()

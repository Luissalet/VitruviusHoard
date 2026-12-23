"""The family's look as a design system: read from the theme, put on an application, started from a screen."""
import re

import pytest

from vitruvius_hoard import house, house_screens
from vitruvius_hoard.agent_tools import TOOLS

BY_NAME = {t.name: t for t in TOOLS}


def run(services, name, **arguments):
    tool = BY_NAME[name]
    return tool.run(services, tool.args(**arguments)) if hasattr(tool, "run") else tool.handler(services, tool.args(**arguments))


def test_values_come_from_the_theme_file():
    out = house.summary("es")
    css = house.THEME.read_text(encoding="utf-8")
    assert out["signals"][0]["dark"] == "#ecb84f" and "--hoard-acento:#ecb84f" in css
    assert out["type"]["interface"] == "Radio Canada" and [r["size"] for r in out["radius"]] == ["3px", "5px", "7px", "11px"]
    assert len(out["tones"]) > 40 and out["tones"]["vitruvius"]


@pytest.mark.parametrize("screen", list(house_screens.BODIES))
@pytest.mark.parametrize("lang", ["es", "en"])
def test_screens_are_whole_and_in_one_language(screen, lang):
    page = house.sheet(screen, lang, "kafka")
    assert "[[" not in page and "{{" not in page and f'lang="{lang}"' in page
    body = house_screens.body(screen, lang)
    used = set(re.findall(r'class="([^"]+)"', body))
    classes = {c for group in used for c in group.split() if c.startswith("h-")}
    known = house.read()["css"]
    assert not [c for c in classes if "." + c not in known]
    assert ("Papel" in body or "Contrato" in body or "Escuadra" in body) == (lang == "es")


def test_dressing_a_project_leaves_its_pages_alone_and_is_idempotent():
    files = {"layout.html": '<!doctype html><html lang="es" style="--mio:1"><head><title>x</title><link rel="stylesheet" href="/assets/style.css"></head><body class="ancho">{{content}}</body></html>',
             "pages/index.html": "<h1>Hola</h1>"}
    changed = house.dress(files, app="kafka", scheme="light")
    layout = changed["layout.html"]
    assert set(changed) == {"layout.html", house.THEME_FILE, house.BRIDGE_FILE}
    assert layout.index(house.THEME_FILE) < layout.index("style.css") < layout.index(house.BRIDGE_FILE)
    assert 'class="h ancho"' in layout and "--mio:1;--hoard-tono:" in layout and 'data-theme="light"' in layout
    assert "data:font/woff2;base64," in changed[house.THEME_FILE] and "/api/family/fonts/" not in changed[house.THEME_FILE]
    assert house.dress({**files, **changed}, app="kafka", scheme="light") == {}
    plain = house.dress({**files, **changed})["layout.html"]
    assert "--hoard-tono" not in plain and "data-theme" not in plain and "--mio:1" in plain


def test_pieces_reach_the_canvas_drawer(tmp_path):
    from vitruvius_hoard import canvas_blocks
    found = canvas_blocks.browse(tmp_path, q="tabla", group="hoard")
    assert [b["id"] for b in found["blocks"]] == ["hoard:table"] and found["groups"][0]["id"] == "hoard"
    prepared = canvas_blocks.BlockSource(tmp_path).prepare("hoard:table", {"id": "x", "files": {"layout.html": ""}}, lang="en")
    assert prepared.name == "Table" and house.THEME_FILE in prepared.files and "h-tabla" in prepared.html and house.THEME_FILE in prepared.html
    dressed = {"id": "x", "files": {"layout.html": f'<link href="/{house.THEME_FILE}">', house.THEME_FILE: "x"}}
    again = canvas_blocks.BlockSource(tmp_path).prepare("hoard:table", dressed, lang="es")
    assert not again.files and house.THEME_FILE not in again.html
    import xml.dom.minidom
    for card in house.piece_cards():
        xml.dom.minidom.parseString(house.piece_picture(card["id"]))


def test_the_family_look_is_never_a_default():
    from vitruvius_hoard import motion, presets
    from vitruvius_hoard.look.check import limits

    assert limits(None) == limits({"profile": "app"})
    assert presets.get("hoard") is None
    assert "#ecb84f" not in motion.page(motion.Composition.model_validate(motion.templates()["launch"]))

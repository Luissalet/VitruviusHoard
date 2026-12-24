"""The family's look as a design system: read from the theme, put on an application, started from a screen."""
import re

import pytest

from vitruvius_hoard import house, house_screens
from vitruvius_hoard.agent_tools import TOOLS
from vitruvius_hoard.tokens import contrast_ratio

BY_NAME = {t.name: t for t in TOOLS}


def run(services, name, **arguments):
    tool = BY_NAME[name]
    return tool.run(services, tool.args(**arguments)) if hasattr(tool, "run") else tool.handler(services, tool.args(**arguments))


def test_values_come_from_the_theme_file():
    out = house.summary("es")
    css = house.THEME.read_text(encoding="utf-8")
    assert out["signals"][0]["dark"] == "#d5b575" and "--hoard-accent: #d5b575;" in css
    assert out["type"]["titles"] == "Cinzel" and [r["size"] for r in out["radius"]] == ["6px", "8px", "10px"]
    assert len(out["tones"]) > 40 and out["tones"]["vitruvius"]


def test_every_palette_is_read_in_light():
    css = house.read()["css"]
    root = house.read()["light"]
    rows = [root] + [dict(re.findall(r"(--hoard-[\w-]+):([^;}]+)", body)) for body in re.findall(r"html\[data-hoard-app=\"[\w-]+\"\]:is\([^)]*\)\{([^}]*)\}", css)]
    assert len(rows) == len(house.tones()) + 1
    for row in rows:
        for ink in ("text", "text-muted", "text-dim", "accent"):
            assert contrast_ratio(row[f"--hoard-{ink}"], row["--hoard-deep"]) >= 4.5, row
        assert contrast_ratio(row["--hoard-accent-ink"], row["--hoard-accent"]) >= 4.5, row


def test_the_look_that_was_turned_down_is_not_offered():
    offered = house.sheet_css() + house._BRIDGE + house_screens.CSS + str(house.summary("es"))
    for gone in ("Radio Canada", "#ecb84f", "backdrop-filter", "linear-gradient", "--hoard-tono", "--hoard-cristal"):
        assert gone not in offered, gone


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
    assert 'class="h ancho"' in layout and "--mio:1" in layout and 'data-hoard-app="kafka"' in layout and 'data-theme="light"' in layout
    assert "h-tabla" in changed[house.THEME_FILE] and "url(" not in changed[house.THEME_FILE]
    assert house.dress({**files, **changed}, app="kafka", scheme="light") == {}
    plain = house.dress({**files, **changed})["layout.html"]
    assert "data-hoard-app" not in plain and "data-theme" not in plain and "--mio:1" in plain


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
    assert "#d5b575" not in motion.page(motion.Composition.model_validate(motion.templates()["launch"]))

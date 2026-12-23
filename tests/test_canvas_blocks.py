"""Library blocks and saved pieces inside an existing application page."""

import json

import pytest

from vitruvius_hoard import canvas_blocks
from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.app_source_map import _HTML
from vitruvius_hoard.block_css import Palette, Uses, portable_css
from vitruvius_hoard.canvas_intents import parse
from vitruvius_hoard.canvas_operations import OperationsBody, SourcePage, apply_operations

FRAMEWORK = (
    "@layer base,utilities;@layer base{*{margin:0}:root{--color-blue-600:#2563eb;--color-gray-500:#6b7280;--unused:1}"
    "html{font-size:20px}body{min-height:100vh;display:grid;color:#111}h3{font-size:1rem}.ghost{color:red}}"
    "@layer utilities{.btn{background:var(--color-blue-600);color:#fff;animation:spin 1s}.note{color:var(--color-gray-500)}"
    "@media (min-width:40rem){.row{display:flex}}@media print{.row{display:block}}.tall{min-height:100svh}}"
    "@keyframes spin{to{rotate:1turn}}@keyframes other{to{opacity:0}}body.demo>main{padding:2rem}"
)
BLOCK = ('<script>Object.entries({"class": "demo"}).forEach(([name,value])=>document.body.setAttribute(name,value));</script>'
         '<main data-vid="main"><div class="row tall" data-vid="row"><h3 id="plan">Plan</h3>'
         '<a class="btn" href="#plan" data-vid="go">Elegir</a><p class="note">Nota</p></div></main>')
LAYOUT = ('<!doctype html><html lang="es"><head><title>B</title><link rel="stylesheet" href="/assets/kit.css"></head><body>'
          '{{content}}<script>\nconst go = document.querySelector("main a");\ngo.dataset.ready = "1";\n</script></body></html>')


def record(root, identifier="kit-planes"):
    entry = root / "app-template-catalog" / "entries" / identifier
    entry.mkdir(parents=True)
    (entry / "source.json").write_text(json.dumps({
        "layout.html": LAYOUT, "pages/index.html": BLOCK, "assets/kit.css": FRAMEWORK,
        "LICENSE": "MIT", "ATTRIBUTION.txt": "Kit"}), encoding="utf-8")
    (entry / "record.json").write_text(json.dumps({
        "id": identifier, "name": "Planes y precios", "framework": "kit", "kind": "block", "category": "precios",
        "tone": "sobrio", "density": "media", "mode": "light", "tags": ["precios"], "description": "Planes con precio.",
        "origin": "imported", "source_key": "source", "assets": {}, "features": [], "headings": [],
        "provenance": {"origin": "Kit", "author": "Kit", "license": "MIT", "license_status": "verified"}}), encoding="utf-8")


@pytest.fixture
def canvas(tmp_path):
    record(tmp_path)
    store = AppProjects(tmp_path)
    project = store.create("Lienzo", files={
        "pages/index.html": '<main><section id="one"><p id="text">Uno</p></section><section id="two">Dos</section></main>'})

    def apply(operations, targets=(), id=None):
        return apply_operations(store, id or project["id"], OperationsBody(operations=operations, targets=list(targets), lang="es"))

    return store, project, apply


def test_css_is_scoped_pruned_and_spelled_in_project_colours():
    uses = Uses(tags={"div", "h3", "a", "p"}, classes={"row", "btn", "note", "tall"}, ids={"plan"},
                root_classes={"demo"}, root_attrs={"class": "demo"})
    css = portable_css([FRAMEWORK], uses, "kit")
    assert css.startswith("@keyframes spin") and "other" not in css and "ghost" not in css and "--unused" not in css
    body = css[css.index("@scope"):]
    assert body.startswith('@scope ([data-block~="kit"]){')
    assert "@container (min-width:40rem){.row{display:flex}}" in body and "@media print" in body
    assert "100vh" not in body and "100svh" not in body and "display:grid" not in body
    assert "--color-blue-600:var(--block-accent" in body and "var(--block-ink" in body and "#2563eb" not in body
    assert "h3{font-size:1.25rem}" in body          # the sheet counted on a 20 px root
    assert body.index("{all:revert}") < body.index("*:not(_)")   # the host's tag rules stay out, the block's reset wins
    assert ".demo>[data-block-main]" in body
    original = portable_css([FRAMEWORK], uses, "kit", project_colours=False)
    assert "#2563eb" in original and "--block-" not in original


def test_status_colours_keep_their_meaning():
    palette = Palette()
    import tinycss2
    red, blue = (tinycss2.parse_one_component_value(value) for value in ("#dc2626", "#2563eb"))
    assert palette.spell(red) is None and "--block-accent" in palette.spell(blue)
    assert "--block-accent" in Palette(keep_status=False).spell(red)


def test_block_lands_after_the_selected_section_and_leaves_with_its_styles(canvas):
    store, project, apply = canvas
    made = apply([{"op": "insert", "block": "kit-planes", "placement": "section"}], ["#text"])
    files = store.get(project["id"])["files"]
    page = files["pages/index.html"]
    assert page.index('id="one"') < page.index('data-block="kit-planes"') < page.index('id="two"')
    assert page.count("<main") == 1 and "data-block-main" in page and "Object.entries" not in page
    assert files["layout.html"].count("/assets/blocks.css") == 1
    assert "/* block kit-planes */" in files["assets/blocks.css"] and files["licenses/kit.txt"].startswith("Kit")
    assert 'document.currentScript' in files["assets/blocks/kit-planes.js"]
    again = apply([{"op": "insert", "block": "kit-planes"}])
    files = store.get(project["id"])["files"]
    ids = [value for tag in _HTML(files["pages/index.html"]).tags for name, value in tag.attrs if name in {"id", "data-vid"}]
    assert len(ids) == len(set(ids))
    assert files["pages/index.html"].count('href="#plan') == 2 and "data-block-ids" in files["pages/index.html"]
    assert files["assets/blocks.css"].count("/* block kit-planes */") == 1 and files["layout.html"].count("blocks.css") == 1
    apply([{"op": "delete"}], made["targets"])
    assert "/* block kit-planes */" in store.get(project["id"])["files"]["assets/blocks.css"]
    apply([{"op": "delete"}], again["targets"])
    assert "/* block kit-planes */" not in store.get(project["id"])["files"]["assets/blocks.css"]


def test_piece_travels_to_another_application_with_the_rules_it_needed(canvas):
    store, project, apply = canvas
    css = "\n.panel .price{color:#2563eb;font-weight:700}\n.panel{padding:8px}\n.unrelated{color:red}\n"
    sheet = next(name for name in project["files"] if name.endswith(".css"))
    saved = store.update(project["id"], {
        sheet: project["files"][sheet] + css,
        "pages/index.html": '<main><div class="panel"><p class="price" id="p">9 €</p></div></main>'}, project["revision"])
    page = SourcePage(saved["files"], lambda revision: saved["files"])
    piece = canvas_blocks.cut(saved, page, [page.bind("#p")], name="Precio")
    source = canvas_blocks.BlockSource(store.root.parent)
    source.pieces.save(piece)
    assert [row["name"] for row in source.pieces.list()] == ["Precio"]
    assert canvas_blocks.cut(saved, page, [page.bind("#p")])["name"] == "9 €"
    other = store.create("Otra", files={"pages/index.html": '<main><p id="p">Hola</p></main>'})
    apply([{"op": "insert", "block": "mine:" + piece["id"], "placement": "section"}], id=other["id"])
    files = store.get(other["id"])["files"]
    assert "9 €" in files["pages/index.html"] and files["pages/index.html"].count('id="p"') == 1
    assert ":scope .price" in files["assets/blocks.css"] and "unrelated" not in files["assets/blocks.css"]
    # At home the cascade is already there: a plain copy, without a second sheet.
    apply([{"op": "insert", "block": "mine:" + piece["id"]}], ["#p"])
    home = store.get(project["id"])["files"]
    assert home["pages/index.html"].count('class="price"') == 2 and "assets/blocks.css" not in home


def test_glass_light_and_motion_travel_with_a_piece(canvas):
    store, project, apply = canvas
    apply([{"op": "material", "value": "glass", "variant": "lens"}, {"op": "light", "value": "pointer"},
           {"op": "motion", "value": "rise"}], [{"selector": "#one", "box": {"x": 0, "y": 0, "w": 300, "h": 120}}])
    saved = store.get(project["id"])
    page = SourcePage(saved["files"], lambda revision: saved["files"])
    piece = canvas_blocks.cut(saved, page, [page.bind("#one")], name="Cristal")
    source = canvas_blocks.BlockSource(store.root.parent)
    source.pieces.save(piece)
    other = store.create("Otra", files={"pages/index.html": "<main><p id='p'>Hola</p></main>"})
    made = apply([{"op": "insert", "block": "mine:" + piece["id"]}], ["#p"], id=other["id"])
    apply([{"op": "insert", "block": "mine:" + piece["id"]}], ["#p"], id=other["id"])
    files = store.get(other["id"])["files"]
    layout, html = files["layout.html"], files["pages/index.html"]
    assert all(mark in layout for mark in ("data-canvas-effects", "data-canvas-lens-runtime", "data-canvas-motion-runtime"))
    tags = _HTML(html).tags
    filters = [dict(tag.attrs)["id"] for tag in tags if tag.name == "filter"]
    owners = [dict(tag.attrs)["data-canvas-lens"] for tag in tags if "data-canvas-lens" in dict(tag.attrs)]
    assert len(set(filters)) == 2 and len(set(owners)) == 2
    assert all(html.count(f"url(#{name})") >= 2 for name in filters)
    assert all(any(owner in (dict(tag.attrs).get("data-vid"), dict(tag.attrs).get("id")) for tag in tags) for owner in owners)
    apply([{"op": "delete"}], made["targets"], id=other["id"])
    assert "data-canvas-motion-runtime" in store.get(other["id"])["files"]["layout.html"]
    rest = next(tag for tag in _HTML(store.get(other["id"])["files"]["pages/index.html"]).tags if "data-block" in dict(tag.attrs))
    apply([{"op": "delete"}], [f'[data-vid="{dict(rest.attrs)["data-vid"]}"]'], id=other["id"])
    assert "data-canvas-motion-runtime" not in store.get(other["id"])["files"]["layout.html"]


@pytest.mark.parametrize("text, words, placement", [
    ("Añade una sección de precios debajo", "precios", "section"),
    ("pon un pie de página al final", "pie de pagina", "end"),
    ("mete un bloque de testimonios encima de esto", "testimonios", "before"),
    ("añade un formulario de contacto", "formulario de contacto", "section"),
    ("add a pricing section", "pricing", "section"),
])
def test_orders_for_library_blocks(text, words, placement):
    plan = parse(text)
    assert plan.operations == [{"op": "insert", "block_query": words, "placement": placement}]


def test_plain_component_orders_stay_as_they_were():
    assert parse("añade un botón al lado").operations[0]["component"] == "button"
    assert "block_query" not in (parse("pon esto dentro de aquello").operations or [{}])[0]


def test_library_blocks_are_named_in_the_language_of_the_canvas(canvas, tmp_path):
    from vitruvius_hoard.canvas_blocks import browse
    from vitruvius_hoard.template_catalog.block_names_en import in_english

    assert in_english("Cuadrículas · hasta 4 columnas · con icono") == "Grids · up to 4 columns · with icon"
    assert in_english("Cronologías · algo nuevo") == "Timelines · algo nuevo"
    assert in_english("Oficio") == "Oficio"
    store, project, _ = canvas
    (card,) = browse(tmp_path / "app-template-catalog")["blocks"]
    assert (card["name"], card["name_en"]) == ("Planes y precios", "Plans and pricing")
    saved = apply_operations(store, project["id"], OperationsBody(
        operations=[{"op": "insert", "block": "kit-planes", "placement": "section"}], targets=["#one"], lang="en"))
    assert 'data-canvas-name="Plans and pricing"' in store.get(project["id"], saved["revision"])["files"]["pages/index.html"]


def test_the_family_pieces_appear_only_when_asked_for_by_name(tmp_path):
    from vitruvius_hoard.canvas_blocks import browse

    assert browse(tmp_path)["total"] == 0 and browse(tmp_path, q="button")["total"] == 0
    for asked in ({"q": "hoard"}, {"q": "familia boton"}, {"group": "hoard"}):
        listed = browse(tmp_path, **asked)
        assert listed["total"] > 0 and all(card["group"] == "hoard" for card in listed["blocks"])

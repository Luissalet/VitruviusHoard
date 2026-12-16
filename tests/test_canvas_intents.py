"""Plain-language canvas orders that become operations without a model (vitruvius_hoard/canvas_intents.py)."""

import pytest

from vitruvius_hoard.canvas_intents import parse


def ops(text):
    plan = parse(text)
    assert plan.handled, text
    return plan.operations


@pytest.mark.parametrize("text, expected", [
    ("Mete un scroll", [{"op": "scroll", "value": "auto"}]),
    ("hazlo desplazable", [{"op": "scroll", "value": "auto"}]),
    ("quita el scroll", [{"op": "scroll", "value": "visible"}]),
    ("Fija esto aquí", [{"op": "position", "value": "sticky", "edge": "top"}]),
    ("pégalo arriba", [{"op": "position", "value": "sticky", "edge": "top"}]),
    ("fíjalo abajo", [{"op": "position", "value": "sticky", "edge": "bottom"}]),
    ("Haz que sea de este material: cristal", [{"op": "material", "value": "glass"}]),
    ("de cristal", [{"op": "material", "value": "glass"}]),
    ("hazlo de metal", [{"op": "material", "value": "metal"}]),
    ("quítale el material", [{"op": "material", "value": "none"}]),
    ("ponlo en píldora", [{"op": "shape", "value": "pill"}]),
    ("redondea las esquinas", [{"op": "shape", "value": "rounded"}]),
    ("Haz el tamaño flexible", [{"op": "resize", "width": "flexible"}]),
    ("hazlo más ancho", [{"op": "resize", "relative": ("width", 1.25)}]),
    ("hazlo más pequeño", [{"op": "resize", "relative": ("both", 0.8)}]),
    ("ponle 300 px de ancho", [{"op": "resize", "width": 300.0}]),
    ("duplica esto", [{"op": "duplicate"}]),
    ("alinéalos arriba", [{"op": "align", "edge": "top"}]),
    ("alinéalos a la izquierda", [{"op": "align", "edge": "left"}]),
    ("repártelos en horizontal", [{"op": "distribute", "axis": "x"}]),
    ("hazlo un poco más pequeño", [{"op": "resize", "relative": ("both", 0.8)}]),
    ("bórralo", [{"op": "delete"}]),
    ("añade un botón al lado", [{"op": "insert", "component": "button", "placement": "after"}]),
    ("mete una tarjeta dentro", [{"op": "insert", "component": "card", "placement": "inside"}]),
    ("añade un botón que diga Pagar", [{"op": "insert", "component": "button", "placement": "after", "label": "Pagar"}]),
])
def test_frequent_orders_map_to_operations(text, expected):
    assert ops(text) == expected


def test_full_width_also_spans_grid_columns():
    operations = ops("Cambia el tamaño: que ocupe todo el ancho")
    assert operations[0] == {"op": "resize", "width": "fill"}
    assert operations[1]["styles"]["grid-column"] == "1 / -1"


def test_combined_order_keeps_its_order():
    assert ops("de cristal y con ancho flexible") == [
        {"op": "material", "value": "glass"}, {"op": "resize", "width": "flexible"}]


def test_moving_into_the_last_selected_piece():
    plan = parse("mete esto dentro de aquello")
    assert plan.group == {"mode": "move", "destination": "last", "placement": "inside"} and plan.needs == 2


def test_buttons_in_a_row_next_to_the_title():
    plan = parse("Pon estos botones aquí, en una fila a la derecha del título")
    assert plan.group == {"mode": "row", "destination": "heading", "placement": "after"}


def test_row_without_destination_groups_in_place():
    assert parse("ponlos en una fila").group == {"mode": "row", "destination": None, "placement": "auto"}


def test_vague_size_asks_instead_of_guessing():
    plan = parse("cambia el tamaño")
    assert plan.clarify and not plan.operations


@pytest.mark.parametrize("text", [
    "cambia el texto del título a Bienvenido",
    "haz una página de login con dos campos",
    "¿por qué el botón no funciona?",
    "traduce esto al inglés",
    "pon el fondo azul",
])
def test_other_requests_go_to_the_agent(text):
    assert not parse(text).handled


GLASS = {"op": "material", "value": "glass"}


@pytest.mark.parametrize("text, expected", [
    ("cristal esmerilado", [{**GLASS, "variant": "frosted"}]),
    ("ponle cristal tipo lente", [{**GLASS, "variant": "lens"}]),
    ("que deforme los bordes", [{**GLASS, "variant": "lens"}]),
    ("hazlo de cristal con reflejos", [{**GLASS, "variant": "glare"}]),
    ("cristal transparente", [{**GLASS, "variant": "clear"}]),
    ("cristal tintado", [{**GLASS, "variant": "tinted"}]),
    ("tíntalo de verde", [{**GLASS, "variant": "tinted", "params": {"tint": "#22c55e"}}]),
    ("ponle cristal azul", [{**GLASS, "variant": "tinted", "params": {"tint": "#3b82f6"}}]),
    ("más desenfoque", [{**GLASS, "params": {"blur": "+8"}}]),
    ("menos desenfoque", [{**GLASS, "params": {"blur": "-8"}}]),
    ("hazlo más transparente", [{**GLASS, "params": {"opacity": "-15"}}]),
    ("más opaco", [{**GLASS, "params": {"opacity": "+15"}}]),
    ("quita el material", [{"op": "material", "value": "none"}]),
    ("que el brillo siga al ratón", [{"op": "light", "value": "pointer"}]),
    ("quita el brillo", [{"op": "light", "value": "none"}]),
    ("ponle fondo aurora", [{"op": "material", "value": "aurora"}]),
])
def test_glass_variants_and_effects(text, expected):
    assert ops(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("que esta tarjeta se levante al pasar el ratón", ("card", "la tarjeta")),
    ("pon la sección de cristal", ("zone", "la sección")),
    ("make this button a pill", None),          # the title is not inside one
    ("de cristal", None),
])
def test_an_order_that_names_the_container_climbs_to_it(tmp_path, monkeypatch, text, expected):
    from types import SimpleNamespace

    from vitruvius_hoard import canvas_intents
    from vitruvius_hoard.app_projects import AppProjects

    store = AppProjects(tmp_path)
    project = store.create("Orden", files={"pages/index.html": (
        '<main><section data-vid="zone"><div data-vid="card"><h2 data-vid="title">Plan</h2><p>Texto</p></div></section></main>')})
    monkeypatch.setattr(store.canvas, "measure", lambda id, selectors, **_: {
        "ok": True, "result": {"selection": [{"selector": selectors[0], "tag": "div", "box": {"w": 10, "h": 10}}]}})
    item = {"selector": '[data-vid="title"]', "tag": "h2", "text": "Plan"}
    found = canvas_intents._around(SimpleNamespace(app_projects=store), project["id"], item, project["revision"], text)
    assert (found and (found["selector"], found["called"])) == (expected and (f'[data-vid="{expected[0]}"]', expected[1]))

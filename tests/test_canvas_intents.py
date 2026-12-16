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
    ("que se ajuste al contenido", [{"op": "resize", "width": "content"}]),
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
    assert parse(text).group is None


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


def test_a_turn_keeps_the_selection_it_was_sent_with(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from vitruvius_hoard import canvas_intents
    from vitruvius_hoard.app_projects import AppProjects
    from vitruvius_hoard.canvas_operations import OperationsBody, operate, selected_refs

    store = AppProjects(tmp_path)
    page = '<main><button>Guardar</button><button id="b">Cancelar</button></main>'
    project = store.create("Turno", files={"pages/index.html": page})["id"]
    services = SimpleNamespace(app_projects=store)
    live = {}

    def select(**item):
        live.update(selection=[{"selector": "main > button:nth-of-type(1)", "tag": "button", **item}],
                    revision=store.get(project)["revision"])

    monkeypatch.setattr("vitruvius_hoard.preview_inspector.read_selection", lambda *_, **__: dict(live))
    agent, person = {"kind": "agent"}, {"kind": "person"}
    select(vsrc="pages/index.html:1:7")
    canvas_intents.turn_context(services, project)
    turn = canvas_intents.hold(project)
    select(selector="#b", vsrc="pages/index.html:1:31")
    assert [ref.vsrc for ref in selected_refs(services, project, agent)] == ["pages/index.html:1:7"]
    assert selected_refs(services, project, person)[0].selector == "#b"
    # Two batches of the same turn, the second on the revision the first one saved.
    for op in ({"op": "style", "styles": {"color": "red"}}, {"op": "shape", "value": "pill"}):
        operate(services, project, OperationsBody(operations=[op]), author=agent)
    saved, _, other = store.get(project)["files"]["pages/index.html"].partition("Guardar")
    assert "color" in saved and "border-radius" in saved and 'style="' not in other.partition("Cancelar")[0]

    canvas_intents.release(project, turn)
    assert selected_refs(services, project, agent)[0].selector == "#b"
    # An old pin is not this turn's selection, unless its own stream is picked up again.
    canvas_intents._pins[project]["at"] -= canvas_intents.SEND_SECONDS + 1
    assert canvas_intents.hold(project) is None
    turn = canvas_intents.hold(project, resumed=True)
    assert turn and canvas_intents.turn_selection(project)
    canvas_intents.release(project, turn, finished=True)
    assert canvas_intents.turn_selection(project) is None and canvas_intents.pinned(project) is None


@pytest.mark.parametrize("op, before, after, expected", [
    ({"op": "material", "value": "glass"}, ["x"], {"#a": "x"}, ["#a"]),
    ({"op": "material", "value": "glass"}, ["x"], {"#a": "y"}, []),
    ({"op": "style", "styles": {"color": "red", "border-color": "red"}}, ["x"], {"#a": "x"}, ["#a"]),
    ({"op": "style", "styles": {"grid-column": "1 / -1"}}, ["x"], {"#a": "x"}, []),     # not a matter of paint
    ({"op": "material", "value": "paper"}, ["x", "y"], {"#a": "z", "#n": "y"}, ["#n"]),
    ({"op": "material", "value": "paper"}, [None], {"#a": None}, []),                     # nothing measured, nothing claimed
])
def test_an_edit_that_does_not_show_is_told_apart(op, before, after, expected):
    from vitruvius_hoard.canvas_intents import _unchanged_look
    from vitruvius_hoard.canvas_operations import Operation

    rows = [{"selector": f"#old{index}", "look": look} for index, look in enumerate(before)]
    assert _unchanged_look([Operation.model_validate(op)], rows, {key: {"look": look} for key, look in after.items()}) == expected


def test_every_step_of_an_order_is_also_said_in_english():
    from vitruvius_hoard.canvas_intents import MOTION, SHAPES, _verify, parse
    from vitruvius_hoard.canvas_replies import MOTION as SAID, SHAPES as SHAPED, step

    assert set(SAID) == {operation["value"] for _, operation, _ in MOTION}
    assert set(SHAPED) == {name for _, name in SHAPES}
    said = {text: "; ".join(filter(None, map(step, parse(text).operations))) for text in (
        "cristal esmerilado", "quita el material", "más transparente", "menos desenfoque", "hazlo más ancho", "ponle 300 px de ancho",
        "ocupa todo el ancho", "que flote", "fija esto arriba", "quita el scroll", "añade un botón al lado", "duplica esto")}
    assert list(said.values()) == [
        "now in frosted glass", "removed the material", "more see-through", "less blur", "made wider", "width 300 px",
        "it now fills the width", "now it floats", "pinned to the top (it sticks on scroll)", "removed its inner scrolling",
        "added a piece (button)", "duplicated"]
    facts, problems = _verify([("width", 300.0)], {"box": {"w": 100}}, {"#a": {"box": {"w": 200}}}, False, es=False)
    assert (facts, problems) == (["width 100 px → 200 px"], ["its width is 200 px, not 300 px: its container limits it"])


@pytest.mark.parametrize("said, meant", [
    ("frosted glass", "cristal esmerilado"), ("make it metal", "hazlo de metal"), ("tint it blue", "tíntalo de azul"),
    ("more transparent", "más transparente"), ("remove the material", "quita el material"), ("make it a pill", "ponlo en píldora"),
    ("round the corners", "redondea las esquinas"), ("make it a bit smaller", "hazlo un poco más pequeño"),
    ("300 px wide", "300 px de ancho"), ("fill the width", "ocupa todo el ancho"), ("make the size flexible", "haz el tamaño flexible"),
    ("make it fit its content", "que se ajuste al contenido"), ("add a scroll", "mete un scroll"), ("remove the scroll", "quita el scroll"),
    ("pin this here", "fija esto aquí"), ("stick it to the bottom", "pégalo abajo"), ("unpin it", "desfíjalo"),
    ("add a button inside that says Pay", "añade un botón dentro que diga Pay"), ("add a card below it", "añade una tarjeta debajo"),
    ("put this inside that", "mete esto dentro de aquello"), ("put them in a row", "ponlos en una fila"),
    ("put these buttons in a row to the right of the title", "pon estos botones en una fila a la derecha del título"),
    ("duplicate this", "duplica esto"), ("delete it", "bórralo"), ("align them to the top", "alinéalos arriba"),
    ("spread them evenly", "repártelos en horizontal"), ("make it smaller and round the corners", "hazlo más pequeño y redondea las esquinas"),
    ("frosted glass and lift on hover", "cristal esmerilado y que se levante al pasar el ratón"),
])
def test_an_english_order_is_the_same_order(said, meant):
    read, expected = parse(said), parse(meant)
    assert expected.handled and (read.operations, read.group, read.needs) == (expected.operations, expected.group, expected.needs)


@pytest.mark.parametrize("text", [
    "make the title red", "do not delete it", "add a scroll animation", "make the left column wider", "delete the button",
    "make the card glass with a blue border", "why does the button not work?", "what is the width?", "translate this to Spanish",
])
def test_other_english_requests_go_to_the_agent(text):
    assert not parse(text).handled

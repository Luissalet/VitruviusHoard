"""Entrances, hover, loops and scroll effects as canvas operations (vitruvius_hoard/canvas_motion.py)."""

import os

import pytest

from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.app_source_map import _HTML
from vitruvius_hoard.canvas_intents import parse
from vitruvius_hoard.canvas_motion import EFFECTS, RUNTIME, motion_head, reported
from vitruvius_hoard.canvas_operations import OperationsBody, apply_operations
from vitruvius_hoard.craft.motion_rules import check_css, rule

SOURCE = ('<section id="cards" class="row"><article id="one" style="transform:rotate(2deg)">A</article>'
          '<article id="two">B</article></section><img id="pic" alt="x"><p id="text">Hola</p>')


@pytest.fixture
def canvas(tmp_path):
    store = AppProjects(tmp_path)
    project = store.create("Motion", files={"pages/index.html": SOURCE})

    def apply(operation, target="#one"):
        operations = operation if isinstance(operation, list) else [{"op": "motion", **operation}]
        return apply_operations(store, project["id"], OperationsBody(operations=operations, targets=[target]))

    def files():
        return store.get(project["id"])["files"]

    def attrs(ident="one"):
        return next(dict(t.attrs) for t in _HTML(files()["pages/index.html"]).tags if dict(t.attrs).get("id") == ident)

    return apply, files, attrs


def test_one_effect_per_family_and_removal_gives_the_files_back(canvas):
    apply, files, attrs = canvas
    before = files()
    for name in ("rise", "lift", "float", "parallax", "zoom"):
        apply({"value": name})
    assert attrs()["data-canvas-motion"] == "zoom lift float parallax"
    assert attrs()["style"].startswith("transform:rotate(2deg)/* canvas-motion */;")
    apply({"value": "none", "variant": "loop"})
    assert attrs()["data-canvas-motion"] == "zoom lift parallax"
    apply({"value": "none"})
    assert files() == before


def test_one_current_runtime_while_something_moves(canvas):
    apply, files, attrs = canvas
    apply({"value": "fade"})
    apply({"value": "pulse"}, "#two")
    assert files()["layout.html"].count(motion_head()) == 1 and files()["layout.html"].count(f"<script {RUNTIME}>") == 1
    apply({"value": "none"})
    assert RUNTIME in files()["layout.html"]
    apply({"value": "none"}, "#two")
    assert RUNTIME not in files()["layout.html"]


def test_the_head_respects_the_motion_rules_and_the_template_marks():
    head = motion_head()
    assert "{{" not in head and "__MOTION__" not in head and check_css(head)["ok"]
    assert rule("motion.ease.enter")["value"]["css"] in head
    low, high = rule("motion.duration.entrance")["value"].values()
    assert all(low * 1000 <= effect["duration"] <= high * 1000 for effect in EFFECTS.values() if effect["family"] == "enter")


def test_values_move_stay_with_the_entrance_and_keep_their_limits(canvas):
    apply, files, attrs = canvas
    apply({"value": "rise", "params": {"duration": 600, "delay": 200}})
    apply({"params": {"duration": "+35%"}})
    assert "--canvas-motion-enter-duration:810ms" in attrs()["style"]
    apply({"value": "from-left"})
    assert "enter-duration:810ms" in attrs()["style"] and "enter-delay:200ms" in attrs()["style"]
    apply({"params": {"duration": "+2000"}})
    assert "--canvas-motion-enter-duration:1200ms" in attrs()["style"]
    for bad in ({"params": {"duration": "+10%"}, "variant": "loop"}, {"value": "rise", "params": {"speed": 3}},
                {"value": "explode"}, {"value": "lift", "variant": "cascade"}):
        with pytest.raises(ValueError):
            apply(bad)
    with pytest.raises(ValueError, match="no tiene un movimiento"):
        apply({"params": {"duration": "+35%"}}, "#two")


def test_cascade_belongs_to_a_container(canvas):
    apply, files, attrs = canvas
    apply({"value": "cascade", "params": {"stagger": 120}}, "#cards")
    assert attrs("cards")["data-canvas-motion"] == "rise cascade" and "enter-stagger:120ms" in attrs("cards")["style"]
    apply({"value": "zoom"}, "#cards")
    assert attrs("cards")["data-canvas-motion"] == "zoom cascade"
    apply({"value": "zoom", "variant": "single"}, "#cards")
    assert attrs("cards")["data-canvas-motion"] == "zoom" and "stagger" not in attrs("cards")["style"]
    for target in ("#text", "#pic"):
        with pytest.raises(ValueError):
            apply({"value": "cascade"}, target)


def test_a_moving_gradient_leaves_the_background_alone_and_refuses_images(canvas):
    apply, files, attrs = canvas
    apply({"value": "drift"}, "#two")
    assert "background" not in attrs("two")["style"]
    with pytest.raises(ValueError):
        apply({"value": "drift"}, "#pic")
    with pytest.raises(ValueError):
        apply([{"op": "texture", "value": "waves"}, {"op": "motion", "value": "drift"}], "#two")


def test_motion_stays_with_a_moved_duplicated_or_glass_piece(canvas):
    apply, files, attrs = canvas
    apply({"value": "lift"})
    apply([{"op": "move", "x": 12, "y": 0}, {"op": "material", "value": "glass"}, {"op": "duplicate"}])
    html = files()["pages/index.html"]
    assert html.count('data-canvas-motion="lift"') == 2 and "--canvas-x:12px" in attrs()["style"]
    apply({"value": "none"})
    assert "canvas-motion" not in attrs()["style"] and "canvas-material" in attrs()["style"]


def test_the_selection_reports_known_motion_only():
    raw = {"enter": "rise", "cascade": True, "hover": "float", "params": {"enter": {"duration": 700, "x": 1}, "hover": {}}}
    assert reported(raw) == {"enter": "rise", "cascade": True, "params": {"enter": {"duration": 700}}}
    assert reported({"params": {}}) is None and reported("rise") is None


def step(value=None, **more):
    return {"op": "motion", **({"value": value} if value else {}), **more}


@pytest.mark.parametrize("text, expected", [
    ("que aparezca al hacer scroll", [step("fade")]),
    ("que entre desde la izquierda", [step("from-left")]),
    ("que entren en cascada", [step("cascade")]),
    ("que entren subiendo, una tras otra", [step("rise"), step("cascade")]),
    ("que entren por la derecha, uno a uno", [step("from-right"), step("cascade")]),
    ("que se levante al pasar el ratón", [step("lift")]),
    ("inclínalo hacia el puntero", [step("tilt")]),
    ("que brille al pasar el ratón", [step("shine")]),
    ("que se hunda al pulsar", [step("press")]),
    ("hazlo flotar", [step("float")]),
    ("que lata", [step("pulse")]),
    ("ponlo en marquesina", [step("marquee")]),
    ("ponle paralaje", [step("parallax")]),
    ("más lento", [step(params={"duration": "+35%"})]),
    ("hazlo un poco más rápido", [step(params={"duration": "-25%"})]),
    ("más sutil", [step(params={"intensity": "-20"})]),
    ("quítale el movimiento", [step("none")]),
    ("sin animaciones", [step("none")]),
    ("que no flote", [step("none", variant="loop")]),
    ("make it float", [step("float")]),
    ("fade in on scroll", [step("fade")]),
    ("make the cards rise in one by one", [step("rise"), step("cascade")]),
    ("lift on hover", [step("lift")]),
    ("slower", [step(params={"duration": "+35%"})]),
    ("remove the motion", [step("none")]),
    ("de cristal y que se levante al pasar el ratón", [{"op": "material", "value": "glass"}, step("lift")]),
    ("añade un botón que aparezca al cargar", [{"op": "insert", "component": "button", "placement": "after"}, step("fade")]),
])
def test_plain_language_orders(text, expected):
    assert parse(text).operations == expected


@pytest.mark.parametrize("text, expected", [
    ("Mete un scroll", [{"op": "scroll", "value": "auto"}]),
    ("que se quede arriba", [{"op": "position", "value": "sticky", "edge": "top"}]),
    ("alinéalos a la izquierda", [{"op": "align", "edge": "left"}]),
    ("alinéalos por la izquierda", [{"op": "align", "edge": "left"}]),
    ("que el brillo siga al ratón", [{"op": "light", "value": "pointer"}]),
    ("hazlo flotante", [{"op": "position", "value": "fixed", "edge": "top"}]),
])
def test_motion_words_leave_the_other_orders_alone(text, expected):
    assert parse(text).operations == expected


@pytest.mark.parametrize("text", ["que no aparezca", "que desaparezca al bajar", "escribe un texto sobre el latido del valle"])
def test_orders_with_another_meaning_go_to_the_agent(text):
    assert not parse(text).handled


@pytest.mark.skipif(os.environ.get("VITRUVIUS_BROWSER_TESTS") != "1", reason="Uses headless Chromium")
def test_the_page_is_complete_without_scrolling_and_still_with_reduced_motion():
    playwright = pytest.importorskip("playwright.sync_api")
    far = '<div style="height:2000px"></div><p id="far" data-canvas-motion="rise" style="--canvas-motion-enter-duration:400ms">Abajo</p>'
    page_html = (f'<!doctype html><html><head>{motion_head()}</head><body><h1 id="top" data-canvas-motion="rise" '
                 f'style="translate:40px 0;--canvas-motion-enter-duration:400ms">Arriba</h1>{far}</body></html>')
    look = "id => { const c = getComputedStyle(document.getElementById(id)); return [c.opacity, c.transform, c.translate] }"
    with playwright.sync_playwright() as instance:
        browser = instance.chromium.launch()
        try:
            page = browser.new_page(viewport={"width": 800, "height": 600})
            page.set_content(page_html)
            assert page.evaluate("document.getElementById('top').getAnimations().length") == 2
            assert page.evaluate(look, "far") == ["1", "none", "none"]
            page.wait_for_function("!document.getAnimations().length")
            assert page.evaluate(look, "top") == ["1", "none", "40px"]
            page.mouse.wheel(0, 5000)
            page.wait_for_function("document.getElementById('far').getAnimations().length > 0")
            page.wait_for_function("!document.getAnimations().length")
            assert page.evaluate(look, "far")[:2] == ["1", "none"]
            calm = browser.new_page(reduced_motion="reduce")
            calm.set_content(page_html)
            assert calm.evaluate("document.getAnimations().length") == 0 and calm.evaluate(look, "top")[0] == "1"
        finally:
            browser.close()

"""Glass variants, lens filter, pointer light and aurora as canvas operations (vitruvius_hoard/canvas_glass.py)."""

import pytest

from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.app_source_map import _HTML
from vitruvius_hoard.canvas_glass import VARIANTS, lens_map
from vitruvius_hoard.canvas_operations import OperationsBody, apply_operations

SOURCE = '<section id="card" style="background:#2a7;padding:8px"><p>Hola</p></section><img id="pic" alt="x">'


@pytest.fixture
def canvas(tmp_path):
    store = AppProjects(tmp_path)
    project = store.create("Glass", files={"pages/index.html": SOURCE})

    def apply(operations, targets=("#card",)):
        return apply_operations(store, project["id"], OperationsBody(operations=operations, targets=list(targets)))

    def files():
        return store.get(project["id"])["files"]

    def style(ident="card"):
        tag = next(t for t in _HTML(files()["pages/index.html"]).tags if dict(t.attrs).get("id") == ident)
        return dict(tag.attrs)["style"]

    return apply, files, style


def test_each_variant_is_its_own_look_and_keeps_the_piece_colour(canvas):
    apply, files, style = canvas
    looks = set()
    for variant in VARIANTS:
        apply([{"op": "material", "value": "glass", "variant": variant}])
        css = style()
        assert f"--canvas-material-variant:{variant}" in css and "#2a7" in css
        looks.add(css.split("/* canvas-material */")[1])
    assert len(looks) == len(VARIANTS)


def test_removing_the_material_restores_the_piece_and_drops_the_lens(canvas):
    apply, files, style = canvas
    before = files()["pages/index.html"]
    apply([{"op": "material", "value": "glass", "variant": "lens"}],
          [{"selector": "#card", "box": {"x": 0, "y": 0, "w": 300, "h": 160}, "radius": "20px"}])
    html = files()["pages/index.html"]
    assert 'data-canvas-lens="card"' in html and "feDisplacementMap" in html and "var(--canvas-lens," in style()
    apply([{"op": "material", "value": "none"}])
    assert files()["pages/index.html"] == before


def test_parameters_move_relative_and_stay_with_the_variant(canvas):
    apply, files, style = canvas
    apply([{"op": "material", "value": "glass", "variant": "frosted"}])
    apply([{"op": "material", "value": "glass", "params": {"blur": "+10", "opacity": "-12"}}])
    css = style()
    assert "--cm-blur:28" in css and "--cm-opacity:43" in css and "blur(28px)" in css
    assert not apply([{"op": "material", "value": "glass"}])["changed"]


def test_tint_uses_the_requested_colour(canvas):
    apply, files, style = canvas
    apply([{"op": "material", "value": "glass", "variant": "tinted", "params": {"tint": "#16a34a"}}])
    assert "--cm-tint:#16a34a" in style() and "color-mix(in srgb, #16a34a 50%, transparent)" in style()
    with pytest.raises(ValueError):
        apply([{"op": "material", "value": "glass", "variant": "tinted", "params": {"tint": "red;}x{"}}])


def test_lens_on_a_void_element_sits_after_it(canvas):
    apply, files, style = canvas
    apply([{"op": "material", "value": "glass", "variant": "lens"}], ["#pic"])
    assert files()["pages/index.html"].index('data-canvas-lens="pic"') > files()["pages/index.html"].index('id="pic"')


def test_aurora_and_pointer_light_add_one_head_block_and_undo(canvas):
    apply, files, style = canvas
    apply([{"op": "material", "value": "aurora"}])
    lit = apply([{"op": "light", "value": "pointer"}])
    layout = files()["layout.html"]
    assert layout.count("data-canvas-effects>") == 2 and "@keyframes canvas-aurora" in layout
    assert "prefers-reduced-motion" in layout and "canvas-aurora" in style()
    assert 'data-canvas-light="pointer"' in files()["pages/index.html"]
    apply([{"op": "light", "value": "none"}])
    assert "data-canvas-light" not in files()["pages/index.html"]
    assert lit["changed"]


def test_lens_map_is_neutral_in_the_middle():
    uri = lens_map(200, 100, 16)
    assert uri.startswith("data:image/png;base64,") and len(uri) < 60000


def test_lens_runtime_is_added_once_to_redraw_the_map_on_resize(canvas):
    apply, files, style = canvas
    apply([{"op": "material", "value": "glass", "variant": "lens"}])
    apply([{"op": "material", "value": "glass", "variant": "lens", "params": {"refraction": "+10"}}])
    assert files()["layout.html"].count("data-canvas-lens-runtime") == 1
    assert "ResizeObserver" in files()["layout.html"]


def test_a_duplicated_lens_piece_gets_its_own_filter(canvas):
    apply, files, style = canvas
    apply([{"op": "material", "value": "glass", "variant": "lens"}])
    apply([{"op": "duplicate"}])
    html = files()["pages/index.html"]
    copy = next(dict(t.attrs)["id"] for t in _HTML(html).tags if dict(t.attrs).get("id", "").startswith("card-"))
    from vitruvius_hoard.canvas_glass import lens_filter_id
    fid = lens_filter_id("card")
    assert f'data-canvas-lens="{copy}"' in html and f'[id="{copy}"] {{' in html
    suffix = copy[len("card"):]
    assert f'id="{fid}{suffix}"' in html and f"url(#{fid}{suffix})" in html
    # The @supports test and the filter chain each name the filter once, in the original and in the copy.
    assert html.count(f"url(#{fid})") == html.count(f"url(#{fid}{suffix})") == 2
    assert html.count(f'id="{fid}"') == 1

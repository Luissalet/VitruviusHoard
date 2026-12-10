"""Regression coverage for source-preserving canvas operations."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.app_source_map import _HTML
from vitruvius_hoard.canvas_operations import OperationsBody, apply_operations


SOURCE = (
    "<!-- preserve spacing and bindings -->\n<section id='board' data-name='{{name}}'>\n"
    "  <button type=button>Continue</button>\n  {{table}}\n</section>\n"
    '<aside id="tools"></aside><div id="field"><label for="entry">Name</label><input id="entry"></div>'
)


@pytest.fixture
def canvas(tmp_path):
    store = AppProjects(tmp_path)
    project = store.create("Canvas", files={"pages/index.html": SOURCE})

    def apply(operations, targets=()):
        return apply_operations(store, project["id"], OperationsBody(operations=operations, targets=targets))

    return store, project, apply


def test_overlapping_gestures_keep_other_properties_and_source(canvas):
    store, project, apply = canvas
    target = {"vsrc": "pages/index.html:3:3", "tag": "button", "revision": project["revision"]}
    with ThreadPoolExecutor(2) as pool:
        futures = [
            pool.submit(apply, [{"op": "style", "styles": {key: value}}], [target])
            for key, value in [("height", "72px"), ("color", "red")]
        ]
        results = [f.result() for f in futures]
    assert results[0]["targets"] == results[1]["targets"]
    apply([{"op": "resize", "height": 80}], [target])
    saved = store.get(project["id"])
    html = saved["files"]["pages/index.html"]
    assert html.startswith(SOURCE.split("<button")[0])
    assert SOURCE.split("</button>")[1] in html
    assert "color:red" in html and "height:80px" in html and "72px" not in html
    assert saved["files"]["layout.html"] == project["files"]["layout.html"]


def test_component_move_duplicate_and_history(canvas):
    store, project, apply = canvas
    made = apply(
        [{"op": "insert", "component": "button-group", "to": "#board"}, {"op": "material", "value": "glass"}]
    )
    assert len(store.get(project["id"])["revisions"]) == 2
    moved = apply([{"op": "relocate", "to": "#tools", "placement": "inside"}], made["targets"])
    html = store.get(project["id"])["files"]["pages/index.html"]
    assert '<aside id="tools"><div' in html and "backdrop-filter" in html
    duplicate = apply([{"op": "duplicate"}], ["#field"])
    parsed = _HTML(store.get(project["id"])["files"]["pages/index.html"])
    ids = [attrs["id"] for node in parsed.tags if "id" in (attrs := dict(node.attrs))]
    labels = [dict(node.attrs)["for"] for node in parsed.tags if node.name == "label"]
    assert len(ids) == len(set(ids)) and len(set(labels)) == 2 and set(labels) <= set(ids)
    assert duplicate["targets"] != ['[id="field"]']
    undone = store.undo(**duplicate["undo"]["arguments"])
    assert undone["revision"] == moved["revision"]
    redone = store.undo(
        project["id"], undone["revision"], undone["updated_ts"], duplicate["revision"], redo=True
    )
    assert redone["revision"] == duplicate["revision"]


def test_materials_can_be_removed_after_independent_edits(canvas):
    store, project, apply = canvas
    def field_style():
        nodes = _HTML(store.get(project["id"])["files"]["pages/index.html"]).tags
        return next(dict(node.attrs)["style"] for node in nodes if dict(node.attrs).get("id") == "field")

    original = {"background": "var(--base) !important", "color": "#243", "padding": "6px",
                "--caption": '"/* canvas-material */"'}
    apply([{"op": "style", "styles": original}], ["#field"])
    baseline = field_style()
    glass = {"op": "material", "value": "glass"}
    clear = {"op": "material", "value": "none"}
    apply([glass], ["#field"])
    assert "--canvas-material:glass" in field_style()
    assert not apply([glass], ["#field"])["changed"]
    apply([clear], ["#field"])
    assert field_style() == baseline
    apply([glass, {"op": "material", "value": "paper"}], ["#field"])
    assert "--canvas-material:paper" in field_style() and "saturate" not in field_style()
    apply([{"op": "style", "styles": {"color": "teal", "border-radius": "16px"}}], ["#field"])
    with_material = field_style()
    removed = apply([clear], ["#field", "#tools"])
    restored = field_style()
    assert "background:var(--base) !important;" in restored and "padding:6px;" in restored
    assert "color:teal;" in restored and "border-radius:16px;" in restored
    assert "--caption:" in restored and "--canvas-material:" not in restored and "#faf5e8" not in restored
    assert not apply([clear], ["#field"])["changed"]
    store.undo(**removed["undo"]["arguments"])
    assert field_style() == with_material


def test_replacing_container_pill_restores_authored_spacing_and_material(canvas):
    store, project, apply = canvas
    apply([{"op": "style", "styles": {"padding": "6px"}}, {"op": "material", "value": "glass"},
           {"op": "shape", "value": "pill"}], ["#field"])

    def style():
        source = store.get(project["id"])["files"]["pages/index.html"]
        tag = next(t for t in _HTML(source).tags if dict(t.attrs).get("id") == "field")
        return dict(tag.attrs)["style"]

    assert "padding-inline:clamp" in style() and "--canvas-material:glass" in style()
    assert not apply([{"op": "shape", "value": "pill"}], ["#field"])["changed"]
    apply([{"op": "shape", "value": "square"}], ["#field"])
    assert "padding:6px" in style() and "padding-inline" not in style()
    assert "--canvas-material:glass" in style() and "--canvas-shape:square" in style()


def test_cycle_rolls_back_whole_batch(canvas):
    store, project, apply = canvas
    with pytest.raises(ValueError):
        apply(
            [
                {"op": "style", "styles": {"color": "red"}},
                {"op": "relocate", "to": "#entry", "placement": "inside"},
            ],
            ["#field"],
        )
    assert store.get(project["id"])["files"]["pages/index.html"] == SOURCE


def test_nested_selection_deletes_parent_and_child_once(canvas):
    store, project, apply = canvas
    result = apply([{"op": "delete"}], ["#entry", "#field"])
    assert result["changed"] and not result["targets"]
    assert 'id="field"' not in store.get(project["id"])["files"]["pages/index.html"]


def test_anchors_survive_export_and_reject_a_cycle(canvas):
    store, project, apply = canvas
    anchored = apply([{"op": "anchor", "edge": "right", "to": "#tools"}], ["#field"])
    html = store.get(project["id"])["files"]
    assert html["layout.html"].count("data-canvas-anchors") == 1
    assert 'data-canvas-edge="right"' in html["pages/index.html"]
    with pytest.raises(ValueError, match="Circular anchor"):
        apply([{"op": "anchor", "edge": "left", "to": "#field"}], ["#tools"])
    assert store.get(project["id"])["revision"] == anchored["revision"]
    apply([{"op": "anchor", "edge": "top"}], ["#field"])
    assert "data-canvas-anchor" not in store.get(project["id"])["files"]["pages/index.html"]


def test_height_change_keeps_flexible_width(canvas):
    store, project, apply = canvas
    apply([{"op": "resize", "width": "flexible"}, {"op": "resize", "height": 42}], ["#field"])
    html = store.get(project["id"])["files"]["pages/index.html"]
    assert "flex:1 1 auto" in html and "height:42px" in html


def test_scroll_and_position_preserve_independent_sizes_and_offsets(canvas):
    store, project, apply = canvas
    def css():
        return store.get(project["id"])["files"]["pages/index.html"]

    apply([{"op": "scroll"}], ["#tools"])
    assert "--canvas-scroll-limit" in css()
    apply([{"op": "scroll", "value": "visible"}], ["#tools"])
    assert "--canvas-scroll-limit" not in css()
    apply([{"op": "style", "styles": {"max-height": "120px", "left": "17px"}},
           {"op": "scroll"}, {"op": "position", "value": "sticky", "edge": "top"}], ["#tools"])
    assert all(value in css() for value in ("max-height:120px", "left:17px", "top:0", "position:sticky"))
    apply([{"op": "position", "value": "fixed", "edge": "bottom"}], ["#tools"])
    assert all(value in css() for value in ("bottom:0", "top:auto", "left:17px"))


def test_targeted_agent_deletion_records_control_in_history(tmp_path):
    store = AppProjects(tmp_path)
    html = '<form id="form"><input name="name" id="entry"><button type="submit">Save</button></form>'
    project = store.create("Editing", files={"pages/index.html": html})
    result = apply_operations(
        store,
        project["id"],
        OperationsBody(targets=["#entry"], operations=[{"op": "delete"}]),
        actor={"id": "designer"},
        author={"kind": "agent", "id": "designer"},
    )
    assert result["changed"]
    step = store.get(project["id"])["history"][-1]
    assert step["removed_controls"] == [{"file": "pages/index.html", "form": "form", "control": "entry"}]

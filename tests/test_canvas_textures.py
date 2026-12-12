"""Textured flat fills keep their ink in saved revisions and offline bundles."""
import zipfile
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree

import pytest

from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.app_source_map import _HTML
from vitruvius_hoard.canvas_operations import OperationsBody, apply_operations
from vitruvius_hoard.canvas_textures import texture_style
from vitruvius_hoard.craft.textures import by_id
from vitruvius_hoard.preview_inspector import normalise


@pytest.mark.parametrize("name", ["blueprint", "waves", "contour", "graphite"])
def test_offline_pattern_is_valid_reversible_and_bounded(name):
    original = "background:#064159; color:snow"
    assert by_id(name)
    style = texture_style(original, name, "light", {"opacity": 15})
    assert style.startswith(original) and "position:" not in style and "overflow:" not in style
    tile = unquote(style.split("data:image/svg+xml,", 1)[1].split('"', 1)[0])
    assert ElementTree.fromstring(tile).get("id") == f"vt-{name}-light-15"
    assert texture_style(style, name, "light", {"opacity": 15}) == style
    revised = texture_style(style, "blueprint", None, {"opacity": 25})
    assert revised.count("data:image") == 1
    assert texture_style(revised, "none", None, {}) == original


@pytest.mark.parametrize("value", [0, -1, 26, 4.5, "12%", "var(--x)", float("nan")])
def test_bad_input_and_untrusted_measurement(value):
    with pytest.raises(ValueError):
        texture_style("", "waves", None, {"opacity": value})
    item = normalise([{"selector": "#demo", "texture": {"name": "waves", "ink": "light", "opacity": value}}])[0]
    assert "texture" not in item


def test_material_and_colour_survive_zip_undo_and_removal(tmp_path):
    store = AppProjects(tmp_path)
    file = "pages/index.html"
    project = store.create("Print", files={file: '<section id="art" style="background:navy">Ink</section>'})
    key = project["id"]

    def apply(**operation):
        return apply_operations(store, key, OperationsBody(targets=["#art"], operations=[operation]))

    apply(op="material", value="paper")
    original = store.get(key)["files"][file]
    saved = apply(op="texture", value="waves", variant="light")
    styled = store.get(key)["files"][file]
    with zipfile.ZipFile(Path(store.export(key)["path"])) as archive:
        assert any(styled.encode() == archive.read(name) for name in archive.namelist() if name.endswith(file))
    assert "vt-waves-light-12" in styled
    store.undo(**saved["undo"]["arguments"])
    assert store.get(key)["files"][file] == original
    apply(op="texture", value="graphite")
    apply(op="style", styles={"color": "white"})
    apply(op="texture", value="none")
    parsed = _HTML(store.get(key)["files"][file])
    style = dict(parsed.tags[0].attrs)["style"]
    assert "color:white" in style and "background:navy" in style and "--canvas-material:paper" in style
    assert "--canvas-texture" not in style


def test_agent_verifies_the_computed_background_on_all_requested_pieces(monkeypatch):
    from vitruvius_hoard import canvas_intents
    from vitruvius_hoard.canvas_operations import Operation

    tile = {"name": "waves", "ink": "dark", "opacity": 12, "active": True}
    measured = {'[id="art"]': {"texture": tile}}
    monkeypatch.setattr(canvas_intents, "_measure", lambda *args, **kwargs: measured)
    result = {"changed": True, "revision": "new", "targets": ['[id="art"]']}

    def check():
        return canvas_intents.agent_verification(None, "doc", [Operation(op="texture", value="waves")], result, [])

    assert check()["matches"]
    tile["active"] = False
    assert not check()["matches"]
    tile["active"] = True
    result["targets"].append("#another")
    assert not check()["matches"]


def test_existing_gradient_aborts_whole_batch(tmp_path):
    store = AppProjects(tmp_path)
    project = store.create("Batch", files={"pages/index.html":
        '<div id="a"></div><div id="b" style="background:linear-gradient(red,blue)"></div>'})
    body = OperationsBody(targets=["#a", "#b"], operations=[{"op": "texture", "value": "contour"}])
    with pytest.raises(ValueError, match="flat fill"):
        apply_operations(store, project["id"], body)
    assert store.get(project["id"])["revision"] == project["revision"]

import base64
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest

from vitruvius_hoard.agent_tools import call_tool, tool_catalog
from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.app_source_map import _HTML
from vitruvius_hoard.software.host import catalog

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "vitruvius_hoard" / "showcase" / "assets"
PAGE = "pages/index.html"
SOURCE = '<main id="box"><img id="photo" src="test.jpg" alt="Proof" style="border:1px solid red"><p>Notes</p></main>'


def url(mime, data):
    return "data:image/" + mime + ";base64," + base64.b64encode(data).decode()


@pytest.mark.parametrize(("mime", "filename"), [
    ("png", ROOT / "client" / "public" / "icon-192.png"),
    ("jpeg", ASSETS / "coast.jpg"),
    ("webp", ASSETS / "library-city-desktop.webp"),
])
def test_canvas_image_exact_bytes_alt_frame_and_history(tmp_path, mime, filename):
    projects = AppProjects(tmp_path)
    services = SimpleNamespace(app_projects=projects)
    data = filename.read_bytes()
    source = url(mime, data)
    alt = 'Taller & "tinta" <A> {{name}}'
    op = dict(op="image", image={"data_url": source, "alt": alt, "fit": "cover", "x": 85, "y": 10, "ratio": "4/5"})
    project = projects.create("Print", template="static-page", files={PAGE: SOURCE})
    args = {"id": project["id"], "targets": ["#photo"], "operations": [op], "expected_revision": project["revision"]}
    result = call_tool(services, "app_project_canvas_operate", args)
    assert result["images"][0]["sha256"] == sha256(data).hexdigest()
    assert result["images"][0]["bytes"] == len(data)
    saved = projects.get(project["id"])
    assert len(saved["revisions"]) == 2
    text = saved["files"][PAGE]
    attrs = dict(next(t for t in _HTML(text).tags if t.name == "img").attrs)
    assert attrs["src"] == source and attrs["alt"] == alt
    assert "{{name}}" not in text and '<p>Notes</p>' in text
    assert "border:1px solid red" in attrs["style"] and "aspect-ratio:4/5" in attrs["style"]
    assert "object-position:85% 10%" in attrs["style"]
    with zipfile.ZipFile(projects.export(project["id"])["path"]) as archive:
        assert archive.read(PAGE) == text.encode()
    args["expected_revision"] = result["revision"]
    assert not call_tool(services, "app_project_canvas_operate", args)["changed"]
    call_tool(services, result["undo"]["tool"], result["undo"]["arguments"])
    assert projects.get(project["id"])["files"] == project["files"]


def test_edit_a_new_image_in_one_step(client):
    api = "/api/app-projects"
    project = client.post(api, json={"name": "Print", "template": "static-page", "files": {PAGE: SOURCE}}).json()
    path = api + "/" + project["id"]
    batch = {"expected_revision": project["revision"], "operations": [
        {"op": "insert", "component": "image", "to": "#box"},
        {"op": "image", "image": {"alt": "", "data_url": url("jpeg", (ASSETS / "ceramic.jpg").read_bytes()),
                                   "fit": "contain"}}]}
    result = client.post(path + "/canvas/operations", json=batch)
    assert result.is_success
    assert client.post(path + "/canvas/operations", json=batch).status_code == 409
    saved = client.get(path).json()
    assert len(saved["revisions"]) == 2
    images = [dict(t.attrs) for t in _HTML(saved["files"][PAGE]).tags if t.name == "img"]
    assert images[0]["alt"] == "Proof" and images[1]["alt"] == ""
    assert images[1]["src"].startswith("data:image/jpeg;base64,")
    stale = {"operations": [{"op": "image", "image": {"alt": "New"}}],
             "targets": [{"selector": "#photo", "revision": project["revision"]}]}
    assert client.post(path + "/canvas/operations", json=stale).status_code == 409


@pytest.mark.parametrize("image", [
    {}, {"x": 51}, {"x": -1, "y": 70}, {"fit": "unknown"}, {"ratio": "0/2"}, {"x": True, "y": 20},
    {"data_url": "https://example.org/a.png", "alt": "A"}, {"data_url": url("png", b"bad"), "alt": ""},
    {"data_url": "data:image/png;base64,!", "alt": ""}, {"data_url": url("svg+xml", b"<svg/>"), "alt": ""},
    {"data_url": url("jpeg", (ROOT / "client" / "public" / "icon-192.png").read_bytes()), "alt": ""},
    {"data_url": url("png", (ROOT / "client" / "public" / "icon-192.png").read_bytes())},
])
def test_invalid_image_leaves_no_partial_change(client, image):
    api = "/api/app-projects"
    project = client.post(api, json={"name": "Print", "template": "static-page", "files": {PAGE: SOURCE}}).json()
    path = api + "/" + project["id"]
    result = client.post(path + "/canvas/operations", json={"targets": ["#photo"], "operations": [
        {"op": "style", "styles": {"color": "red"}}, {"op": "image", "image": image}]})
    assert result.status_code in {400, 422}
    assert client.get(path).json()["revision"] == project["revision"]


@pytest.mark.parametrize("markup", ['<picture><img id="photo" src="test.jpg"></picture>',
                                    '<img id="photo" srcset="old.jpg 2x">', '<button id="photo">Photo</button>'])
def test_guard_ambiguous_sources_and_non_images(client, markup):
    api = "/api/app-projects"
    project = client.post(api, json={"name": "Print", "template": "static-page", "files": {PAGE: markup}}).json()
    path = api + "/" + project["id"]
    picture = url("png", (ROOT / "client" / "public" / "icon-192.png").read_bytes())
    result = client.post(path + "/canvas/operations", json={"targets": ["#photo"], "operations": [
        {"op": "image", "image": {"data_url": picture, "alt": ""}}]})
    assert result.status_code == 400
    assert client.get(path).json()["revision"] == project["revision"]


def test_image_size_and_declared_media_type():
    from vitruvius_hoard.canvas_images import MAX_BYTES, _inspect

    with pytest.raises(ValueError, match="2 MiB"):
        _inspect(url("png", b"x" * (MAX_BYTES + 3)), False)
    with pytest.raises(ValueError, match="PNG"):
        _inspect(url("png", (ASSETS / "coast.jpg").read_bytes()), True)


def test_image_measurement_flags_overridden_css_and_unloaded_file():
    from vitruvius_hoard.canvas_images import ImageEdit
    from vitruvius_hoard.canvas_intents import _image_measurement

    after = {"#photo": {"computed": {"objectFit": "contain", "objectPosition": "20% 40%"},
                        "image": {"width": 0, "height": 0, "alt": "Proof"}}}
    report = _image_measurement(after, ImageEdit(fit="cover", x=20, y=40, alt="Proof"))
    assert report["measured"] and not report["matches"]
    assert report["checks"] == {"loaded": False, "fit": False, "alt": True, "position": True}


def test_cold_catalog_exposes_image_edits():
    name = "app_project_canvas_operate"
    native = next(row for row in tool_catalog() if row["name"] == name)
    frozen = next(row for row in catalog() if row["name"] == name)
    assert native == {key: value for key, value in frozen.items() if key != "module"}

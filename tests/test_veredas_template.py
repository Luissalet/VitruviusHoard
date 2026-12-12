"""The editable Veredas trail guide ships with the same map in every style."""
import json
from xml.etree import ElementTree
from zipfile import ZipFile

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.template_catalog.catalog import ORIGINALS, content, load_record, record_path
from vitruvius_hoard.template_catalog.styles import VARIANTS


def test_new_map_supersedes_stale_thumbnails_without_rewriting_the_catalogue(tmp_path):
    record = ORIGINALS["veredas"][0]
    path = record_path(tmp_path, "veredas")
    path.parent.mkdir(parents=True)
    stale = dict(record, description="Anterior", thumbnail_key="v1", thumbnail_mobile_key="mobile",
                 quality={"score": 5}, provenance={**record["provenance"], "version": "1"})
    path.write_text(json.dumps(stale), encoding="utf-8")
    assert load_record(tmp_path, "veredas") == record
    assert json.loads(path.read_text(encoding="utf-8")) == stale


def test_map_and_trail_source_are_stable_across_styles():
    record = ORIGINALS["veredas"][0]
    original = content(None, record, "original")
    assert original == content(None, record, "original")
    for style in VARIANTS:
        variant = content(None, record, style)
        assert set(variant) == set(original)
        assert all(value == variant[key] for key, value in original.items() if key != "assets/starter-tokens.css")
    svg = ElementTree.fromstring(original["assets/valle.svg"])
    assert svg.get("viewBox") == "0 0 860 680"
    assert not svg.findall(".//{*}image") and not svg.findall(".//{*}script")
    ids = {e.get("id") for e in svg.iter() if e.get("id")}
    assert all(e.get("href") in {"#" + name for name in ids} for e in svg.findall(".//{*}use"))
    page = original["pages/index.html"]
    for key in ("north", "east", "south"):
        assert page.count(f'data-route="{key}"') == 2
        assert page.count(f'data-track="{key}"') == page.count(f'data-profile="{key}"') == 1
    assert page.count("Mirador Alto") == 1


def test_search_create_edit_export_and_undo_trails(client, services):
    def tool(name, /, **args):
        return call_tool(services, name, args)

    search = tool("app_template_catalog_search", q="senderismo", origin="original")
    assert search["templates"][0]["id"] == "veredas"
    args = {"name": "Veredas", "lang": "es", "description": "", "style": "nocturne", "include_files": True}
    created = client.post("/api/app-template-catalog/veredas/projects", json=args)
    assert created.status_code == 201
    a = created.json()
    b = tool("app_template_catalog_create", id="veredas", **args)
    assert a["id"] != b["id"] and a["revision"] == b["revision"] and a["files"] == b["files"]
    patch = tool("app_project_patch", id=b["id"], expected_revision=b["revision"],
                 file="pages/index.html", old="Mirador Alto", new="Alto de la Hoz")
    archive = tool("app_project_export", id=b["id"])
    with ZipFile(archive["path"]) as z:
        assert z.read("assets/valle.svg").decode() == a["files"]["assets/valle.svg"]
        assert z.read("assets/veredas.js").decode() == a["files"]["assets/veredas.js"]
        assert "Alto de la Hoz" in z.read("pages/index.html").decode()
    restored = tool(patch["undo"]["tool"], **patch["undo"]["arguments"])
    assert restored["files"] == a["files"]

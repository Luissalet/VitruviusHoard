"""Typefaces inside a project: from a service link to @font-face data, with the licence and without the network."""
import json
import zipfile

import pytest

from vitruvius_hoard import app_fonts
from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.app_projects import starter_files
from vitruvius_hoard.hoard_link.agentkit import AppError

FACE = (app_fonts.BUNDLED_ASSETS / "Barlow.ttf").read_bytes()
LINKS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '<link href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;1,6..72,600&amp;family=Plain+Sans:wght@500;700&display=swap" rel="stylesheet">\n')
LAYOUT = f"<!doctype html><html lang='es'><head><title>t</title>\n{LINKS}<link rel=\"stylesheet\" href=\"/assets/style.css\"></head><body>{{{{content}}}}</body></html>"
SHEET = ('@import url("https://fonts.googleapis.com/css2?family=Plain+Sans");\n:root{--font-heading:"Georgia",serif;--font-body:system-ui}\n'
         'h1{font-family:var(--font-heading)}body{font-family:var(--font-body)}')


def catalogue(calls):
    def meta(name, variable, weights):
        key = app_fonts.slug(name)
        return {"id": key, "family": name, "license": "OFL-1.1", "source": "https://example.org", "variable": variable, "weights": weights,
                "styles": ["normal", "italic"], "defSubset": "latin", "unicodeRange": {"latin": "U+0000-00FF"},
                "variants": {str(w): {s: {"latin": {"url": {"woff2": f"https://files/{key}/{w}-{s}.woff2"}}} for s in ("normal", "italic")} for w in weights}}

    def get(url):
        calls.append(url)
        if url.startswith("https://api.fontsource.org"):
            rows = {"newsreader": meta("Newsreader", True, [200, 400, 800]), "plain-sans": meta("Plain Sans", False, [400, 700])}
            key = url.rsplit("/", 1)[-1]
            if key not in rows:
                raise LookupError(url)
            return json.dumps(rows[key]).encode()
        if "google/fonts" in url:
            if "/ofl/" in url:
                return b"Copyright 2020 The Authors. SIL Open Font License"
            raise LookupError(url)
        return FACE
    return get


def offline(url):
    raise AssertionError(url)


def make(services):
    files = {**starter_files("Fonts"), "layout.html": LAYOUT, "assets/style.css": SHEET}
    return services.app_projects.create("Fonts", template="custom", files=files)


def test_service_links_become_faces_that_travel_in_the_zip(services):
    project = make(services)
    before = call_tool(services, "app_project_fonts", {"id": project["id"]}, cap=False)
    assert not before["self_contained"] and {f for row in before["external"] for f in row["families"]} == {"Newsreader", "Plain Sans"}
    done = app_fonts.include(services, project["id"], project["revision"], heading="Newsreader", body="Plain Sans", get=catalogue([]))
    assert done["self_contained"] and not done["failed"] and {row["family"] for row in done["included"]} == {"Newsreader", "Plain Sans"}
    saved = services.app_projects.get(project["id"])["files"]
    whole = "\n".join(saved.values())
    assert "googleapis" not in whole and "gstatic" not in whole and saved["layout.html"].count(app_fonts.LINK) == 1
    assert saved["layout.html"].index(app_fonts.LINK) < saved["layout.html"].index("/assets/style.css")
    sheet = saved[app_fonts.FILE]
    assert 'font-family:"Newsreader";font-style:normal;font-weight:200 800' in sheet and "font-style:italic;font-weight:200 800" in sheet
    assert 'font-family:"Plain Sans";font-style:normal;font-weight:700' in sheet and "unicode-range:U+0000-00FF" in sheet
    assert "Open Font License" in saved["assets/fonts/newsreader-licence.txt"]
    assert '--font-heading:"Newsreader", ui-serif' in saved["assets/style.css"] and '--font-body:"Plain Sans", ui-sans-serif' in saved["assets/style.css"]
    assert services.app_projects.export(project["id"])["verified"]
    archive = next((services.app_projects._directory(project["id"]) / "exports").glob("*.zip"))
    with zipfile.ZipFile(archive) as bundle:
        assert app_fonts.FILE in bundle.namelist()

    # The second project reads the kept copy: no request leaves this computer.
    other = make(services)
    assert app_fonts.include(services, other["id"], other["revision"], get=offline)["self_contained"]
    undone = call_tool(services, done["undo"]["tool"], done["undo"]["arguments"], cap=False)
    assert undone["revision"] == project["revision"]


def test_an_unknown_family_keeps_its_link_and_a_local_file_replaces_it(services, tmp_path):
    project = make(services)
    files = {"layout.html": LAYOUT.replace("Plain+Sans", "House+Face"), "assets/style.css": "body{margin:0}"}
    project = services.app_projects.update(project["id"], files, project["revision"])
    partial = app_fonts.include(services, project["id"], project["revision"], get=catalogue([]))
    assert [row["family"] for row in partial["failed"]] == ["House Face"] and not partial["self_contained"]
    face = tmp_path / "house.ttf"
    face.write_bytes(FACE)
    added = call_tool(services, "app_project_fonts", {"id": project["id"], "expected_revision": partial["revision"], "localize": False,
                                                      "files": [{"family": "House Face", "path": str(face), "weight": "700"}]}, cap=False)
    assert "House Face" in [row["family"] for row in added["included"]]
    with pytest.raises(AppError):
        app_fonts.include(services, project["id"], project["revision"], ["Newsreader"], get=offline)
    face.write_bytes(b"not a font")
    with pytest.raises(ValueError):
        app_fonts.include(services, project["id"], added["revision"], localize=False, font_files=[{"family": "X", "path": str(face)}])


def test_the_packaged_faces_need_no_network(services):
    project = services.app_projects.create("Barlow board")
    done = app_fonts.include(services, project["id"], project["revision"], ["Barlow", "Instrument Serif"], get=offline)
    assert [row["family"] for row in done["included"]] == ["Barlow", "Instrument Serif"]

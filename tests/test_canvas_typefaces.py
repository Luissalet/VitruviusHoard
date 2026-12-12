"""Font pairs edit one token sheet and travel with the generated application."""
from base64 import b64decode
import re
from zipfile import ZipFile

import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.canvas_typefaces import ASSETS, FILE, type_options, type_patch, type_source
from vitruvius_hoard.template_catalog.catalog import content, ORIGINALS


def test_generated_pairs_cover_all_originals_and_retain_other_variables():
    for record, _, _ in ORIGINALS.values():
        files = content(None, record, "original")
        project = {"id": "test", "files": files, "selected_revision": "a"}
        original = files[FILE]
        assert type_source(files)
        for option in type_options(project)["options"]:
            choice = option["id"]
            patch = type_patch(project, "a", choice)
            assert patch == type_patch(project, "a", choice)
            assert patch["file"] == FILE and files[FILE].count(patch["old"]) == 1
            files[FILE] = files[FILE].replace(patch["old"], patch["new"])
            assert type_options(project)["selected"] == choice
            assert files[FILE].count("@font-face") == len(option["families"])
            for other in ("--vt-mono", "--vt-primary", "--vt-radius"):
                assert original.partition("}")[0].split(other)[1].split(";")[0] == (
                    files[FILE].partition("}")[0].split(other)[1].split(";")[0])


def test_font_pair_and_palette_commute_with_saved_edits_and_zip(services, client):
    def tool(name, /, **arguments):
        return call_tool(services, name, arguments)

    first, second = [tool("app_template_catalog_create", id="oficio", name="Cerámica") for _ in range(2)]
    for item in (first, second):
        edit = tool("app_project_patch", id=item["id"], expected_revision=item["revision"],
                    file="pages/index.html", old="Taza Cal", new="Taza Nube")
    url = "/api/app-projects/" + first["id"]
    before = client.get(url).json()
    assert before["typeface_file"] == FILE and before["revision"] == edit["revision"]
    data = client.get(url + "/typefaces").json()
    assert data["revision"] == before["revision"] and len(data["options"]) == 6
    args = {"expected_revision": before["revision"], "choice": "review"}
    assert client.post(url + "/typefaces", json={**args, "choice": "absent"}).status_code == 400
    save = client.post(url + "/typefaces", json=args)
    assert save.status_code == 200, save.text[:150]
    after = client.get(url).json()
    assert [key for key, value in before["files"].items() if after["files"][key] != value] == [FILE]
    assert "Taza Nube" in after["files"]["pages/index.html"]
    assert client.post(url + "/typefaces", json=args).status_code == 409
    repeat = client.post(url + "/typefaces", json={**args, "expected_revision": after["revision"]}).json()
    assert repeat["revision"] == after["revision"] and not repeat["changed"]
    palette = {"expected_revision": after["revision"], "choice": "civic-dark"}
    a = client.post(url + "/palette", json=palette).json()
    other = "/api/app-projects/" + second["id"]
    b = client.post(other + "/palette", json={**palette, "expected_revision": edit["revision"]}).json()
    current = services.app_projects.get(second["id"])
    patch = type_patch(current, b["revision"], "review")
    result = tool("app_project_patch", **patch)
    assert result["revision"] == a["revision"]
    archive = tool("app_project_export", id=second["id"])
    with ZipFile(archive["path"]) as z:
        css = z.read(FILE).decode()
        assert css == client.get(url).json()["files"][FILE]
        assert css.count("SIL OPEN FONT LICENSE") >= 2
        encoded = re.findall(r"data:font/ttf;base64,([A-Za-z0-9+/=]+)", css)
        assert [b64decode(font) for font in encoded] == [(ASSETS / file).read_bytes() for file in ("InstrumentSerif.ttf", "Barlow.ttf")]
    assert tool(result["undo"]["tool"], **result["undo"]["arguments"])["revision"] == b["revision"]


@pytest.mark.parametrize("extra", [
    ":root {--vt-heading:Georgia}", "@media print{:root{--vt-body:Georgia}}",
    "/* Vitruvius bundled typefaces */", '@font-face{font-family:"VT Barlow"}',
])
def test_ambiguous_sheet_and_custom_font_code_are_preserved(extra):
    files = content(None, ORIGINALS["fase"][0], "original")
    assert type_source({FILE: files[FILE] + extra}) is None
    patch = type_patch({"id": "test", "files": files}, "a", "review")
    packaged = files[FILE].replace(patch["old"], patch["new"])
    assert type_source({FILE: packaged.replace("font-display:swap", "font-display:block")}) is None

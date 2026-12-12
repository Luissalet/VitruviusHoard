"""A palette change edits only the existing root colours at the exact source revision."""
import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.canvas_palette import palette_source, palette_options
from vitruvius_hoard.template_catalog.catalog import content, ORIGINALS

FILE = "assets/starter-tokens.css"
CUSTOM = "assets/style.css"
ROOT = ":root { --surface: #fcf6e8; --ink: #133f43; --accent: #a13d1d; }"


def test_api_and_mcp_share_the_same_revision_guard_and_preserve_project_edits(services, client):
    def call(tool, **kw):
        return call_tool(services, tool, kw)

    first, second = [call("app_template_catalog_create", id="fase", name="Sesiones") for _ in range(2)]
    for project in (first, second):
        edit = call("app_project_patch", id=project["id"], expected_revision=project["revision"],
                    file="pages/index.html", old="Isla Norte", new="Dunas del sur")
    url = "/api/app-projects/" + first["id"]
    before = client.get(url).json()
    assert before["palette_file"] == FILE
    revision = before["revision"]
    assert edit["revision"] == revision
    assert "palette" not in call("app_project_get", id=first["id"], file_paths=["pages/index.html"])
    assert call("app_project_get", id=first["id"])["palette_file"] == FILE
    options = client.get(url + "/palette").json()
    recipes = call("app_project_get", id=second["id"], file_paths=[FILE])["palette"]
    assert recipes["current"] == options["current"]
    assert len(recipes["options"]) == 16
    for recipe, option in zip(recipes["options"], options["options"], strict=True):
        assert {k: v for k, v in recipe.items() if k != "patch"} == option
        assert min(option["ratios"].values()) >= 4.5
    choice = next(row for row in recipes["options"] if row["id"] == "civic-light")
    body = {"expected_revision": revision, "choice": choice["id"]}
    assert client.post(url + "/palette", json={**body, "choice": "absent"}).status_code == 400
    assert client.get(url).json()["revision"] == revision
    save = client.post(url + "/palette", json=body)
    assert save.status_code == 200, save.text[:150]
    after = client.get(url).json()
    via_tool = call("app_project_patch", **choice["patch"])
    assert save.json()["revision"] == via_tool["revision"] == after["revision"] != revision
    assert {path for path, value in before["files"].items() if after["files"][path] != value} == {FILE}
    assert "Dunas del sur" in after["files"]["pages/index.html"]
    assert before["files"][FILE].split("--vt-heading:")[1] == after["files"][FILE].split("--vt-heading:")[1]
    assert client.post(url + "/palette", json=body).status_code == 409
    historical = call("app_project_get", id=first["id"], revision=revision, file_paths=[FILE])
    assert historical["palette"]["options"][0]["patch"]["expected_revision"] == revision
    assert call(via_tool["undo"]["tool"], **via_tool["undo"]["arguments"])["revision"] == revision
    assert call(save.json()["undo"]["tool"], **save.json()["undo"]["arguments"])["revision"] == revision


def test_all_originals_have_a_deterministic_palette():
    for record, _, _ in ORIGINALS.values():
        files = content(None, record, "original")
        source = palette_source(files)
        project = {"id": "test", "selected_revision": "a"}
        a = palette_options(project, source, patches=True)
        assert a == palette_options(project, source, patches=True)
        for option in a["options"]:
            patch = option["patch"]
            edited = files[FILE].replace(patch["old"], patch["new"])
            assert palette_source({FILE: edited})[3] == option["values"]


@pytest.mark.parametrize("css", [
    ROOT, ":root{--bg:#FAFAFA;--fg:#191919;--primary:#a13d1d;--space:3px}",
])
def test_keep_other_rules_and_exact_whitespace(css):
    extra = "\nh1 {color:#133f43}\n"
    source = palette_source({CUSTOM: css + extra})
    data = palette_options({"id": "demo", "selected_revision": "r"}, source, patches=True)
    patch = data["options"][0]["patch"]
    assert patch["old"] == css and patch["file"] == CUSTOM
    assert patch["new"].count(" ") == css.count(" ")
    if "--space" in css:
        assert patch["new"].endswith("--space:3px}")
    else:
        assert "--ink: " in patch["new"]


@pytest.mark.parametrize("css", [
    ROOT + ROOT, ROOT + "@media(max-width:400px){:root{--ink:#111111}}",
    ROOT.replace("#133f43", "var(--text)"), ROOT.replace("#133f43", "#133f43!important"),
    ROOT.replace("--ink:", "--ink:#111111; --ink:"), ROOT.replace("--ink:", "/*--ink:") + "*/",
    ROOT.replace("--ink:", "--test:'foo;--ink:").replace("43;", "43;';"),
    "html " + ROOT, ":root{--ink:#112233}", ROOT.replace("--accent", "--link"),
])
def test_skip_unsupported_or_ambiguous_styles(css):
    assert palette_source({CUSTOM: css}) is None

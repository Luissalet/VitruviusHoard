"""Validated, reversible project defaults for the interactive originals."""
import json
from zipfile import ZipFile

import pytest

from vitruvius_hoard.agent_tools import call_tool, tool_catalog
from vitruvius_hoard.hoard_link.agentkit import AppError
from vitruvius_hoard.software.host import catalog


BEAT = {"bpm": 120, "swing": 20, "mute": "0100", "rows": ["2000100010001000", "1" * 16, "0" * 16, "0" * 16]}
SOFA = {"kind": 0, "x": 210, "y": 80, "r": 1, "finish": 3}
ROOM = {"w": 300, "d": 300, "rug": True, "items": [SOFA]}
PLAN = {"room": ROOM, "plan": True, "grid": False}


def create(services, template):
    return call_tool(services, "app_template_catalog_create", {"id": template, "include_files": True})


def change(services, project, settings, **fields):
    return call_tool(services, "app_project_edit_template_data", {
        "id": project["id"], "expected_revision": project["revision"], "start_settings": settings, **fields})


@pytest.mark.parametrize(("template", "settings"), [("pulso", BEAT), ("estancia", PLAN)])
def test_start_settings_api_mcp_export_conflict_and_undo(services, client, template, settings):
    original = create(services, template)
    url = "/api/app-projects/" + original["id"] + "/start-settings"
    assert client.get(url).status_code == 409
    updated = change(services, original, settings)
    assert [row["path"] for row in updated["changed_files"]] == ["layout.html"]
    assert updated["revision"] != original["revision"]
    assert not change(services, updated, settings)["changed"]
    archive = call_tool(services, "app_project_export", {"id": original["id"]})
    assert archive["verified"]
    with ZipFile(archive["path"]) as saved:
        html = saved.read("layout.html").decode()
        raw = html.split(f'id="{template}-v1">')[1].split("</script>")[0]
        assert json.loads(raw) == settings
        assert html.replace(raw, "{}") == original["files"]["layout.html"]
    assert client.post(url, json={"expected_revision": original["revision"], "start_settings": {}}).status_code == 409
    reset = client.post(url, json={"expected_revision": updated["revision"], "start_settings": {}})
    assert reset.status_code == 200 and reset.json()["revision"] == original["revision"]
    undo = reset.json()["undo"]
    restored = call_tool(services, undo["tool"], undo["arguments"])
    assert restored["files"]["layout.html"] == html


def test_start_settings_only_accept_supported_data(services, client):
    for template, good, invalid in [
        ("pulso", BEAT, [PLAN, {**BEAT, "bpm": 59}, {**BEAT, "swing": True}, {**BEAT, "mute": "0222"},
                         {**BEAT, "rows": ["3" * 16] * 4}, {**BEAT, "rows": ["0" * 16] * 5}]),
        ("estancia", PLAN, [BEAT, {**PLAN, "grid": 1}, {**PLAN, "room": {**ROOM, "w": 305}},
                            *[{**PLAN, "room": {**ROOM, "items": items}} for items in (
                                [SOFA, SOFA], [{**SOFA, "r": 0}], [{**SOFA, "x": 230}],
                                [{**SOFA, "kind": -1}], [{**SOFA, "finish": 6}], [{**SOFA, "x": False}],
                                [{**SOFA, "y": 5}], [{**SOFA, "other": 1}])]]),
    ]:
        project = create(services, template)
        url = "/api/app-projects/" + project["id"] + "/start-settings"
        for settings in invalid + [{**good, "extra": "</script>"}, {**good, "mute": "<"}]:
            response = client.post(url, json={"expected_revision": project["revision"], "start_settings": settings})
            assert response.status_code == 400
        with pytest.raises(AppError):
            change(services, project, good, name="Another title")
        assert services.app_projects.get(project["id"])["revision"] == project["revision"]
    with pytest.raises(AppError) as error:
        change(services, create(services, "oficio"), {})
    assert error.value.code == "unsupported_start"


def test_start_settings_preserve_comments_and_refuse_ambiguous_sources(services):
    original = create(services, "pulso")
    block = '<script type="application/json" id="pulso-v1">{}</script>'
    def rewrite(project, replacement):
        layout = original["files"]["layout.html"].replace(block, replacement)
        return services.app_projects.update(project["id"], {"layout.html": layout}, project["revision"])

    comment = "<!--" + block + "-->"
    edited = rewrite(original, comment + block)
    result = change(services, edited, BEAT)
    assert comment in services.app_projects.get(result["id"])["files"]["layout.html"]
    for source in (block * 2, comment, block.replace("application/json", "text/javascript")):
        result = rewrite(result, source)
        with pytest.raises(AppError) as error:
            change(services, result, BEAT)
        assert error.value.code == "unsupported_start"


def test_start_settings_tool_schemas_match_the_cold_catalogue():
    for name in ("app_project_canvas_view", "app_project_edit_template_data"):
        native = next(row for row in tool_catalog() if row["name"] == name)
        frozen = next(row for row in catalog() if row["name"] == name)
        assert native == {key: value for key, value in frozen.items() if key != "module"}

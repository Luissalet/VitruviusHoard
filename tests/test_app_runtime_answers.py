"""What the application runtime answers: unknown actions, the field at fault, limits read from the record, pages and dark captures."""
import json
import urllib.error
import urllib.request

import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.app_projects import AppProjects, starter_files
from vitruvius_hoard.app_runtime import Collections, ActionError, validate_spec
from vitruvius_hoard.app_template_markers import unknown_markers


def post(url, body):
    request = urllib.request.Request(url, json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def bank():
    return {
        "format": "vitruvius-app/v2", "name": "Synthetic bank",
        "collections": {"accounts": {
            "fields": [{"name": "name", "type": "text"},
                       {"name": "limit_cents", "type": "integer", "min": 0, "required": False},
                       {"name": "balance_cents", "type": "integer", "min": {"negate": {"field": "limit_cents"}}}],
            "records": [{"id": "daily", "name": "Daily", "balance_cents": 1000},
                        {"id": "card", "name": "Card", "limit_cents": 60000, "balance_cents": -31248}]}},
        "actions": {"transfer": {
            "input": [{"name": "source", "type": "ref", "collection": "accounts"},
                      {"name": "target", "type": "ref", "collection": "accounts", "required": False},
                      {"name": "name", "type": "text", "required": False},
                      {"name": "cents", "type": "integer", "min": 1}],
            "exactly_one": ["target", "name"],
            "lookups": {"named": {"collection": "accounts", "field": "name", "equals": {"input": "name"}}},
            "different": [{"input": "source"}, {"coalesce": [{"input": "target"}, {"record": "named", "field": "id"}]}],
            "effects": [{"op": "adjust", "collection": "accounts", "id": {"input": "source"}, "field": "balance_cents",
                         "amount": {"negate": {"input": "cents"}}}]}},
    }


def test_a_limit_can_come_from_the_record(tmp_path):
    store = Collections(tmp_path / "app.db", validate_spec(bank()))
    assert store.perform("transfer", {"source": "card", "target": "daily", "cents": 28752})["changes"][0]["record"]["balance_cents"] == -60000
    with pytest.raises(ActionError) as beyond:
        store.perform("transfer", {"source": "card", "target": "daily", "cents": 1})
    assert beyond.value.code == "insufficient_balance"
    with pytest.raises(ActionError) as overdrawn:
        store.perform("transfer", {"source": "daily", "target": "card", "cents": 1001})
    assert overdrawn.value.code == "insufficient_balance" and store.get("accounts", "daily")["balance_cents"] == 1000


@pytest.mark.parametrize("bound", [{"field": "name"}, {"field": "balance_cents"}, {"field": "missing"}, {"negate": {"input": "x"}}, "0", True])
def test_a_limit_must_read_another_integer_of_the_record(bound):
    spec = bank()
    spec["collections"]["accounts"]["fields"][2]["min"] = bound
    with pytest.raises(ValueError):
        validate_spec(spec)


def files_for(spec, **extra):
    return {"project.json": json.dumps(spec), "layout.html": "<!doctype html><html lang='es'><head><title>{{name}}</title></head><body>{{content}}</body></html>",
            "pages/index.html": "<h1>Inicio</h1>", **extra}


@pytest.fixture
def projects(tmp_path):
    made = AppProjects(tmp_path)
    yield made
    made.close()


def test_typed_actions_name_the_rule_and_the_inputs_at_fault(projects):
    project = projects.create("Bank", template="custom", files=files_for(bank()))
    url = projects.preview(project["id"])["url"] + "/api/actions/transfer"
    assert post(url, {"source": "daily", "target": "daily", "cents": 5}) == (
        400, {"error": "Action requires different values", "code": "same_value", "fields": ["source", "target"]})
    assert post(url, {"source": "daily", "name": "Daily", "cents": 5})[1]["fields"] == ["source", "name"]
    status, both = post(url, {"source": "daily", "target": "card", "name": "Card", "cents": 5})
    assert (status, both["code"], both["fields"]) == (400, "exactly_one", ["target", "name"])
    assert post(url, {"source": "daily", "cents": 5})[1]["code"] == "exactly_one"
    status, missing = post(url, {"source": "daily", "target": "card"})
    assert (status, missing["code"], missing["fields"]) == (400, "invalid_input", ["cents"])


def test_an_unknown_record_action_is_not_found_before_asking_for_an_id(projects):
    project = projects.create("Board")
    url = projects.preview(project["id"])["url"] + "/actions/"
    assert post(url + "transfer", {"origen": "x"}) == (404, {"error": "Action not found"})
    assert post(url + "update", {"title": "x"}) == (400, {"error": "Action needs a record id"})


def test_unknown_markers_are_listed_with_the_one_to_use():
    files = files_for(bank(), **{
        "pages/accounts/[id].html": "<p>{{name}} {{param_id}}</p>\n<main data-account='{{id}}'>{{saldo}}</main><template>{{client}}</template><script>const a='{{other}}'</script>"})
    rows = unknown_markers(files)
    assert [(row["file"], row["marker"], row["line"], row.get("use")) for row in rows] == [
        ("pages/accounts/[id].html", "{{id}}", 2, "{{param_id}}"), ("pages/accounts/[id].html", "{{saldo}}", 2, None)]
    assert unknown_markers(starter_files("Board")) == []


def test_capture_takes_any_page_and_the_dark_scheme(tmp_path):
    from types import SimpleNamespace

    from vitruvius_hoard.config import Config
    from vitruvius_hoard.services import Services
    services = Services(Config(data_dir=tmp_path / "data", port=56171, render_timeout_s=60, embed_backend="none"), link=SimpleNamespace())
    try:
        project = services.app_projects.create("Bank", template="custom", files=files_for(bank(), **{
            "layout.html": "<!doctype html><html lang='es'><head><title>t</title><style>body{background:#fff;color:#111}@media(prefers-color-scheme:dark){body{background:#101820;color:#eee}}</style></head><body>{{content}}</body></html>",
            "pages/accounts/[id].html": "<h1>Cuenta {{param_id}}</h1><p>{{id}}</p>"}))
        got = call_tool(services, "app_project_get", {"id": project["id"]}, cap=False)
        assert got["unknown_markers"][0]["use"] == "{{param_id}}"
        for isolated in (False, True):
            render = call_tool(services, "app_project_render", {"id": project["id"], "path": "/accounts/daily", "dark": True, "widths": [390],
                                                                "isolated": isolated, "detail": True}, cap=False)
            if "error" in render["metrics"]:
                pytest.skip(str(render["metrics"]["error"]))
            assert render["app_project"]["path"] == "/accounts/daily" and render["app_project"]["dark"] and render["dark"]
            assert render["app_project"]["revision"] == project["revision"]
            probe = services.db.one("SELECT metrics FROM renders WHERE id = ?", (render["id"],))["metrics"]
            assert "rgb(16, 24, 32)" in probe and "Cuenta daily" in probe
        with pytest.raises(Exception, match="/accounts/\\[id\\]"):
            services.app_project_render(project["id"], path="/nope", isolated=True)
        with pytest.raises(ValueError, match="page path"):
            services.app_project_render(project["id"], path="//elsewhere/x")
    finally:
        services.stop()

from hashlib import sha256
import json

import pytest

from vitruvius_hoard.agent_tools import AppCreateArgs, call_tool, run_app_project_create, tool_catalog
from vitruvius_hoard.app_project_results import turn_source
from vitruvius_hoard.hoard_link.agentkit import AppError


def as_json(result):
    return json.dumps(result, ensure_ascii=False).encode("utf-8")


def test_source_tools_return_small_receipts_and_preserve_full_source(services, monkeypatch):
    def call(tool, **arguments):
        return call_tool(services, tool, arguments)

    projects = services.app_projects
    full = run_app_project_create(services, AppCreateArgs(name="Work Board"))
    id = full["id"]
    with monkeypatch.context() as patched:
        patched.setattr(projects, "create", lambda **_kwargs: full)
        creation = call("app_project_create", name="Work Board")
        created_bulk = call("app_project_create", name="Work Board", include_files=True)
        created_full = call("app_project_create", name="Work Board", include_all_files=True)
        assert created_full["files"] == full["files"]
        assert created_full["omitted_files"] == []

    read = call("app_project_get", id=id)
    assert creation["undo"] == full["undo"]
    assert read["file_manifest"] == creation["file_manifest"]
    assert read["selected_revision"] == creation["revision"]
    assert "files" not in creation and "files" not in read
    assert creation["omitted_files"] == read["omitted_files"] == read["file_manifest"]
    assert {entry["path"] for entry in read["file_manifest"]} == set(full["files"])
    bulk = call("app_project_get", id=id, include_files=True)
    assert bulk["file_manifest"] == read["file_manifest"]
    assert created_bulk["files"] == bulk["files"]
    assert created_bulk["omitted_files"] == bulk["omitted_files"] == [
        entry for entry in bulk["file_manifest"] if entry["path"] not in bulk["files"]
    ]
    assert set(full["files"]) - set(bulk["files"]) == {"Dockerfile", "LICENSE", "server.py"}
    assert bulk.get("history") == projects.get(id).get("history")
    single = call("app_project_get", id=id, file_paths=["server.py"], include_files=True)
    assert single["files"] == {"server.py": full["files"]["server.py"]}
    assert single["omitted_files"] == [entry for entry in single["file_manifest"] if entry["path"] != "server.py"]
    with pytest.raises(AppError) as miss:
        call("app_project_get", id=id, file_paths=["../server.py"])
    assert miss.value.status == 404

    path = "pages/index.html"
    column = full["files"][path].index("<h2>Current records") + 1
    edit_args = {"id": id, "vsrc": f"{path}:1:{column}", "tag": "h2",
                 "expected_revision": creation["revision"],
                 "change": {"kind": "text", "value": "Registros de edición"}}
    edit = call("app_project_edit_source", **edit_args)
    assert len(as_json(edit)) < 4000 and edit["changed"]
    assert edit["revision"] != creation["revision"]
    assert edit["selected_revision"] == edit["revision"]
    assert edit["preview"] == full["preview"]
    current = projects.get(id)
    contents = current["files"][path].encode("utf-8")
    assert "Registros de edición" in current["files"][path]
    assert edit["changed_files"] == [{"path": path, "bytes": len(contents), "sha256": sha256(contents).hexdigest()}]
    assert "files" not in edit
    historical = call("app_project_get", id=id, revision=creation["revision"], file_paths=[path])
    assert historical["selected_revision"] == creation["revision"]
    assert historical["files"] == {path: full["files"][path]}

    repeated = {**edit_args, "expected_revision": edit["revision"]}
    for include_files in (False, True):
        with pytest.raises(AppError) as noop:
            call("app_project_edit_source", **repeated, include_files=include_files)
        assert noop.value.code == "no_source_change"
        example = noop.value.details["example"]
        assert example["id"] == id and example["expected_revision"] == edit["revision"]
        assert example["vsrc"].startswith(path + ":")
    assert as_json(projects.get(id)) == as_json(current)
    restored = call(edit["undo"]["tool"], **edit["undo"]["arguments"])
    assert restored["files"] == full["files"]

    original_edit = projects.edit_source
    saved = []

    def record_edit(*args, **kwargs):
        receipt = original_edit(*args, **kwargs)
        saved.append(as_json(receipt))
        return receipt

    monkeypatch.setattr(projects, "edit_source", record_edit)
    full_edit = call("app_project_edit_source", **edit_args, include_files=True)
    assert full_edit["files"] == current["files"] and full_edit["undo"]["tool"] == "app_project_undo"
    assert saved == [as_json(full_edit)]


@pytest.mark.asyncio
async def test_project_get_reports_whether_the_canvas_preview_is_open(services):
    project = run_app_project_create(services, AppCreateArgs(name="Preview state"))
    other_project = run_app_project_create(services, AppCreateArgs(name="Other preview"))
    id = project["id"]
    canvas = services.app_projects.canvas

    def read():
        return call_tool(services, "app_project_get", {"id": id, "file_paths": ["pages/index.html"]})

    other = canvas.attach(other_project["id"], other_project["revision"])
    assert read()["preview_open"] is False
    assert canvas.call(id, "app_project_canvas_view", {}, {})["error"]["code"] == "no_preview"
    preview = canvas.attach(id, project["revision"])
    assert read()["preview_open"] is True
    canvas.detach(preview)
    canvas.detach(other)
    assert read()["preview_open"] is False

    view = next(tool for tool in tool_catalog() if tool["name"] == "app_project_canvas_view")
    assert "preview_open=true" in view["description"]


def test_shared_assistant_files_are_opt_in_and_preview_context_is_byte_bounded(services):
    path = "pages/index.html"
    shared = "assets/voice-assistant/form.js"
    project = run_app_project_create(services, AppCreateArgs(
        name="Contact form", template="static-page",
        files={path: "<h1>Contacto</h1>", shared: "// Shared form assistant",
               "assets/voice-assistant/custom.js": "// Authored extension"},
    ))
    id, rev = project["id"], project["revision"]
    bulk = call_tool(services, "app_project_get", {"id": id, "include_files": True})
    assert shared in {entry["path"] for entry in bulk["file_manifest"]}
    assert shared not in bulk["files"] and "assets/voice-assistant/custom.js" in bulk["files"]
    exact = call_tool(services, "app_project_get", {"id": id, "file_paths": [shared]})
    assert exact["files"] == {shared: project["files"][shared]}
    assert turn_source(project, path)["source"] == project["files"][path]
    assert turn_source(project, path)["revision"] == rev
    with pytest.raises(LookupError):
        turn_source(project, shared)


@pytest.mark.parametrize("path", ["pages/index.html", "public/index.html"])
@pytest.mark.parametrize(("size", "inlined"), [(65_535, True), (65_536, True), (65_537, False)])
def test_turn_source_inlines_only_the_active_html_up_to_64_kib(path, size, inlined):
    text = "á" * (size // 2) + "x" * (size % 2)
    project = {
        "id": "project",
        "revision": "saved",
        "selected_revision": "saved",
        "files": {path: text, "assets/style.css": "main { color: black; }"},
    }
    result = turn_source(project, path)
    assert result["bytes"] == size
    assert result.get("source") == (text if inlined else None)
    assert "files" not in result
    assert result["file_manifest"] == [
        {"path": name, "bytes": len(body.encode("utf-8")), "sha256": sha256(body.encode("utf-8")).hexdigest()}
        for name, body in sorted(project["files"].items())
    ]


def test_turn_source_reads_the_current_revision_even_when_the_frame_reports_an_older_one(client):
    path = "pages/index.html"
    projects = client.svc.app_projects
    first = projects.create(name="Page", template="static-page", files={path: "<h1>Before</h1>"})
    second = projects.update(first["id"], expected_revision=first["revision"], files={path: "<h1>After</h1>"})
    endpoint = f"/api/app-projects/{first['id']}/turn-source"
    response = client.get(endpoint, params={"path": path, "revision": first["revision"]})
    assert response.is_success
    assert response.json()["revision"] == second["revision"]
    assert response.json()["source"] == second["files"][path]

    restored = projects.undo(first["id"], second["revision"], second["updated_ts"], first["revision"])
    response = client.get(endpoint, params={"path": path, "revision": second["revision"]})
    assert response.is_success
    assert response.json()["revision"] == restored["revision"]
    assert response.json()["source"] == restored["files"][path]

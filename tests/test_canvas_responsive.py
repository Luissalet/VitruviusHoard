"""Responsive edits preserve source, keep the active preview and travel with exports."""
import tempfile
import zipfile

import pytest

from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.app_project_results import layout_report
from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.canvas_operations import OperationsBody, apply_operations
from vitruvius_hoard.hoard_link.agentkit import AppError

PAGE = "pages/index.html"
TITLE = '<h1 id="cover" style="width:620px">Front page</h1>'
FIT = {"op": "responsive", "value": "fit", "max_width": 480}


def test_preset_batch_is_scoped_idempotent_and_exportable(tmp_path):
    store = AppProjects(tmp_path)
    project = store.create("Page", template="static-page", files={PAGE: TITLE + "<h1>Another</h1>"})
    pid = project["id"]

    def apply(*operations):
        return apply_operations(store, pid, OperationsBody(targets=["#cover"], operations=operations))

    saved = apply(FIT, dict(FIT, value="flow", max_width=768), dict(FIT, value="stack"))
    assert not apply(FIT)["changed"]
    source = store.get(pid)["files"]
    assert 'data-canvas-adapt="fit-480 flow-768 stack-480"' in source[PAGE]
    assert source[PAGE].endswith("<h1>Another</h1>") and 'style="width:620px"' in source[PAGE]
    css = source["layout.html"]
    assert css.count("data-canvas-breakpoints") == 1
    assert css.index("max-width: 768px") < css.index("max-width: 480px")
    with zipfile.ZipFile(store.export(pid)["path"]) as archive:
        assert archive.read(PAGE) == source[PAGE].encode()
        assert archive.read("layout.html") == css.encode()
        assert b"data-vsrc" not in archive.read(PAGE)
    restored = store.undo(**saved["undo"]["arguments"])
    assert restored["revision"] == project["revision"]


def test_replace_remove_and_stale_target_are_atomic(tmp_path):
    store = AppProjects(tmp_path)
    project = store.create("Page", template="static-page", files={PAGE: TITLE})
    pid = project["id"]
    batch = OperationsBody(targets=["#cover"], operations=[FIT, dict(FIT, value="stack")])
    saved = apply_operations(store, pid, batch)
    with pytest.raises(AppError) as error:
        apply_operations(store, pid, batch.model_copy(update={"expected_revision": project["revision"]}))
    assert error.value.status == 409
    with pytest.raises(AppError):
        apply_operations(store, pid, OperationsBody(operations=[FIT], targets=[{
            "vsrc": PAGE + ":1:1", "tag": "h1", "revision": project["revision"],
        }]))
    with pytest.raises(ValueError):
        apply_operations(store, pid, OperationsBody(targets=["#cover"], operations=[
            dict(FIT, enabled=False), dict(FIT, value="unknown")]))
    assert store.get(pid)["revision"] == saved["revision"]
    apply_operations(store, pid, OperationsBody(targets=["#cover"], operations=[
        dict(FIT, enabled=False), dict(FIT, value="flow")]))
    assert 'data-canvas-adapt="flow-480"' in store.get(pid)["files"][PAGE]


def test_measure_saved_revision_without_switching_live_runtime(services):
    store = services.app_projects
    old = store.create("Page", template="static-page", files={PAGE: TITLE})
    pid = old["id"]
    current = store.update(pid, {PAGE: TITLE.replace("620", "240")}, old["revision"])
    live = store.preview(pid, current["revision"])
    result = call_tool(services, "app_project_render", {"id": pid, "revision": old["revision"], "isolated": True})
    assert result["app_project"]["revision"] == old["revision"] and result["app_project"]["isolated"]
    assert result["widths"] == [320, 390, 768, 1440]
    assert all(row["error"] == "measurement_unavailable" for row in result["layout"])
    assert store.processes[pid]["process"].pid == live["pid"]
    assert store.get(pid)["revision"] == current["revision"]
    with pytest.raises(ValueError):
        services.app_project_render(pid, isolated=True, widths=[320, 320])


def test_findings_keep_source_and_ignore_intentional_truncation():
    target = {"tag": "h1", "vsrc": PAGE + ":1:1"}
    report = layout_report({"widths": [390, 768], "app_project": {"revision": "r1"}, "_probe": {"layout": {
        "390": {"width": 390, "page": "/", "overflow_px": 110,
                "overflowing": [{"el": "h1", "text": "Title", "target": target, "by": 110}],
                "clipped": [{"intended": True}, {"intended": False, "el": "p", "axis": "x", "text": "Body", "hidden_px": 20}],
                "overlaps": [{"a": "h2", "a_text": "Caption", "b": "h1", "b_text": "Title", "b_target": target, "share": 70}]},
        "768": {"error": "failed"},
    }}})
    issues = report[0]["issues"]
    assert [issue["kind"] for issue in issues] == ["overflow", "clip", "overlap"]
    assert issues[0]["target"] == issues[2]["other"]["target"] == dict(target, revision="r1")
    assert "target" not in issues[1]
    assert report[1] == {"width": 768, "error": "failed"}


def test_assay_directory_retries_transient_win32_lock(monkeypatch):
    cleanup = tempfile.TemporaryDirectory.cleanup
    attempts = []

    def delayed_release(directory):
        attempts.append(directory.name)
        if len(attempts) == 1:
            error = PermissionError("locked")
            error.winerror = 32
            raise error
        cleanup(directory)

    monkeypatch.setattr(tempfile.TemporaryDirectory, "cleanup", delayed_release)
    with AppProjects._assay_directory() as folder:
        (folder / "output.log").write_text("ok")
    assert not folder.exists() and attempts == [str(folder)] * 2

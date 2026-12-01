import shutil
from types import SimpleNamespace

import pytest

from vitruvius_hoard.app_projects import AppProjects


@pytest.fixture
def projects(tmp_path):
    apps = AppProjects(tmp_path, host_port=39587)
    apps._voice_directory = SimpleNamespace(origin="http://127.0.0.1:39587")
    try:
        yield apps
    finally:
        apps.close()


def test_preview_replacement_and_stop_only_discard_runtime_source(projects):
    created = projects.create("Runtime copies", files={"fixture.txt": "initial"})
    project_id = created["id"]
    root = projects.root / project_id
    marker = root / "data" / "fixture-note.txt"
    marker.parent.mkdir(exist_ok=True)
    marker.write_text("persistent", encoding="utf-8")
    first = projects.preview(project_id)
    runs = root / "runs"
    [first_source] = list(runs.glob("*/source"))

    changed = projects.update(project_id, {"fixture.txt": "edited"}, created["revision"])
    assert changed["preview"]["url"] == first["url"]
    [current_source] = list(runs.glob("*/source"))
    assert current_source != first_source
    assert (current_source / "fixture.txt").read_text(encoding="utf-8") == "edited"
    assert (first_source.parent / "output.log").is_file()

    projects.stop(project_id)
    assert list(runs.glob("*/source")) == []
    assert (current_source.parent / "output.log").is_file()
    assert marker.read_text(encoding="utf-8") == "persistent"
    assert projects.get(project_id, created["revision"])["files"]["fixture.txt"] == "initial"
    assert projects.get(project_id)["files"]["fixture.txt"] == "edited"


def test_failed_preview_start_discards_its_source_copy(projects):
    created = projects.create("Failed preview", files={"server.py": 'raise RuntimeError("fixture")'})
    with pytest.raises(ValueError, match="Application did not start"):
        projects.preview(created["id"])

    root = projects.root / created["id"]
    assert list((root / "runs").glob("*/source")) == []
    assert len(list((root / "runs").glob("*/output.log"))) == 1
    assert projects.get(created["id"])["revision"] == created["revision"]


def test_runtime_source_removal_retries_a_windows_sharing_violation(tmp_path, monkeypatch):
    source = (tmp_path / "source").resolve()
    source.mkdir()
    original_rmtree = shutil.rmtree
    attempts = []

    def remove(path):
        attempts.append(path)
        if len(attempts) == 1:
            error = PermissionError("fixture sharing violation")
            error.winerror = 32
            raise error
        original_rmtree(path)

    monkeypatch.setattr(shutil, "rmtree", remove)
    AppProjects._discard_runtime_source(source)
    assert attempts == [source, source]
    assert not source.exists()

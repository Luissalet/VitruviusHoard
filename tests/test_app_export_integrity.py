"""An exported version is byte-stable, independently verifiable and tied to the selected source."""
import hashlib
import io
import json
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import pytest

from vitruvius_hoard import app_export
from vitruvius_hoard.agent_tools import call_tool
from vitruvius_hoard.app_projects import AppProjects


def test_reexport_matches_with_exact_member_bytes_and_sorted_source(tmp_path):
    store = AppProjects(tmp_path)
    original = store.create("Field notes", template="static-page", files={
        "public/estación.txt": "Tarde\r\nNoche", "pages/index.html": "<h1>Rutas</h1>\n",
    })
    pid = original["id"]
    a = store.export(pid)
    path = Path(a["path"])
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("vitruvius-export.json"))
        assert archive.namelist() == [*sorted(original["files"]), "vitruvius-export.json"]
        assert {info.date_time for info in archive.infolist()} == {(1980, 1, 1, 0, 0, 0)}
        assert manifest["source_sha256"] == original["source_sha256"]
        assert a["file_count"] == len(manifest["files"]) == len(original["files"])
        for name, content in original["files"].items():
            data = archive.read(name)
            assert data == content.encode("utf-8")
            assert manifest["files"][name] == {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}
    updated = store.update(pid, {"pages/index.html": "<h1>Otras rutas</h1>"}, original["revision"])
    b = store.export(pid, original["revision"], compare_sha256=a["sha256"].upper())
    assert b["matches_sha256"] and a["verified"] and b["verified"] and a["path"] != b["path"]
    assert path.read_bytes() == Path(b["path"]).read_bytes()
    assert a["size_bytes"] == path.stat().st_size
    c = store.export(pid, compare_sha256=a["sha256"])
    assert c["revision"] == updated["revision"] and not c["matches_sha256"]


def test_copy_is_explicit_and_does_not_change_source_digest(tmp_path):
    store = AppProjects(tmp_path)
    pid = store.create("Records")["id"]
    empty = store.export(pid, include_data=True)
    assert not empty["includes_data"]
    database = store._directory(pid) / "data" / "app.db"
    database.parent.mkdir(exist_ok=True)
    with closing(sqlite3.connect(database)) as conn:
        conn.execute("create table field_notes(note text)")
        conn.commit()
        first = store.export(pid, include_data=True)
        assert store.export(pid, include_data=True, compare_sha256=first["sha256"])["matches_sha256"]
        conn.execute("insert into field_notes values ('Lighthouse')")
        conn.commit()
        second = store.export(pid, include_data=True, compare_sha256=first["sha256"])
        assert not second["matches_sha256"]
        assert first["source_sha256"] == second["source_sha256"]
    assert store.export(pid, compare_sha256=empty["sha256"])["matches_sha256"]
    with zipfile.ZipFile(second["path"]) as archive:
        manifest = json.loads(archive.read("vitruvius-export.json"))
        assert manifest["includes_data"]
        assert manifest["files"]["data/app.db"]["sha256"] == hashlib.sha256(archive.read("data/app.db")).hexdigest()


def test_api_and_agent_compare_same_bytes_and_report_missing_revisions(client):
    pid = client.svc.app_projects.create("Prints")["id"]
    endpoint = f"/api/app-projects/{pid}/export"
    result = call_tool(client.svc, "app_project_export", {"id": pid})
    receipt = client.post(endpoint, json={"compare_sha256": result["sha256"]}).json()
    assert receipt["matches_sha256"]
    download = client.get(receipt["download_url"])
    assert hashlib.sha256(download.content).hexdigest() == result["sha256"]
    assert zipfile.ZipFile(io.BytesIO(download.content)).testzip() is None
    assert client.post(endpoint, json={"revision": "missing"}).status_code == 404
    assert client.post(endpoint, json={"compare_sha256": "bad digest"}).status_code in (400, 422)
    assert client.get(receipt["download_url"].replace(pid, "0" * len(pid))).status_code == 404


def test_failed_verification_never_publishes_partial_zip(tmp_path, monkeypatch):
    store = AppProjects(tmp_path)
    pid = store.create("Notes")["id"]
    original = app_export._check_archive

    def corrupt(path, manifest, entries):
        entries["layout.html"]["sha256"] = "0" * 64
        original(path, manifest, entries)

    monkeypatch.setattr(app_export, "_check_archive", corrupt)
    with pytest.raises(ValueError, match="verification failed"):
        store.export(pid)
    assert not list((store._directory(pid) / "exports").iterdir())


def test_invalid_archive_is_not_published(tmp_path, monkeypatch):
    store = AppProjects(tmp_path)
    pid = store.create("Notes")["id"]
    original = app_export._check_archive

    def truncate(path, manifest, entries):
        path.write_bytes(b"partial")
        original(path, manifest, entries)

    monkeypatch.setattr(app_export, "_check_archive", truncate)
    with pytest.raises(ValueError, match="read back"):
        store.export(pid)
    assert not list((store._directory(pid) / "exports").iterdir())


def test_reserved_path_cannot_shadow_the_manifest(tmp_path):
    store = AppProjects(tmp_path)
    pid = store.create("Source", files={"vitruvius-export.json": "{}"})["id"]
    with pytest.raises(ValueError, match="already in use"):
        store.export(pid)


@pytest.mark.parametrize("with_data", [True, False])
def test_inconsistent_project_index_cannot_mislabel_an_export(tmp_path, with_data):
    store = AppProjects(tmp_path)
    first, other = (store.create("Same source") for _ in range(2))
    assert first["revision"] == other["revision"] and first["id"] != other["id"]
    root = store._directory(first["id"])
    path = root / "project-index.json"
    index = json.loads(path.read_bytes())
    index["id"] = other["id"]
    path.write_text(json.dumps(index), encoding="utf-8")
    (root / "data").mkdir(exist_ok=True)
    with closing(sqlite3.connect(root / "data" / "app.db")) as conn:
        conn.execute("create table notes(text)")
        conn.commit()
    with pytest.raises(ValueError, match="project identity"):
        store.export(first["id"], include_data=with_data)
    assert not list((root / "exports").glob("*.zip"))
    assert not list((store._directory(other["id"]) / "exports").glob("*.zip"))


def test_changed_snapshot_is_not_reported_as_verified(tmp_path):
    store = AppProjects(tmp_path)
    project = store.create("Notes")
    project["files"]["pages/index.html"] = "<h1>A different revision</h1>"
    with pytest.raises(ValueError, match="saved source"):
        app_export.export_bundle(store._directory(project["id"]), project, False, None)

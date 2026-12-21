"""Reproducible, verified ZIPs for a saved application revision."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import uuid
import zipfile
from contextlib import closing
from pathlib import Path, PurePosixPath

from .sites.media import MEDIA, names_in

MANIFEST = "vitruvius-export.json"
DATABASE = "data/app.db"


def _entry(name: str) -> zipfile.ZipInfo:
    # DOS epoch, regular file, no timestamps or permissions inherited from the export host.
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


def _check_archive(path, manifest, entries):
    with zipfile.ZipFile(path) as archive:
        if archive.namelist() != [*entries, MANIFEST] or archive.read(MANIFEST) != manifest:
            raise ValueError("The ZIP contents do not match the export manifest.")
        for name, expected in entries.items():
            with archive.open(name) as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest != expected["sha256"] or archive.getinfo(name).file_size != expected["bytes"]:
                raise ValueError(f"Export verification failed for {name}.")


def _write_snapshot(archive, database, snapshot):
    with closing(sqlite3.connect(database)) as live, closing(sqlite3.connect(snapshot)) as copied:
        live.backup(copied)
    info = _entry(DATABASE)
    info.file_size = snapshot.stat().st_size
    digest = hashlib.sha256()
    with snapshot.open("rb") as source, archive.open(info, "w") as output:
        while chunk := source.read(1024 * 1024):
            digest.update(chunk)
            output.write(chunk)
    return {"bytes": info.file_size, "sha256": digest.hexdigest()}


def export_bundle(root: Path, project: dict, include_data: bool, compare_sha256: str | None, media: Path | None = None) -> dict:
    # Equal source revisions can belong to different projects with independent records.
    if project.get("id") != root.name:
        raise ValueError("The saved project identity does not match the requested export.")
    files = project["files"]
    database = root / DATABASE
    actual_data = bool(include_data and database.is_file())
    serialized = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    source_hash = hashlib.sha256(serialized).hexdigest()
    if project["source_sha256"] != source_hash or project["selected_revision"] != source_hash[:20]:
        raise ValueError("The saved source does not match the requested project revision.")
    reserved = {MANIFEST, DATABASE}
    for path in files:
        if str(PurePosixPath(path)).casefold() in reserved:
            raise ValueError(f"Export path already in use: {path}. Rename the project file.")
    target = root / "exports"
    target.mkdir(exist_ok=True)
    metadata = {
        "format": "vitruvius-app-export/v1", "project_id": project["id"],
        "revision": project["selected_revision"], "source_sha256": project["source_sha256"],
        "includes_data": actual_data,
    }
    entries = {}
    # Publish only a closed archive that was successfully read back. Temporary data stays out of downloads.
    with tempfile.TemporaryDirectory(dir=target, prefix=".export-") as work:
        staged = Path(work) / "bundle.zip"
        with zipfile.ZipFile(staged, "w") as archive:
            for name in sorted(files):
                content = files[name].encode("utf-8")
                entries[name] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
                archive.writestr(_entry(name), content)
            for name in names_in(files):
                picture = (media or root / "media") / name
                if picture.is_file():
                    content = picture.read_bytes()
                    entries[f"{MEDIA}/{name}"] = {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
                    archive.writestr(_entry(f"{MEDIA}/{name}"), content)
            if actual_data:
                entries[DATABASE] = _write_snapshot(archive, database, Path(work) / "snapshot.db")
            manifest = json.dumps({**metadata, "files": entries}, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8")
            archive.writestr(_entry(MANIFEST), manifest)
        try:
            _check_archive(staged, manifest, entries)
        except zipfile.BadZipFile as error:
            raise ValueError("The ZIP could not be read back. Export verification failed.") from error
        with staged.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        size = staged.stat().st_size
        out = target / (uuid.uuid4().hex + ".zip")
        staged.replace(out)
    return {
        "id": project["id"], "revision": metadata["revision"], "source_sha256": metadata["source_sha256"],
        "path": str(out), "sha256": digest, "includes_data": actual_data, "verified": True,
        "size_bytes": size, "file_count": len(entries), "manifest": MANIFEST,
        **({"matches_sha256": digest == compare_sha256.lower()} if compare_sha256 else {}),
    }

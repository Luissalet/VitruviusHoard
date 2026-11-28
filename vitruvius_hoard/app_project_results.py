"""Compact application receipts for agent tools."""

from hashlib import sha256

from .transfer_assistant import ASSET_ROOT, ASSETS, FORM_ROOT, FORM_ASSETS


TURN_SOURCE_LIMIT = 4096
SHARED_SOURCE_PATHS = {"Dockerfile", "LICENSE", *(ASSET_ROOT + name for name in ASSETS),
                       *(FORM_ROOT + name for name in FORM_ASSETS)}
RUNTIME_HEADER = '"""Standalone application runtime, copied into exported projects.'


def source_summary(project, *, changed_paths=None):
    keys = ("id", "name", "template", "revision", "selected_revision", "updated_ts", "source_sha256",
            "preview", "preview_warning", "undo")
    summary = {key: project[key] for key in keys if key in project}
    files = project["files"]
    paths = sorted(files) if changed_paths is None else changed_paths
    entries = []
    for path in paths:
        content = files[path].encode("utf-8")
        entries.append({"path": path, "bytes": len(content), "sha256": sha256(content).hexdigest()})
    if changed_paths is not None:
        summary.update(changed=bool(entries), changed_files=entries)
    else:
        summary["file_manifest"] = entries
    return summary


def project_source(project, *, include_files=False, include_all_files=False, file_paths=None):
    summary = source_summary(project)
    files = project["files"]
    if file_paths is not None:
        for path in file_paths:
            if path not in files:
                raise LookupError(f"Project source file not found: {path}")
        summary["files"] = {path: files[path] for path in file_paths}
    elif include_all_files:
        summary = {**project, **summary}
    elif include_files:
        shared = SHARED_SOURCE_PATHS
        if files.get("server.py", "").startswith(RUNTIME_HEADER):
            shared = shared | {"server.py"}
        summary = {**project, **summary, "files": {path: text for path, text in files.items() if path not in shared}}
    sent = summary.get("files", {})
    summary["omitted_files"] = [entry for entry in summary["file_manifest"] if entry["path"] not in sent]
    return summary


def turn_source(project, path):
    files = project["files"]
    if not (path.startswith("pages/") and path.endswith(".html") and path in files):
        raise LookupError("Preview source page not found")
    content = files[path]
    size = len(content.encode("utf-8"))
    return {"id": project["id"], "path": path, "revision": project["selected_revision"],
            "bytes": size, **({"source": content} if size <= TURN_SOURCE_LIMIT else {})}


def render_summary(render):
    keys = ("id", "url", "widths", "files", "app_project", "capture_truncation")
    summary = {key: render[key] for key in keys if key in render}
    lint = render["lint"]
    findings = lint["findings"]
    summary["lint"] = {
        "score": lint["score"],
        "count": len(findings),
        "counts": lint["counts"],
        "findings": [
            {key: finding[key] for key in ("check_id", "tier", "severity", "title", "detail", "fix") if key in finding}
            for finding in findings if finding.get("tier") in ("floor", "reflex")
        ],
    }
    if "error" in render["metrics"]:
        summary["error"] = render["metrics"]["error"]
        summary["hint"] = render["metrics"].get("hint")
    return summary

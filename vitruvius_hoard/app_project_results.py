"""Compact application receipts for agent tools."""

from hashlib import sha256

from .app_source_map import BOOKING_PUBLIC_PAGE
from .app_template_markers import unknown_markers
from .transfer_assistant import ASSET_ROOT, ASSETS, FORM_ROOT, FORM_ASSETS


PREVIEW_INLINE_LIMIT_BYTES = 65_536
SHARED_SOURCE_PATHS = {"Dockerfile", "LICENSE", *(ASSET_ROOT + name for name in ASSETS),
                       *(FORM_ROOT + name for name in FORM_ASSETS)}
RUNTIME_HEADER = '"""Standalone application runtime, copied into exported projects.'


def source_summary(project, *, changed_paths=None):
    keys = ("id", "name", "template", "revision", "selected_revision", "updated_ts", "source_sha256",
            "preview", "preview_warning", "undo", "quotes_normalized")
    summary = {key: project[key] for key in keys if key in project}
    files = project["files"]
    markers = unknown_markers(files)
    if markers:
        # The runtime serves these literally. A marker for a [segment] page is {{param_<segment>}}.
        summary["unknown_markers"] = markers[:12]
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
    if file_paths is None or len(file_paths) == 1:
        from .canvas_palette import palette_options, palette_source
        source = palette_source(files)
        if source and file_paths is None:
            summary["palette_file"] = source[0]
        elif source and file_paths == [source[0]]:
            summary["palette"] = palette_options(project, source, patches=True)
    sent = summary.get("files", {})
    summary["omitted_files"] = [entry for entry in summary["file_manifest"] if entry["path"] not in sent]
    return summary


def turn_source(project, path):
    files = project["files"]
    if path not in files or not (path == BOOKING_PUBLIC_PAGE or (path.startswith("pages/") and path.endswith(".html"))):
        raise LookupError("Preview source page not found")
    content = files[path]
    size = len(content.encode("utf-8"))
    return {"id": project["id"], "path": path, "revision": project["selected_revision"], "bytes": size,
            "file_manifest": source_summary(project)["file_manifest"],
            **({"source": content} if size <= PREVIEW_INLINE_LIMIT_BYTES else {})}


def layout_report(render):
    """Keep the geometry and actionable targets, without sending the DOM snapshot to the canvas."""
    revision = render["app_project"]["revision"]
    layouts = render.get("_probe", {}).get("layout", {})
    rows = []
    for width in render.get("widths", []):
        data = layouts.get(str(width), {})
        if data.get("error") or data.get("width") != width or "overflow_px" not in data:
            rows.append({"width": width, "error": data.get("error") or "measurement_unavailable"})
            continue
        issues = []

        def issue(kind, label, text, target, **evidence):
            item = {"kind": kind, "element": label[:100], "text": text[:60], **evidence}
            if target:
                item["target"] = {**target, "revision": revision}
            issues.append(item)

        for message in data.get("script_errors", []):
            issue("script", "JavaScript", message, None)
        if data["overflow_px"] > 2:
            for entry in data["overflowing"]:
                issue("overflow", entry["el"], entry["text"], entry.get("target"), px=entry["by"])
                parent = entry.get("container")
                if parent:
                    issues[-1]["container"] = {"element": parent["el"][:100],
                                                "target": {**parent["target"], "revision": revision}}
            if not data["overflowing"]:
                issue("overflow", "document", "", None, px=data["overflow_px"])
        for entry in data["clipped"]:
            if not entry["intended"]:
                issue("clip", entry["el"], entry["text"], entry.get("target"),
                      px=max(0, entry["hidden_px"]), axis=entry["axis"])
        for entry in data["overlaps"]:
            other = {"element": entry["b"][:100], "text": entry["b_text"]}
            if entry.get("b_target"):
                other["target"] = {**entry["b_target"], "revision": revision}
            issue("overlap", entry["a"], entry["a_text"], entry.get("a_target"), other=other, share=entry["share"])
        rows.append({"width": width, "page": data.get("page"), "overflow_px": data["overflow_px"], "issues": issues})
    if any("contrast" in data for data in layouts.values()):
        from .canvas_contrast import add_contrast
        add_contrast(rows, layouts, revision)
    if any("headings" in data for data in layouts.values()):
        from .canvas_type import add_headings
        add_headings(rows, layouts, revision)
    return rows


def compare_loads(root, first, second):
    """Report differences in actual pixels. A cropped or missing width cannot pass."""
    from .render_changes import compare_captures

    checks = []
    for width in second["widths"]:
        diff = compare_captures(root, first, second, width)
        if diff.get("error"):
            checks.append({"viewport_width": width, "state": "unavailable", "error": diff["error"]})
            continue
        state = ("partial" if diff["partial"] else "identical" if diff["exact_match"]
                 else "changed" if diff["changed_pixels"] else "below_threshold")
        diff.pop("diff_image")
        checks.append({**diff, "state": state})
    baseline = {"id": first["id"], "files": [
        {"width": item["width"], "truncated": bool(item.get("truncated"))} for item in first["files"]]}
    return {"first": baseline, "checks": checks,
            "identical": bool(checks) and all(item["state"] == "identical" for item in checks)}


def render_summary(render):
    keys = ("id", "url", "widths", "files", "app_project", "capture_truncation", "layout", "repeatability")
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

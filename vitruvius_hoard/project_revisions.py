"""Read and compare saved application source revisions."""

from difflib import unified_diff
import json

from .sites.media import used_media


def create_variant(projects, id, revision, name, *, author):
    source = projects.get(id, revision)
    files = source["files"]
    spec = json.loads(files["project.json"])
    spec["name"] = name
    files = {**files, "project.json": json.dumps(spec, ensure_ascii=False, indent=2) + "\n"}
    made = projects.create_from_files(name, source["template"], files, author=author)
    used_media(files, projects.media_folder(id), projects.media_folder(made["id"]))
    return made


def compare(projects, id, base_revision=None, target_revision=None, path=None):
    target = projects.get(id, target_revision)
    revisions = target["revisions"]
    previous = max(0, revisions.index(target["selected_revision"]) - 1)
    base = projects.get(id, base_revision or revisions[previous])
    before, after = base["files"], target["files"]
    changes = []
    for name in sorted(before.keys() | after.keys()):
        old, new = before.get(name), after.get(name)
        if old == new:
            continue
        status = "added" if old is None else "removed" if new is None else "modified"
        changes.append({"path": name, "status": status})
    diff = None
    if path is not None:
        old, new = before.get(path), after.get(path)
        if old is None and new is None:
            raise LookupError("File not found in either revision")
        lines = unified_diff(
            [] if old is None else old.splitlines(keepends=True),
            [] if new is None else new.splitlines(keepends=True),
            fromfile="/dev/null" if old is None else f"a/{path}",
            tofile="/dev/null" if new is None else f"b/{path}",
        )
        diff = []
        for line in lines:
            diff.append(line.removesuffix("\n"))
            if not line.endswith("\n"):
                diff.append(r"\ No newline at end of file")
    return {
        "id": id, "name": target["name"], "revisions": revisions,
        "base_revision": base["selected_revision"], "target_revision": target["selected_revision"],
        "changes": changes, "diff": diff,
    }

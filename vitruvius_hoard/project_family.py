"""Link a design application and its shared workspace."""

from .hoard_link import family
from .hoard_link.atomic import read_json, write_json_atomic


def _receipt(projects, id):
    return projects._directory(id) / "shared-workspace.json"


def _public(receipt):
    return {key: receipt[key] for key in ("uri", "title", "linked") if key in receipt}


def shared_workspace(projects, id):
    with projects.lock:
        receipt = read_json(_receipt(projects, id)) or {}
    return _public(receipt)


def link_shared_workspace(projects, id):
    with projects.lock:
        path = _receipt(projects, id)
        receipt = read_json(path)
        if not receipt:
            project = projects.get(id)
            receipt = {"request": {
                "name": project["name"], "owner": "vitruvius", "request_id": f"vitruvius-workspace-{id}",
            }}
            write_json_atomic(path, receipt)
    if receipt.get("linked"):
        return {"ok": True, **_public(receipt)}

    if "uri" not in receipt:
        created = family.call("atlas", "atlas_project_create", receipt["request"], timeout=8)
        project = (created.get("result") or {}).get("project") or {}
        if not created.get("ok") or not project.get("id"):
            return {"ok": False}
        receipt.update({"uri": f"hoard://atlas/project/{project['id']}", "title": project["name"], "linked": False})
        with projects.lock:
            current = read_json(_receipt(projects, id))
            if current.get("linked"):
                return {"ok": True, **_public(current)}
            write_json_atomic(path, receipt)

    atlas_id = receipt["uri"].rsplit("/", 1)[-1]
    result = family.call("atlas", "atlas_family_reference_save", {
        "project_id": atlas_id, "uri": f"hoard://vitruvius/project/{id}", "title": receipt["request"]["name"],
    }, timeout=8)
    if result.get("ok") and (result.get("result") or {}).get("ok", True):
        receipt["linked"] = True
        with projects.lock:
            write_json_atomic(_receipt(projects, id), receipt)
    return {"ok": bool(receipt["linked"]), **_public(receipt)}

"""Work with records in the central memory through the family client."""

import hashlib
import json

from .hoard_link import fam_know


def publish_project(projects, id: str) -> dict:
    project = projects.get(id)
    spec = json.loads(project["files"]["project.json"])
    uri = f"hoard://vitruvius/project/{project['id']}"
    item = {
        "uri": uri,
        "kind": "project",
        "title": project["name"],
        "text": "\n".join(dict.fromkeys(filter(None, (spec.get("description"), spec.get("description_es"))))),
        "by_app": "vitruvius",
    }
    return publish_card(item, project["revision"])


def publish_card(item: dict, revision: int | str) -> dict:
    # Reverting text in a later revision must replace an intervening publication.
    encoded = json.dumps([revision, item], sort_keys=True, ensure_ascii=False).encode("utf-8")
    key = hashlib.sha256(encoded).hexdigest()
    result = fam_know.remember(item, idempotency_key=f"vitruvius-{item['kind']}-" + key, timeout_s=5)
    return {"ok": bool(result.get("ok")), "queued": bool(result.get("queued")), "uri": item["uri"]}


def search(query: str) -> dict:
    response = fam_know.recall(query, limit=12, timeout_s=5)
    if not response.get("ok"):
        return {"ok": False, "kind": response.get("kind")}
    result = response.get("result")
    hits = result.get("hits", []) if isinstance(result, dict) else result or []
    items = []
    for hit in hits:
        uri = hit.get("uri") or ""
        if not uri.startswith("hoard://"):
            continue
        items.append({
            "uri": uri,
            "title": hit.get("title"),
            "app": uri.split("/")[2],
            "snippet": hit.get("snippet"),
            "locator": hit.get("locator"),
        })
    return {"ok": True, "items": items, "cached": bool(response.get("cached"))}

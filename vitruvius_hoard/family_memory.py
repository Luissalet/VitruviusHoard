"""Work with records in the central memory through the family client."""

from .hoard_link import fam_know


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

"""The faults of an application's screen, fixed one by one as proposals on its canvas.

A look check measures the page, ``repair.plan`` says which line writes each value, and here every edit goes through the ordinary project
update into one proposal: each change carries the measure that asks for it and the person keeps or discards it on the element."""

from __future__ import annotations

import re
from typing import Any, Iterable, Optional

from ..app_proposals import project_uri
from ..proposal_cuts import tree
from . import repair, service
from .check import limits

AGENT = "Vitruvius"


def _path(files: dict[str, str], address: str) -> Optional[str]:
    name = re.sub(r"^https?://[^/]+", "", address or "").split("?")[0].lstrip("/")
    return name if name in files else next((f for f in files if name and f.endswith("/" + name)), None)


def _sheet(files: dict[str, str]) -> Optional[str]:
    """Where a new rule goes: the last stylesheet of the page that is the project's own."""
    linked = [_path(files, h) for h in re.findall(r"""<link\b[^>]*href=["']([^"']+\.css)[^"']*["']""", files.get("layout.html", ""))]
    own = [p for p in linked if p and not re.search(r"hoard-theme|blocks\.css|canvas", p)]
    return own[-1] if own else next((p for p in linked if p), None) or next((f for f in files if f.endswith(".css")), None)


def _styles(source: str) -> list[tuple[int, int]]:
    return [(m.start(1), m.end(1)) for m in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", source, re.S | re.I)]


def _html(files: dict[str, str]) -> list[str]:
    return sorted((f for f in files if f.endswith(".html")), key=lambda f: (f == "layout.html", f != "pages/index.html", f))


def _element(source: str, text: str) -> Optional[Any]:
    """The one element whose whole text is ``text``."""
    wanted, found = re.sub(r"\s+", " ", text).strip(), []

    def look(piece: Any) -> None:
        for item in piece.items:
            if not item.name:
                continue
            inside = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", source[item.open_end:item.end].rsplit("</", 1)[0])).strip()
            if inside == wanted:
                found.append(item)
            else:
                look(item)
    look(tree(source))
    return found[0] if len(found) == 1 else None


def write(files: dict[str, str], change: dict[str, Any]) -> dict[str, str]:
    """The files one planned change rewrites; empty when its place is not in the project's source."""
    kind = change["kind"]
    if kind in ("css", "new"):
        name = _path(files, change["file"]) if change.get("file") not in ("", "<style>", None) else None
        if kind == "new" or name:
            name = name or _sheet(files)
            out = repair.edit(files[name], change) if name else None
            return {name: out} if name and out and out != files[name] else {}
        for name in _html(files):
            for start, end in _styles(files[name]):
                out = repair.edit(files[name][start:end], change)
                if out and out != files[name][start:end]:
                    return {name: files[name][:start] + out + files[name][end:]}
        return {}
    if kind == "inline":
        old = ";".join(f"{k}:{v}" for k, v in change["was"].items())
        for name in _html(files):
            for m in re.finditer(r"""\sstyle=(["'])(.*?)\1""", files[name], re.S):
                body = m.group(2)
                if all(re.sub(r"\s", "", v) in re.sub(r"\s", "", body) for v in change["was"].values()) and old:
                    return {name: files[name][:m.start(2)] + repair.write(body, change["set"]) + files[name][m.end(2):]}
        return {}
    if kind == "text":
        for name in _html(files):
            if files[name].count(change["text"]) == 1:
                return {name: files[name].replace(change["text"], change["new"])}
        return {}
    if kind == "remove":
        for name in _html(files):
            piece = _element(files[name], change["text"])
            if piece is not None:
                return {name: files[name][:piece.start].rstrip(" \t") + files[name][piece.end:].lstrip("\n")}
    return {}


def because(change: dict[str, Any]) -> str:
    return "; ".join(f"{w['title']}: {w['measured']}" if w["measured"] else w["title"] for w in change["why"][:4])


def mend(svc: Any, proposals: Any, project_id: str, *, page: str = "/", widths: Optional[list[int]] = None, schemes: Optional[list[str]] = None, rules: Iterable[str] = (),
         look_id: Optional[str] = None, apply: bool = False, lang: str = "es", session: str = "", profile: Optional[str] = None) -> dict[str, Any]:
    """Measure one page of a project and leave its fixes waiting on the canvas (or write them at once with ``apply``)."""
    project = svc.app_projects.get(project_id)
    files = dict(project["files"])
    worn = "hoard-theme.css" in files.get("layout.html", "")
    profile = profile or ("hoard" if worn else "app")
    rep = service.get(svc, look_id, lang) if look_id else None
    if rep is None:
        rep = service.run(svc, project_id=project_id, page=page, widths=widths, schemes=schemes, profile=profile, lang=lang)
    plan = repair.plan(rep, limits({"profile": rep.get("profile") or profile}), rules)
    title = "Arreglos de aspecto" if lang == "es" else "Look fixes"
    pid, done, left, seen = None, [], [], project["revision"]
    for change in plan:
        new = write(files, change)
        if not new:
            left.append(change)
            continue
        arguments = {"id": project_id, "expected_revision": seen, "files": new, "lang": lang}
        if apply:
            saved = svc.app_projects.update(project_id, new, seen, author={"kind": "agent", "name": AGENT}, lang=lang)
            seen = saved["revision"]
        else:
            if pid is None:
                pid = proposals.open(project_uri(project_id), title, title=project["name"], agent=AGENT, session=session, bind=False)["id"]
            out = proposals.plan("app_project_update", arguments, write=True, agent=AGENT, session=session, mode="propose", proposal=pid, reason=because(change))()
            if not (out.get("proposal") or {}).get("changes"):
                left.append(change)
                continue
        files.update(new)
        done.append({"why": because(change), "file": next(iter(new)), "selector": change.get("selector") or change.get("sel") or "", "set": change.get("set") or {}, "text": change.get("text"), "new": change.get("new")})
    if pid:
        counted = len(done)
        proposals.ready(pid, (f"{counted} {'arreglo medido' if counted == 1 else 'arreglos medidos'} en {page}" if lang == "es" else f"{counted} measured {'fix' if counted == 1 else 'fixes'} on {page}"))
    handled = {w["rule"] for c in plan if c not in left for w in c["why"]}
    return {
        "id": project_id, "look": rep["id"], "score": rep["score"], "verdict_text": rep["verdict_text"], "proposal": pid, "applied": bool(apply and done), "changes": done,
        "by_hand": [{"rule": f["rule"], "title": f["title"], "fix": f["fix"], "count": f["count"], "sites": [{"sel": s["sel"], "measured": s["measured"]} for s in f["sites"][:3]]} for f in rep["findings"] if f["rule"] not in handled],
        "revision": svc.app_projects.get(project_id)["revision"], "ui": f"/design/#/canvas/{project_id}", "report": rep["ui"],
    }

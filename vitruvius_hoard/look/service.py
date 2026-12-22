"""Look checks kept by the app: ``data/looks/<id>/report.json`` with the plain and the marked captures beside it."""

from __future__ import annotations

import json
import re
import shutil
import time
import uuid
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, urlparse

from .. import i18n
from .check import RULES, WORDS, look_at_picture, measured

LOOPBACK = {"127.0.0.1", "localhost", "::1"}
KEEP = 60
FAMILY = "family.json"
PICTURES = {".png", ".jpg", ".jpeg", ".webp"}


def _root(svc) -> Path:
    d = Path(svc.config.data_dir) / "looks"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _held(root: Path) -> set[str]:
    """The reports the review of the family still names; they do not count towards the ones that are kept."""
    try:
        apps = json.loads((root / FAMILY).read_text(encoding="utf-8"))["apps"].values()
    except (OSError, ValueError, KeyError, TypeError):
        return set()
    return {r.get("id") for a in apps for r in [*(a.get("looks") or []), a.get("before") or {}]}


def _trim(root: Path) -> None:
    held = _held(root)
    for old in sorted((p for p in root.iterdir() if p.is_dir() and p.name not in held), key=lambda p: p.stat().st_mtime, reverse=True)[KEEP:]:
        shutil.rmtree(old, ignore_errors=True)


def _target(svc, url, html, path, render_id, project_id, page) -> tuple[Optional[str], Optional[str], str]:
    """(target, html, title) of what was asked for."""
    if project_id:
        project = svc.app_projects.get(project_id)
        _, address = svc.app_projects.preview_runtime(project_id, project["selected_revision"])
        return address.rstrip("/") + ("/" + (page or "/").lstrip("/")), None, project["name"]
    if render_id:
        render = svc.get_render(render_id)
        if render is None:
            raise LookupError(f"Unknown render '{render_id}'.")
        _, source = svc._render_lint_inputs(render)
        if source:
            return None, source, render.get("title") or render_id
        if render.get("url"):
            return render["url"], None, render.get("title") or render["url"]
        files = render.get("files") or []
        if not files:
            raise ValueError("The render has no page and no capture to look at.")
        return files[-1]["path"], None, render.get("title") or render_id
    if path:
        p = Path(path).expanduser()
        if not p.is_file():
            raise LookupError(f"No such file: {path}")
        return str(p), None, p.name
    if url:
        return url, None, url
    if html:
        found = re.search(r"(?is)<title[^>]*>(.*?)</title>", html)
        return None, html, (found.group(1).strip() if found else "") or "HTML"
    raise ValueError("Give a url, html, path (page or picture), render_id or project_id.")


def run(svc, *, url: Optional[str] = None, html: Optional[str] = None, path: Optional[str] = None, render_id: Optional[str] = None,
        project_id: Optional[str] = None, page: str = "/",
        widths: Optional[list[int]] = None, schemes: Optional[list[str]] = None, click: Optional[list[str]] = None, root: Optional[str] = None,
        ignore: str = "", skip: Optional[list[str]] = None, press: bool = False, profile: Optional[str] = None, wait_ms: int = 900, title: str = "", lang: Optional[str] = None) -> dict[str, Any]:
    lang = i18n.norm_lang(lang)
    opened = bool(project_id) and svc.app_projects.status(project_id)["state"] != "running"
    target, source, name = _target(svc, url, html, path, render_id, project_id, page)
    if not profile:  # the family's apps answer to the family theme; what is made here, or found outside, to its own
        profile = "hoard" if target and not project_id and urlparse(target).hostname in LOOPBACK else "app" if project_id else "page"
    look_id = uuid.uuid4().hex[:12]
    folder = _root(svc) / look_id
    folder.mkdir()
    t0 = time.monotonic()
    try:
        picture = target and Path(target).suffix.lower() in PICTURES and not re.match(r"^[a-z]+://", target)
        if picture:
            shutil.copyfile(target, folder / ("picture" + Path(target).suffix.lower()))
            out = look_at_picture(folder / ("picture" + Path(target).suffix.lower()), lang)
        else:
            local = source is not None or urlparse(target or "").hostname in LOOPBACK or not re.match(r"^https?://", target or "")
            if not local:
                svc.check_url(target)
            worker = svc.app_browser if local else svc.browser
            out = worker.look(target=target or "", html=source, widths=sorted({int(w) for w in widths or (1440, 390)}, reverse=True), schemes=schemes or ["dark"],
                              click=click or [], root=root, ignore=ignore, skip=skip or [], press=press, wait=wait_ms, out=folder, lang=lang,
                              limits_={"profile": profile})
        if out.get("error"):
            raise ValueError(f"{out['error']}" + (f" ({out['hint']})" if out.get("hint") else ""))
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    finally:
        if opened and not svc.app_projects.canvas.has_preview(project_id):       # nobody else is looking at it
            svc.app_projects.stop(project_id)
    out.update(id=look_id, profile=profile, title=title or name, source=name if source is not None else (target or name), lang=lang, created_ts=time.time(), ms=round((time.monotonic() - t0) * 1000))
    for s in out["screens"]:
        for key in ("shot", "marks"):
            if s.get(key):
                s[key] = Path(s[key]).name
    (folder / "report.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    _trim(_root(svc))
    try:
        svc._emit_event("vitruvius.look.done", {"look_id": look_id, "score": out["score"], "verdict": out["verdict"], "faults": out["faults"]})
    except Exception:  # noqa: BLE001 — the report is already kept
        pass
    return public(svc, out)


def public(svc, rep: dict[str, Any], lang: Optional[str] = None) -> dict[str, Any]:
    """The report with addresses and absolute paths for its captures, in the language asked for."""
    lang = i18n.norm_lang(lang or rep.get("lang"))
    folder = _root(svc) / rep["id"]
    rep = json.loads(json.dumps(rep))
    for s in rep["screens"]:
        s["files"] = {k: {"name": s[k], "url": f"/design/api/look/{rep['id']}/{quote(s[k])}", "path": str(folder / s[k])} for k in ("shot", "marks") if s.get(k)}
    title, fix = (2, 3) if lang == "es" else (4, 5)
    for f in rep["findings"]:
        f["title"], f["fix"] = RULES[f["rule"]][title], RULES[f["rule"]][fix]
        for site in f["sites"]:
            site["measured"] = measured(f["rule"], site.get("got") or {}, lang)
    for edit in rep.get("fixes") or []:
        for why in edit["why"]:
            why["title"], why["measured"] = RULES[why["rule"]][title], measured(why["rule"], why.pop("got", None) or {}, lang)
    rep["lang"], rep["verdict_text"], rep["ui"] = lang, WORDS[lang][rep["verdict"]], f"/design/#/critique/look-{rep['id']}"
    return rep


def get(svc, look_id: str, lang: Optional[str] = None) -> Optional[dict[str, Any]]:
    if not re.fullmatch(r"[0-9a-f]{12}", look_id or ""):
        return None
    path = _root(svc) / look_id / "report.json"
    return public(svc, json.loads(path.read_text(encoding="utf-8")), lang) if path.is_file() else None


def latest(svc, limit: int = 20, source: Optional[str] = None) -> list[dict[str, Any]]:
    rows, held = [], _held(_root(svc))
    for p in sorted(_root(svc).glob("*/report.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if source and source not in (r.get("source"), r.get("title")):
            continue
        rows.append({k: r.get(k) for k in ("id", "title", "source", "verdict", "score", "faults", "checks", "created_ts")} | {"family": r.get("id") in held})
        if len(rows) >= limit:
            break
    return rows


def file(svc, look_id: str, name: str) -> Optional[Path]:
    if not re.fullmatch(r"[0-9a-f]{12}", look_id or "") or not re.fullmatch(r"[\w-]+\.(jpg|jpeg|png|webp)", name or ""):
        return None
    p = _root(svc) / look_id / name
    return p if p.is_file() else None

"""The whole family at once: each application the Hub lists, opened like a person would, measured and kept with its picture.

What the last review of each one said lives in ``data/looks/family.json``; the reports it names are kept like any other look check.
"""

from __future__ import annotations

import json
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Iterable, Optional

from ..hoard_link.atomic import replace_with_retry
from .. import i18n
from ..hoard_link import family as link
from . import service
from .check import LEVELS, RULES

_LOCK = threading.Lock()
_JOBS: dict[str, dict[str, Any]] = {}
CLOSED = {"es": "El Hub no contesta", "en": "The Hub does not answer"}
NONE_OPEN = {"es": "Ninguna de esas aplicaciones está abierta", "en": "None of those applications is open"}
NOT_THERE = {"es": "El Hub no tiene ninguna de esas aplicaciones", "en": "The Hub has none of those applications"}


def _job(svc) -> dict[str, Any]:
    return _JOBS.setdefault(str(svc.config.data_dir), {"running": False, "stop": False, "done": 0, "total": 0, "current": "", "error": ""})


def kept(svc) -> dict[str, dict[str, Any]]:
    """The last review of each application, by its id."""
    try:
        return json.loads((service._root(svc) / service.FAMILY).read_text(encoding="utf-8"))["apps"]
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def _keep(svc, row: dict[str, Any]) -> None:
    path = service._root(svc) / service.FAMILY
    with _LOCK:
        apps = kept(svc)
        apps[row["id"]] = row
        fresh = path.with_suffix(".tmp")
        fresh.write_text(json.dumps({"apps": apps}, ensure_ascii=False), encoding="utf-8")
        replace_with_retry(fresh, path)


def listed() -> Optional[list[dict[str, Any]]]:
    """The applications of the Hub with a page of their own, or None when it does not answer."""
    status, body = link.fetch(link._hub() + "/api/apps", timeout=4, headers=link._headers())
    if status != 200 or not isinstance(body, dict) or not isinstance(body.get("apps"), list):
        return None
    return [{"id": a["id"], "name": a.get("name") or a["id"], "url": a["url"], "open": a.get("state") == "running"} for a in body["apps"]
            if isinstance(a, dict) and a.get("id") and not a.get("alias_of") and re.match(r"^https?://", str(a.get("url") or ""))]


def _open(app: str) -> str:
    """Ask the Hub to open an application that is closed. Returns why it could not, or nothing."""
    status, body = link._post(f"/api/apps/{app}/start", {"wait": True}, 90.0)
    if status == 200 and isinstance(body, dict) and body.get("ok"):
        return ""
    return str((body or {}).get("error") if isinstance(body, dict) else "")[:300] or f"HTTP {status}"


def _place(sel: str) -> str:
    """The piece a selector points at, without what is only of that page: ``section#x-12 button.h-btn`` is ``button.h-btn``."""
    last = (sel or "").split(" ")[-1]
    return re.sub(r"#[\w.:-]+", "", last) or last


def _brief(rep: dict[str, Any], title: str) -> dict[str, Any]:
    return {"id": rep["id"], "title": title, "score": rep["score"], "faults": rep["faults"], "checks": rep["checks"]}


def review(svc, app: dict[str, Any], *, sections: int = 0, schemes: Optional[list[str]] = None, widths: Optional[list[int]] = None, lang: str = "es",
           stop=lambda: False) -> dict[str, Any]:
    """Look at one application, and at up to ``sections`` of the pages its menu leads to."""
    before = kept(svc).get(app["id"]) or {}
    if not app.get("open", True):
        refused = _open(app["id"])
        if refused:
            row = {**{k: app[k] for k in ("id", "name", "url")}, "looks": [], "created_ts": time.time(), **before, "error": refused}
            _keep(svc, row)
            return row
    row = {**{k: app[k] for k in ("id", "name", "url")}, "looks": [], "marks": [], "error": "", "created_ts": time.time()}
    marks: dict[tuple[str, str], dict[str, Any]] = {}

    def add(rep: dict[str, Any], title: str) -> None:
        row["looks"].append(_brief(rep, title))
        for f in rep["findings"]:
            for site in f["sites"]:
                m = marks.setdefault((f["rule"], _place(site["sel"])), {"rule": f["rule"], "sel": _place(site["sel"]), "count": 0, "measured": site.get("measured") or ""})
                m["count"] += 1

    try:
        first = service.run(svc, url=app["url"], title=app["name"], schemes=schemes, widths=widths, lang=lang)
        add(first, "")
        for part in (first.get("sections") or [])[:sections]:
            if stop():
                break
            try:  # a section reached with a button is measured where the button is in sight
                add(service.run(svc, url=part.get("url") or app["url"], click=[part["click"]] if part.get("click") else None, title=f"{app['name']}, {part['title']}",
                                schemes=schemes, widths=[max(widths or [1440])] if part.get("click") else widths, lang=lang), part["title"])
            except (ValueError, LookupError) as error:
                row["looks"].append({"id": "", "title": part["title"], "error": str(error)[:300]})
    except (ValueError, LookupError) as error:
        row["error"] = str(error)[:300]
    good = [r for r in row["looks"] if r["id"]]
    if good:
        row.update(score=max(r["score"] for r in good), faults=sum(r["faults"] for r in good), checks=sum(r["checks"] for r in good),
                   marks=sorted(marks.values(), key=lambda m: (LEVELS[RULES[m["rule"]][0]], -m["count"]))[:80])
        if before.get("looks") and before.get("score") is not None:
            row["before"] = {"score": before["score"], "created_ts": before["created_ts"], "id": next((r["id"] for r in before["looks"] if r["id"]), "")}
    elif before.get("looks"):
        row = {**before, "error": row["error"]}
    _keep(svc, row)
    still = service._held(service._root(svc))
    for old in {r["id"] for r in before.get("looks") or [] if r.get("id")} | {(before.get("before") or {}).get("id")}:
        if old and old not in still:  # what this review leaves behind
            shutil.rmtree(service._root(svc) / old, ignore_errors=True)
    return row


def start(svc, apps: Optional[Iterable[str]] = None, *, sections: int = 0, schemes: Optional[list[str]] = None, widths: Optional[list[int]] = None,
          lang: Optional[str] = None) -> dict[str, Any]:
    """Review those applications in the background; ``status`` tells how it goes. With none named, every open one; one that is named and closed is opened first."""
    lang = i18n.norm_lang(lang)
    found = listed()
    if found is None:
        raise ValueError(CLOSED[lang])
    wanted = {str(a).casefold() for a in apps or []}
    chosen = [a for a in found if (a["id"].casefold() in wanted or a["name"].casefold() in wanted if wanted else a["open"])]
    if not chosen:
        raise ValueError((NOT_THERE if wanted else NONE_OPEN)[lang])
    job = _job(svc)
    with _LOCK:
        if job["running"]:
            return status(svc, lang)
        job.update(running=True, stop=False, done=0, total=len(chosen), current=chosen[0]["name"], error="")

    def work() -> None:
        try:
            for app in chosen:
                if job["stop"]:
                    break
                job["current"] = app["name"]
                review(svc, app, sections=sections, schemes=schemes, widths=widths, lang=lang, stop=lambda: job["stop"])
                job["done"] += 1
            told = status(svc, lang)
            svc._emit_event("vitruvius.look.family", {"apps": job["done"], "with_faults": sum(1 for a in told["apps"] if a.get("faults")), "repeated": len(told["repeated"])})
        except Exception as error:  # noqa: BLE001 — what was measured is kept; the screen shows why it stopped
            job["error"] = str(error)[:300]
        finally:
            job.update(running=False, current="")

    threading.Thread(target=work, name="look-family", daemon=True).start()
    return status(svc, lang)


def stop(svc, lang: Optional[str] = None) -> dict[str, Any]:
    _job(svc)["stop"] = True
    return status(svc, lang)


def repeated(rows: Iterable[dict[str, Any]], lang: str) -> list[dict[str, Any]]:
    """The same fault on the same piece in two applications or more: it belongs to what they share, and one change mends them all."""
    title, fix = (2, 3) if lang == "es" else (4, 5)
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        for m in row.get("marks") or []:
            if m["rule"] not in RULES or not re.search(r"[.#\[]", m["sel"]):  # a bare tag says nothing about who wrote it
                continue
            one = seen.setdefault((m["rule"], m["sel"]), {"rule": m["rule"], "level": RULES[m["rule"]][0], "title": RULES[m["rule"]][title], "fix": RULES[m["rule"]][fix],
                                                          "sel": m["sel"], "measured": m["measured"], "apps": [], "count": 0})
            one["apps"].append(row["id"])
            one["count"] += m["count"]
    return sorted((r for r in seen.values() if len(r["apps"]) > 1), key=lambda r: (LEVELS[r["level"]], -len(r["apps"]), -r["count"]))[:60]


def status(svc, lang: Optional[str] = None) -> dict[str, Any]:
    """Each application with its last review, how the running one goes, and the faults that repeat."""
    lang = i18n.norm_lang(lang)
    found, rows = listed(), kept(svc)
    apps = []
    for app in found or []:
        apps.append({**{k: v for k, v in (rows.pop(app["id"], None) or {}).items() if k != "marks"}, **app})
    apps += [{**{k: v for k, v in r.items() if k != "marks"}, "open": False} for r in rows.values()]
    for a in apps:
        first = next((r["id"] for r in a.get("looks") or [] if r.get("id")), "")
        if first:
            a["shot"] = _shot(svc, first)
            a["ui"] = f"/design/#/critique/look-{first}"
    apps.sort(key=lambda a: (a.get("score") is None, not a["open"], -(a.get("score") or 0), a["name"].casefold()))
    job = {k: v for k, v in _job(svc).items() if k != "stop"}
    return {**job, "hub": found is not None, "apps": apps, "repeated": repeated(kept(svc).values(), lang), "lang": lang}


def _shot(svc, look_id: str) -> str:
    """The address of the widest capture of a look check."""
    shots = [p.name for p in (Path(service._root(svc)) / look_id).glob("*.jpg") if not p.stem.endswith("-marks")]
    wide = max(shots, key=lambda n: int((re.findall(r"\d+", n) or [0])[0]), default="")
    return f"/design/api/look/{look_id}/{wide}" if wide else ""

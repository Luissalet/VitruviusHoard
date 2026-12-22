"""Legacy-pattern review across the family: every Hoard repository next to this one (and Faustus) scanned with the same rules.

The last report is kept in ``data/webguide/family-scan.json`` so the craft library page and the agents read it without
scanning again. Product code only: dependencies, builds, tests and hashed bundles are left out.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from pathlib import Path

from ..config import REPO_ROOT
from . import legacy

REPORT = REPO_ROOT / "data" / "webguide" / "family-scan.json"
SKIP = legacy.SKIP_DIRS | {"tests", "test", "__tests__", "e2e", "fixtures", "docs", "inspiration", "tmp", "out", "release",
                           "target", "android", "ios", "Pods", "playwright-report", "storybook-static", "third_party_notices"}
HASHED = re.compile(r"[-.][A-Za-z0-9_-]{8,}\.(?:js|css|mjs)$")  # vite/webpack output such as index-3fA9c1b2.js


def _identity(path: Path) -> str:
    """The application a folder holds: the id of its manifest, or the repository it was cloned from, or its own name."""
    try:
        return str(json.loads((path / "faustus-plugin.json").read_text(encoding="utf-8"))["id"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    try:
        url = re.search(r"^\s*url\s*=\s*(\S+)", (path / ".git" / "config").read_text(encoding="utf-8", errors="replace"), re.M)
    except OSError:
        url = None
    return re.split(r"[/\\:]", url.group(1).rstrip("/"))[-1].removesuffix(".git") if url else path.name


def roots(extra: list[str] | None = None) -> list[dict]:
    """Hoard repositories beside this one, plus Faustus two levels up when it is there. Of several copies of one application, only one."""
    family = REPO_ROOT.parent
    found = []
    for path in sorted(family.iterdir(), key=lambda p: p.name.casefold()):
        if path.is_dir() and not path.name.startswith(".") and ((path / ".git").exists() or any(path.glob("*/.git"))):
            found.append({"app": path.name, "path": str(path)})
    copies: dict[str, list[dict]] = {}
    for row in found:
        copies.setdefault(_identity(Path(row["path"])).casefold(), []).append(row)
    found = [min(rows, key=lambda r: (Path(r["path"]) != REPO_ROOT, not (Path(r["path"]) / ".git").is_dir(), len(r["app"]))) for rows in copies.values()]
    faustus = family.parent.parent / "Faustus"
    if (faustus / ".git").exists():
        found.append({"app": "Faustus", "path": str(faustus)})
    for item in extra or []:
        p = Path(item)
        if p.exists():
            found.append({"app": p.name, "path": str(p)})
    return found


def _files(root: Path, cap: int):
    count = 0
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
        for name in sorted(files):
            if Path(name).suffix.lower() in legacy.KIND_OF_EXT and not legacy.SKIP_NAME.search(name) and not HASHED.search(name):
                yield Path(current) / name
                count += 1
                if count >= cap:
                    return


def scan_app(app: str, path: str, max_files: int = 400) -> dict:
    root = Path(path)
    findings, scanned = [], 0
    for file in _files(root, max_files):
        try:
            if file.stat().st_size > legacy.MAX_BYTES:
                continue
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        scanned += 1
        findings.extend(legacy.scan_text(text, file.relative_to(root).as_posix(), legacy.KIND_OF_EXT[file.suffix.lower()], max_per_rule=2))
    by_rule: dict[str, int] = {}
    for f in findings:
        by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + f["count"]
    top = sorted(findings, key=lambda f: -f["count"])[:30]
    return {"app": app, "path": path, "files_scanned": scanned, "capped": scanned >= max_files, "hits": sum(by_rule.values()),
            "findings": len(findings), "by_rule": dict(sorted(by_rule.items(), key=lambda kv: -kv[1])),
            "top": [{k: f[k] for k in ("rule", "file", "count", "locations", "name_es", "native", "native_es", "keep_when", "cite") if k in f} for f in top]}


_JOB = {"running": False, "done": 0, "total": 0, "current": "", "started": None, "error": None}
_LOCK = threading.Lock()


def scan(apps: list[str] | None = None, max_files: int = 400, extra_roots: list[str] | None = None) -> dict:
    """Scan every family repository (or only ``apps``), save the report and return it."""
    started = time.time()
    wanted = {a.casefold() for a in apps or []}
    targets = [r for r in roots(extra_roots) if not wanted or r["app"].casefold() in wanted]
    _JOB.update(total=len(targets), done=0)
    rows = []
    for r in targets:
        _JOB["current"] = r["app"]
        rows.append(scan_app(r["app"], r["path"], max_files))
        _JOB["done"] += 1
    rows.sort(key=lambda r: (-r["hits"], r["app"].casefold()))
    totals: dict[str, int] = {}
    for r in rows:
        for rule, n in r["by_rule"].items():
            totals[rule] = totals.get(rule, 0) + n
    names = {rule["id"]: rule for rule in legacy.RULES}
    summary = [{"rule": rule, "hits": n, "apps": sum(1 for r in rows if rule in r["by_rule"]), "name_es": names[rule]["name_es"],
                "native": names[rule]["native"], "native_es": names[rule]["native_es"], "keep_when": names[rule]["keep_when"], "cite": legacy.CITE.format(id=names[rule]["guide"])}
               for rule, n in sorted(totals.items(), key=lambda kv: -kv[1])]
    report = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "seconds": round(time.time() - started, 1), "apps": rows, "summary": summary,
              "files_scanned": sum(r["files_scanned"] for r in rows), "hits": sum(totals.values()), "partial": bool(wanted),
              "note": "Candidates, not defects: check keep_when, then read the guide with web_guide_read before changing code."}
    if not wanted:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    return report


def last() -> dict:
    if not REPORT.exists():
        return {"at": None, "apps": [], "summary": [], "note": "No family review yet: run web_legacy_family_scan with action start."}
    return json.loads(REPORT.read_text(encoding="utf-8"))


def status() -> dict:
    """Progress of the background review plus the last saved report."""
    return {"job": dict(_JOB), "report": last()}


def start(max_files: int = 400) -> dict:
    """Review the whole family in the background (about a minute and a half); read progress with status()."""
    with _LOCK:
        if _JOB["running"]:
            return {"started": False, "job": dict(_JOB)}
        _JOB.update(running=True, done=0, total=0, current="", started=time.strftime("%Y-%m-%dT%H:%M:%S"), error=None)

    def run():
        try:
            scan(max_files=max_files)
        except Exception as error:  # keep the message for the page; the previous report stays
            _JOB["error"] = str(error)
        finally:
            _JOB["running"] = False
            _JOB["current"] = ""

    threading.Thread(target=run, name="webguide-family-scan", daemon=True).start()
    return {"started": True, "job": dict(_JOB)}

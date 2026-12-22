"""What the person makes in Vitruvius, for the rest of the family: applications, diagrams, design systems, motion pieces and references.

The kinds, their formats and what the app takes in are declared in ``x-family.materials`` of ``faustus-plugin.json``; here are the three
answers behind them: the list of things, a view of one and the thing itself in a format."""

from __future__ import annotations

import base64
import mimetypes
import re
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

from .hoard_link import fam_materials as fm

APP = "vitruvius"


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _projects(svc: Any, q: Any) -> Iterable[dict[str, Any]]:
    for p in svc.app_projects.list():
        if q.id and p["id"] != q.id:
            continue
        yield fm.thing("project", p["id"], p["name"], updated=p["updated_ts"], created=p.get("created_ts"), revision=p["revision"],
                       summary=_plural(len(p["revisions"]), "versión", "versiones"))


def _diagrams(svc: Any, q: Any) -> Iterable[dict[str, Any]]:
    from .diagrams import document_tools as documents
    for d in documents.store(svc).list():
        if q.id and d["id"] != q.id:
            continue
        yield fm.thing("diagram", d["id"], d.get("title") or _diagram_name(svc, d["id"]), updated=d["created_ts"], revision=str(d["revision"]), summary=f"Revisión {d['revision']}")


def _diagram_name(svc: Any, ident: str) -> str:
    from .diagrams import document_tools as documents
    return documents.name_of(svc, ident) or "Diagrama"


def _systems(svc: Any, q: Any) -> Iterable[dict[str, Any]]:
    rows = [svc.tokens_get(q.id)] if q.id else svc.tokens_list(limit=200)
    for r in rows:
        if r:
            type_ = (r.get("tokens") or {}).get("typography") or {}
            fonts = ", ".join(dict.fromkeys(str(f).split(",")[0].strip("\"' ") for f in (type_.get("heading"), type_.get("body")) if f))
            yield fm.thing("design-system", r["id"], r["name"], updated=r["created_ts"], created=r["created_ts"], summary=fonts)


def _motions(svc: Any, q: Any) -> Iterable[dict[str, Any]]:
    from .motion import MotionStore
    store = MotionStore(svc.config.data_dir)
    stamp = Path(svc.config.data_dir) / "motion.sqlite3"
    changed = stamp.stat().st_mtime if stamp.is_file() else time.time()
    for m in store.list():
        if q.id and m["id"] != q.id:
            continue
        scenes = store.get(m["id"])["composition"].get("scenes") or []
        seconds = sum(float(s.get("duration") or 0) for s in scenes)
        yield fm.thing("motion", m["id"], m["title"], updated=changed, revision=str(m["revision"]), summary=f"{_plural(len(scenes), 'escena', 'escenas')}, {seconds:g} s")


def _references(svc: Any, q: Any) -> Iterable[dict[str, Any]]:
    rows = [svc.reference_get(q.id)] if q.id else svc.reference_page(limit=min(100, q.limit)).get("references", [])
    for r in rows:
        if r:
            yield fm.thing("reference", r["id"], r.get("title") or r.get("url") or "Referencia", updated=r["created_ts"], created=r["created_ts"], summary=(r.get("description") or r.get("note") or "")[:160],
                           formats=["image/webp", *(["link/url"] if str(r.get("url") or "").startswith("http") else [])])


KINDS: dict[str, Callable[[Any, Any], Iterable[dict[str, Any]]]] = {"project": _projects, "diagram": _diagrams, "design-system": _systems, "motion": _motions, "reference": _references}


def _picture(files: Any) -> Optional[Path]:
    for key in ("desktop", "tablet", "mobile", "poster"):
        path = Path(str((files or {}).get(key) or ""))
        if path.name and path.is_file():
            return path
    return None


def page_alone(svc: Any, project_id: str) -> str:
    """The first page of an application as one HTML file: its styles, scripts and images inside."""
    project = svc.app_projects.get(project_id)
    files = project["files"]
    with svc.app_projects.assay_preview(project_id, project["revision"], deadline=time.monotonic() + 20) as url:
        with urllib.request.urlopen(url.rstrip("/") + "/", timeout=15) as answer:  # noqa: S310 — our own runtime on this machine
            html = re.sub(r"""\s+data-v(?:src|gen)=(?:"[^"]*"|'[^']*')""", "", answer.read().decode("utf-8"))

    def own(address: str) -> Optional[str]:
        name = address.split("?")[0].split("#")[0].lstrip("/")
        return files.get(name) if address.startswith("/") else None

    def sheet(match: re.Match[str]) -> str:
        css = own(match.group(1))
        return match.group(0) if css is None or "stylesheet" not in match.group(0) else "<style>\n" + css.replace("</style", "<\\/style") + "\n</style>"

    def script(match: re.Match[str]) -> str:
        code = own(match.group(2))
        if code is None:
            return match.group(0)
        attrs = re.sub(r"\s+(src=[\"'][^\"']*[\"']|defer|async)", "", match.group(1) + match.group(3))
        kind = "" if "type=" in attrs else ' type="module"' if "defer" in match.group(0) else ""
        return f"<script{attrs}{kind}>\n" + code.replace("</script", "<\\/script") + "\n</script>"

    def picture(match: re.Match[str]) -> str:
        body = own(match.group(2))
        if body is None:
            return match.group(0)
        mime = mimetypes.guess_type(match.group(2).split("?")[0])[0] or "application/octet-stream"
        return match.group(1) + f"data:{mime};base64," + base64.b64encode(body.encode("utf-8")).decode() + match.group(3)

    html = re.sub(r"""<link\b[^>]*href=["']([^"']+)["'][^>]*>""", sheet, html)
    html = re.sub(r"""<script\b([^>]*?)\bsrc=["']([^"']+)["']([^>]*)>\s*</script>""", script, html)
    return re.sub(r"""(\bsrc=["']|url\(["']?)(/assets/[^"')]+)(["')])""", picture, html)


def _motion_html(svc: Any, ident: str) -> str:
    from .motion import Composition, MotionStore, page
    return page(Composition.model_validate(MotionStore(svc.config.data_dir).get(ident)["composition"]), at=0)


def install(app: Any, services: Callable[[], Any]) -> Any:
    """The routes of the family for the things of this app."""

    def things(q: Any) -> list[dict[str, Any]]:
        svc, out = services(), []
        for kind, rows in KINDS.items():
            if not q.kinds or kind in q.kinds:
                out += rows(svc, q)
        return out

    def preview(ref: Any) -> Optional[list[dict[str, Any]]]:
        svc = services()
        if ref.kind == "project":
            project = svc.app_projects.get(ref.id)
            cover, current = svc.covers.get(ref.id, project["revision"])
            if cover is None:
                cover = svc.covers.make(ref.id, project["revision"])
            pages = sorted(re.sub(r"^pages/|\.html$", "", n) for n in project["files"] if n.startswith("pages/"))
            return [fm.image(cover, alt=project["name"], width=960, height=600),
                    fm.facts([({"es": "Páginas", "en": "Pages"}, ", ".join(pages[:12])), ({"es": "Versiones", "en": "Revisions"}, str(len(project["revisions"])))])]
        if ref.kind == "diagram":
            from .diagrams import document_tools as documents
            row = documents.store(svc).get(ref.id, None)
            folder = Path(svc.config.data_dir) / "diagram-pictures"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{ref.id}-{row['revision']}.svg"
            if not path.is_file():
                path.write_text(row["rendering"]["svg"]["light"], encoding="utf-8")
            return [fm.image(path, alt=row["content"].get("title") or "Diagrama")]
        if ref.kind == "design-system":
            row = svc.tokens_get(ref.id)
            if not row:
                return None
            colour = row["tokens"].get("color") or {}
            ramps = {**{k: colour[k] for k in ("primary", "neutral") if isinstance(colour.get(k), dict)}, **(colour.get("semantic") or {})}
            swatches = [{"name": f"{name} {step}", "value": ramp[step]} for name, ramp in ramps.items() if isinstance(ramp, dict) for step in ("100", "300", "500", "700", "900") if str(ramp.get(step) or "").startswith("#")]
            type_ = row["tokens"].get("typography") or {}
            return [fm.colors(swatches[:40]), fm.facts([({"es": "Titulares", "en": "Headings"}, str(type_.get("heading") or "")), ({"es": "Cuerpo", "en": "Body"}, str(type_.get("body") or ""))])]
        if ref.kind == "motion":
            from .motion import Composition, MotionStore, stills
            kept = MotionStore(svc.config.data_dir).get(ref.id)
            composition = kept["composition"]
            folder = Path(svc.config.data_dir) / "motion-pictures"
            folder.mkdir(parents=True, exist_ok=True)
            pictures = []
            for i, (scene, drawing) in enumerate(zip(composition["scenes"], stills(Composition.model_validate(composition)))):
                path = folder / f"{ref.id}-{kept['revision']}-{i}.svg"
                if not path.is_file():
                    path.write_text(drawing, encoding="utf-8")
                pictures.append(fm.image(path, alt=scene.get("name") or "", width=composition.get("width"), height=composition.get("height")))
            rows = [[s.get("name") or "", f"{float(s.get('duration') or 0):g} s", " / ".join(str(layer.get("text")) for layer in s.get("layers") or [] if layer.get("text"))] for s in composition.get("scenes") or []]
            return [fm.gallery(pictures), fm.table(["Escena", "Dura", "Texto"], rows, total=len(rows))]
        if ref.kind == "reference":
            row = svc.reference_get(ref.id)
            if not row:
                return None
            picture = _picture(row.get("files"))
            blocks = [fm.image(picture, alt=row.get("title") or "")] if picture else []
            if row.get("palette"):
                blocks.append(fm.colors([{"name": c, "value": c} for c in row["palette"] if re.fullmatch(r"#[0-9a-fA-F]{6}", str(c))]))
            if row.get("description") or row.get("note"):
                blocks.append(fm.text("\n\n".join(filter(None, (row.get("description"), row.get("note"))))))
            return blocks or None
        return None

    def material(ref: Any, type: str) -> Optional[dict[str, Any]]:  # noqa: A002 — the name of the contract
        svc = services()
        if ref.kind == "project":
            project = svc.app_projects.get(ref.id)
            if type == "design/html":
                return fm.content(page_alone(svc, ref.id), type)
            if type == "code/zip":
                done = svc.app_projects.export(ref.id, project["revision"])
                return fm.file(done["path"], type, name=f"{project['name']}.zip") if done.get("path") else None
            return fm.file(svc.covers.make(ref.id, project["revision"]), type, name=f"{project['name']}.jpg")
        if ref.kind == "diagram":
            from .diagrams import document_tools as documents, exchange
            row = documents.store(svc).get(ref.id, None)
            if type == "image/svg":
                return fm.content(row["rendering"]["svg"]["light"], type)
            if type == "text/markdown":
                return fm.content("```mermaid\n" + exchange.mermaid(row) + "\n```\n", type)
            if type == "data/json":
                return fm.data({"format": "vitruvius.diagram/1", "revision": row["revision"], "content": row["content"]}, type)
            kind = "pdf" if type == "document/pdf" else "png"
            path = Path(svc.config.data_dir) / "diagram-pictures" / f"{ref.id}-{row['revision']}.{kind}"
            if not path.is_file():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(exchange.image(row, kind, "light"))
            return fm.file(path, type)
        if ref.kind == "design-system":
            return fm.content(svc.tokens_export(ref.id, "css"), type) if type == "style/css" else fm.data(svc.tokens_export(ref.id, "w3c"), type)
        if ref.kind == "motion":
            return fm.content(_motion_html(svc, ref.id), type)
        if ref.kind == "reference":
            row = svc.reference_get(ref.id)
            if not row:
                return None
            if type == "link/url":
                return fm.url(row["url"], title=row.get("title")) if str(row.get("url") or "").startswith("http") else None
            picture = _picture(row.get("files"))
            return fm.file(picture, "image/" + picture.suffix.lstrip(".").replace("jpg", "jpeg")) if picture else None
        return None

    def known(work: Callable[..., Any]) -> Callable[..., Any]:
        def ask(ref: Any, *more: Any) -> Any:
            try:
                return work(ref, *more)
            except LookupError:  # deleted since it was listed: the routes answer that it is not here
                return None
        return ask

    return fm.install_fastapi(app, APP, things=things, preview=known(preview), material=known(material))


def stamp(value: float) -> str:
    return datetime.fromtimestamp(value).astimezone().isoformat(timespec="seconds")

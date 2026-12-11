"""/api/library/*, /api/catalog/*, /api/sources*, /api/open (a central-memory URI back to the library item it names)."""

from __future__ import annotations

import asyncio
import json
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from ..open_uri import CATALOGS, DesignResolver, OpenError
from .deps import services

router = APIRouter(prefix="/api")


@router.get("/library/search")
def library_search(request: Request, query: str = Query(..., min_length=1), kind: Optional[str] = None,
                   source: Optional[str] = None, area: Optional[str] = None, limit: int = Query(8, ge=1, le=50),
                   mode: str = Query("auto", pattern="^(auto|hybrid|bm25|dense)$")):
    svc = services(request)
    items = svc.library_search(query, kind=kind, source=source, area=area, limit=limit, mode=mode)
    return {"count": len(items), "items": items, "dense": svc.dense.usable()}


@router.get("/library/embeddings")
def embeddings_status(request: Request):
    return services(request).dense.status()


@router.post("/library/embeddings")
def embeddings_build(request: Request):
    return services(request).embeddings_build()


class BriefBody(BaseModel):
    subject: str = Field(..., min_length=1, max_length=2000)
    vibe: Optional[str] = None
    product_type: Optional[str] = None
    platform: Optional[str] = None
    mode: str = "marketing"
    knobs: Optional[dict[str, Any]] = None
    use_model: bool = False
    lang: Optional[str] = None
    show_simulation_notice: Optional[bool] = None
    allow_typical_direction: bool = False


@router.post("/library/brief")
def library_brief(request: Request, body: BriefBody):
    return services(request).library_brief(**body.model_dump())


@router.get("/library/rules")
def library_rules(request: Request, area: Optional[str] = None, severity: Optional[str] = None,
                  source: Optional[str] = None, limit: int = Query(30, ge=1, le=200)):
    items = services(request).library_rules(area=area, severity=severity, source=source, limit=limit)
    return {"count": len(items), "rules": items}


@router.get("/catalog/styles")
def catalog_styles(request: Request, limit: int = Query(100, ge=1, le=500)):
    return {"styles": services(request).catalog_styles(limit=limit)}


@router.get("/catalog/palettes")
def catalog_palettes(request: Request, limit: int = Query(100, ge=1, le=500)):
    return {"palettes": services(request).catalog_palettes(limit=limit)}


@router.get("/catalog/fonts")
def catalog_fonts(request: Request, limit: int = Query(100, ge=1, le=500)):
    return {"fonts": services(request).catalog_fonts(limit=limit)}


class SourceAddBody(BaseModel):
    id: Optional[str] = None
    url: str = Field(..., min_length=1)
    kind: str = "git"
    license: str = ""
    category: str = ""
    paths: Optional[list[str]] = None
    tags: Optional[list[str]] = None
    structured: bool = False


@router.get("/sources")
def sources_list(request: Request):
    return {"sources": services(request).sources_list()}


@router.post("/sources", status_code=201)
def sources_add(request: Request, body: SourceAddBody):
    source_id = body.id or body.url.rstrip("/").rsplit("/", 1)[-1].lower().replace(".git", "")
    return services(request).source_add(id=source_id, url=body.url, kind=body.kind, license=body.license,
                                        category=body.category, paths=body.paths, tags=body.tags,
                                        structured=body.structured)


@router.post("/sources/{source_id}/ingest")
def sources_ingest(request: Request, source_id: str):
    try:
        return services(request).source_ingest(source_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


def _resolver(request: Request) -> DesignResolver:
    return design_resolver(services(request))


def design_resolver(svc: Any) -> DesignResolver:
    resolver = getattr(svc, "_open_resolver", None)
    if resolver is None:
        from ..diagrams.documents import DocumentStore
        resolver = svc._open_resolver = DesignResolver(svc.db, getattr(svc, "app_projects", None),
                                                       diagrams=DocumentStore(svc.config.data_dir))
    return resolver


@router.get("/open")
async def open_uri(request: Request, uri: str = Query(..., min_length=1, max_length=2048), locator: Optional[str] = Query(None, max_length=512)):
    """Where a ``hoard://vitruvius/...`` URI of the central memory opens in this module (read only): ``{ok, kind, id,
    chunk?, locator_found, path}``; ``path`` is the interface's hash route. 400 ``bad_uri``, 404 ``not_found``."""
    try:
        return await asyncio.to_thread(_resolver(request).resolve, uri, locator)
    except OpenError as error:
        return JSONResponse(error.to_dict(), status_code=error.status)


def _loads(value: Any, default: Any) -> Any:
    try:
        return json.loads(value) if isinstance(value, str) and value else default
    except ValueError:
        return default


def _item(svc: Any, kind: str, id: str) -> dict[str, Any]:
    db = svc.db
    if kind == "source":
        row = db.one("SELECT * FROM sources WHERE id = ?", (id,))
        if row is None:
            raise LookupError("Unknown source")
        return {"kind": kind, "id": id, "title": id, "source": svc._source_dict(row)}
    try:
        local = int(id)
    except ValueError as error:
        raise LookupError("Unknown item") from error
    if not 0 < local < 2**63:
        raise LookupError("Unknown item")
    if kind == "document":
        row = db.one("SELECT * FROM documents WHERE id = ?", (local,))
        if row is None:
            raise LookupError("Unknown document")
        chunks = [{"id": c["id"], "ordinal": c["ordinal"], "heading": c["heading"], "text": c["text"]}
                  for c in db.query("SELECT id, ordinal, heading, text FROM chunks WHERE document_id = ? ORDER BY ordinal, id", (local,))]
        return {"kind": kind, "id": local, "title": row["title"] or row["path"], "source_id": row["source_id"], "path": row["path"],
                "doc_kind": row["kind"], "lang": row["lang"], "chunks": chunks}
    table = CATALOGS[kind][0]
    row = db.one(f"SELECT * FROM {table} WHERE id = ?", (local,))
    if row is None:
        raise LookupError("Unknown item")
    data = dict(row)
    for key in ("keywords", "colors", "effects", "best_for", "avoid"):
        if key in data:
            data[key] = _loads(data[key], [])
    if "typography" in data:
        data["typography"] = _loads(data["typography"], {})
    data.pop("raw", None)
    title = {"style": data.get("name"), "palette": data.get("name"), "rule": data.get("title"),
             "font-pairing": " / ".join(x for x in (data.get("heading"), data.get("body")) if x)}[kind]
    return {"kind": kind, "id": local, "title": title or kind, "source_id": data.get("source_id"), "item": data}


@router.get("/library/item")
def library_item(request: Request, kind: str = Query(..., pattern="^(source|document|style|palette|font-pairing|rule)$"),
                 id: str = Query(..., min_length=1, max_length=200)):
    """One item of the design library as the interface shows it (a document with all its chunks)."""
    try:
        svc = services(request)
        item = _item(svc, kind, id)
        if kind == "document":
            try:
                item["uri"], item["related_title"] = design_resolver(svc).document_metadata(item["id"])
            except LookupError:
                pass  # A local document can outlive its imported source.
        return item
    except LookupError as error:
        raise HTTPException(404, str(error)) from error

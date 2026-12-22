"""REST and bundled pages for the craft library and the web guides (cold: no engine, no data store)."""
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse, Response
from pydantic import BaseModel, Field

from .. import webguide
from ..webguide import legacy
from . import ROOT, dashboard, heroes, page, pages, read, scenes, search, ui_sets

router = APIRouter()


class ScanBody(BaseModel):
    path: str | None = Field(None, max_length=1000)
    sources: list[dict] | None = None
    include_vendor: bool = False
    max_files: int = Field(600, ge=1, le=5000)


def _html(doc: dict) -> HTMLResponse:
    return HTMLResponse(doc["html"])


@router.get("/api/craft")
def craft_search(query: str = Query("", max_length=300), kind: str | None = Query(None, max_length=30), limit: int = Query(10, ge=1, le=200),
                 lang: str = Query("es", max_length=5)):
    try:
        return search(query, kind or None, limit, lang)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@router.get("/api/craft/{kind}/{item_id:path}/page")
def craft_page(kind: str, item_id: str, lang: str = Query("es", max_length=5)):
    try:
        return _html(page(kind, item_id, {"lang": lang}))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@router.get("/api/craft/{kind}/{item_id:path}")
def craft_read(kind: str, item_id: str):
    try:
        return read(kind, item_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@router.get("/api/webguide")
def guide_search(query: str = Query("", max_length=300), category: str | None = Query(None, max_length=40), limit: int = Query(8, ge=1, le=50)):
    return webguide.search(query, category, limit) if query else webguide.listing(category)


@router.get("/api/webguide/legacy-rules")
def guide_rules():
    return {"rules": legacy.rules()}


@router.get("/api/webguide/family")
def guide_family():
    from ..webguide import family
    return family.status()


@router.post("/api/webguide/family/scan")
def guide_family_scan():
    from ..webguide import family
    return family.start()


@router.get("/api/webguide/{guide_id}")
def guide_read(guide_id: str):
    try:
        return webguide.read(guide_id)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.post("/api/webguide/scan")
def guide_scan(body: ScanBody):
    try:
        if body.sources:
            return legacy.scan_sources(body.sources)
        if not body.path:
            raise HTTPException(400, "Give a path or inline sources")
        return legacy.scan_path(body.path, max_files=body.max_files, include_vendor=body.include_vendor)
    except FileNotFoundError as error:
        raise HTTPException(404, str(error)) from error


class MotionCheckBody(BaseModel):
    composition: dict | None = None
    css: str | None = Field(None, max_length=400_000)


class ModelViewsBody(BaseModel):
    model: str = Field(..., min_length=1, max_length=1000)
    out_dir: str = Field(..., min_length=1, max_length=1000)
    count: int = Field(4, ge=1, le=8)
    candidates: int = Field(24, ge=8, le=48)


@router.post("/api/craft/motion-check")
def motion_check(body: MotionCheckBody):
    from . import motion_rules
    try:
        return motion_rules.check(body.composition, body.css)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error


@router.post("/api/craft/model-views")
def model_views(body: ModelViewsBody):
    import base64
    from . import model_views as mv
    try:
        result = mv.choose(body.model, body.out_dir, body.count, body.candidates)
    except FileNotFoundError as error:
        raise HTTPException(404, str(error)) from error
    except (ValueError, RuntimeError) as error:
        raise HTTPException(400, str(error)) from error
    from pathlib import Path
    result["sheet_data_url"] = "data:image/png;base64," + base64.b64encode(Path(result["contact_sheet"]).read_bytes()).decode("ascii")
    return result


@router.get("/craft/scroll/{grammar_id}/index.html")
def scroll_page(grammar_id: str):
    from . import scroll
    try:
        return _html(scroll.page(grammar_id))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.get("/craft/motion/index.html")
def motion_board():
    from . import motion_rules
    return _html(motion_rules.board(standalone=False))


@router.get("/craft/")
def home():
    return FileResponse(ROOT / "library.html")


@router.get("/craft/library.js")
def library_js():
    return Response((ROOT / "library.js").read_bytes(), media_type="text/javascript")


@router.get("/craft/scenes.js")
def scenes_js():
    return Response((ROOT / "scenes.js").read_bytes(), media_type="text/javascript")


@router.get("/craft/textures/")
def textures():
    return _html(pages.textures_page())


@router.get("/craft/heroes/{hero_id}/index.html")
def hero(hero_id: str):
    try:
        return _html(heroes.page(hero_id))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.get("/craft/scenes/{scene_id}/index.html")
def scene(scene_id: str, lang: str = Query("es", max_length=5)):
    try:
        return _html(scenes.page(scene_id, lang=lang))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.get("/craft/dashboard/index.html")
def calm_dashboard():
    return _html(dashboard.calm_dashboard())


@router.get("/craft/ui-sets/")
def ui_sets_board():
    return _html(ui_sets.board_page())


@router.get("/craft/ui-sets/{set_id}/index.html")
def ui_set_board(set_id: str):
    try:
        return _html(ui_sets.set_page(set_id, standalone=False))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.get("/craft/ui-sets/{set_id}/{control_id}/index.html")
def ui_set_control(set_id: str, control_id: str):
    try:
        return _html(ui_sets.control_page(set_id, control_id))
    except LookupError as error:
        raise HTTPException(404, str(error)) from error


@router.get("/craft/ui-sets/{set_id}/{filename}")
def ui_set_file(set_id: str, filename: str):
    try:
        data = ui_sets.asset(set_id, filename)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    return Response(data, media_type="text/plain; charset=utf-8" if filename == "LICENSE" else "text/javascript")

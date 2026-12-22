"""Human UI and agent use the same validated motion handlers."""
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from ..agent_tools import MotionSaveArgs, MotionRenderArgs, MotionSoundArgs, run_motion_save, run_motion_render, run_motion_sound_plan, run_motion_sound_render
from ..motion import Composition, MotionStore, templates, page, stills
from .deps import services

router = APIRouter(prefix="/api/motions")


@router.get("/templates")
def recipes():
    return {"templates": templates()}


@router.get("")
def list_motions(request: Request):
    return {"compositions": MotionStore(services(request).config.data_dir).list()}


@router.post("/preview")
def preview(body: Composition, at: float = Query(0, ge=0, le=60), lang: str = Query("es", pattern="^(es|en)$")):
    return HTMLResponse(page(body, at=at or min(0.8, body.scenes[0].duration / 2), lang=lang))


@router.post("/stills")
def scene_stills(body: Composition):
    return {"scenes": stills(body)}


@router.post("")
def save(request: Request, body: MotionSaveArgs):
    return run_motion_save(services(request), body)


@router.post("/render")
def render(request: Request, body: MotionRenderArgs):
    return run_motion_render(services(request), body)


@router.get("/sound/status")
def sound_status():
    from .. import sound
    return sound.status()


@router.post("/sound/plan")
def sound_plan(request: Request, body: MotionSoundArgs):
    try:
        return run_motion_sound_plan(services(request), body)
    except (ValueError, LookupError) as error:
        raise HTTPException(400, str(error)) from error


@router.post("/sound/render")
def sound_render(request: Request, body: MotionSoundArgs):
    try:
        out = run_motion_sound_render(services(request), body)
    except (ValueError, LookupError) as error:
        raise HTTPException(400, str(error)) from error
    if out.get("available") is False:
        raise HTTPException(503, out["hint"])
    return out


@router.get("/{id}")
def get(request: Request, id: str, revision: int | None = None):
    return MotionStore(services(request).config.data_dir).get(id, revision)

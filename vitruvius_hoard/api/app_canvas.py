"""Browser relay for the Applications page hosting the preview iframe."""
from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .deps import services
from .app_projects import execute
from ..canvas_intents import apply_order, plan_order, turn_context
from ..canvas_operations import OperationsBody, operate
from ..preview_inspector import normalise

router = APIRouter(prefix="/api/app-projects/{id}/canvas")


def _require_same_origin_page(request: Request):
    site = request.headers.get("sec-fetch-site")
    origin = request.headers.get("origin")
    expected_origin = f"{request.url.scheme}://{request.url.netloc}"
    if site not in (None, "same-origin") or (origin and origin != expected_origin):
        raise HTTPException(403, "The canvas relay belongs to the Applications page")


class CanvasResult(BaseModel):
    session: str = Field(pattern=r"^[a-f0-9]{32}$")
    id: str = Field(pattern=r"^[a-f0-9]{32}$")
    ok: bool
    result: Any = None
    error: dict | None = None
    discard_if_closed: bool = False


class CanvasSelection(BaseModel):
    session: str
    sequence: int
    revision: str
    selection: list[dict]


@router.post("/selection", status_code=204)
def report_selection(request: Request, id: str, body: CanvasSelection):
    _require_same_origin_page(request)
    services(request).app_projects.canvas.report_selection(id, body.session, body.sequence, {
        "revision": body.revision, "selection": normalise(body.selection),
    })


@router.get("/breakpoints")
def breakpoints():
    from ..canvas_responsive import LIMITS, PRESETS
    return {"limits": LIMITS, "presets": PRESETS}


@router.post("/operations")
def canvas_operations(request: Request, id: str, body: OperationsBody):
    return execute(lambda: operate(services(request), id, body, author={"kind": "person"}))


class CanvasOrder(BaseModel):
    text: str = Field(max_length=2000)
    lang: str = "es"
    apply: bool = False


@router.post("/order")
def canvas_order(request: Request, id: str, body: CanvasOrder):
    """An order typed in the canvas Conversation: `apply=false` says whether it runs without a model (and pins the
    selection for the turn); `apply=true` runs it, measures it in the preview and returns the reply to show."""
    _require_same_origin_page(request)
    lang = "es" if body.lang != "en" else "en"
    if not body.apply:
        return execute(lambda: plan_order(services(request), id, body.text))
    return execute(lambda: apply_order(services(request), id, body.text, lang))


@router.get("/turn-context")
def canvas_turn_context(request: Request, id: str):
    """The selected pieces (compact cards) the agent receives with each canvas turn."""
    _require_same_origin_page(request)
    return execute(lambda: turn_context(services(request), id))


@router.get("/events")
async def canvas_events(request: Request, id: str, revision: str | None = None):
    _require_same_origin_page(request)
    projects = services(request).app_projects
    if projects.status(id)["state"] != "running":
        raise HTTPException(404, "No running preview")

    async def stream():
        session = projects.canvas.attach(id, revision)
        try:
            if projects.status(id)["state"] != "running":
                return
            yield f"event: ready\ndata: {json.dumps(session.id)}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(session.next_event(), 10)
                except TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                if event is None:
                    break
                yield f"event: call\ndata: {json.dumps(event)}\n\n"
        finally:
            projects.canvas.detach(session)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@router.post("/result", status_code=204)
async def canvas_result(request: Request, id: str, body: CanvasResult):
    _require_same_origin_page(request)
    result = {"ok": body.ok, "result" if body.ok else "error": body.result if body.ok else body.error}
    if not services(request).app_projects.canvas.resolve(id, body.session, body.id, result) and not body.discard_if_closed:
        raise HTTPException(404, "Canvas call is no longer pending")

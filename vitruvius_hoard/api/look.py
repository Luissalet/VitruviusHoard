"""/api/look*: the same functions as design_look_check and design_look_reports."""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .. import i18n
from ..look import PROFILES, RULES, family, service
from ..look.mend import mend
from .deps import services
from .studio import _lang, _run

router = APIRouter(prefix="/api/look")


class LookBody(BaseModel):
    url: Optional[str] = Field(None, max_length=2000)
    html: Optional[str] = Field(None, max_length=4_000_000)
    path: Optional[str] = Field(None, max_length=1000)
    render_id: Optional[str] = Field(None, max_length=40)
    project_id: Optional[str] = Field(None, max_length=80)
    page: str = Field("/", max_length=300)
    widths: Optional[list[int]] = Field(None, max_length=6)
    schemes: Optional[list[Literal["dark", "light"]]] = None
    click: Optional[list[str]] = Field(None, max_length=8)
    root: Optional[str] = Field(None, max_length=300)
    ignore: str = Field("", max_length=600)
    skip: Optional[list[str]] = Field(None, max_length=60)
    press: bool = False
    profile: Optional[Literal["hoard", "app", "page"]] = None
    wait_ms: int = Field(900, ge=0, le=15000)
    title: str = Field("", max_length=200)
    lang: Optional[str] = Field(None, max_length=8)


@router.post("")
def look_run(request: Request, body: LookBody):
    return _run(service.run, services(request), **body.model_dump(exclude={"lang"}), lang=_lang(request, body.lang))


class FixBody(BaseModel):
    id: str = Field(..., max_length=40)
    page: str = Field("/", max_length=300)
    look_id: Optional[str] = Field(None, max_length=12)
    rules: list[str] = Field(default_factory=list, max_length=40)
    mode: Literal["propose", "apply"] = "propose"
    lang: Optional[str] = Field(None, max_length=8)


@router.post("/fix")
def look_fix(request: Request, body: FixBody):
    """The faults a line can fix, as changes waiting on the canvas of that application."""
    svc = services(request)
    return _run(mend, svc, svc.proposals, body.id, page=body.page, look_id=body.look_id, rules=body.rules, apply=body.mode == "apply", lang=_lang(request, body.lang))


@router.get("")
def look_list(request: Request, limit: int = Query(20, ge=1, le=60), source: Optional[str] = Query(None, max_length=2000)):
    return {"looks": service.latest(services(request), limit, source)}


@router.get("/rules")
def look_rules(request: Request, lang: Optional[str] = Query(None, max_length=8)):
    es = i18n.norm_lang(lang, request.headers.get("accept-language")) == "es"
    return {"profiles": PROFILES, "rules": [{"rule": k, "level": v[0], "weight": v[1], "title": v[2 if es else 4], "fix": v[3 if es else 5]} for k, v in RULES.items()]}


class FamilyBody(BaseModel):
    apps: Optional[list[str]] = Field(None, max_length=80)
    sections: int = Field(0, ge=0, le=20)
    schemes: Optional[list[Literal["dark", "light"]]] = None
    widths: Optional[list[int]] = Field(None, max_length=6)
    lang: Optional[str] = Field(None, max_length=8)


@router.get("/family")
def look_family(request: Request, lang: Optional[str] = Query(None, max_length=8)):
    """Every application of the family with its last look check, and the faults several of them share."""
    return family.status(services(request), _lang(request, lang))


@router.post("/family")
def look_family_start(request: Request, body: FamilyBody):
    return _run(family.start, services(request), body.apps, sections=body.sections, schemes=body.schemes, widths=body.widths, lang=_lang(request, body.lang))


@router.post("/family/stop")
def look_family_stop(request: Request, lang: Optional[str] = Query(None, max_length=8)):
    return family.stop(services(request), _lang(request, lang))


@router.get("/{look_id}")
def look_get(request: Request, look_id: str, lang: Optional[str] = Query(None, max_length=8)):
    out = service.get(services(request), look_id, _lang(request, lang))
    if out is None:
        raise HTTPException(404, f"No look check '{look_id}'.")
    return out


@router.get("/{look_id}/{name}")
def look_file(request: Request, look_id: str, name: str):
    p = service.file(services(request), look_id, name)
    if p is None:
        raise HTTPException(404, "No such capture.")
    return FileResponse(p)

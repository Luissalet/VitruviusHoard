"""/api/house: the family's look as a design system to read, start from and put on."""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .. import house, house_screens
from ..hoard_link.agentkit import AppError
from .deps import services

router = APIRouter(prefix="/api/house")
Lang, Scheme = Literal["es", "en"], Literal["dark", "light"]


def _answer(operation):
    try:
        return operation()
    except AppError:
        raise
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


@router.get("")
def system(lang: Lang = "es"):
    return {**house.summary(lang), "screens": house_screens.listing(lang)}


@router.get("/theme.css")
def theme(inside: bool = False):
    """``inside`` writes the fonts in the file, for a page that travels alone."""
    css = house.fonts_inside() if inside else house.THEME.read_text(encoding="utf-8")
    return Response(css, media_type="text/css", headers={"Cache-Control": "no-cache", **({"Content-Disposition": 'attachment; filename="hoard-theme.css"'} if inside else {})})


@router.get("/sheet")
def sheet(screen: str = "list", lang: Lang = "es", scheme: Scheme = "dark", app: str = ""):
    return Response(_answer(lambda: house.sheet(screen, lang, app, scheme, base="/design")), media_type="text/html", headers={"Cache-Control": "no-cache"})


@router.get("/pieces/{piece}.svg")
def picture(piece: str, scheme: Scheme = "dark"):
    return Response(_answer(lambda: house.piece_picture(piece, scheme)), media_type="image/svg+xml", headers={"Cache-Control": "no-cache"})


class NewProject(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    screen: str = "list"
    lang: Lang = "es"
    scheme: Scheme = "dark"
    app: str = Field("", max_length=40)
    description: str = Field("", max_length=2000)


@router.post("/projects", status_code=201)
def create(request: Request, body: NewProject):
    project = _answer(lambda: house.create(services(request), **body.model_dump(), author={"kind": "person"}))
    return {k: project[k] for k in ("id", "name", "revision") if k in project}


class Dress(BaseModel):
    project_id: str = Field(..., max_length=40)
    expected_revision: Optional[str] = Field(None, max_length=80)
    app: str = Field("", max_length=40)
    scheme: Scheme = "dark"
    lang: Lang = "es"
    mode: Literal["apply", "propose"] = "apply"


@router.post("/apply")
def apply(request: Request, body: Dress):
    """``propose`` leaves it on the canvas, seen on the page and not saved yet."""
    if body.mode == "propose":
        return _answer(lambda: house.propose(services(request), request.app.state.proposals, body.project_id, app=body.app, scheme=body.scheme, lang=body.lang))
    return _answer(lambda: house.apply(services(request), body.project_id, body.expected_revision, app=body.app, scheme=body.scheme, lang=body.lang, author={"kind": "person"}))

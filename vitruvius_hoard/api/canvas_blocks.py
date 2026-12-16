"""Blocks for the canvas drawer: the library, the person's own pieces and the clipboard."""

from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .app_projects import execute
from .deps import services
from ..canvas_blocks import BlockSource, browse, piece_thumbnail
from ..canvas_operations import Reference, copy_piece

router = APIRouter(prefix="/api")


class BlockQuery(BaseModel):
    q: str = Field("", max_length=200)
    group: str | None = Field(None, max_length=40)
    limit: int = Field(40, ge=1, le=120)
    offset: int = Field(0, ge=0)


class CopyBody(BaseModel):
    targets: list[Reference] = Field(default_factory=list)


class PieceBody(CopyBody):
    name: str | None = Field(None, max_length=120)


class PieceName(BaseModel):
    name: str = Field(min_length=1, max_length=120)


def _source(request):
    return BlockSource(services(request).config.data_dir)


@router.get("/canvas-blocks")
def blocks(request: Request, query: Annotated[BlockQuery, Query()]):
    return execute(lambda: browse(_source(request).catalog, **query.model_dump()))


@router.get("/canvas-pieces")
def pieces(request: Request):
    return execute(lambda: {"pieces": _source(request).pieces.list()})


@router.get("/canvas-pieces/{id}/thumbnail")
def thumbnail(request: Request, id: str):
    return execute(lambda: FileResponse(piece_thumbnail(services(request), _source(request).pieces, id),
                                        media_type="image/webp", headers={"Cache-Control": "private, max-age=86400"}))


@router.patch("/canvas-pieces/{id}")
def rename(request: Request, id: str, body: PieceName):
    return execute(lambda: _source(request).pieces.rename(id, body.name))


@router.delete("/canvas-pieces/{id}")
def delete(request: Request, id: str):
    return execute(lambda: _source(request).pieces.delete(id))


@router.post("/app-projects/{id}/canvas/copy")
def copy(request: Request, id: str, body: CopyBody):
    return execute(lambda: copy_piece(services(request), id, body.targets, clipboard=True, author={"kind": "person"}))


@router.post("/app-projects/{id}/canvas/pieces", status_code=201)
def save(request: Request, id: str, body: PieceBody):
    return execute(lambda: copy_piece(services(request), id, body.targets, name=body.name, author={"kind": "person"}))

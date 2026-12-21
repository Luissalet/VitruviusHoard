"""Pages, linked pieces and content of a site made on the canvas."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .app_projects import execute
from .deps import services
from ..hoard_link.agentkit import AppError
from ..sites import service, tables
from ..sites.service import ContentBody, LinkBody, PageBody, PieceBody, say

router = APIRouter(prefix="/api/app-projects/{id}/site")
PERSON = {"kind": "person"}


def told(lang, operation):
    """Messages of the site modules carry both languages: answer in the one of the page."""
    def run():
        try:
            return operation()
        except AppError:
            raise
        except LookupError as error:
            raise AppError("not_found", say(error.args[0] if error.args else error, lang), status=404) from error
        except ValueError as error:
            raise AppError("site", say(error, lang)) from error
    return execute(run)


class RecordsQuery(BaseModel):
    limit: int = Field(200, ge=1, le=2000)
    offset: int = Field(0, ge=0)
    q: str = Field("", max_length=200)
    lang: service.Lang = "es"


@router.get("")
def site(request: Request, id: str):
    return execute(lambda: service.overview(services(request), id))


@router.post("/pages")
def pages(request: Request, id: str, body: PageBody):
    return execute(lambda: service.change_page(services(request), id, body, author=PERSON))


@router.post("/link")
def link(request: Request, id: str, body: LinkBody):
    return execute(lambda: service.change_link(services(request), id, body, author=PERSON))


@router.post("/pieces")
def pieces(request: Request, id: str, body: PieceBody):
    return execute(lambda: service.change_piece(services(request), id, body, author=PERSON))


@router.post("/content")
def content(request: Request, id: str, body: ContentBody):
    return execute(lambda: service.change_content(services(request), id, body, author=PERSON))


@router.get("/content/{collection}")
def collection(request: Request, id: str, collection: str, query: Annotated[RecordsQuery, Query()]):
    return told(query.lang, lambda: service.records(services(request), id, collection, query.limit, query.offset, query.q))


@router.post("/table")
def table(id: str, file: Annotated[UploadFile, File()], sheet: Annotated[str, Form()] = "", lang: Annotated[str, Form()] = "es"):
    """What a file holds, before it becomes a collection."""
    def read():
        columns, rows, sheets = tables.from_bytes(file.filename or "", file.file.read(tables.MAX_BYTES + 1), sheet or None)
        return {"columns": columns, "rows": rows, "sheets": sheets, "name": (file.filename or "").rsplit(".", 1)[0]}
    return told(lang, read)


@router.get("/tables")
def family_tables(id: str, q: str = "", lang: str = "es"):
    return told(lang, lambda: {"tables": tables.in_family(q)})


@router.post("/media", status_code=201)
def media(request: Request, id: str, file: Annotated[UploadFile, File()], lang: Annotated[str, Form()] = "es"):
    def keep():
        projects = services(request).app_projects
        projects.get(id)
        return {"src": projects.keep_media(id, file.file.read(), (file.filename or "imagen").rsplit(".", 1)[0])}
    return told(lang, keep)


@router.get("/media/{name}")
def picture(request: Request, id: str, name: str):
    def serve():
        folder = services(request).app_projects.media_folder(id)
        path = (folder / name).resolve()
        if path.parent != folder.resolve() or not path.is_file():
            raise LookupError("Picture not found")
        return FileResponse(path, headers={"Cache-Control": "private, max-age=31536000, immutable"})
    return execute(serve)

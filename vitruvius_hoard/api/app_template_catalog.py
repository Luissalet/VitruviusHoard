"""Application template catalogue routes, mounted within Design."""

from typing import Annotated

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse

from .app_projects import execute
from .deps import services
from ..template_catalog import catalog, render, tools

router = APIRouter(prefix="/api/app-template-catalog")


@router.get("")
def browse(request: Request, query: Annotated[tools.Browse, Query()]):
    render.hurry()
    return execute(lambda: tools.browse(services(request), query))


@router.post("/warm", status_code=202)
def warm(request: Request):
    """Start rendering the original templates' thumbnails in the background; answers at once."""
    return {"started": render.warm_originals(services(request))}


@router.post("/recommend")
def recommend(request: Request, body: tools.Recommend):
    return execute(lambda: tools.recommend(services(request), body))


@router.get("/{id}")
def view(request: Request, id: str, include_files: bool = False,
         color: Annotated[str | None, Query(max_length=16)] = None,
         compare_color: Annotated[str | None, Query(max_length=16)] = None):
    return execute(lambda: tools.view(services(request), tools.View(
        id=id, include_files=include_files, color=color, compare_color=compare_color)))


@router.get("/{id}/thumbnail")
def thumbnail(request: Request, id: str, style: str = "original", width: int = render.DEFAULT_THUMBNAIL_WIDTH,
              page: str = "/"):
    service = services(request)

    def serve():
        path = render.thumbnail(service, catalog.catalog_dir(service.config.data_dir), id, style, width, page)
        return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "private, max-age=3600"})

    return execute(serve)


@router.post("/{id}/projects", status_code=201)
def create(request: Request, id: str, body: tools.NewProject):
    return execute(lambda: catalog.create(services(request), id, **body.model_dump(), author={"kind": "person"}))

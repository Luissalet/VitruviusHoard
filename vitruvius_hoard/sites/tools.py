"""The site operations as agent tools. Each one returns the new revision and how to undo it."""

from __future__ import annotations

from pydantic import BaseModel, Field

from ..hoard_link.agentkit import AppError
from . import service
from .service import ContentBody, LinkBody, PageBody, PieceBody, say


class SiteArgs(BaseModel):
    id: str = Field(..., min_length=1, max_length=40, description="Application project.")
    collection: str | None = Field(None, max_length=80, description="Read the records of this collection instead of the whole site.")
    q: str = Field("", max_length=200, description="With collection: only records with these words.")
    limit: int = Field(100, ge=1, le=2000)
    offset: int = Field(0, ge=0)


class PageArgs(PageBody):
    id: str = Field(..., min_length=1, max_length=40)


class LinkArgs(LinkBody):
    id: str = Field(..., min_length=1, max_length=40)


class PieceArgs(PieceBody):
    id: str = Field(..., min_length=1, max_length=40)


class ContentArgs(ContentBody):
    id: str = Field(..., min_length=1, max_length=40)


def read(services, args: SiteArgs) -> dict:
    if not args.collection:
        return service.overview(services, args.id)
    try:
        return service.records(services, args.id, args.collection, args.limit, args.offset, args.q)
    except LookupError as error:
        raise AppError("not_found", say(error.args[0] if error.args else error, "es"), status=404) from error


def tools(Tool, ann, author):
    return [
        Tool("app_site", "Read a site: pages, linked pieces, collections. Leer una web: páginas, piezas enlazadas y contenido.\n"
             "Pages come with their address, their links and the links that lead nowhere (`broken`). Linked pieces say in which pages "
             "they are and what each copy keeps. Pass collection to read its records.",
             SiteArgs, ann(True), read, capped=False),
        Tool("app_site_page", "Add, copy, rename, move or remove a page. Añadir, copiar, renombrar, ordenar o quitar una página.\n"
             "{action:'add',title:'Contacto'} takes the header and footer of the home page, links them as shared pieces and puts the page in the menu. "
             "from_menu creates every page the menu already names. rename changes title, description and path, and the links that point at it. "
             "`open` is the address of the page to show.",
             PageArgs, ann(False, False, False), lambda services, args: service.change_page(services, args.id, args, author=author())),
        Tool("app_site_link", "Make an element lead to a page, a section, a web or an email. Enlazar un botón, un texto o una imagen.\n"
             "A button becomes a link that looks the same. to:null takes the link away. Omit targets for the current selection.",
             LinkArgs, ann(False, False, True), lambda services, args: service.change_link(services, args.id, args, author=author())),
        Tool("app_site_piece", "Linked pieces: change one copy and every copy changes. Piezas enlazadas: cabecera, pie, tarjeta.\n"
             "link turns an element into a shared piece and finds the ones made like it. After that, edit any copy with the ordinary canvas tools: "
             "the others follow. own makes one copy keep its words, picture (keeps:['content']) or look (['style']) at the target, share gives it back. "
             "unlink frees a copy and relink joins it again. insert puts copies in pages. each:on for cards that all have their own words.",
             PieceArgs, ann(False, False, False), lambda services, args: service.change_piece(services, args.id, args, author=author())),
        Tool("app_site_content", "Fill a site from a table. Llenar una lista de la web desde una tabla o una hoja.\n"
             "import takes text (CSV, TSV, JSON), path (CSV, XLSX) or uri (a table of another app). place repeats a card for each record, "
             "detail gives every record its own page, list sorts, filters or limits a list, rows writes records, fields changes the columns "
             "and refresh reads the table again. Text typed on a card in the canvas goes to its record.",
             ContentArgs, ann(False, False, False), lambda services, args: service.change_content(services, args.id, args, author=author())),
    ]


REHEARSED = frozenset({"app_site", "app_site_page", "app_site_link", "app_site_piece", "app_site_content"})

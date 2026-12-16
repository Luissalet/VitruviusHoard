"""Argument models shared by HTTP, the native MCP host and the design module."""

from typing import Literal

from pydantic import BaseModel, Field

from . import catalog
from .groups import GROUP_IDS

Kind = Literal["application", "page", "block"]
Group = Literal[GROUP_IDS]


class Browse(BaseModel):
    q: str = Field("", max_length=400)
    kind: Kind | None = None
    mode: Literal["light", "dark"] | None = None
    origin: Literal["original", "imported"] | None = None
    group: Group | None = Field(None, description="Everyday family such as dashboard, shop, account, forms or navigation. The reply lists every group with its count.")
    limit: int = Field(24, ge=1, le=100)
    offset: int = Field(0, ge=0)


class View(BaseModel):
    id: str
    include_files: bool = False
    color: str | None = Field(None, max_length=16, description="Brand hex, e.g. #ef8a55. Originals only. Adds light and dark entries in styles.")
    compare_color: str | None = Field(None, max_length=16, description="A second distinct HEX with color. Compare styles by seed and mode before creating.")


class Recommend(BaseModel):
    description: str = Field(min_length=1, max_length=1000)
    kind: Kind | None = None


class NewProject(BaseModel):
    name: str | None = Field(None, max_length=160)
    style: str = "original"
    description: str | None = Field(None, max_length=2000)
    lang: Literal["es", "en"] | None = Field(None, description="Language of the created document. Defaults to the template language.")
    include_files: bool = False


class Create(NewProject):
    id: str


def browse(service, args):
    return catalog.browse(catalog.catalog_dir(service.config.data_dir), **args.model_dump())


def view(service, args):
    return catalog.detail(catalog.catalog_dir(service.config.data_dir), **args.model_dump())


def recommend(service, args):
    return catalog.recommend(service, **args.model_dump())


DECLARATIONS = [
    ("app_template_catalog_search", "Lista o busca por texto en el catálogo de aplicaciones, páginas y bloques.\nFiltra por group; groups devuelve los recuentos por grupo.", Browse, browse),
    ("app_template_catalog_get", "Template previews. Compara dos colores de marca en originales con color y compare_color en HEX.", View, view),
    ("app_template_catalog_recommend", "Suggest up to three templates. Propone hasta tres plantillas según la descripción.\nIncluye «color de marca #f90» y el modo para personalizar originales. Use suggested_style as style when creating. Compare brand_colors via app_template_catalog_get with color and compare_color.", Recommend, recommend),
    ("app_template_catalog_create", "Crea un proyecto editable. Usa en style el ID del estilo devuelto por app_template_catalog_get.", Create, None),
]


def tools(Tool, ann, project_tool_author):
    def create(service, args):
        return catalog.create(service, **args.model_dump(), author=project_tool_author())

    return [Tool(name, description, model, ann(True) if run else ann(draft_safe=True),
                 run or create, capped=False) for name, description, model, run in DECLARATIONS]


def native_entries():
    return [{"module": "design", "name": name, "description": description,
             "inputSchema": model.model_json_schema(),
             "annotations": {"readOnlyHint": bool(run), "destructiveHint": False,
                             "idempotentHint": bool(run), "openWorldHint": False,
                             **({"draftSafeHint": True} if not run else {})}}
            for name, description, model, run in DECLARATIONS]

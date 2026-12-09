"""«Related across the family» for a design project: what the other apps of the family know about it.

The page only names the project on screen (``GET /design/api/app-projects/{id}/related``). The server builds the
question itself from the project's name and the first words of its description (the ``description`` field of its
``project.json``), never from the pages, styles or code of the project, and fixes the scope, so whatever the page
sends as ``title``, ``text`` or ``scope`` is ignored. The shared element (``hoard_link.related_element``) is served at
``/design/api/family/related.js``; each entry opens through ``.../related/open`` (the hub's ``/api/open`` relayed with
the app's token, ``hoard_link.fam_related.open_target``)."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from ..hoard_link import fam_related
from ..hoard_link.related_element import RELATED_JS
from .deps import services

router = APIRouter()

#: design projects carry no sphere of their own: they all live in the personal sphere of the family memory
SCOPE = {"sphere": "personal"}
#: this app and the modules it hosts (the API docs library came from Babel): never "another app"
OWN_APPS = ("vitruvius", "babel")
#: how much of the description the question is built from (only a few distinctive words of it are sent on)
DESCRIPTION_CHARS = 400
NO_STORE = {"Cache-Control": "no-store"}


def project_uri(id: str) -> str:
    return f"hoard://vitruvius/project/{id}"


def project_question(svc, id: str) -> dict:
    """``{uri, title, text, scope}`` for an active project; ``LookupError`` for an unknown or archived one."""
    project = svc.app_projects.get(id)
    description = ""
    try:
        spec = json.loads(project.get("files", {}).get("project.json") or "{}")
    except ValueError:
        spec = {}
    if isinstance(spec, dict) and isinstance(spec.get("description"), str):
        description = " ".join(spec["description"].split())[:DESCRIPTION_CHARS]
    return {"uri": project_uri(project["id"]), "title": str(project.get("name") or ""), "text": description,
            "scope": dict(SCOPE)}


def _question(request: Request, id: str) -> dict:
    try:
        return project_question(services(request), id)
    except (LookupError, ValueError) as error:          # unknown, archived or not a project id at all
        raise HTTPException(404, str(error) or "Project not found") from error


@router.get("/api/app-projects/{id}/related", include_in_schema=False)
async def related(request: Request, id: str, limit: int = fam_related.DEFAULT_LIMIT):
    question = await asyncio.to_thread(_question, request, id)
    body = await asyncio.to_thread(fam_related.related, uri=question["uri"], title=question["title"],
                                   text=question["text"] or None, scope=question["scope"], exclude_app=list(OWN_APPS),
                                   limit=limit)
    return JSONResponse(body, headers=NO_STORE)


@router.get("/api/app-projects/{id}/related/open", include_in_schema=False)
async def related_open(request: Request, id: str, uri: str = "", locator: str | None = None):
    await asyncio.to_thread(_question, request, id)
    body = await asyncio.to_thread(fam_related.open_target, uri, locator or None)
    return JSONResponse(body, headers=NO_STORE)


@router.get(fam_related.SCRIPT_PATH, include_in_schema=False)
def related_script():
    return Response(RELATED_JS, media_type="application/javascript", headers={"Cache-Control": "no-cache"})

"""Serve title-only family queries from saved design records."""

from __future__ import annotations

from ipaddress import ip_address
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from ..hoard_link import fam_related
from ..hoard_link.related_element import RELATED_JS
from .deps import services
from .library import design_resolver

router = APIRouter()
SCOPE = {"sphere": "personal"}
OWN_APPS = ("vitruvius", "babel")
NO_STORE = {"Cache-Control": "no-store"}
RELATED_TIMEOUT_S = 4.0


def project_question(svc, id: str) -> dict:
    project = svc.app_projects.family_metadata(id)
    return {"uri": f"hoard://vitruvius/project/{project['id']}", "title": project["name"], "scope": dict(SCOPE)}


def document_question(svc, id: int) -> dict:
    uri, title = design_resolver(svc).document_metadata(id)
    return {"uri": uri, "title": title, "scope": dict(SCOPE)}


def _question(lookup, svc, id):
    try:
        return lookup(svc, id)
    except (LookupError, ValueError) as error:
        raise HTTPException(404, "Item not found") from error


def _local_link(url, host):
    if not isinstance(url, str):
        return False
    try:
        target = urlsplit(url)
        if target.scheme not in ("http", "https") or target.username is not None or not target.hostname:
            return False
        return target.hostname in {"localhost", host} or ip_address(target.hostname).is_loopback
    except ValueError:
        return False


def _related(request, question, limit):
    title = question["title"]
    if not title or len(title.split()) < 2:
        return JSONResponse(fam_related.declined(), headers=NO_STORE)
    body = fam_related.related(**question, exclude_app=list(OWN_APPS), limit=limit, timeout_s=RELATED_TIMEOUT_S)
    # The shared element gives every anchor a fallback app URL, including modifier-clicks.
    host = request.url.hostname
    if isinstance(body.get("apps"), list):
        body["apps"] = [{**app, "url": app["url"] if _local_link(app.get("url"), host) else ""}
                        for app in body["apps"]]
    if isinstance(body.get("items"), list):
        body["items"] = [
            {**item, "uri": item["uri"] + "#" + quote(item["locator"], safe=":")}
            if item.get("locator") else item
            for item in body["items"]
        ]
    return JSONResponse(body, headers=NO_STORE)


def _open(request, uri, locator):
    body = fam_related.open_target(uri, locator or None)
    if body.get("ok") and not _local_link(body.get("url"), request.url.hostname):
        body = {"ok": False, "reason": "unavailable"}
    return JSONResponse(body, headers=NO_STORE)


@router.get("/api/app-projects/{id}/related", include_in_schema=False)
def related(request: Request, id: str, limit: int = fam_related.DEFAULT_LIMIT):
    return _related(request, _question(project_question, services(request), id), limit)


@router.get("/api/app-projects/{id}/related/open", include_in_schema=False)
def related_open(request: Request, id: str, uri: str = "", locator: str | None = None):
    _question(project_question, services(request), id)
    return _open(request, uri, locator)


@router.get("/api/library/documents/{id}/related", include_in_schema=False)
def document_related(request: Request, id: int, limit: int = fam_related.DEFAULT_LIMIT):
    return _related(request, _question(document_question, services(request), id), limit)


@router.get("/api/library/documents/{id}/related/open", include_in_schema=False)
def document_related_open(request: Request, id: int, uri: str = "", locator: str | None = None):
    _question(document_question, services(request), id)
    return _open(request, uri, locator)


@router.get(fam_related.SCRIPT_PATH, include_in_schema=False)
def related_script():
    return Response(RELATED_JS, media_type="application/javascript", headers={"Cache-Control": "no-cache"})

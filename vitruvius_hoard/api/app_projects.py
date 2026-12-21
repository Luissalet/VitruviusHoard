"""Native application projects and owned local previews."""
import asyncio
import json
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response, StreamingResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from .deps import services
from ..agent_tools import (
    AppArchiveArgs, AppCallArgs, AppCanvasEditArgs, AppChangeUndoArgs, AppCreateArgs, AppCritiqueRoundBody,
    AppCritiqueUndoBody, AppDeleteBody, AppExportArgs, AppPreviewArgs, AppProjectFontsBody, AppRenderArgs, AppSourceEditArgs, AppUndoArgs, AppUpdateArgs,
    app_project_fonts, run_app_project_create,
)
from ..app_creation import ProjectCreationError
from ..illustrated_cover import CoverDraft, preview_cover
from ..app_projects import templates
from ..app_project_results import turn_source
from ..project_revisions import compare as compare_project_revisions, create_variant
from ..family_memory import publish_project
from ..project_family import link_shared_workspace, shared_workspace
from ..preview_inspector import StaleSelection, inspector_script, read_selection, write_selection
from ..hoard_link.agentkit import AppError
from ..preview_comments import list_comments
from ..agent_tools import VoiceAssistantRevision

router = APIRouter(prefix="/api/app-projects")


def execute(operation):
    try:
        return operation()
    except AppError as error:
        return JSONResponse(error.to_dict(), status_code=error.status)
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except StaleSelection as error:
        raise HTTPException(409, str(error)) from error
    except (ValueError, OSError) as error:
        raise HTTPException(400, str(error)) from error


@router.get("/templates")
def template_list():
    return {"templates": templates()}


class SelectionBody(BaseModel):
    selection: list = []
    revision: str | None = None


@router.get("/preview-inspector.js")
def preview_inspector():
    return Response(inspector_script(), media_type="text/javascript", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/{id}/selection")
def selection_get(request: Request, id: str, revision: str | None = None):
    return execute(lambda: read_selection(services(request), id, revision))


@router.put("/{id}/selection")
def selection_put(request: Request, id: str, body: SelectionBody):
    return execute(lambda: write_selection(services(request), id, body.selection, body.revision))


class CommentBody(BaseModel):
    note: str = ""
    revision: str | None = None
    page: str = "/"
    element: dict = {}
    crop: str | None = None
    attrs: dict = {}


class CommentTextBody(BaseModel):
    text: str = ""


class AnchorsBody(BaseModel):
    anchors: list = []
    revision: str | None = None
    session: str | int | None = None


def _comments(request, id):
    services(request).app_projects._directory(id)
    return services(request).preview_comments


@router.get("/{id}/comments")
def comments_get(request: Request, id: str, status: str = "all"):
    return execute(lambda: list_comments(services(request), id, status))


@router.post("/{id}/comments")
def comment_add(request: Request, id: str, body: CommentBody):
    return execute(lambda: _comments(request, id).add(id, body.note, body.revision, body.page, body.element, body.crop, body.attrs))


@router.put("/{id}/comments/anchors")
def comment_anchors(request: Request, id: str, body: AnchorsBody):
    return execute(lambda: _comments(request, id).set_anchors(id, body.revision, body.anchors, body.session))


@router.get("/{id}/comments/{comment_id}/crop")
def comment_crop(request: Request, id: str, comment_id: str):
    path = execute(lambda: _comments(request, id).crop(id, comment_id))
    return FileResponse(path, media_type="image/jpeg" if path.suffix == ".jpg" else "image/png", headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/{id}/comments/{comment_id}/respond")
def comment_respond(request: Request, id: str, comment_id: str, body: CommentTextBody):
    return execute(lambda: _comments(request, id).respond(id, comment_id, body.text))


@router.post("/{id}/comments/{comment_id}/dismiss")
def comment_dismiss(request: Request, id: str, comment_id: str, body: CommentTextBody):
    return execute(lambda: _comments(request, id).dismiss(id, comment_id, body.text, "person"))


@router.post("/{id}/comments/{comment_id}/resolve")
def comment_resolve(request: Request, id: str, comment_id: str):
    return execute(lambda: _comments(request, id).resolve_person(id, comment_id))


@router.post("/{id}/comments/{comment_id}/reopen")
def comment_reopen(request: Request, id: str, comment_id: str, body: CommentTextBody):
    return execute(lambda: _comments(request, id).reopen(id, comment_id, body.text))


@router.post("/{id}/comments/{comment_id}/undo")
def comment_undo(request: Request, id: str, comment_id: str):
    return execute(lambda: _comments(request, id).undo(id, comment_id))


@router.get("")
def project_list(request: Request, archived: bool = False):
    return {"projects": services(request).app_projects.list(archived)}


@router.post("/cover-preview")
def project_cover_preview(body: CoverDraft):
    return preview_cover(body)


@router.post("", status_code=201)
def project_create(request: Request, body: AppCreateArgs, ui_lang: Literal["en", "es"] | None = None):
    def create():
        try:
            return run_app_project_create(services(request), body, author={"kind": "person"})
        except ProjectCreationError as error:
            message = error.es if (ui_lang or body.lang) == "es" else str(error)
            raise HTTPException(400, {"error": message, "code": "project_creation_input"}) from error

    return execute(create)


@router.post("/{id}/voice-assistant/refresh")
def project_refresh_voice_assistant(request: Request, id: str, body: VoiceAssistantRevision):
    return execute(lambda: services(request).app_projects.refresh_voice_assistant(id, body.expected_revision))


@router.get("/{id}")
def project_get(request: Request, id: str, revision: str | None = None):
    def get():
        from ..canvas_palette import palette_source
        from ..canvas_typefaces import type_source
        project = services(request).app_projects.get(id, revision)
        source = palette_source(project["files"])
        if source:
            project["palette_file"] = source[0]
            if type_source(project["files"]):
                project["typeface_file"] = source[0]
        return project

    return execute(get)


class StartBody(BaseModel):
    expected_revision: str = Field(min_length=1, max_length=64)
    start_settings: dict


@router.get("/{id}/start-settings")
def project_start(request: Request, id: str):
    from ..app_start_settings import live_start
    return execute(lambda: live_start(services(request).app_projects, id))


@router.post("/{id}/start-settings")
def project_start_save(request: Request, id: str, body: StartBody):
    from ..app_start_settings import save_start
    return execute(lambda: save_start(services(request).app_projects, id, body.expected_revision,
                                      body.start_settings, author={"kind": "person"}))


class PaletteBody(BaseModel):
    expected_revision: str = Field(min_length=1, max_length=64)
    choice: str = Field(min_length=1, max_length=64)
    lang: Literal["es", "en"] = "en"


@router.get("/{id}/palette")
def project_palette(request: Request, id: str):
    from ..canvas_palette import palette_source, palette_options

    def options():
        project = services(request).app_projects.get(id)
        source = palette_source(project["files"])
        if not source:
            raise LookupError("No compatible palette")
        return palette_options(project, source)

    return execute(options)


class PaletteSample(BaseModel):
    color: str | None = Field(None, max_length=16)
    data_url: str | None = None
    lang: Literal["es", "en"] = "en"


@router.post("/{id}/palette/sample")
def project_palette_sample(request: Request, id: str, body: PaletteSample):
    from ..canvas_palette import sample_palette

    return execute(lambda: sample_palette(services(request).app_projects.get(id), **body.model_dump()))


@router.post("/{id}/palette")
def project_palette_save(request: Request, id: str, body: PaletteBody):
    from ..canvas_palette import apply_palette

    return execute(lambda: apply_palette(services(request).app_projects, id, body.expected_revision,
                                         body.choice, body.lang))


@router.get("/{id}/typefaces")
def project_typefaces(request: Request, id: str):
    from ..canvas_typefaces import type_options
    return execute(lambda: type_options(services(request).app_projects.get(id), preview=True))


@router.post("/{id}/typefaces")
def project_typefaces_save(request: Request, id: str, body: PaletteBody):
    from ..canvas_typefaces import apply_typefaces
    return execute(lambda: apply_typefaces(services(request).app_projects, id, body.expected_revision,
                                           body.choice, body.lang))


class VariantBody(BaseModel):
    revision: str
    name: str


@router.post("/{id}/variants", status_code=201)
def project_variant(request: Request, id: str, body: VariantBody):
    return execute(lambda: create_variant(services(request).app_projects, id, body.revision, body.name,
                                          author={"kind": "person"}))


@router.get("/{id}/shared-workspace")
def project_workspace(request: Request, id: str):
    return execute(lambda: shared_workspace(services(request).app_projects, id))


@router.post("/{id}/shared-workspace")
def project_workspace_link(request: Request, id: str):
    return execute(lambda: link_shared_workspace(services(request).app_projects, id))


@router.post("/{id}/publish")
def project_publish(request: Request, id: str):
    return execute(lambda: publish_project(services(request).app_projects, id))


@router.get("/{id}/compare")
def project_compare(request: Request, id: str, base_revision: str | None = None,
                    target_revision: str | None = None, path: str | None = None):
    return execute(lambda: compare_project_revisions(services(request).app_projects, id, base_revision, target_revision, path))


def _encode_revision(change):
    return f'id: {change["revision"]}\nevent: revision\ndata: {json.dumps(change, separators=(",", ":"))}\n\n'


async def revision_stream(projects, id, baseline):
    with projects.revision_events.subscribe(id) as queue:
        try:
            cursor, latest, change = await run_in_threadpool(projects.revision_cursor, id, baseline)
            yield "retry: 500\n\n"
            if change:
                yield _encode_revision(change)
            # A bounded connection also lets the HTTP server drain during shutdown.
            loop = asyncio.get_running_loop()
            deadline = loop.time() + 30
            while loop.time() < deadline:
                try:
                    notification = await asyncio.wait_for(queue.get(), min(10, deadline - loop.time()))
                except TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                if notification is None:
                    return
                sequence, change = notification
                if sequence <= cursor:
                    continue
                if change["previous_revision"] != latest:
                    # A lagging subscriber can catch up from the last snapshot it received.
                    cursor, latest, change = await run_in_threadpool(projects.revision_cursor, id, latest)
                    if change:
                        yield _encode_revision(change)
                    continue
                cursor, latest = sequence, change["revision"]
                yield _encode_revision(change)
        except LookupError:
            # An archived project closes its stream.
            return


@router.get("/{id}/turn-source")
def project_turn_source(request: Request, id: str, path: str = Query(max_length=512)):
    return execute(lambda: turn_source(services(request).app_projects.get(id), path))


class EditTurnBody(BaseModel):
    turn: str = Field(pattern=r"^[a-f0-9-]{36}$")
    lang: Literal["es", "en"]
    active: bool = True


@router.post("/{id}/edit-turn")
def bind_edit_turn(request: Request, id: str, body: EditTurnBody):
    out = execute(lambda: services(request).app_projects.bind_edit_turn(id, body.turn, body.lang, body.active))
    if not body.active:
        request.app.state.proposals.turn_ended(id)      # the turn is over: its proposal is ready to be decided
    return out


class AgentEditsBody(BaseModel):
    mode: Literal["propose", "direct"]


@router.post("/{id}/agent-edits")
def set_agent_edits(request: Request, id: str, body: AgentEditsBody):
    return execute(lambda: services(request).app_projects.set_agent_edits(id, body.mode))


@router.get("/{id}/proposals")
def project_proposals(request: Request, id: str, lang: Literal["es", "en"] = "es"):
    """The proposals of a project, with the place of each change in the open page."""
    return execute(lambda: request.app.state.proposals.shown(id, lang=lang))


@router.get("/{id}/edit-rejections")
def project_edit_rejections(request: Request, id: str, turn: str | None = Query(None, max_length=36)):
    return execute(lambda: services(request).app_projects.edit_rejections(id, turn))


@router.get("/{id}/panel-tools")
def project_panel_tools(request: Request, id: str):
    return execute(lambda: services(request).app_projects.panel_tools(id))


@router.get("/{id}/events")
def project_events(request: Request, id: str, revision: str | None = None):
    projects = services(request).app_projects
    execute(lambda: projects._directory(id))
    baseline = request.headers.get("last-event-id") or revision
    return StreamingResponse(revision_stream(projects, id, baseline), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.put("/{id}")
def project_update(request: Request, id: str, body: AppUpdateArgs, ui_lang: Literal["en", "es"] = "en"):
    return execute(lambda: services(request).app_projects.update(
        id, body.files, body.expected_revision, examples=body.examples, tokens_id=body.tokens_id, lang=ui_lang))


@router.post("/{id}/undo-change")
def project_undo_change(request: Request, id: str, body: AppChangeUndoArgs):
    return execute(lambda: services(request).app_projects.undo_change(
        id, body.change_id, body.expected_revision, body.expected_updated_ts, author={"kind": "person"}))


@router.post("/{id}/undo")
def project_undo(request: Request, id: str, body: AppUndoArgs):
    if body.revision is None:
        raise HTTPException(400, "Choose a source revision to restore")
    return execute(lambda: services(request).app_projects.undo(
        id, body.expected_revision, body.expected_updated_ts, body.revision, author={"kind": "person"},
        redo=body.redo))


@router.post("/{id}/archive")
def project_archive(request: Request, id: str, body: AppArchiveArgs):
    return execute(lambda: services(request).app_projects.archive(id, **body.model_dump(exclude={"id"})))


@router.post("/{id}/delete")
def project_delete(request: Request, id: str, body: AppDeleteBody):
    return execute(lambda: services(request).app_projects.delete(id, **body.model_dump()))


@router.post("/{id}/source-edit")
def project_edit_source(request: Request, id: str, body: AppSourceEditArgs):
    return execute(lambda: services(request).app_projects.edit_source(
        id, **body.model_dump(exclude={"id"}), author={"kind": "person"}))


class CanvasEditBody(AppCanvasEditArgs):
    target_presentation: dict | None = None


@router.post("/{id}/canvas-edit")
def project_canvas_edit(request: Request, id: str, body: CanvasEditBody):
    return execute(lambda: services(request).app_projects.canvas_edit(
        id, **body.model_dump(exclude={"id"}), author={"kind": "person"}, project_fields=True))


@router.get("/{id}/canvas-edit/scale")
def project_canvas_scale(request: Request, id: str, revision: str, path: str = "/",
                         root_font_px: float = Query(16, gt=0, le=1000)):
    return execute(lambda: services(request).app_projects.canvas_scale(id, revision, path, root_font_px))


@router.get("/{id}/source-count")
def project_source_count(request: Request, id: str, vsrc: str, path: str = "/"):
    return execute(lambda: services(request).app_projects.source_count(id, vsrc, path))


@router.post("/{id}/preview")
def project_preview(request: Request, id: str, body: AppPreviewArgs):
    return execute(lambda: services(request).app_projects.stop(id) if body.operation == "stop" else services(request).app_projects.preview(id, body.revision))


@router.get("/{id}/preview/open")
def project_preview_open(request: Request, id: str, path: str = "/", lang: str = "en"):
    es = lang.lower().startswith("es")
    headers = {"Cache-Control": "no-store"}
    if not path.startswith("/") or path.startswith("//") or "\\" in path or any(ord(char) < 32 for char in path):
        message = "Indica una ruta de la aplicación, como /transferir." if es else "Enter an application path, such as /transferir."
        return PlainTextResponse(message, status_code=400, headers=headers)
    try:
        url = services(request).app_projects.open_preview_url(id)
    except LookupError:
        message = "No se encuentra el proyecto." if es else "Application project not found."
        return PlainTextResponse(message, status_code=404, headers=headers)
    except (OSError, ValueError):
        message = ("No se pudo iniciar la vista previa. Vuelve a cargar este enlace o consulta el proyecto en Aplicaciones."
                   if es else "The preview could not start. Reload this link or check the project in Applications.")
        return PlainTextResponse(message, status_code=503, headers=headers)
    return RedirectResponse(url + path, status_code=307, headers=headers)


@router.post("/{id}/export")
def project_export(request: Request, id: str, body: AppExportArgs):
    def export():
        from pathlib import Path
        result = services(request).app_projects.export(id, body.revision, body.include_data, compare_sha256=body.compare_sha256)
        result["download_url"] = f'/api/app-projects/{id}/exports/{Path(result["path"]).name}'
        return result
    return execute(export)


@router.get("/{id}/exports/{filename}")
def project_bundle(request: Request, id: str, filename: str):
    import re
    if not re.fullmatch(r"[a-f0-9]{32}\.zip", filename):
        raise HTTPException(404, "Bundle not found")
    def download():
        path = services(request).app_projects._directory(id) / "exports" / filename
        if not path.is_file():
            raise HTTPException(404, "Bundle not found")
        return FileResponse(path, media_type="application/zip", filename="application.zip")
    return execute(download)


@router.get("/{id}/critique-loop")
def project_critique_loop(request: Request, id: str, lang: str = "en"):
    return execute(lambda: services(request).app_projects.critique_loop(id, lang))


@router.post("/{id}/critique-loop/round")
def project_critique_round(request: Request, id: str, body: AppCritiqueRoundBody):
    return execute(lambda: services(request).app_project_critique_round(id, **body.model_dump()))


@router.post("/{id}/critique-loop/undo")
def project_critique_undo(request: Request, id: str, body: AppCritiqueUndoBody):
    return execute(lambda: services(request).app_projects.undo_critique_round(id, **body.model_dump()))


@router.get("/{id}/cover.jpg")
def project_cover(request: Request, id: str, revision: str | None = Query(None, max_length=80)):
    """The top of the first page. 202 while it is being made (an older one is sent if there is one)."""
    def cover():
        path, current = services(request).covers.get(id, revision)
        if path is None:
            return JSONResponse({"ok": True, "state": "making"}, status_code=202, headers={"Retry-After": "3"})
        return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "max-age=604800" if current and revision else "no-store"})
    return execute(cover)


@router.get("/{id}/fonts")
def project_fonts(request: Request, id: str):
    return execute(lambda: app_project_fonts(services(request), id, AppProjectFontsBody()))


@router.post("/{id}/fonts")
def project_fonts_include(request: Request, id: str, body: AppProjectFontsBody):
    return execute(lambda: app_project_fonts(services(request), id, body, author={"kind": "person"}))


@router.post("/{id}/render")
def project_render(request: Request, id: str, body: AppRenderArgs):
    def capture():
        result = services(request).app_project_render(
            id, body.revision, body.widths, path=body.path, dark=body.dark, isolated=body.isolated, repeat=body.repeat)
        if body.isolated or body.repeat:
            from ..app_project_results import render_summary
            return render_summary(result)
        return result
    return execute(capture)


@router.post("/{id}/call")
def project_call(request: Request, id: str, body: AppCallArgs):
    return execute(lambda: services(request).app_project_call(id, **body.model_dump(exclude={"id"})))

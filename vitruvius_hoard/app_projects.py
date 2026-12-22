"""Versioned source projects, standalone export and owned preview processes."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import sqlite3
import stat
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from contextlib import closing, contextmanager
from functools import cache
from http.client import HTTPConnection, HTTPException
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from .app_canvas import CanvasSessions
from .app_canvas_edits import canvas_token_scale, plan_canvas_edit
from .app_creation import ProjectCreationError
from .app_markup import validate_attribute_quotes, validate_revision_markup
from .app_materials import describe_materials
from .app_preview import PreviewProxy, wait_for_ready_file
from . import app_critique_loop
from .app_revision_events import RevisionEvents, revision_change
from .app_runtime import validate_spec
from .app_source_map import form_control_edits, missing_form_control, sample_source_edit
from .app_source_map import BOOKING_PUBLIC_PAGE, SourceMapError, edit_source, first_changed_source, source_count, source_position, text_edit_proofs
from .booking import TEMPLATE as BOOKING_TEMPLATE, site_files
from .hoard_link.agentkit import AppError
from .hoard_link.atomic import write_json_atomic
from .html_attribute_quotes import literal_positions, normalize_html_attribute_quotes, recovered_quotes
from .preview_inspector import MAX_TEXT, presentation_fields
from .sites import settle
from .sites.media import MEDIA, keep_media, used_media
from .static_page import TEMPLATE as STATIC_PAGE_TEMPLATE, page_files as static_page_files
from .transfer_assistant.embedded import embedded_assistant_assets
from .transfer_assistant.voice_directory import VoiceDirectory
from .transfer_assistant import ENTRY as TRANSFER_ASSISTANT_ENTRY
from .transfer_assistant import FORM_ENTRY, form_assistant_files

# Previously shipped starter runtimes, normalized by starter_files' text read.
# These copies predate the optional template hook.
_LEGACY_STARTER_RUNTIMES = {
    "29bbdc519e5e42838904793f190e085eca277bf4377b55219becb615cd205fd9",
    "a8eb8d4b158b8147d374880480f02e74e1218c9b0e0a54e0ffaa5facca855ca9",
}
_PROJECT_SCAFFOLD_FILES = {"project.json", "layout.html", "pages/index.html"}
_FORM_CONTROL_LABELS = {
    "submit": ("submit button", "botón de enviar"),
    "reset": ("reset button", "botón de restablecer"),
    "button": ("button", "botón"),
    "select": ("select field", "campo de selección"),
    "textarea": ("multiline field", "campo de varias líneas"),
    "input:text": ("text field", "campo de texto"),
}

_TEMPLATES = [
    {"id": "work-board", "name": "Work board", "name_es": "Tablero de trabajo", "accent": "#355c7d", "fields": [
        {"name": "title", "label": "Task", "type": "text"}, {"name": "status", "label": "Status", "type": "choice", "choices": ["To do", "In progress", "Done"]}, {"name": "notes", "label": "Notes", "type": "text", "required": False}]},
    {"id": "reference-library", "name": "Reference library", "name_es": "Biblioteca de referencias", "accent": "#6b583a", "fields": [
        {"name": "title", "label": "Title", "type": "text"}, {"name": "category", "label": "Category", "type": "text"}, {"name": "source", "label": "Source", "type": "text", "required": False}, {"name": "reviewed", "label": "Reviewed", "type": "boolean"}]},
    {"id": "inventory", "name": "Inventory", "name_es": "Inventario", "accent": "#286c56", "fields": [
        {"name": "name", "label": "Item", "type": "text"}, {"name": "quantity", "label": "Quantity", "type": "number"}, {"name": "location", "label": "Location", "type": "text"}]},
    BOOKING_TEMPLATE,
    STATIC_PAGE_TEMPLATE,
]


_RECORD_STARTER_COPY = {
    "en": {
        "application": "Application",
        "overview": "Overview",
        "records": "Records",
        "count": "records in this application.",
        "manage": "Manage records",
        "current": "Current records",
        "search_records": "Search records",
        "search": "Search",
        "add": "Add a record",
        "saved": "Saved records",
        "back": "Back to records",
        "edit": "Edit record",
    },
    "es": {
        "application": "Aplicación",
        "overview": "Resumen",
        "records": "Registros",
        "count": "registros en esta aplicación.",
        "manage": "Gestionar registros",
        "current": "Registros actuales",
        "search_records": "Buscar registros",
        "search": "Buscar",
        "add": "Añadir un registro",
        "saved": "Registros guardados",
        "back": "Volver a registros",
        "edit": "Editar registro",
    },
}
_RECORD_FIELD_LABELS_ES = {
    "work-board": {"title": "Tarea", "status": "Estado", "notes": "Notas"},
    "reference-library": {"title": "Título", "category": "Categoría", "source": "Fuente", "reviewed": "Revisado"},
    "inventory": {"name": "Artículo", "quantity": "Cantidad", "location": "Ubicación"},
}
_BOARD_STATUS_LABELS_ES = {"To do": "Pendiente", "In progress": "En curso", "Done": "Hecho"}


def templates():
    return json.loads(json.dumps(_TEMPLATES))


def _literal(value):
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _standalone_runtime():
    return Path(__file__).with_name("app_runtime.py").read_text(encoding="utf-8")


def starter_files(name, template="work-board", description="", accent=None, fields=None, items=None, lang="en",
                  description_es=None):
    selected = next((row for row in templates() if row["id"] == template), None)
    if not selected:
        raise ProjectCreationError("Unknown application template", "Elige un punto de partida de la lista.")
    if not isinstance(name, str) or not name.strip():
        raise ProjectCreationError("Project needs a name", "Escribe un nombre para la aplicación.")
    colour = accent or selected["accent"]
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", colour):
        raise ProjectCreationError("accent must be a six-digit hex colour", "Indica un color hexadecimal de seis dígitos.")
    static = template == STATIC_PAGE_TEMPLATE["id"]
    locale = "es" if lang == "es" else "en"
    copy = _RECORD_STARTER_COPY[locale]
    page_description = description_es if locale == "es" and description_es is not None else description
    if fields is None:
        fields = selected["fields"]
        if locale == "es" and template in _RECORD_FIELD_LABELS_ES:
            labels = _RECORD_FIELD_LABELS_ES[template]
            for field in fields:
                field["label"] = labels[field["name"]]
                if template == "work-board" and field["name"] == "status":
                    field["choice_labels"] = dict(_BOARD_STATUS_LABELS_ES)
    spec = validate_spec({"format": "vitruvius-app/v1", "name": name, "description": page_description,
                          "fields": fields, "template": template})

    common = {
        "project.json": json.dumps(spec, ensure_ascii=False, indent=2) + "\n",
        "server.py": _standalone_runtime(),
        "Dockerfile": 'FROM python:3.13-slim\nWORKDIR /app\nCOPY . .\nEXPOSE 3000\nCMD ["python", "server.py", "--host", "0.0.0.0", "--port", "3000"]\n',
        "LICENSE": Path(__file__).with_name("LICENSE").read_text(encoding="utf-8"),
    }
    if static:
        return {**common, **static_page_files(name, colour, lang, page_description)}
    properties = []
    for field in spec["fields"]:
        kind = field["type"]
        typed = " | ".join(_literal(choice) for choice in field["choices"]) if kind == "choice" else {"text": "string", "number": "number", "boolean": "boolean"}[kind]
        properties.append(f'  {_literal(field["name"])}{"" if field.get("required", True) else "?"}: {typed};')
    contracts = "export interface RecordInput {\n" + "\n".join(properties) + "\n}\nexport interface AppRecord extends RecordInput { id: string; }\nexport type AppRoute = '/' | '/records' | `/records/${string}`;\n"
    css = f":root{{--accent:{colour};color-scheme:light}}" + """*{box-sizing:border-box}body{margin:0;background:#f4f3ed;color:#222d30;font:16px/1.6 system-ui,sans-serif}header,main,footer{max-width:1100px;margin:auto;padding:24px clamp(20px,5vw,56px)}header{display:flex;justify-content:space-between;gap:20px;flex-wrap:wrap;border-bottom:1px solid #c8cec9}nav{display:flex;gap:24px}a{color:#234a61;text-underline-offset:4px}h1{overflow-wrap:anywhere;font:clamp(34px,5vw,64px)/1.1 Georgia,serif;margin:16px 0}h2{font:28px/1.2 Georgia,serif;margin:32px 0 16px}p{max-width:65ch}section{margin-top:28px}button,input,select{font:inherit;min-height:44px}button{border:1px solid #233e3c;background:#e3eae2;color:#213c37;padding:8px 18px;cursor:pointer}input,select{width:100%;border:1px solid #8a9992;padding:8px;background:#fff;color:#222d30}input[type=checkbox]{width:22px;height:22px;min-height:22px}label{overflow-wrap:anywhere;display:flex;flex-direction:column;gap:6px}#record-form{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));align-items:end;gap:16px;margin:24px 0}.table-wrap{overflow-x:auto}table{width:100%;min-width:560px;border-collapse:collapse;background:#fff}th,td{text-align:left;vertical-align:top;border-bottom:1px solid #d2d9d3;padding:12px;overflow-wrap:anywhere}th{overflow-wrap:normal;white-space:nowrap;font-size:13px;font-weight:600;letter-spacing:.03em}td:first-child{font-weight:600}.search{display:flex;gap:12px;flex-wrap:wrap}.search label{flex:1;min-width:min(220px,100%)}.empty{padding:20px;background:#e8eee7}#status{min-height:24px;color:#234a61}a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid var(--accent);outline-offset:4px}::selection{background:#c9ddce;color:#182923}@media(max-width:600px){header{display:block}nav{margin-top:12px}th,td{padding:9px;font-size:14px}}@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto}}"""
    if template == "reference-library":
        css += "body{background:#eee8dd}header{border-bottom:2px solid #6b583a}h1{font-style:italic}table{background:#faf7ef}"
    elif template == "inventory":
        css += "body{background:#eaf0ed}h1{font-family:system-ui,sans-serif;font-size:clamp(32px,5vw,58px);font-weight:650}table{border-top:3px solid #286c56}"
    api = '''/** @typedef {import('../contracts').RecordInput} RecordInput */
/** @typedef {import('../contracts').AppRecord} AppRecord */
/** @param {string} path @param {string} method @param {unknown} [body] @returns {Promise<any>} */
async function request(path, method, body) {
  const response = await fetch(path, {method, headers: {'Content-Type': 'application/json'}, body: body === undefined ? undefined : JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `Request failed: ${response.status}`);
  return result;
}
/** @param {RecordInput} input @returns {Promise<AppRecord>} */
export const createRecord = (input) => request('/actions/create', 'POST', input);
/** @param {string} id @param {Partial<RecordInput>} input @returns {Promise<AppRecord>} */
export const updateRecord = (id, input) => request('/actions/update', 'POST', {...input, id});
/** @param {string} id @returns {Promise<{ok:boolean}>} */
export const deleteRecord = (id) => request('/actions/delete', 'POST', {id});
/** @param {string} id @returns {`/records/${string}`} */
export const recordPath = (id) => `/records/${encodeURIComponent(id)}`;
'''
    client = '''import {createRecord, updateRecord, deleteRecord, recordPath} from './api.js';
const es = document.documentElement.lang === 'es';
const form = document.querySelector('#record-form');
const status = document.querySelector('#status');
const dirty = new Set();
if (form) for (const event of ['input', 'change']) EventTarget.prototype.addEventListener.call(form, event, e => { if (e.target instanceof HTMLInputElement || e.target instanceof HTMLSelectElement) dirty.add(e.target.name); });
if (form instanceof HTMLFormElement && status) {
  EventTarget.prototype.addEventListener.call(form, 'submit', async (event) => {
    event.preventDefault();
    const button = Element.prototype.querySelector.call(form, 'button');
    if (button) button.disabled = true;
    try {
      const spec = {fields: JSON.parse(Element.prototype.getAttribute.call(form, 'data-fields') || '[]')};
      const values = Object.fromEntries(spec.fields.map(field => {
        const input = HTMLFormControlsCollection.prototype.namedItem.call(Object.getOwnPropertyDescriptor(HTMLFormElement.prototype, 'elements').get.call(form), field.name);
        if (!(input instanceof HTMLInputElement || input instanceof HTMLSelectElement)) throw new Error('Missing field: '+field.name);
        return [field.name, field.type === 'boolean' ? input instanceof HTMLInputElement && input.checked : field.type === 'number' ? Number(input.value) : input.value];
      }));
      const id = Element.prototype.getAttribute.call(form, 'data-id');
      const captured = JSON.stringify(values);
      const row = id ? await updateRecord(id, Object.fromEntries(Object.entries(values).filter(([name]) => dirty.has(name)))) : await createRecord(values);
      Element.prototype.setAttribute.call(form, 'data-id', row.id);
      const now = Object.fromEntries(spec.fields.map(field => { const input = HTMLFormControlsCollection.prototype.namedItem.call(Object.getOwnPropertyDescriptor(HTMLFormElement.prototype, 'elements').get.call(form), field.name); return [field.name, input instanceof HTMLInputElement || input instanceof HTMLSelectElement ? field.type === 'boolean' ? input instanceof HTMLInputElement && input.checked : field.type === 'number' ? Number(input.value) : input.value : null]; }));
      if (JSON.stringify(now) === captured) location.assign(recordPath(row.id));
      else status.textContent = es ? 'Datos guardados. Tus cambios posteriores siguen en el formulario.'
        : 'Submitted values saved. Your newer edits are still here.';
    } catch (error) { status.textContent = es ? 'No se pudo guardar el registro.' : (error instanceof Error ? error.message : String(error)); }
    finally { if (button) button.disabled = false; }
  });
}
const remove = document.querySelector('#delete-record');
if (remove instanceof HTMLButtonElement && status) remove.addEventListener('click', async () => {
  remove.disabled = true;
  try { await deleteRecord(remove.dataset.id || ''); location.assign('/records'); }
  catch (error) { status.textContent = error instanceof Error ? error.message : String(error); remove.disabled = false; }
});
'''
    files = {
        **common,
        "layout.html": (
            f'<!doctype html><html lang="{locale}"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1"><title>{{name}}</title>'
            '<link rel="stylesheet" href="/assets/style.css"></head><body><header><strong>{{name}}</strong>'
            f'<nav aria-label="{copy["application"]}"><a href="/">{copy["overview"]}</a>'
            f'<a href="/records">{copy["records"]}</a></nav></header>'
            '<main>{{content}}</main><footer><p id="status" role="status" aria-live="polite"></p></footer>'
            '<script type="module" src="/assets/client.js"></script></body></html>'
        ),
        "pages/index.html": (
            '<h1>{{name}}</h1><p>{{description}}</p>'
            f'<section><h2>{copy["overview"]}</h2><p>' '{{count}} ' f'{copy["count"]}</p>'
            f'<a href="/records">{copy["manage"]}</a></section><section><h2>{copy["current"]}</h2>'
            '<div class="table-wrap">{{table}}</div></section>'
        ),
        "pages/records/index.html": (
            f'<h1>{copy["records"]}</h1><form class="search" action="/records" method="get">'
            f'<label>{copy["search_records"]}' '<input name="q" value="{{query}}" type="search"></label>'
            f'<button type="submit">{copy["search"]}</button></form><section><h2>{copy["add"]}</h2>'
            '{{form}}</section>' f'<section><h2>{copy["saved"]}</h2>'
            '<div class="table-wrap">{{table}}</div></section>'
        ),
        "pages/records/[id].html": (
            '<h1>{{record_title}}</h1>'
            f'<p><a href="/records">{copy["back"]}</a></p><section><h2>{copy["edit"]}</h2>'
            '{{form}}</section>'
        ),
        "assets/style.css": css, "assets/api.js": api, "assets/client.js": client,
        "contracts.d.ts": contracts,
        "tsconfig.json": json.dumps({"compilerOptions": {"allowJs": True, "checkJs": True, "noEmit": True, "target": "ES2022", "module": "ESNext", "moduleResolution": "Bundler", "lib": ["ES2022", "DOM"]}, "include": ["assets/api.js", "contracts.d.ts"]}, indent=2),
        "README.md": f'# {name}\n\nRun `python server.py --port 3000` and open http://127.0.0.1:3000. Python 3.10+; no packages or workbench required. SQLite data is stored in data/app.db. Edit pages/*.html, layout.html, assets and project.json; restart after editing to use the changed source.\n\nPages are discovered from the pages directory, with index.html and [parameter].html paths. JSON operations are available through /api/records and POST /actions/create, /actions/update, /actions/delete. /api/schema and /api/routes describe the project. contracts.d.ts and the annotated API client share the field types; run `tsc -p tsconfig.json` if TypeScript is installed.\n\nGenerated application source belongs to the exported project. It uses an ordinary local HTTP server, without account, authentication or external service setup. Add production infrastructure appropriate to your deployment.\n',
    }
    if template == "booking":
        if lang not in ("es", "en"):
            raise ValueError("Booking language must be es or en")
        copy = {"es": description_es if description_es is not None else description, "en": description}
        files.update(site_files(spec, colour, items, lang, copy))
    return files


class AppProjects:
    def __init__(self, data_dir, host_port=5191, *, token_name=None, form_chat=None, prepare_form_chat=None):
        self.root = Path(data_dir) / "app-projects"
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self._edit_turns = {}
        self.processes = {}
        self.proxies = {}
        self._voice_directory = None
        self.host_port = host_port
        self.token_name = token_name or (lambda _: None)
        self.form_chat = form_chat
        self.prepare_form_chat = prepare_form_chat
        self.canvas = CanvasSessions()
        self.revision_events = RevisionEvents()

    @staticmethod
    def _archived(root, index):
        # Earlier creation undos left an empty marker. An explicit index state takes precedence.
        return index["archived"] if "archived" in index else (root / "archived").exists()

    def _project_path(self, id):
        if not re.fullmatch(r"[a-f0-9]{16}", id):
            raise ValueError("Invalid project id")
        return self.root / id

    def _load_index(self, id, *, include_archived=False):
        root = self._project_path(id)
        try:
            index = json.loads((root / "project-index.json").read_text(encoding="utf-8"))
        except FileNotFoundError as error:
            raise LookupError("Application project not found") from error
        if not include_archived and self._archived(root, index):
            raise LookupError("Application project not found")
        return root, index

    def _directory(self, id):
        return self._load_index(id)[0]

    def bind_edit_turn(self, id, turn, lang, active):
        with self.lock:
            self._directory(id)
            self._expire_edit_turns()
            if active:
                registered = self._edit_turns.get(turn)
                if registered is not None:
                    if registered["id"] != id:
                        return {"active": False}
                    registered["until"] = time.monotonic() + 900
                    return {"active": True}
                if len(self._edit_turns) >= 128:
                    return {"active": False}
                self._edit_turns[turn] = {"id": id, "lang": lang, "until": time.monotonic() + 900, "rejects": 0}
            elif self._edit_turns.get(turn, {}).get("id") == id:
                del self._edit_turns[turn]
            return {"active": active}

    def credit_assistant_removal(self, id, revision, updated_ts):
        """Credit only the removal saved by the matching Conversation tool call."""
        with self.lock:
            root, index = self._load_index(id)
            for step in reversed(index.get("history", [])):
                author = step.get("author") or {}
                if (step["revision"] == revision and step.get("ts") == updated_ts
                        and step.get("removed_controls") and author.get("kind") == "agent"):
                    if author.get("via") == "copilot":
                        return False
                    step["author"] = {**author, "via": "copilot"}
                    write_json_atomic(root / "project-index.json", index)
                    return True
            return False


    def _expire_edit_turns(self):
        now = time.monotonic()
        self._edit_turns = {key: state for key, state in self._edit_turns.items() if state["until"] > now}

    def edit_turn(self, id):
        with self.lock:
            self._expire_edit_turns()
            for key, state in reversed(self._edit_turns.items()):
                if state["id"] == id:
                    return key, state["lang"]
            # A malformed ID can inherit an unambiguous locale, but not a project or its stop counter.
            if not re.fullmatch(r"[a-f0-9]{16}", id) and len(self._edit_turns) == 1:
                return None, next(iter(self._edit_turns.values()))["lang"]
            return None, None

    def reset_edit_rejections(self, turn):
        with self.lock:
            if turn in self._edit_turns:
                self._edit_turns[turn]["rejects"] = 0

    @staticmethod
    def _diagnostic_paths(root):
        return root / "edit-rejections.previous.jsonl", root / "edit-rejections.jsonl"

    def record_edit_rejection(self, id, tool, arguments, error, turn):
        with self.lock:
            try:
                root = self._directory(id)
            except (LookupError, ValueError):
                root = self.root
                turn = None
            if root != self.root and root.resolve() != self.root.resolve() / root.name:
                return
            previous, current = self._diagnostic_paths(root)
            if any(path.is_symlink() for path in (previous, current)):
                return
            attempt = arguments.get("replacements", [])
            if not isinstance(attempt, list):
                attempt = []
            if tool == "app_project_patch" and "replacements" not in arguments and (
                all(isinstance(arguments.get(name), str) for name in ("file", "old", "new"))
            ):
                attempt = [arguments]
            snippets = [
                {name: str(row.get(name, ""))[:300] for name in ("file", "old", "new")}
                for row in attempt[:64] if isinstance(row, dict)
            ]
            if not snippets and isinstance(arguments.get("change"), dict):
                snippets = [{"new": json.dumps(arguments["change"], ensure_ascii=False)[:300]}]
            if not snippets and isinstance(arguments.get("files"), dict):
                snippets = [{"file": str(path)[:300], "new": str(text)[:300]}
                            for path, text in list(arguments["files"].items())[:64]]
            state = self._edit_turns.get(turn)
            count = 0
            if state is not None:
                state["rejects"] += 1
                count = state["rejects"]
            file = error.details.get("file") or (snippets[0].get("file") if snippets else None)
            if not file and isinstance(arguments.get("vsrc"), str):
                file = arguments["vsrc"].rsplit(":", 2)[0]
            row = {"id": uuid.uuid4().hex, "time": time.time(), "turn": turn, "tool": tool,
                   "code": error.code, "message": error.message[:600], "file": str(file or "")[:300],
                   "replacements": snippets, "omitted_replacements": max(0, len(attempt) - 64),
                   "consecutive": count}
            line = json.dumps(row, ensure_ascii=True, separators=(",", ":")).encode("ascii") + b"\n"
            # Two bounded generations. Existing entries are never edited.
            if current.is_file():
                with current.open("rb") as stream:
                    rotate = current.stat().st_size + len(line) > 768 * 1024 or sum(1 for _ in stream) >= 32
                if rotate:
                    current.replace(previous)
            with current.open("ab") as stream:
                stream.write(line)
            return row

    _PANEL_TOOLS_KEEP = 32
    _PANEL_SHAPE_FINISH = frozenset({
        "tool_calls", "function_call", "stop", "length", "content_filter", "end_turn", "max_tokens",
        "tool_use", "stop_sequence", "interrupted", "cancelled", "other", "unknown",
    })

    def record_panel_tools(self, id, diagnosis):
        """Keep the agent's first-round report for a panel turn of this project: whether
        the canvas edit tools were offered and, if not, a reason code and a count."""
        reason = diagnosis.get("reason")
        candidates = diagnosis.get("candidates")
        if (type(diagnosis.get("edit_tools")) is not bool or not isinstance(reason, str)
                or not re.fullmatch(r"[a-z_]{1,40}", reason)
                or type(candidates) is not int or not 0 <= candidates <= 99):
            return None
        with self.lock:
            root = self._directory(id)
            if root.resolve() != self.root.resolve() / root.name:
                return None
            turn = next((key for key, state in reversed(self._edit_turns.items())
                         if state["id"] == id and state["until"] > time.monotonic()), None)
            row = {"time": time.time(), "turn": turn, "edit_tools": diagnosis["edit_tools"],
                   "reason": reason, "candidates": candidates}
            return self._append_panel_diagnostic(root / "panel-tools.jsonl", row)

    def record_panel_edit_shape(self, id, report):
        """Store only bounded, validated measurements from the relay."""
        shape = self.validate_panel_edit_shape(report)
        if shape is None:
            return None
        with self.lock:
            root = self._directory(id)
            if root.resolve() != self.root.resolve() / root.name:
                return None
            return self._append_panel_diagnostic(root / "panel-edit-shapes.jsonl", {"time": time.time(), **shape})

    @classmethod
    def validate_panel_edit_shape(cls, report):
        enums = {
            "transport": ("native", "text"),
            "finish_reason": cls._PANEL_SHAPE_FINISH,
            "cut": ("none", "straight_quote", "reserved_marker", "end_of_stream"),
            "stage": ("parser", "dispatch", "application", "truncated"),
        }
        shape = {key: report.get(key) for key in enums}
        if any(not isinstance(value, str) or value not in enums[key] for key, value in shape.items()):
            return None
        for key in ("tools_sent", "context_tokens", "round"):
            value = report.get(key)
            if type(value) is not int or not (1 if key == "round" else 0) <= value <= 16_777_216:
                return None
            shape[key] = value
        fields = report.get("fields")
        if not isinstance(fields, list) or len(fields) > 64:
            return None
        shape["fields"] = []
        for field in fields:
            if not isinstance(field, dict):
                return None
            measured = {}
            for side in ("old", "new"):
                lengths = field.get(side)
                if not isinstance(lengths, dict):
                    return None
                measured[side] = {}
                for key in ("raw", "parsed"):
                    value = lengths.get(key)
                    if value is not None and (type(value) is not int or not 0 <= value <= 16_777_216):
                        return None
                    measured[side][key] = value
                form = lengths.get("argument_form")
                if measured[side]["raw"] is not None and form in ("top_level_string", "nested_json"):
                    measured[side]["argument_form"] = form
            shape["fields"].append(measured)
        return shape

    def _append_panel_diagnostic(self, path, row):
        if path.is_symlink():
            return None
        lines = self._panel_diagnostic_lines(path)[-(self._PANEL_TOOLS_KEEP - 1):]
        lines.append(json.dumps(row, ensure_ascii=True, separators=(",", ":")).encode("ascii"))
        # A fresh, exclusive temporary inside the verified project directory.
        handle, temporary = tempfile.mkstemp(prefix=f".{path.stem}-", suffix=".tmp", dir=path.parent)
        try:
            with os.fdopen(handle, "wb") as stream:
                stream.write(b"\n".join(lines) + b"\n")
            os.replace(temporary, path)
        except BaseException:
            try:
                os.unlink(temporary)
            except OSError:
                pass
            raise
        return row

    @staticmethod
    def _panel_diagnostic_lines(path):
        if not path.is_file() or path.is_symlink():
            return []
        with path.open("rb") as stream:
            offset = max(0, stream.seek(0, os.SEEK_END) - 256 * 1024)
            stream.seek(offset)
            if offset:
                stream.readline()
            return stream.read().splitlines()

    def panel_tools(self, id):
        with self.lock:
            root = self._directory(id)
            if root.resolve() != self.root.resolve() / root.name:
                raise LookupError("Project diagnostics not found")
            def rows(filename):
                for line in self._panel_diagnostic_lines(root / filename)[-self._PANEL_TOOLS_KEEP:]:
                    try:
                        yield json.loads(line)
                    except (ValueError, RecursionError):
                        continue

            report = {"turns": list(rows("panel-tools.jsonl"))}
            shapes = [{"time": row["time"], **shape}
                      for row in rows("panel-edit-shapes.jsonl") if isinstance(row, dict)
                      and type(row.get("time")) in {float, int}
                      and (shape := self.validate_panel_edit_shape(row)) is not None]
            if shapes:
                report["edit_shapes"] = shapes
            return report

    def edit_rejections(self, id, turn=None):
        with self.lock:
            root = self._directory(id)
            if root.resolve() != self.root.resolve() / root.name:
                raise LookupError("Project diagnostics not found")
            rows = []
            for path in self._diagnostic_paths(root):
                if path.is_file() and not path.is_symlink():
                    with path.open("rb") as stream:
                        recent = stream.read(768 * 1024).splitlines()
                    for line in recent:
                        try:
                            row = json.loads(line)
                        except (ValueError, UnicodeError):
                            continue
                        if not turn or row.get("turn") == turn:
                            rows.append(row)
            return {"rejections": rows}

    @staticmethod
    def _read_snapshot(root, revision):
        return json.loads((root / "revisions" / revision / "snapshot.json").read_text(encoding="utf-8"))

    def family_metadata(self, id):
        with self.lock:
            _, index = self._load_index(id)
            return {"id": index["id"], "name": index["name"]}

    def get(self, id, revision=None):
        with self.lock:
            root, index = self._load_index(id)
            selected = revision or index["revision"]
            if selected not in index["revisions"]:
                raise LookupError("Project revision not found")
            snapshot = self._read_snapshot(root, selected)
            public = self._public_index(index, include_materials=True)
            return {**public, "selected_revision": selected, "files": snapshot["files"], "source_sha256": snapshot["source_sha256"], "preview": self.status(id)}

    def _with_materials(self, entry):
        if not entry.get("examples") and not entry.get("tokens_id"):
            return entry
        return {**entry, "materials": describe_materials(entry, self.token_name)}

    def list(self, archived=False):
        with self.lock:
            result = []
            for path in sorted(self.root.glob("*/project-index.json")):
                if path.parent.name.startswith(".retired-"):
                    continue
                item = json.loads(path.read_text(encoding="utf-8"))
                if self._archived(path.parent, item) == archived:
                    metadata = self._public_index(item)
                    if archived:
                        metadata["archived"] = True
                    result.append({**metadata, "preview": self.status(item["id"])})
            return sorted(result, key=lambda item: item["updated_ts"], reverse=True)

    def _set_archived(self, root, index, archived):
        id = index["id"]
        if archived:
            self.stop(id)
        updated = {**index, "archived": archived, "updated_ts": max(time.time(), index["updated_ts"] + 0.000001)}
        write_json_atomic(root / "project-index.json", updated)
        if archived:
            self.revision_events.close_project(id)
        return updated

    def archive(self, id, expected_revision, confirm=False, operation="archive", expected_updated_ts=None, lang="en"):
        es = lang == "es"
        if operation not in ("archive", "restore"):
            raise ValueError("Choose archive or restore.")
        if confirm is not True:
            raise AppError("confirm_required",
                           "Confirma que quieres cambiar el estado del proyecto." if es else "Confirm the project state change.")
        archived = operation == "archive"
        with self.lock:
            root, index = self._load_index(id, include_archived=True)
            if (index["revision"] != expected_revision
                    or expected_updated_ts is not None and index["updated_ts"] != expected_updated_ts):
                raise AppError("conflict",
                               "La versión o el estado del proyecto ha cambiado. Vuelve a cargarlo."
                               if es else "The project revision or state changed. Reload the project.")
            changed = self._archived(root, index) != archived
            if changed:
                index = self._set_archived(root, index, archived)
            result = {"id": id, "revision": index["revision"], "archived": archived,
                      "updated_ts": index["updated_ts"], "changed": changed}
            if changed:
                result["undo"] = {"tool": "app_project_archive", "arguments": {
                    "id": id, "expected_revision": index["revision"], "expected_updated_ts": index["updated_ts"],
                    "operation": "restore" if archived else "archive", "confirm": True, "lang": lang,
                }}
            return result

    @staticmethod
    def _deletion_stat(path, es):
        info = path.lstat()
        is_reparse_point = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        if is_reparse_point or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
            raise AppError("unsafe_project_data",
                           "El proyecto contiene un enlace o un tipo de archivo que no se puede borrar."
                           if es else "The project contains a link or file type that cannot be deleted.")
        return info

    @classmethod
    def _deletion_inventory(cls, root, es):
        directories = []
        pending = [root]
        files = []
        while pending:
            directory = pending.pop()
            directories.append(directory.relative_to(root))
            for entry in directory.iterdir():
                info = cls._deletion_stat(entry, es)
                if stat.S_ISDIR(info.st_mode):
                    pending.append(entry)
                else:
                    files.append((entry.relative_to(root), info.st_size))
        return directories, files

    def delete(self, id, expected_revision, expected_updated_ts, confirm=False, lang="en"):
        es = lang == "es"
        if confirm is not True:
            raise AppError("confirm_required",
                           "Confirma que quieres borrar definitivamente el proyecto."
                           if es else "Confirm that you want to permanently delete the project.")
        with self.lock:
            root = self._project_path(id)
            try:
                # Check from the volume root before opening anything inside the archive.
                for parent in reversed(Path(os.path.abspath(root)).parents):
                    self._deletion_stat(parent, es)
                self._deletion_stat(root, es)
                self._deletion_stat(root / "project-index.json", es)
                _, index = self._load_index(id, include_archived=True)
            except (FileNotFoundError, LookupError, NotADirectoryError) as error:
                raise AppError("not_found", "No se ha encontrado el proyecto." if es
                               else "Application project not found") from error
            if index.get("id") != id:
                raise AppError("unsafe_project_data", "El registro no corresponde al proyecto." if es
                               else "The stored record does not match this project.")
            if not self._archived(root, index):
                raise AppError("project_active", "Archiva el proyecto antes de borrarlo." if es
                               else "Archive the project before deleting it.", status=409)
            if index["revision"] != expected_revision or index["updated_ts"] != expected_updated_ts:
                raise AppError("conflict", "El proyecto ha cambiado. Vuelve a cargar la lista de archivados." if es
                               else "The project changed. Reload the archived projects.")

            retired = root.with_name(f".retired-{id}")
            try:
                self.stop(id)
                directories, files = self._deletion_inventory(root, es)
                if os.path.lexists(retired):
                    raise FileExistsError(retired)
                # The same-volume rename removes the intact project from the workspace in one step.
                root.rename(retired)
            except OSError as error:
                raise AppError("delete_failed",
                               "No se ha podido retirar la carpeta. El proyecto sigue intacto en Archivados y puedes restaurarlo."
                               if es else "Could not move the folder. The project is intact in Archived and can be restored.",
                               status=500) from error

            self.revision_events.close_project(id)
            receipt = {"id": id, "name": index["name"], "path": str(root), "deleted": True,
                       "files": 0, "bytes": 0, "cleanup_complete": True}
            try:
                for path, size in reversed(files):
                    (retired / path).unlink()
                    receipt["files"] += 1
                    receipt["bytes"] += size
                for path in reversed(directories):
                    (retired / path).rmdir()
            except OSError:
                receipt.update(
                    cleanup_complete=False, remaining_path=str(retired),
                    warning=(f"Proyecto borrado. Queda pendiente limpiar la carpeta {retired}."
                             if es else f"Project deleted. The folder {retired} still needs cleanup."),
                )
            return receipt


    def edit_source(self, id, vsrc, tag, expected_revision, change, lang="en", *, actor=None, target=None,
                    author=None, reject_unchanged=False, remove_controls=None):
        with self.lock:
            current = self.get(id)
            if current["revision"] != expected_revision:
                raise ValueError(
                    "La revisión cambió. Abre la vista previa actual." if lang == "es"
                    else "The revision changed. Open the current preview."
                )
            filename = None
            source = None
            try:
                filename, line, column = source_position(vsrc)
                source = current["files"].get(filename)
                if source is None:
                    raise SourceMapError("The source file has changed. Open the current preview.",
                                         "El fichero fuente ha cambiado. Abre la vista previa actual.")
                normalized, quotes_normalized = normalize_html_attribute_quotes(source)
                updated = edit_source(normalized, line, column, tag, change)
            except SourceMapError as error:
                if reject_unchanged:
                    details = self._source_edit_details(current, filename, source, vsrc)
                    raise AppError("source_position", error.spanish if lang == "es" else str(error),
                                   details=details) from error
                if lang == "es":
                    raise ValueError(error.spanish) from error
                raise
            if updated == source:
                self._explicit_control_removals((), remove_controls, lang)
                if reject_unchanged:
                    message = ("La posición existe, pero el valor pedido ya está aplicado."
                               if lang == "es" else "The position exists, but the requested value is already applied.")
                    raise AppError("no_source_change", message,
                                   details=self._source_edit_details(current, filename, source, vsrc))
                return current
            target = {**(target or {}), "vsrc": vsrc}
            presentation = self._edit_presentation(tag, change) if change["kind"] == "text" else None
            saved = self.update(id, {filename: updated}, expected_revision, actor=actor,
                                target=target, author=author, target_presentation=presentation, lang=lang,
                                remove_controls=remove_controls)
            if quotes_normalized:
                saved["quotes_normalized"] = saved.get("quotes_normalized", 0) + quotes_normalized
            return saved

    @staticmethod
    def _source_edit_details(project, filename, source, vsrc):
        details = {"file": filename, "position": vsrc}
        example = sample_source_edit(source, filename) if source else None
        if example:
            details["example"] = {"id": project["id"], "expected_revision": project["revision"], **example}
        return details

    def canvas_scale(self, id, revision, path="/", root_font_px=16):
        with self.lock:
            current = self.get(id, revision)
            served, html = self._preview_html(id, path)
            if served != revision:
                raise ValueError("The preview changed before its token scale could be read.")
            return {"scale": canvas_token_scale(current["files"], html, path, root_font_px)}

    @staticmethod
    def _edit_presentation(tag, change, supplied=None):
        result = {"tag": tag.lower()[:40], **presentation_fields(supplied)}
        if change["kind"] == "text":
            result["text"] = change["value"][:MAX_TEXT]
        return result

    def canvas_edit(self, id, vsrc, tag, expected_revision, change, path="/", operation="apply",
                    expected_count=None, root_font_px=16, lang="en", *, actor=None, author=None,
                    target_presentation=None, project_fields=False, remove_controls=None):
        with self.lock:
            current = self.get(id)
            if current["revision"] != expected_revision or current["preview"]["state"] != "running":
                raise ValueError("La revisión cambió. Selecciona el elemento en la vista previa actual." if lang == "es"
                                 else "The revision changed. Select the element in the current preview.")
            try:
                _, html = self._preview_html(id, path, revision=expected_revision)
                changes, target, scale, token, count = plan_canvas_edit(
                    current["files"], html, path, vsrc, tag, change, root_font_px, project_fields=project_fields,
                )
            except SourceMapError as error:
                if lang == "es":
                    raise ValueError(error.spanish) from error
                raise
            confirmation = bool(changes) and (target["kind"] == "class" or count > 1) and expected_count != count
            result = {"revision": expected_revision, "target": target, "affects": count, "token": token,
                      "scale": scale, "confirmation_required": confirmation, "changed": False}
            if target["kind"] == "class":
                # Only the authored preview route was counted. This stylesheet can be linked elsewhere.
                result.update(affects_scope="page", shared_stylesheet=True)
            if operation == "plan" or confirmation or not changes:
                self._explicit_control_removals((), remove_controls, lang)
                return result
            presentation = self._edit_presentation(tag, change, target_presentation)
            updated = self.update(id, changes, expected_revision, actor=actor,
                                  target={"vsrc": vsrc}, author=author, target_presentation=presentation, lang=lang,
                                  remove_controls=remove_controls)
            return {**result, "revision": updated["revision"], "changed": True, "undo": updated["undo"],
                    **{key: updated[key] for key in ("preview_warning",) if key in updated}}

    def _preview_html(self, id, path, *, revision=None):
        route = urlsplit(path)
        if not path.startswith("/") or path.startswith("//") or route.netloc or route.fragment:
            raise ValueError("Provide a page path in this preview, such as /records?q=search.")
        with self.lock:
            self._directory(id)
            preview = self.status(id)
            if preview["state"] != "running":
                raise ValueError("Start this project's preview before counting served elements.")
            if revision is not None and preview["revision"] != revision:
                preview = self.preview(id, revision)
            origin = urlsplit(preview["url"])
            if origin.scheme != "http" or origin.hostname != "127.0.0.1" or not origin.port:
                raise ValueError("The project's preview did not provide a loopback address.")
            with closing(HTTPConnection(origin.hostname, origin.port, timeout=5)) as connection:
                try:
                    connection.request("GET", path)
                    response = connection.getresponse()
                    if response.status != 200 or response.headers.get_content_type() != "text/html":
                        raise ValueError("This preview path did not return an HTML page.")
                    html = response.read().decode("utf-8")
                except (OSError, HTTPException) as error:
                    raise ValueError("The project's preview did not respond.") from error
        return preview["revision"], html

    def source_count(self, id, vsrc, path="/"):
        source_position(vsrc)
        revision, html = self._preview_html(id, path)
        return {"id": id, "revision": revision, "path": path, "vsrc": vsrc,
                "same_vsrc_count": source_count(html, vsrc)}

    @staticmethod
    def _undo_chain(history, target=None, redo=False):
        """Return the active step positions, newest first, optionally at a restored revision.

        A redo goes back to the step the last undo left. The same snapshot can also sit further back in
        the chain with a different predecessor, so a restore marked as a redo is resolved against the
        steps undone since the last edit first."""
        parents = {}
        last_position = {}
        undone = []
        head = None

        def locate(revision, forward=False):
            if forward and undone and history[undone[-1]]["revision"] == revision:
                return undone[-1]
            position = head
            while position is not None and history[position]["revision"] != revision:
                position = parents[position]
            return position if position is not None else last_position.get(revision)

        for position, row in enumerate(history):
            revision = row["revision"]
            restores_snapshot = row.get("action") in ("undo", "critique-restore", "critique-undo")
            forward = restores_snapshot and bool(row.get("redo"))
            restored = locate(revision, forward) if restores_snapshot else None
            if restored is None:
                parents[position] = head
                head = position
                undone = []
            else:
                if forward and undone and restored == undone[-1]:
                    undone.pop()
                elif head is not None:
                    undone.append(head)
                head = restored
            last_position[revision] = head

        position = head if target is None else locate(target, redo)
        chain = []
        while position is not None:
            chain.append(position)
            position = parents[position]
        return chain

    def _save(self, root, index, files, *, previous_files=None, before_commit=None, action="edit",
              author=None, details=None, lang=None):
        destinations = set()
        for name, source in files.items():
            path = PurePosixPath(name)
            if not isinstance(source, str) or path.is_absolute() or ".." in path.parts or "\\" in name or ":" in name or not path.parts:
                raise ValueError("Project files need relative paths and text content")
            destination = os.path.normcase(str(Path(*path.parts)))
            if destination in destinations:
                raise ValueError("Project file paths refer to the same file: " + name)
            destinations.add(destination)
        required = _PROJECT_SCAFFOLD_FILES | {"server.py"}
        if not required.issubset(files):
            raise ValueError("Project needs project.json, server.py, layout.html and pages/index.html")
        spec = validate_spec(json.loads(files["project.json"]))
        validate_revision_markup(files, previous_files or {}, preserve_h1=action == "edit", lang=lang,
                                 restoring=action == "undo")
        serialized = json.dumps(files, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()
        revision = digest[:20]
        directory = root / "revisions" / revision
        if not directory.exists():
            stage = root / "revisions" / (".stage-" + uuid.uuid4().hex)
            stage.mkdir(parents=True)
            try:
                for name, source in files.items():
                    path = stage / "source" / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(source.encode("utf-8"))
                write_json_atomic(stage / "snapshot.json", {"files": files, "source_sha256": digest})
                stage.rename(directory)
            finally:
                if stage.exists() and stage.resolve().parent == (root / "revisions").resolve():
                    shutil.rmtree(stage)
        now = time.time()
        previous = index.get("revision")
        history = index.get("history")
        if history is None:
            history = [{"revision": saved, "action": "legacy"} for saved in index.get("revisions", [])]
        if revision != previous:
            undo_revision = previous
            if action == "undo":
                chain = self._undo_chain(history, revision, redo=bool((details or {}).get("redo")))
                undo_revision = history[chain[1]]["revision"] if len(chain) > 1 else None
            history = [*history, {"id": uuid.uuid4().hex, "revision": revision, "previous_revision": previous,
                                  "ts": now, "undo_revision": undo_revision, "action": action,
                                  "author": author, **(details or {})}]
        updated = {**index, "name": spec["name"], "revision": revision, "updated_ts": now,
                   "revisions": list(dict.fromkeys([*index.get("revisions", []), revision])), "history": history}
        if before_commit is not None:
            before_commit(revision)
        write_json_atomic(root / "project-index.json", updated)
        id = updated["id"]
        saved = self.get(id)
        if revision != previous and id in self.processes and saved["preview"]["state"] == "running":
            try:
                self.preview(id, revision)
            except (OSError, ValueError) as error:
                saved["preview_warning"] = str(error)
            saved["preview"] = self.status(id)
        return saved

    def create(self, name, template="work-board", description="", accent=None, fields=None, items=None, lang="en",
               description_es=None, files=None, *, author=None, art_direction=None):
        if files is None or not _PROJECT_SCAFFOLD_FILES.issubset(files):
            starter = "work-board" if files is not None and template == "custom" else template
            defaults = starter_files(name, starter, description, accent, fields, items, lang, description_es)
            files = {**defaults, **(files or {})}
        elif "server.py" not in files:
            files = {**files, "server.py": _standalone_runtime()}
        if art_direction and "project.json" in files:
            spec = json.loads(files["project.json"])
            if isinstance(spec, dict):
                spec["art_direction"] = art_direction
                files = {**files, "project.json": json.dumps(spec, ensure_ascii=False, indent=2) + "\n"}
        project = self.create_from_files(name, template, files, author=author)
        return {**project, "undo": self._undo_call(project)}

    @staticmethod
    def _undo_call(project, revision=None):
        return {"tool": "app_project_undo", "arguments": {
            "id": project["id"], "expected_revision": project["revision"], "revision": revision,
            "expected_updated_ts": project["updated_ts"],
        }}

    def create_from_files(self, name, template, files, *, author=None):
        """Create a project from a complete generated source (instruments use this)."""
        with self.lock:
            id = uuid.uuid4().hex[:16]
            root = self.root / id
            index = {"id": id, "name": name, "template": template, "created_ts": time.time(), "revisions": []}
            return self._save(root, index, files, action="create", author=author)

    def refresh_voice_assistant(self, id, expected_revision, *, author=None, remove_controls=None):
        """Update the installed assistant bundles in one reversible source revision."""
        with self.lock:
            current = self.get(id)
            if current["revision"] != expected_revision:
                raise AppError("conflict", "Read the current project revision before refreshing the voice assistant",
                               status=409, details={"revision": current["revision"]})
            assets = embedded_assistant_assets(current["files"])
            files = sorted(path for path, content in assets.items() if current["files"].get(path) != content)
            if not files:
                self._explicit_control_removals((), remove_controls, "en")
                return {"id": id, "revision": expected_revision, "changed": False, "files": []}
            saved = self.update(id, {path: assets[path] for path in files}, expected_revision,
                                author=author, remove_controls=remove_controls)
            return {"id": id, "revision": saved["revision"], "changed": True, "files": files, "undo": saved["undo"],
                    **{key: saved[key] for key in ("preview_warning",) if key in saved}}

    @staticmethod
    def _change_details(current, files, target=None, examples=None, tokens_id=None):
        spec = json.loads(files["project.json"])
        library = spec.get("biblioteca") if isinstance(spec, dict) else None
        library = library if isinstance(library, dict) else {}
        references = [item[:120] for item in (examples or [])]
        for key in ("presets", "recetas", "reglas_movimiento"):
            value = library.get(key)
            if isinstance(value, list):
                references.extend(item[:120] for item in value[:12] if isinstance(item, str))
        tokens = tokens_id or library.get("tokens_id")
        target = target or {}
        return {
            "files": sorted(path for path in current["files"].keys() | files.keys()
                            if files.get(path) != current["files"].get(path)),
            "target": target.get("vsrc") or target.get("selector"),
            "examples": list(dict.fromkeys(references))[:12],
            "tokens_id": tokens[:120] if isinstance(tokens, str) else None,
        }

    def patch(self, id, expected_revision, replacements, *, actor=None, author=None, lang="en", remove_controls=None):
        """Stage literal replacements, then save through the ordinary revision path."""
        with self.lock:
            current = self.get(id)
            es = lang == "es"
            if current["revision"] != expected_revision:
                raise AppError("conflict", "Lee la revisión actual antes de aplicar el parche."
                               if es else "Read the current project revision before patching.",
                               status=409, details={"revision": current["revision"]})

            files = current["files"]
            staged = {}
            quotes_normalized = 0
            for position, replacement in enumerate(replacements, 1):
                filename, old, new = (replacement[key] for key in ("file", "old", "new"))
                where = {"file": filename, "replacement": position}
                path = PurePosixPath(filename)
                if (path.is_absolute() or ".." in path.parts or "\\" in filename or ":" in filename
                        or filename != path.as_posix() or not path.name or "\0" in filename):
                    raise AppError("invalid_path", f"Usa una ruta relativa del proyecto: {filename}"
                                   if es else f"Use a project-relative file path: {filename}", details=where)
                if path.suffix.lower() not in {".css", ".js", ".html", ".json", ".md"}:
                    raise AppError("unsupported_file", f"Solo se admiten ficheros CSS, JS, HTML, JSON y Markdown: {filename}"
                                   if es else f"Only CSS, JS, HTML, JSON and Markdown files are supported: {filename}",
                                   details=where)
                if filename not in files:
                    raise AppError("not_found", f"El fichero no existe en esta revisión: {filename}"
                                   if es else f"File is absent from this revision: {filename}", status=404, details=where)

                source = staged.get(filename, files[filename])
                try:
                    new.encode("utf-8")
                except UnicodeEncodeError as error:
                    raise AppError("invalid_text", "El reemplazo debe ser texto UTF-8."
                                   if es else "The replacement must be UTF-8 text.", details=where) from error
                if "\0" in source or "\0" in new:
                    raise AppError("invalid_text", f"No se admite contenido binario: {filename}"
                                   if es else f"Binary content is not supported: {filename}", details=where)
                if not old:
                    raise AppError("invalid_match", "El texto que se busca no puede estar vacío."
                                   if es else "The old text must not be empty.", details=where)

                html = path.suffix.lower() == ".html"
                occurrence = replacement.get("occurrence")
                first = None
                count = 0
                positions = []
                for count, offset in enumerate(literal_positions(source, old, html=html), 1):
                    if len(positions) < 10:
                        positions.append(offset)
                    if count == (occurrence if occurrence is not None else 1):
                        first = offset
                        if occurrence is not None:
                            break
                if first is None or (occurrence is None and count != 1):
                    raise AppError("literal_match", self._literal_match_message(
                        position, filename, count, occurrence, es), details={
                        **where, "occurrences": count,
                        "closest_literal": self._closest_literal(source, old, positions[0] if positions else -1),
                        **self._literal_choices(source, positions, replacement),
                    })
                if html:
                    quotes_normalized += recovered_quotes(source, old, first)
                staged[filename] = source[:first] + new + source[first + len(old):]

            changes = {path: text for path, text in staged.items() if text != files[path]}
            saved = (self.update(id, changes, expected_revision, actor=actor, author=author, lang=lang,
                                 remove_controls=remove_controls) if changes or remove_controls else current)
            if quotes_normalized:
                saved["quotes_normalized"] = saved.get("quotes_normalized", 0) + quotes_normalized
            return saved, sorted(path for path in changes if saved["files"][path] != files[path])

    @staticmethod
    def _literal_match_message(position, filename, count, occurrence, es):
        if occurrence is not None and count:
            return (f"Reemplazo {position} en {filename}: occurrence {occurrence} no existe; hay {count} apariciones. "
                    "Usa retry_with con el número de la aparición que quieres (mira matches)."
                    if es else f"Replacement {position} in {filename}: occurrence {occurrence} does not exist; there are "
                    f"{count} occurrences. Use retry_with with the number of the one you mean (see matches).")
        if count > 1:
            return (f"Reemplazo {position} en {filename}: {count} apariciones, se esperaba 1. Repite este reemplazo "
                    f"como en retry_with, con occurrence (1-{count}) según la línea de matches, o amplía old con texto "
                    "vecino que solo esté una vez."
                    if es else f"Replacement {position} in {filename}: {count} occurrences, expected 1. Repeat this "
                    f"replacement as in retry_with, with occurrence (1-{count}) chosen by the line in matches, or extend "
                    "old with nearby text that occurs once.")
        return (f"Reemplazo {position} en {filename}: {count} apariciones, se esperaba 1."
                if es else f"Replacement {position} in {filename}: {count} occurrences, expected 1.")

    @staticmethod
    def _literal_choices(source, positions, replacement):
        """For an ambiguous literal: where each occurrence is, and the same replacement made unambiguous."""
        if not positions:
            return {}
        matches = []
        for number, start in enumerate(positions, 1):
            line_start = source.rfind("\n", 0, start) + 1
            line_end = source.find("\n", start)
            if line_end < 0:
                line_end = len(source)
            beginning = max(line_start, min(start - 60, line_end - 160))
            line = source[beginning:min(beginning + 160, line_end)]
            matches.append({"occurrence": number, "line": source.count("\n", 0, start) + 1, "context": line.strip()})
        retry = {key: replacement[key] for key in ("file", "old", "new")}
        return {"matches": matches, "retry_with": {**retry, "occurrence": 1}}

    @staticmethod
    def _closest_literal(source, old, first):
        if first >= 0:
            return source[max(0, first - 75):first + min(len(old) + 75, 225)]
        target = old[:300]
        matches = re.finditer(r"<[^>]{1,298}>|[^<>\r\n]{1,300}", source[:200_000])
        candidates = [match.group() for _, match in zip(range(1200), matches) if match.group().strip()]
        matcher = SequenceMatcher(None, target, autojunk=False)

        def quick(text):
            matcher.set_seq2(text)
            return matcher.quick_ratio()

        def score(text):
            matcher.set_seq2(text)
            return matcher.ratio()

        plausible = sorted(candidates, key=quick, reverse=True)[:12]
        return max(plausible, key=score, default=None)

    @staticmethod
    def _removal_error(request, lang, reason):
        en, es = {
            "unknown": ("The control is not identified in the edited form.", "El control no se identifica en el formulario editado."),
            "ambiguous": ("Use a file and a unique form and control.", "Indica un fichero, un formulario y un control inequívocos."),
            "ordinal": ("Use the control's ID or name, or label: followed by a unique label.",
                        "Usa el ID o el nombre del control, o label: seguido de una etiqueta única."),
            "duplicate": ("The control is listed twice.", "Se ha indicado el mismo control dos veces."),
            "retained": ("The edit keeps the specified control.", "La edición conserva el control indicado."),
        }[reason]
        raise AppError("invalid_remove_controls", es if lang == "es" else en, details={
            "file": request.get("file"), "form": request["form"], "control": request["control"],
        })

    @classmethod
    def _explicit_control_removals(cls, edits, requests, lang):
        removed = {}
        used = Counter()
        for request in requests or ():
            form_ref, control_ref = request["form"], request["control"]
            matches = []
            for filename, before, after in edits:
                if (request.get("file") and filename != request["file"]) or not before.matches(form_ref):
                    continue
                for index, control in enumerate(before.controls, 1):
                    if control.matches(control_ref) or (
                        control_ref == control.label_ref and before.control_ref(control) == control_ref
                    ):
                        matches.append((filename, before, after, index, control))
            if not matches:
                cls._removal_error(request, lang, "ordinal" if re.fullmatch(r"@[0-9]+", control_ref) else "unknown")
            if len(matches) != 1:
                cls._removal_error(request, lang, "ambiguous")
            filename, before, after, index, control = matches[0]
            key = (filename, before, index)
            if key in removed:
                cls._removal_error(request, lang, "duplicate")
            if control_ref == control.label_ref:
                if after is not None and after.has_label(control.label):
                    cls._removal_error(request, lang, "retained")
            else:
                remaining = after.controls if after is not None else ()
                group = (filename, before, control.kind, control.name)
                lost = sum((item.kind, item.name) == group[2:] for item in before.controls) - sum(
                    (item.kind, item.name) == group[2:] for item in remaining
                )
                identifiers = [value for value in (control.element_id, control.name)
                               if value and sum(item.matches(value) for item in before.controls) == 1]
                if (used[group] >= lost
                        or (after is not None and any(value in after.identifiers for value in identifiers))
                        or (not identifiers and any(item.fragment == control.fragment for item in remaining))):
                    cls._removal_error(request, lang, "retained")
                used[group] += 1
            removed[key] = {"file": filename, "form": before.ref, "control": before.control_ref(control)}
        return removed

    @classmethod
    def _check_form_controls(cls, previous, changes, lang, remove_controls=None):
        edits = []
        for filename, updated in changes.items():
            source = previous.get(filename)
            if source is None or source == updated or PurePosixPath(filename).suffix.lower() != ".html":
                continue
            label_forms = {request["form"] for request in remove_controls or ()
                           if request["control"].startswith("label:") and request.get("file") in (None, filename)}
            edits.extend((filename, before, after) for before, after in form_control_edits(
                normalize_html_attribute_quotes(source)[0], updated, include_removed=bool(remove_controls),
                label_forms=label_forms,
            ))
        removed = cls._explicit_control_removals(edits, remove_controls, lang)
        for filename, before, after in edits:
            surviving = after.controls if after is not None else ()
            remaining = [control for index, control in enumerate(before.controls, 1)
                         if (filename, before, index) not in removed]
            missing = missing_form_control(remaining, surviving, preserve_ids=bool(remove_controls))
            if not missing:
                continue
            control, name = missing
            if not (control.element_id or control.name):
                # The guard has already rejected the edit. Refine the hint when
                # one missing label identifies the otherwise indistinct fragment.
                absent = [item for item in remaining if item.kind == control.kind and item.label_ref
                          and (after is None or not after.has_label(item.label))
                          and before.control_ref(item) == item.label_ref]
                if len(absent) == 1:
                    control = absent[0]
            form = before.ref
            label_en, label_es = _FORM_CONTROL_LABELS.get(control.kind, ("field", "campo"))
            details = {"file": filename, "form": form.removeprefix("@") if not before.key else form,
                       "control": control.kind, "preserve_fragment": control.fragment}
            if name:
                label_en += f" named {name}"
                label_es += f" llamado {name}"
                details["name"] = name
            if sum(path == filename and saved.matches(form) for path, saved, _ in edits) != 1:
                form = f"@{before.index}"
            en = f"The edit removes a {label_en} from form {form} in {filename}. "
            es = f"La edición elimina un {label_es} del formulario {form} en {filename}. "
            if control_ref := before.control_ref(control):
                request = {"file": filename, "form": form, "control": control_ref}
                details["removal_example"] = {"remove_controls": [request]}
                example = json.dumps(details["removal_example"], ensure_ascii=False)
                en += f"If the person asked to remove this control, retry the edit with {example}. Otherwise keep the control."
                es += f"Si la persona ha pedido quitar este control, repite la edición con {example}. Si no, consérvalo."
            else:
                en += "Keep the control unless the person asks to remove it. A removal needs an ID, a name or label: followed by a unique label."
                es += "Conserva el control salvo que la persona pida quitarlo. Para retirarlo, usa un ID, un nombre o label: seguido de una etiqueta única."
            message = {"en": en, "es": es}.get(lang, f"{es} / {en}")
            raise AppError("form_control_removed", message, details=details)
        return list(removed.values())


    @staticmethod
    def _canvas_removed_controls(previous, changes):
        from collections import Counter

        def identity(control):
            return control.kind, control.element_id, control.name

        removed = []
        for path, source in changes.items():
            if not path.endswith(".html") or path not in previous:
                continue
            for before, after in form_control_edits(previous[path], source, include_removed=True):
                counts = Counter(identity(c) for c in after.controls) if after is not None else Counter()
                for index, control in enumerate(before.controls, 1):
                    key = identity(control)
                    if counts[key]:
                        counts[key] -= 1
                    else:
                        removed.append({"file": path, "form": before.ref,
                                        "control": before.control_ref(control) or f"@{index}"})
        return removed

    def update(self, id, files, expected_revision, *, actor=None, target=None, examples=None, tokens_id=None,
               author=None, target_presentation=None, lang=None, remove_controls=None, canvas_structure=False):
        with self.lock:
            current = self.get(id)
            dropped = {name for name, source in files.items() if source is None}
            files = {name: source for name, source in files.items() if source is not None}
            quotes_normalized = 0
            for name, source in files.items():
                if name.lower().endswith(".html") and isinstance(source, str):
                    files[name], recovered = normalize_html_attribute_quotes(source)
                    validate_attribute_quotes(name, files[name], lang)
                    quotes_normalized += recovered
            quote_receipt = {"quotes_normalized": quotes_normalized} if quotes_normalized else {}
            if current["revision"] != expected_revision:
                baseline = self.get(id, expected_revision)
                conflicts = [name for name, content in {**files, **dict.fromkeys(dropped)}.items() if baseline["files"].get(name) != current["files"].get(name) and content != current["files"].get(name)]
                if conflicts:
                    raise ValueError("Project files changed: " + ", ".join(conflicts) + "; read their current source before applying edits")
            merged = {name: source for name, source in {**current["files"], **files}.items() if name not in dropped}
            merged = settle(current["files"], merged, keep=lambda data, name: self.keep_media(id, data, name))
            if merged == current["files"]:
                self._explicit_control_removals((), remove_controls, lang)
                return {**current, **quote_receipt}
            change = None

            def before_commit(revision):
                nonlocal change
                change = revision_change(current, {"revision": revision, "files": merged})
                hint = dict(target or {})
                if expected_revision != current["revision"]:
                    hint.pop("vsrc", None)
                    hint.pop("box", None)
                if not hint.get("vsrc") and not hint.get("selector"):
                    sources = []
                    for name in change["files"]:
                        if name in merged and (name in change["ranges"] or name == "layout.html"):
                            position = first_changed_source(name, current["files"].get(name, ""), merged[name])
                            if position:
                                sources.append(position)
                    hint["sources"] = sources
                self.canvas.prepare_edit(id, current["revision"], actor, {"box": None, **hint},
                                         change=self._with_materials(details))
                # Whole-frame refreshes can still outline a caller-supplied selector.
                if hint.get("selector"):
                    change["selectors"] = [hint["selector"]]

            if author is None:
                author = ({"kind": "agent", "id": actor.get("id", "agent"), "name": actor.get("name")}
                          if actor else {"kind": "person"})
            removed = []
            if canvas_structure:
                removed = self._canvas_removed_controls(current["files"], files)
            elif author.get("kind") == "agent":
                removed = self._check_form_controls(current["files"], files, lang, remove_controls)
            details = self._change_details(current, merged, target, examples, tokens_id)
            if removed:
                details["removed_controls"] = removed
            history_details = {**details, "target_presentation": target_presentation} if target_presentation else details
            root, index = self._load_index(id)
            saved = self._save(root, index, merged, previous_files=current["files"], author=author,
                               details=history_details, lang=lang,
                               before_commit=before_commit if actor is not None else None)
            self.revision_events.publish(id, change or revision_change(current, saved))
            return {**saved, **quote_receipt, "undo": self._undo_call(saved, current["revision"])}

    def fold(self, id, base):
        """Make one step of the history out of the saves in a row, by the same author, that one decision needed since ``base``."""
        with self.lock:
            root, index = self._load_index(id)
            history = index.get("history") or []
            first = next((i for i in range(len(history) - 1, 0, -1) if history[i].get("previous_revision") == base), None)
            steps = history[first:] if first is not None else []
            if len(steps) < 2 or any(s.get("action") != "edit" or s.get("author") != steps[0].get("author") for s in steps):
                return False
            before, after = self.get(id, base)["files"], self.get(id)["files"]
            whole = {**steps[-1], "previous_revision": base, "undo_revision": base,
                     "files": sorted(p for p in before.keys() | after.keys() if before.get(p) != after.get(p))}
            kept = {row["revision"] for row in [*history[:first], whole]} | {base}
            between = {s["revision"] for s in steps} - kept                      # half-made versions that nobody chose
            write_json_atomic(root / "project-index.json", {**index, "history": [*history[:first], whole], "revisions": [r for r in index.get("revisions", []) if r not in between]})
            return True

    def media_folder(self, id):
        """Pictures of the project that are files of their own. They never change once saved, so every revision can use them."""
        return self._project_path(id) / "media"

    def keep_media(self, id, source, name="imagen"):
        """Store a picture (a data URL or a path) and return its address in the project."""
        return keep_media(self.media_folder(id), source, name)

    def add_voice_assistant(self, id, expected_revision, page, form_selector, schema, allow_submit=False, *,
                            author=None, remove_controls=None):
        with self.lock:
            project = self.get(id, expected_revision)
            if page not in project["files"] or not page.endswith(".html"):
                raise ValueError("Select an HTML source file in the project")
            patch = form_assistant_files(page, project["files"][page], form_selector, schema, allow_submit)
            saved = self.update(id, patch, expected_revision, author=author, remove_controls=remove_controls)
            receipt = {"id": id, "revision": saved["revision"], "page": page, "form_selector": form_selector,
                       "changed": "undo" in saved}
            if "undo" in saved:
                receipt["undo"] = saved["undo"]
            return receipt

    def revision_cursor(self, id, baseline):
        """Read current source and the corresponding subscription cursor atomically."""
        with self.lock:
            current = self.get(id)
            change = None
            if baseline and baseline != current["revision"]:
                try:
                    previous = self.get(id, baseline)
                except LookupError:
                    previous = None
                change = revision_change(previous, current, baseline=baseline)
            return self.revision_events.sequence, current["revision"], change

    def _public_index(self, index, *, include_materials=False):
        public = {key: value for key, value in index.items() if key != "critique_loop"}
        if "history" in public:
            if include_materials:
                history = [self._with_materials(entry) for entry in public["history"]]
            else:
                history = [{key: value for key, value in entry.items() if key != "materials"}
                           for entry in public["history"]]
            if history and history[-1].get("action") == "undo":
                # Older indexes may have recorded the predecessor of a different visit to the same snapshot.
                chain = self._undo_chain(history)
                undo_revision = history[chain[1]]["revision"] if len(chain) > 1 else None
                history[-1] = {**history[-1], "undo_revision": undo_revision}
            public["history"] = history
        return public

    def undo(self, id, expected_revision, expected_updated_ts, revision=None, *, author=None, redo=False):
        with self.lock:
            current = self.get(id)
            if current["revision"] != expected_revision or current["updated_ts"] != expected_updated_ts:
                raise ValueError("Application revision changed after the original operation")
            root, index = self._load_index(id)
            if revision is None:
                if current["revisions"] != [expected_revision]:
                    raise ValueError("The application has retained edits")
                self._set_archived(root, index, True)
                return {"id": id, "archived": True, "revision": expected_revision}
            previous = self.get(id, revision)
            change = revision_change(current, {**previous, "revision": revision})
            details = {"files": change["files"]}
            if redo:
                # Marks the step a redo, so the history resolves it to the visit the last undo left.
                details["redo"] = True
            saved = self._save(root, index, previous["files"], previous_files=current["files"], action="undo", author=author,
                               details=details)
            if saved["revision"] != current["revision"]:
                self.revision_events.publish(id, change)
            return saved

    def undo_change(self, id, change_id, expected_revision, expected_updated_ts, *, author=None):
        """Reverse a single recorded edit while keeping other files and conflicting later edits."""
        with self.lock:
            current = self.get(id)
            if current["revision"] != expected_revision or current["updated_ts"] != expected_updated_ts:
                raise AppError("conflict", "Application revision changed after the history was read")
            history = current.get("history", [])
            position = next((i for i, row in enumerate(history) if row.get("id") == change_id), None)
            if position is None or history[position].get("action") != "edit":
                raise LookupError("Editable history step not found")
            entry = history[position]
            chain = self._undo_chain(history)
            reverted = {history[i]["reverted_change"]: i for i in reversed(chain) if history[i].get("reverted_change")}
            reversal = reverted.get(change_id)
            last_touch = position if reversal is None else reversal
            later_paths = {path for i in chain if i > last_touch
                           and history[i].get("action") != "undo-change" and history[i].get("id") not in reverted
                           for path in history[i].get("files", ())}
            if reversal is not None and later_paths.isdisjoint(entry["files"]):
                return {**current, "already_undone": True}
            active = position in chain
            original = self.get(id, entry["previous_revision"])["files"]
            edited = self.get(id, entry["revision"])["files"]
            files = dict(current["files"])
            conflicts = []
            for path in entry["files"]:
                if path in later_paths:
                    conflicts.append(path)
                    continue
                if files.get(path) == original.get(path):
                    continue
                if not active or files.get(path) != edited.get(path):
                    conflicts.append(path)
                elif path in original:
                    files[path] = original[path]
                else:
                    files.pop(path, None)
            if conflicts:
                raise AppError("conflict", "Later changes overlap: " + ", ".join(conflicts), details={"files": conflicts})
            if files == current["files"]:
                return {**current, "already_undone": True}
            details = {**self._change_details(current, files), "reverted_change": change_id}
            root, index = self._load_index(id)
            saved = self._save(root, index, files, previous_files=current["files"],
                               action="undo-change", author=author, details=details)
            self.revision_events.publish(id, revision_change(current, saved))
            return {**saved, "undo": self._undo_call(saved, current["revision"])}

    def critique_loop(self, id, lang="en"):
        with self.lock:
            _, index = self._load_index(id)
            loop = index.get("critique_loop", app_critique_loop.empty_loop())
            return app_critique_loop.loop_view(id, index["revision"], loop, lang)

    def prepare_critique_round(self, id, expected_revision, tokens_id, lang="en"):
        with self.lock:
            _, index = self._load_index(id)
            loop = index.get("critique_loop", app_critique_loop.empty_loop())
            if index["revision"] != expected_revision:
                raise AppError("conflict", "La versión de la aplicación ha cambiado. Vuelve a cargarla." if lang == "es"
                               else "The application revision changed. Read the current source before scoring.", status=409)
            if loop["rounds"] and tokens_id is not None and tokens_id != loop["tokens_id"]:
                raise AppError("critique_settings_changed", "Mantén el mismo sistema de diseño en todo el bucle." if lang == "es"
                               else "Use the same design system throughout the critique loop.", status=409)
            return (index["updated_ts"], loop["rounds"][-1]["id"] if loop["rounds"] else None,
                    loop["tokens_id"] if loop["rounds"] else tokens_id)

    def record_critique_round(self, id, revision, receipt, report, render_id, lang="en"):
        updated_ts, previous_round, tokens_id = receipt
        with self.lock:
            root, index = self._load_index(id)
            loop = index.get("critique_loop", app_critique_loop.empty_loop())
            latest = loop["rounds"][-1]["id"] if loop["rounds"] else None
            if index["revision"] != revision or index["updated_ts"] != updated_ts or latest != previous_round:
                raise AppError("conflict", "La fuente o las rondas han cambiado durante la evaluación. Vuelve a cargar la aplicación." if lang == "es"
                               else "Source or critique rounds changed while scoring. Read the application and retry.", status=409)
            current = self.get(id)
            best = loop["best_round"]
            baseline = self.get(id, loop["rounds"][best]["revision"]) if best is not None else None
            loop, entry = app_critique_loop.add_round(loop, current, baseline, report, render_id, tokens_id)
            final, preview_warning = self._save_critique_loop(root, index, current, loop, entry["active_revision"], "critique-restore")
            view = app_critique_loop.loop_view(id, final["revision"], loop, lang)
            return {**view, "preview_warning": preview_warning, "undo": {
                "tool": "app_project_critique_round_undo", "arguments": {
                    "id": id, "expected_round_id": entry["id"], "expected_revision": final["revision"],
                    "expected_updated_ts": final["updated_ts"], "lang": lang,
                },
            }}

    def undo_critique_round(self, id, expected_round_id, expected_revision, expected_updated_ts, lang="en"):
        with self.lock:
            root, index = self._load_index(id)
            loop = index.get("critique_loop", app_critique_loop.empty_loop())
            if (not loop["rounds"] or loop["rounds"][-1]["id"] != expected_round_id
                    or index["revision"] != expected_revision or index["updated_ts"] != expected_updated_ts):
                raise AppError("conflict", "La fuente o las rondas han cambiado desde esta evaluación." if lang == "es"
                               else "Source or critique rounds changed after this round.", status=409)
            current = self.get(id)
            target = loop["rounds"][-1]["revision"]
            loop = app_critique_loop.remove_round(loop)
            final, preview_warning = self._save_critique_loop(root, index, current, loop, target, "critique-undo")
            return {**app_critique_loop.loop_view(id, final["revision"], loop, lang), "preview_warning": preview_warning}

    def _save_critique_loop(self, root, index, current, loop, target, action):
        index = {**index, "critique_loop": loop}
        if current["revision"] == target:
            write_json_atomic(root / "project-index.json", index)
            return current, None
        id = current["id"]
        files = self.get(id, target)["files"]
        saved = self._save(root, index, files, previous_files=current["files"], action=action, author={"kind": "system"},
                           details=self._change_details(current, files))
        self.revision_events.publish(id, revision_change(current, saved))
        return saved, saved.get("preview_warning")

    def status(self, id):
        item = self.processes.get(id)
        if not item:
            return {"state": "stopped"}
        alive = item["process"].poll() is None
        proxy = self.proxies.get(id)
        return {"state": "running" if alive else "stopped", "revision": item["revision"], "url": item["url"] if alive else None,
                "open_path": f"/api/app-projects/{id}/preview/open",
                "pid": item["process"].pid if alive else None, "session": proxy.session if alive and proxy else None}

    def running_preview_url(self, id):
        with self.lock:
            self._directory(id)
            return self.status(id).get("url")

    def open_preview_url(self, id):
        """Resolve an existing preview or start the saved revision for a stable link."""
        with self.lock:
            try:
                url = self.running_preview_url(id)
            except ValueError as error:
                raise LookupError("Application project not found") from error
            return url or self.preview(id)["url"]

    @staticmethod
    def _discard_runtime_source(source):
        # Windows can hold the runtime working directory briefly after the launcher exits.
        deadline = time.monotonic() + 2.0
        while True:
            try:
                if source.resolve() == source:
                    shutil.rmtree(source)
                return
            except FileNotFoundError:
                return
            except OSError as error:
                if getattr(error, "winerror", None) != 32 or time.monotonic() >= deadline:
                    logging.getLogger(__name__).warning("Could not discard preview runtime source", exc_info=True)
                    return
                time.sleep(0.05)

    @classmethod
    def _close_process(cls, item):
        process = item["process"]
        try:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
        finally:
            try:
                item["log"].close()
            finally:
                if process.poll() is not None and (source := item.get("source")) is not None:
                    cls._discard_runtime_source(source)

    def stop(self, id):
        with self.lock:
            item = self.processes.pop(id, None)
            self.canvas.detach_project(id)
            proxy = self.proxies.pop(id, None)
            if proxy:
                proxy.close()
            if item:
                self._close_process(item)
            return {"state": "stopped"}

    def agent_edits(self, id):
        """How the canvas agent works on this project: ``direct`` (its changes are saved, and can be undone) or, when somebody asks for it,
        ``propose`` (each change waits for the person)."""
        with self.lock:
            return "propose" if self._load_index(id)[1].get("agent_edits") == "propose" else "direct"

    def set_agent_edits(self, id, mode):
        if mode not in ("propose", "direct"):
            raise ValueError("Elige propose o direct / Choose propose or direct")
        with self.lock:
            root, index = self._load_index(id)
            write_json_atomic(root / "project-index.json", {**index, "agent_edits": mode})
        return {"id": id, "agent_edits": mode}

    def _preview_text_edits(self, root, project):
        selected = project["selected_revision"]
        neighbors = defaultdict(set)
        edits_by_file = defaultdict(dict)
        field_edits_by_file = defaultdict(dict)
        for step in project.get("history", []):
            before, after = step.get("previous_revision"), step.get("revision")
            if not before or not after or before == after:
                continue
            neighbors[before].add(after)
            neighbors[after].add(before)
            presentation = step.get("target_presentation") or {}
            vsrc, tag = step.get("target"), presentation.get("tag")
            if step.get("action") != "edit" or not vsrc or not tag or "text" not in presentation:
                continue
            try:
                filename, line, column = source_position(vsrc)
            except SourceMapError:
                continue
            if filename not in project["files"]:
                continue
            edge = frozenset((before, after))
            if step.get("files") == [filename]:
                edits_by_file[filename][edge] = (line, column, tag)
            elif step.get("files") == ["project.json"]:
                field_edits_by_file[filename][edge] = (line, column, tag)

        filenames = edits_by_file.keys() | field_edits_by_file.keys()
        snapshot_files = filenames | {"project.json"}
        known_revisions = set(project["revisions"])
        snapshots = {selected: project["files"]}

        def read_source(revision, filename):
            if revision not in known_revisions:
                return None
            if revision not in snapshots:
                try:
                    files = self._read_snapshot(root, revision)["files"]
                except FileNotFoundError:
                    files = {}
                snapshots[revision] = {name: files[name] for name in snapshot_files if name in files}
            return snapshots[revision].get(filename)

        @cache
        def read_fields(revision):
            try:
                data = json.loads(read_source(revision, "project.json") or "{}")
            except ValueError:
                return {}
            return data if isinstance(data, dict) else {}

        proofs = []
        for filename in filenames:
            def read_html(revision):
                return read_source(revision, filename)

            edits, field_edits = edits_by_file[filename], field_edits_by_file[filename]
            if edits:
                proofs.extend(text_edit_proofs(filename, selected, neighbors, edits, read_html))
            if field_edits:
                for field in ("name", "description"):
                    proofs.extend(text_edit_proofs(filename, selected, neighbors, edits, read_html,
                                                   binding=(field, field_edits, read_fields)))
        return sorted(proofs)

    def preview(self, id, revision=None):
        with self.lock:
            project = self.get(id, revision)
            selected = project["selected_revision"]
            status = self.status(id)
            if FORM_ENTRY in project["files"] and self.prepare_form_chat is not None:
                self.prepare_form_chat()
            if status["state"] == "running" and status["revision"] == selected:
                return status
            has_voice = TRANSFER_ASSISTANT_ENTRY in project["files"] or FORM_ENTRY in project["files"]
            if self._voice_directory is None:
                self._voice_directory = VoiceDirectory()
            if has_voice:
                self._voice_directory.refresh(speculative=True)
            root = self._directory(id)
            text_edits = self._preview_text_edits(root, project)
            run = root / "runs" / uuid.uuid4().hex
            candidate = self._start_runtime(project, run, root / "data" / "app.db")
            try:
                proxy = self.proxies.get(id)
                if proxy is None:
                    proxy = self.proxies[id] = PreviewProxy(
                        self.host_port, form_chat=self.form_chat, voice_directory=self._voice_directory,
                    )
            except Exception:
                self._close_process(candidate)
                raise
            previous = self.processes.get(id)
            candidate["url"] = proxy.url
            proxy.voice_revision = selected if has_voice else ""
            proxy.text_edits = (selected, text_edits)
            public_page = project["files"].get(BOOKING_PUBLIC_PAGE) if project.get("template") == "booking" else None
            proxy.booking_home = (selected, public_page.encode("utf-8")) if public_page is not None else None
            proxy.backend = (urlsplit(candidate["runtime_url"]).port, selected)
            self.processes[id] = candidate
            if previous:
                self._close_process(previous)
            return self.status(id)

    def _start_runtime(self, project, run, database, *, deadline=None):
        ready = run / "ready.json"
        output = run / "output.log"
        source = run / "source"
        source.mkdir(parents=True)
        source = source.resolve()
        log = None
        try:
            for name, content in project["files"].items():
                path = source / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content.encode("utf-8"))
            used_media(project["files"], self.media_folder(project["id"]), source / MEDIA)
            selected = project["selected_revision"]
            server = source / "server.py"
            renderer = Path(__file__).with_name("app_source_map.py")
            command = [sys.executable, "-u", str(server), "--port", "0", "--database",
                       str(database), "--ready-file", str(ready), "--revision", selected]
            runtime_hash = hashlib.sha256(project["files"]["server.py"].encode("utf-8")).hexdigest()
            if runtime_hash in _LEGACY_STARTER_RUNTIMES:
                command.insert(2, str(renderer))
            preview_env = {**os.environ, "VITRUVIUS_PREVIEW_SOURCE_MAP": str(renderer), "VITRUVIUS_PREVIEW_PARENT": str(os.getpid())}
            log = output.open("wb")
            process = subprocess.Popen(
                command, cwd=source, env=preview_env, stdout=log, stderr=log,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except BaseException:
            try:
                if log is not None:
                    log.close()
            finally:
                self._discard_runtime_source(source)
            raise
        runtime = {"process": process, "log": log, "revision": selected, "source": source}
        try:
            ready_by = time.monotonic() + 15
            if deadline is not None:
                ready_by = min(ready_by, deadline)
            receipt_text = wait_for_ready_file(ready, process, ready_by)
            if receipt_text is None or process.poll() is not None:
                raise ValueError("Application did not start: " + output.read_text(encoding="utf-8", errors="replace"))
            payload = json.loads(receipt_text)
            if not isinstance(payload, dict) or not isinstance(payload.get("url"), str):
                raise ValueError("Invalid preview process address")
            receipt = urlsplit(payload["url"])
            if receipt.scheme != "http" or receipt.hostname != "127.0.0.1" or not receipt.port:
                raise ValueError("Invalid preview process address")
            runtime["runtime_url"] = f"http://127.0.0.1:{receipt.port}"
            return runtime
        except BaseException:
            self._close_process(runtime)
            raise

    def preview_runtime(self, id, revision=None):
        """Pin server-side reads and captures to the requested runtime."""
        with self.lock:
            status = self.preview(id, revision)
            return status, self.processes[id]["runtime_url"]

    @staticmethod
    @contextmanager
    def _assay_directory():
        directory = tempfile.TemporaryDirectory(prefix="vitruvius-assay-")
        try:
            yield Path(directory.name)
        finally:
            # A Windows venv launcher can exit before its child releases output.log or app.db.
            deadline = time.monotonic() + 2.0
            while True:
                try:
                    directory.cleanup()
                    break
                except PermissionError as error:
                    if getattr(error, "winerror", None) not in (5, 32) or time.monotonic() >= deadline:
                        raise
                    time.sleep(0.05)

    @contextmanager
    def assay_preview(self, id, revision, *, deadline):
        """Give a page check its own runtime without switching the editor preview or writing project data."""
        with self.lock:
            project = self.get(id, revision)
            live_database = self._directory(id) / "data" / "app.db"
        with self._assay_directory() as run:
            database = run / "app.db"
            if live_database.is_file():
                with (closing(sqlite3.connect(live_database.resolve().as_uri() + "?mode=ro", uri=True)) as live,
                      closing(sqlite3.connect(database)) as snapshot):
                    live.backup(snapshot)
            runtime = self._start_runtime(project, run, database, deadline=deadline)
            try:
                yield runtime["runtime_url"]
            finally:
                self._close_process(runtime)

    def export(self, id, revision=None, include_data=False, *, compare_sha256=None):
        from .app_export import export_bundle
        with self.lock:
            return export_bundle(self._directory(id), self.get(id, revision), include_data, compare_sha256,
                                 media=self.media_folder(id))

    def close(self):
        self.revision_events.close()
        for id in list(self.processes):
            self.stop(id)

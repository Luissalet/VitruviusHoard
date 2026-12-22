"""The page a browser gets when it opens an address of a module that is not on (``/design/...``, ``/babel/...``,
``/theseus/...``). API calls keep the runtime's JSON 409; a navigation (GET/HEAD asking for HTML, outside ``/api/``)
gets this page instead: the module's state and one explicit button that turns the module on through
the same control the workbench uses (``software_module_set``), then reloads the very same address (hash included,
so the item it named opens). Nothing is turned on without that click."""

from __future__ import annotations

from html import escape

LABELS = {"design": {"es": "Diseño", "en": "Design"},
          "babel": {"es": "Documentación", "en": "Documentation"},
          "theseus": {"es": "Ingeniería inversa", "en": "Reverse engineering"}}

TEXT = {
    "es": {"title": "{label} {state}",
           "enable": "Encender y abrir", "busy": "Encendiendo…", "workbench": "Módulos",
           "retry": "Volver a intentar", "failed": "No se ha encendido: ",
           "states": {"off": "no está en marcha", "starting": "está arrancando", "stopping": "se está apagando", "error": "ha fallado"}},
    "en": {"title": "{label} {state}",
           "enable": "Turn on and open", "busy": "Turning on…", "workbench": "Modules",
           "retry": "Try again", "failed": "Could not turn it on: ",
           "states": {"off": "is not running", "starting": "is starting", "stopping": "is stopping", "error": "has failed"}},
}


def wants_page(scope) -> bool:
    """A browser navigation: GET/HEAD, outside ``/api/``, asking for HTML."""
    if scope.get("type") != "http" or scope.get("method") not in ("GET", "HEAD"):
        return False
    path = str(scope.get("path") or "")
    if "/api/" in path or path.endswith((".js", ".css", ".json", ".webmanifest", ".png", ".svg", ".ico", ".map")):
        return False
    accept = ""
    for key, value in scope.get("headers") or ():
        if key == b"accept":
            accept = value.decode("latin-1").lower()
    return "text/html" in accept


def language(scope) -> str:
    for key, value in scope.get("headers") or ():
        if key == b"accept-language":
            return "en" if value.decode("latin-1").strip().lower().startswith("en") else "es"
    return "es"


def page(module: str, state: str, automatic: bool, lang: str = "es") -> str:
    t = TEXT.get(lang, TEXT["es"])
    label = LABELS.get(module, {}).get(lang, module)
    state_text = t["states"].get(state, state)
    title = t["title"].format(label=label, state=state_text)
    can_enable = state in ("off", "error")
    button = (f'<button id="enable" class="h-btn h-btn-1" type="button" data-busy="{escape(t["busy"])}">'
              f'{escape(t["enable"])}</button>') if can_enable else \
             f'<button id="reload" class="h-btn h-btn-1" type="button">{escape(t["retry"])}</button>'
    return f"""<!doctype html><html lang="{lang}" data-hoard-app="vitruvius"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>
<link rel="icon" href="/icon.png"><link rel="stylesheet" href="/theme/hoard-theme.css">
<script>try{{if(localStorage.getItem("vitruvius-theme")==="light")document.documentElement.dataset.theme="light"}}catch{{}}</script>
<link rel="stylesheet" href="/workbench/module-off.css"><script type="module" src="/workbench/module-off.js"></script></head>
<body class="h"><main class="module-off" data-module="{escape(module)}" data-state="{escape(state)}"
 data-automatic="{'true' if automatic else 'false'}" data-failed="{escape(t["failed"])}">
<p class="from"><img src="/icon.png" alt="" width="20" height="20"><i class="h-canal"></i>Vitruvius</p><h1>{escape(title)}</h1>
<div class="actions">{button}<a class="h-btn" href="/modules">{escape(t["workbench"])}</a></div>
<p id="status" role="status" aria-live="polite"></p></main></body></html>"""

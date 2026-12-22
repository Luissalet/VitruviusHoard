"""The look of the Hoard family as a design system that can be read, applied and checked.

Its only source is the shared theme (``hoard_link/ui/hoard-theme.css``), so what is said here is what every app shows. It gives
the values in both schemes, the tone of each app, the presets of the catalogue, and the files an application project needs to
wear it: the theme with its fonts inside, ready for a standalone export."""

from __future__ import annotations

import base64
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parent / "hoard_link" / "ui"
THEME = ROOT / "hoard-theme.css"
FONT_FILES = {"radio-canada.woff2": "Radio Canada", "literata.woff2": "Literata", "literata-italic.woff2": "Literata"}
_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
_VALUE = re.compile(r"(--hoard-[\w-]+)\s*:\s*([^;]+);?")


def _strip(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


@lru_cache(maxsize=1)
def _read(stamp: float = 0.0) -> dict[str, Any]:
    css = _strip(THEME.read_text(encoding="utf-8"))
    dark: dict[str, str] = {}
    light: dict[str, str] = {}
    tones: dict[str, str] = {}
    depth_free = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", css)      # what depends on the window is not the base value
    for selector, body in _BLOCK.findall(depth_free):
        selector = selector.strip()
        values = {k: v.strip() for k, v in _VALUE.findall(body)}
        app = re.fullmatch(r'html\[data-hoard-app="([\w-]+)"\]', selector)
        if app and "--hoard-tono" in values:
            tones[app.group(1)] = values["--hoard-tono"]
        elif selector == ":root":
            dark.update(values)
        elif re.fullmatch(r"(:root)?\[data-theme=\"?light\"?\](,\s*:root\[data-hub-theme=\"?light\"?\])?", selector):
            light.update(values)
    return {"dark": dark, "light": {**dark, **light}, "tones": tones, "css": css}


def read() -> dict[str, Any]:
    return _read(THEME.stat().st_mtime)


def value(name: str, scheme: str = "dark") -> str:
    """A variable with its references followed: ``value("acento")`` -> ``#ecb84f``."""
    table = read()[scheme]
    out = table.get(name if name.startswith("--") else f"--hoard-{name}", "")
    for _ in range(8):
        found = re.search(r"var\((--hoard-[\w-]+)(?:,[^()]*)?\)", out)
        if not found:
            break
        out = out.replace(found.group(0), table.get(found.group(1), ""))
    return out.strip()


def tones() -> dict[str, str]:
    return dict(read()["tones"])


SURFACES = (("pozo", "Pozo", "Well"), ("campo", "Campo", "Field"), ("base", "Contenido", "Content"), ("alza", "Realce", "Raised"), ("tecla", "Tecla", "Key"), ("papel-2", "Papel", "Paper"))
INKS = (("tinta", "Nombres y valores", "Names and values"), ("tinta-2", "Texto secundario", "Secondary text"), ("tinta-3", "Etiquetas y horas", "Labels and times"), ("tinta-off", "Desactivado", "Disabled"))
SIGNALS = (("acento", "Acción y elegido", "Action and selection"), ("acento-tinta", "Texto encendido", "Lit text"), ("peligro", "Peligro", "Danger"), ("bien", "Hecho", "Done"), ("quitado", "Quitado", "Removed"))
MEASURES = (("f0", "Dato menor", "Minor data"), ("f1", "Dato y tabla densa", "Data and dense tables"), ("f2", "Cuerpo", "Body"), ("f3", "Título de panel", "Panel title"), ("f4", "Máximo de interfaz", "Interface maximum"))
RADII = (("r1", "Insignia", "Badge"), ("r2", "Botón, campo, fila", "Button, field, row"), ("r3", "Menú y aviso", "Menu and notice"), ("r4", "Ventana suelta", "Loose window"))

RULES = {
    "es": ["El contenido manda: si hay más marco que contenido, sobra marco.", "Luz solo en lo elegido, lo que trabaja y la acción principal.", "Un acento, el mismo en todas las apps; el tono de cada una, solo en su marca.",
           "Cristal solo en lo que flota sobre algo; lo que se lee, sobre superficie opaca.", "Jerarquía por peso y tono: un título casi nunca es más grande.", "Una línea de 1 px separa; las cajas, no.",
           "Filas de 30 px, 36 con miniatura, 44 en el móvil.", "Mayúscula solo inicial, sin punto en etiquetas y botones, sin subtítulos que expliquen la pantalla.", "Se mueve lo que se ha tocado o ha cambiado, y nada pasa de 220 ms."],
    "en": ["Content rules: if there is more frame than content, there is too much frame.", "Light only on what is selected, what is working and the main action.", "One accent, the same in every app; each app's tone, only on its mark.",
           "Glass only on what floats over something; what is read sits on an opaque surface.", "Hierarchy by weight and tone: a title is almost never bigger.", "A 1 px line separates; boxes do not.",
           "Rows of 30 px, 36 with a thumbnail, 44 on a phone.", "Sentence case, no full stop on labels and buttons, no subtitles that explain the screen.", "What was touched or has changed moves, and nothing takes over 220 ms."],
}

#: ready pieces, with the names an agent or a person would look for
PIECES: list[dict[str, Any]] = [
    {"id": "button", "es": "Botón", "en": "Button", "words": "boton button accion action", "html": '<button type="button" class="h-btn">Marcar pagado</button>'},
    {"id": "button-main", "es": "Botón principal", "en": "Main button", "words": "principal primary", "html": '<button type="button" class="h-btn h-btn-1">Guardar</button>'},
    {"id": "button-flat", "es": "Botón sin relieve", "en": "Flat button", "words": "secundario secondary ghost", "html": '<button type="button" class="h-btn h-btn-0">Descartar todo</button>'},
    {"id": "segments", "es": "Selector", "en": "Segments", "words": "selector segmentos segmented toggle", "html": '<div class="h-seg" role="group" aria-label="Cuándo"><button type="button" aria-pressed="true">Ahora</button><button type="button" aria-pressed="false">Esta noche</button></div>'},
    {"id": "tabs", "es": "Pestañas", "en": "Tabs", "words": "pestañas tabs", "html": '<div class="h-tabs" role="tablist"><button type="button" role="tab" aria-selected="true">Datos</button><button type="button" role="tab" aria-selected="false">Historial</button></div>'},
    {"id": "field", "es": "Campo con etiqueta", "en": "Labelled field", "words": "campo formulario input form field", "html": '<label class="h-dato"><span>Importe</span><input class="h-campo" inputmode="decimal" value="86,42"></label>'},
    {"id": "select", "es": "Desplegable", "en": "Dropdown", "words": "desplegable select dropdown", "html": '<label class="h-dato"><span>Carpeta</span><select class="h-sel"><option>Casa</option><option>Coche</option></select></label>'},
    {"id": "switch", "es": "Interruptor", "en": "Switch", "words": "interruptor switch toggle", "html": '<div class="h-dato"><span>Avisar</span><input type="checkbox" class="h-int" checked aria-label="Avisar"></div>'},
    {"id": "checkbox", "es": "Casilla", "en": "Checkbox", "words": "casilla checkbox tarea task", "html": '<label class="h-fila"><input type="checkbox" class="h-cas" checked><span class="h-crece">Soldar el sensor</span></label>'},
    {"id": "row", "es": "Fila de lista", "en": "List row", "words": "fila lista row list", "html": '<button type="button" class="h-fila" aria-pressed="true"><i class="h-canal"></i><span class="h-crece">Pendientes</span><small>10</small></button>'},
    {"id": "table", "es": "Tabla", "en": "Table", "words": "tabla table datos data", "html": '<table class="h-tabla"><thead><tr><th aria-sort="ascending">Papel ↑</th><th>Plazo</th><th class="h-num">Importe</th><th>Estado</th></tr></thead><tbody><tr aria-selected="true" tabindex="0"><td>Factura de la luz</td><td>lun 28 dic</td><td class="h-num">86,42 €</td><td><span class="h-ins h-ins-x">Vence mañana</span></td></tr><tr aria-selected="false" tabindex="0"><td>Cuota de la comunidad</td><td>jue 31 dic</td><td class="h-num">64,00 €</td><td><span class="h-ins">Domiciliado</span></td></tr></tbody></table>'},
    {"id": "badge", "es": "Insignia", "en": "Badge", "words": "insignia badge estado status", "html": '<span class="h-ins h-ins-on">4 por decidir</span>'},
    {"id": "progress", "es": "Progreso", "en": "Progress", "words": "progreso progress", "html": '<div class="h-prog" role="progressbar" aria-valuenow="62" aria-label="Exportar" style="--v:.62"></div>'},
    {"id": "notice", "es": "Aviso en línea", "en": "Inline notice", "words": "aviso notice alert", "html": '<div class="h-aviso"><span class="h-crece">2 papeles vencen antes del viernes</span><button type="button" class="h-btn h-btn-0 h-btn-s">Ver</button></div>'},
    {"id": "empty", "es": "Vacío", "en": "Empty state", "words": "vacio empty", "html": '<div class="h-vacio"><b>Ningún papel con «gas»</b><button type="button" class="h-btn">Borrar la búsqueda</button></div>'},
    {"id": "menu", "es": "Menú", "en": "Menu", "words": "menu contextual", "html": '<div class="h-menu h-suelto" role="menu" style="position:static"><button type="button" class="h-fila" role="menuitem"><span class="h-crece">Duplicar</span><small>Ctrl D</small></button><button type="button" class="h-fila" role="menuitem"><span class="h-crece">Eliminar</span></button></div>'},
    {"id": "dialog", "es": "Diálogo", "en": "Dialog", "words": "dialogo dialog confirmar confirm", "html": '<form class="h-dialogo h-suelto" role="dialog" aria-label="Eliminar" style="position:static;transform:none"><h2>¿Eliminar «ITV»?</h2>Deja de avisar del plazo.<div class="h-pie"><button type="button" class="h-btn">Cancelar</button><button type="button" class="h-btn h-btn-x h-lleno">Eliminar</button></div></form>'},
    {"id": "toolbar", "es": "Barra de herramientas", "en": "Toolbar", "words": "barra herramientas toolbar buscar search", "html": '<div class="h-herr"><input class="h-campo" type="search" placeholder="Buscar papel" aria-label="Buscar papel" style="max-width:220px"><span class="h-crece"></span><button type="button" class="h-btn">Buscar en el correo</button><button type="button" class="h-btn h-btn-1">Añadir papel</button></div>'},
]


def fonts_inside(css: Optional[str] = None) -> str:
    """The theme with its fonts written in it, for a page that travels alone."""
    css = THEME.read_text(encoding="utf-8") if css is None else css

    def data(match: re.Match[str]) -> str:
        name = match.group(1).rsplit("/", 1)[-1]
        path = ROOT / "fonts" / name
        return f'url("data:font/woff2;base64,{base64.b64encode(path.read_bytes()).decode()}")' if name in FONT_FILES and path.is_file() else match.group(0)

    return re.sub(r"""url\(["']?((?:fonts/|/api/family/fonts/|\./fonts/)[\w-]+\.woff2)["']?\)""", data, css)


def summary(lang: str = "es") -> dict[str, Any]:
    """The system in one answer: what each value is for, in both schemes, its rules and its pieces."""
    at = 1 if lang == "es" else 2
    rows = lambda table: [{"name": f"--hoard-{r[0]}", "use": r[at], "dark": value(r[0]), "light": value(r[0], "light")} for r in table]  # noqa: E731
    return {
        "name": "Hoard", "source": "hoard_link/ui/hoard-theme.css", "surfaces": rows(SURFACES), "ink": rows(INKS), "signals": rows(SIGNALS),
        "type": {"interface": "Radio Canada", "reading": "Literata", "scale": [{"name": f"--hoard-{n}", "use": (es if lang == "es" else en), "size": value(n)} for n, es, en in MEASURES]},
        "radius": [{"name": f"--hoard-{n}", "use": (es if lang == "es" else en), "size": value(n)} for n, es, en in RADII],
        "heights": {"control": value("alto"), "row": value("fila")}, "motion": {"row": value("t1"), "colour": value("t2"), "move": value("t3"), "curve": value("curva")},
        "glass": {"use": ("Solo lo que flota: .h-panel, .h-barra, .h-suelto" if lang == "es" else "Only what floats: .h-panel, .h-barra, .h-suelto"), "panel": value("cristal"), "loose": value("cristal-denso"), "blur": value("desenfoque")},
        "tones": tones(), "rules": RULES["es" if lang == "es" else "en"], "pieces": [{"id": p["id"], "name": p["es" if lang == "es" else "en"], "html": p["html"]} for p in PIECES],
        "check": "design_look_check",
    }


# ---------------------------------------------------------------------------- wearing it

THEME_FILE, SCREEN_CSS, SCREEN_JS, BRIDGE_FILE = "assets/hoard-theme.css", "assets/hoard-screens.css", "assets/hoard-screens.js", "assets/hoard-bridge.css"
#: the names the starters and most hand-written pages use for their colours, answered with the family's
_BRIDGE = """/* The names this application already uses, answered by the family theme. */
:root:root:root,body{--vt-bg:var(--hoard-base);--vt-fg:var(--hoard-tinta);--vt-panel:var(--hoard-alza);--vt-soft:var(--hoard-elegido);--vt-muted:var(--hoard-tinta-2);--vt-line:var(--hoard-border);--vt-primary:var(--hoard-acento);--vt-on-primary:var(--hoard-sobre-acento);--vt-radius:5px;--vt-heading:var(--hoard-sans);--vt-body:var(--hoard-sans);--vt-mono:var(--hoard-mono);
--surface:var(--hoard-base);--panel:var(--hoard-alza);--ink:var(--hoard-tinta);--accent:var(--hoard-acento);--bg:var(--hoard-base);--fg:var(--hoard-tinta);--muted:var(--hoard-tinta-2);--line:var(--hoard-border)}
:root:root:root{color-scheme:dark}:root:root:root[data-theme=light]{color-scheme:light}
body{background:var(--hoard-base);color:var(--hoard-tinta)}
:where(body){font:400 var(--hoard-f2)/20px var(--hoard-sans)}
:where(h1,h2,h3,h4,h5,h6){font-family:var(--hoard-sans);font-size:var(--hoard-f2);font-weight:600;line-height:1.3}
:where(h1){font-size:var(--hoard-f4)}:where(h2){font-size:var(--hoard-f3)}
:where(a){color:var(--hoard-tinta)}
:where(button,input,select,textarea){font:inherit;color:inherit}
:where(button,input:not([type=checkbox],[type=radio],[type=range],[type=color],[type=file]),select){min-height:var(--hoard-alto);border-radius:var(--hoard-r2)}
:where(button){padding:4px 11px;border:1px solid var(--hoard-borde);background:var(--hoard-tecla)}
:where(input:not([type=checkbox],[type=radio],[type=range],[type=color],[type=file]),select,textarea){padding:4px 9px;border:1px solid var(--hoard-linea);background:var(--hoard-campo)}
:where(input[type=checkbox],input[type=radio],input[type=range],progress){accent-color:var(--hoard-acento)}
@media (max-width:767px){body.h :is(button,input:not([type=checkbox],[type=radio]),select,summary,[role=button]){min-height:40px}body.h :is(header,nav,footer) a{padding-block:10px}}
"""


def tone_of(app: str) -> str:
    if not app:
        return ""
    found = tones().get(app)
    if not found:
        raise LookupError(f"'{app}' has no tone in the theme. Known: {', '.join(sorted(tones()))}.")
    return found


def _marks(attributes: str, app: str, scheme: str) -> str:
    """The <html> attributes that put the tone and the scheme on, without touching the rest."""
    out = re.sub(r"""\s+data-(?:hoard-app|theme)\s*=\s*(?:"[^"]*"|'[^']*'|\S+)""", "", attributes)
    style = re.search(r"""\s+style\s*=\s*"([^"]*)\"""", out)
    kept = [d for d in (style.group(1).split(";") if style else []) if d.strip() and "--hoard-tono" not in d]
    if style:
        out = out.replace(style.group(0), "")
    if app:
        kept.append(f"--hoard-tono:{tone_of(app)}")
        out += f' data-hoard-app="{app}"'
    if scheme == "light":
        out += ' data-theme="light"'
    return out + (f' style="{";".join(kept)}"' if kept else "")


def dress(files: dict[str, str], *, app: str = "", scheme: str = "dark") -> dict[str, str]:
    """The files that change when a project puts the family theme on: the theme itself, a bridge for its own colour names, the head of
    every document, and its stylesheets with each value said by the theme. Its pages, texts and layout stay as they are."""
    from .house_wear import wear
    changed = {THEME_FILE: fonts_inside(), BRIDGE_FILE: _BRIDGE}
    worn = wear(files, dict(re.findall(r"(--(?!hoard-)[\w-]+):(var\(--hoard-[\w-]+\))", _BRIDGE)), scheme)
    changed.update(worn)
    for name, source in {**files, **worn}.items():
        if not name.endswith(".html") or not re.search(r"<html\b", source, re.I) or not re.search(r"</head\s*>", source, re.I):
            continue
        out = re.sub(r"<html\b([^>]*)>", lambda m: f"<html{_marks(m.group(1), app, scheme)}>", source, count=1, flags=re.I)
        if THEME_FILE not in out:
            first = re.search(r"<link\b[^>]*stylesheet[^>]*>|<style\b|</head\s*>", out, re.I)
            out = out[:first.start()] + f'<link rel="stylesheet" href="/{THEME_FILE}">\n' + out[first.start():]
        if BRIDGE_FILE not in out:
            end = re.search(r"</head\s*>", out, re.I)
            out = out[:end.start()] + f'<link rel="stylesheet" href="/{BRIDGE_FILE}">\n' + out[end.start():]
        body = re.search(r"<body\b([^>]*)>", out, re.I)
        if body and not re.search(r"""class\s*=\s*["'][^"']*\bh\b""", body.group(1)):
            attrs = body.group(1)
            attrs = re.sub(r"""(class\s*=\s*["'])""", r"\1h ", attrs, count=1) if re.search(r"class\s*=", attrs) else attrs + ' class="h"'
            out = out[:body.start()] + f"<body{attrs}>" + out[body.end():]
        if out != files[name]:
            changed[name] = out
    return {k: v for k, v in changed.items() if files.get(k) != v}


def layout(lang: str = "es", app: str = "", scheme: str = "dark", *, sheets: tuple[str, ...] = (), head: str = "", foot: str = "") -> str:
    links = "".join(f'<link rel="stylesheet" href="{s}">\n' for s in sheets)
    return (f'<!doctype html>\n<html lang="{lang}"{_marks("", app, scheme)}>\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{{{{name}}}}</title>\n{links}{head}</head>\n<body class=\"h\">{{{{content}}}}{foot}</body>\n</html>\n")


def screen_files(screen: str, lang: str = "es", app: str = "", scheme: str = "dark") -> dict[str, str]:
    """A project that opens on one of the family's screens, with the theme and its fonts inside."""
    from . import house_screens as hs
    return {
        "layout.html": layout(lang, app, scheme, sheets=("/" + THEME_FILE, "/" + SCREEN_CSS), foot=f'\n<script defer src="/{SCREEN_JS}"></script>'),
        "pages/index.html": hs.body(screen, lang) + "\n", THEME_FILE: fonts_inside(), SCREEN_CSS: hs.CSS, SCREEN_JS: hs.JS,
    }


def sheet(screen: str, lang: str = "es", app: str = "", scheme: str = "dark", base: str = "") -> str:
    """One screen as a page of its own, to look at the system in use."""
    from . import house_screens as hs
    name = tones() and (app.title() if app else ("Papeles" if lang == "es" else "Documents"))
    page = layout(lang, app, scheme, sheets=(base + "/api/house/theme.css",), head=f"<style>{hs.CSS}</style>\n<!-- a sample inside another page: no /api/copilot/launcher.js of its own -->\n", foot=f"<script>{hs.JS}</script>")
    return page.replace("{{content}}", hs.body(screen, lang)).replace("{{name}}", name)


def create(svc: Any, *, name: str, screen: str = "list", lang: str = "es", app: str = "", scheme: str = "dark", description: str = "", author: Any = None) -> dict[str, Any]:
    files = screen_files(screen, lang, app, scheme)
    return svc.app_projects.create(name, "static-page", description, files=files, lang=lang, author=author)


def apply(svc: Any, project_id: str, expected_revision: Optional[str] = None, *, app: str = "", scheme: str = "dark", author: Any = None, lang: str = "es") -> dict[str, Any]:
    project = svc.app_projects.get(project_id)
    changed = dress(project["files"], app=app, scheme=scheme)
    if not changed:
        return {"id": project_id, "revision": project["revision"], "changed": False, "files": []}
    saved = svc.app_projects.update(project_id, changed, expected_revision or project["revision"], author=author, lang=lang)
    return {"id": project_id, "revision": saved["revision"], "changed": True, "files": sorted(changed), **({"undo": saved["undo"]} if saved.get("undo") else {})}


def propose(svc: Any, proposals: Any, project_id: str, *, app: str = "", scheme: str = "dark", lang: str = "es") -> dict[str, Any]:
    """The same, waiting on the canvas: the person sees the application dressed and decides."""
    from .app_proposals import project_uri
    from .look.mend import AGENT
    project = svc.app_projects.get(project_id)
    out = {"id": project_id, "revision": project["revision"], "changed": False, "files": [], "ui": f"/design/#/canvas/{project_id}"}
    changed = dress(project["files"], app=app, scheme=scheme)
    if not changed:
        return out
    title = "Tema de la familia" if lang == "es" else "Family theme"
    waiting = next((p for p in proposals.list(uri=project_uri(project_id))["proposals"] if p["agent"] == AGENT and p["title"] == title and p["counts"]["pending"]), None)
    if waiting:                                                                  # asked twice: the one that waits is the answer
        return {**out, "changed": True, "files": sorted(changed), "proposal": waiting["id"]}
    pid = proposals.open(project_uri(project_id), title, title=title, agent=AGENT, bind=False)["id"]
    proposals.plan("design_house_apply", {"id": project_id, "expected_revision": project["revision"], "app": app, "scheme": scheme, "lang": lang}, write=True, agent=AGENT, mode="propose", proposal=pid)()
    proposals.ready(pid, "")
    return {**out, "changed": True, "files": sorted(changed), "proposal": pid}


def piece(identifier: str) -> dict[str, Any]:
    found = next((p for p in PIECES if p["id"] == identifier.removeprefix("hoard:")), None)
    if found is None:
        raise LookupError(f"Unknown piece '{identifier}'. Use one of: {', '.join(p['id'] for p in PIECES)}.")
    return found


def piece_cards(query: str = "") -> list[dict[str, Any]]:
    """The pieces as cards of the canvas drawer."""
    import unicodedata
    plain = lambda s: "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c))  # noqa: E731
    asked = plain(query).split()
    return [{"id": "hoard:" + p["id"], "name": p["es"], "name_en": p["en"], "group": "hoard", "category": "Hoard", "description": "", "features": [],
             "thumbnail": f"/design/api/house/pieces/{p['id']}.svg"} for p in PIECES if all(w in plain(f"hoard {p['es']} {p['en']} {p['words']}") for w in asked)]


def piece_picture(identifier: str, scheme: str = "dark") -> str:
    """The piece itself, drawn by the browser inside an SVG: always what the theme says today."""
    from html import escape
    markup = re.sub(r"<(input|br|hr|img)\b([^>]*?)/?>", r"<\1\2/>", piece(identifier)["html"])
    markup = re.sub(r"\s(checked|disabled|hidden)(?=[\s/>])", r' \1="\1"', markup)
    css = re.sub(r"@font-face\{[^}]*\}", "", read()["css"])
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="200" viewBox="0 0 320 200"><foreignObject width="320" height="200"><html xmlns="http://www.w3.org/1999/xhtml"'
            f'{" data-theme=" + chr(34) + "light" + chr(34) if scheme == "light" else ""}><head><style>{escape(css, quote=False)}\nbody{{margin:0;height:200px;display:grid;place-items:center;background:var(--hoard-base);overflow:hidden}}'
            f'.piece{{max-width:288px;min-width:0}}</style></head><body class="h"><div class="piece">{markup}</div></body></html></foreignObject></svg>')

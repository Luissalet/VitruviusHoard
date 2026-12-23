"""Library blocks and saved pieces as fragments that can be dropped into any application page.

`prepare` turns one entry (a catalogue block, a piece the person saved, or the canvas clipboard) into markup, scoped CSS
and scripts. `install` writes the shared files of an inserted block into the project and `prune` drops what no page uses
any more. Every inserted block sits in an element with `data-block`, so its styles never reach the rest of the page."""

from __future__ import annotations

import json
import re
import shutil
import time
from dataclasses import dataclass, field
from html import escape, unescape
from pathlib import Path
from uuid import uuid4

from .app_source_map import _HTML, _VOID, _attribute_edit
from .block_css import Palette, Uses, drawn_ink, portable_css, recolour_declarations
from .canvas_glass import lens_filter_id
from .hoard_link.agentkit import AppError
from .sites.media import unpacked

CSS_FILE = "assets/blocks.css"
CLIPBOARD = "clip"
_SECTION = re.compile(r"/\* block ([\w-]+) \*/.*?/\* end \1 \*/\n?", re.S)
_HEADER = (
    "/* Inserted blocks. Each one is scoped to its own element and takes the project's colours from these three. */\n"
    ":root,body{--block-paper:var(--vt-panel,var(--panel,var(--surface)));--block-ink:var(--vt-fg,var(--fg,var(--ink)));"
    "--block-accent:var(--vt-primary,var(--primary,var(--accent)))}\n"
    "[data-block]{container-type:inline-size;box-sizing:border-box;min-inline-size:min(100%,12rem);flex:1 1 auto}\n"
    "*+[data-block],:where([data-block]+*){margin-block-start:1.5rem}\n"
    # The gutter belonged to the page the block came from. This page has its own.
    "[data-block]>[data-block-main][data-block-main][data-block-main]{padding:0}\n"
)
_REFERENCES = {"for", "aria-labelledby", "aria-describedby", "aria-controls", "aria-owns", "aria-activedescendant",
               "commandfor", "list", "form", "popovertarget", "headers", "aria-errormessage"}
_STATUS_CATEGORIES = {"avisos", "notificaciones", "etiquetas", "alertas", "anuncios", "seguimiento"}
_BODY_ATTRIBUTES = re.compile(r"^\s*Object\.entries\((\{.*?\})\)\.forEach\(", re.S)
_ROW = re.compile(r"(inline-)?(flex|grid)(-(wrap|col|row))?$|(gap|space|items|grid-cols)-")
_WIDTHS = {"max-w-xs": 20, "max-w-sm": 24, "max-w-md": 28, "max-w-lg": 32, "max-w-xl": 36}
_MARKER = re.compile(r"\{\{(\w+)\}\}")

# Scripts were written for a page of their own. They get a document that only sees their block.
_SCRIPT_HEAD = (
    '(()=>{const host=document.currentScript&&document.currentScript.closest("[data-block]");if(!host)return;'
    'const tail=host.dataset.blockIds||"";const byId=id=>host.querySelector("#"+CSS.escape(id))||'
    '(tail&&host.querySelector("#"+CSS.escape(id+tail)))||null;'
    'const local=s=>String(s).replace(/(^|[\\s,>+~])main(?![\\w-])/g,"$1[data-block-main]");'
    'const one=s=>/^#[\\w-]+$/.test(s)?byId(s.slice(1)):host.querySelector(local(s))||(host.matches(local(s))?host:null);'
    'const own={getElementById:byId,querySelector:one,querySelectorAll:s=>host.querySelectorAll(local(s)),'
    'body:host,documentElement:host};'
    'const view=new Proxy(document,{get(t,k){if(Object.hasOwn(own,k))return own[k];const v=Reflect.get(t,k,t);'
    'return typeof v==="function"?v.bind(t):v},set(t,k,v){t[k]=v;return true}});((document)=>{\n'
)
_SCRIPT_TAIL = "\n})(view)})();\n"


@dataclass
class Prepared:
    key: str
    name: str
    html: str                                   # complete element, identities still the ones of the library
    css: str = ""
    files: dict = field(default_factory=dict)   # project path -> text (scripts, licences)
    plain: bool = False                         # same project: the cascade is already there


def _spans(source):
    return _HTML(source)


def _text(source, tag):
    closing = source.rfind("</", tag.start + len(tag.raw), tag.end) if tag.end else -1
    return source[tag.start + len(tag.raw):closing] if closing >= 0 else ""


def _without(source, spans):
    for start, end in sorted(spans, reverse=True):
        source = source[:start] + source[end:]
    return source


def edit_tags(source, change):
    """Rewrite opening tags: `change(tag, attrs)` returns {name: value or None}."""
    pieces, cursor = [], 0
    for tag in _spans(source).tags:
        edits = change(tag, dict(tag.attrs))
        if not edits:
            continue
        opening = tag.raw
        for name, value in edits.items():
            opening = _attribute_edit(opening, _HTML(opening).tags[0], {"kind": "attribute", "name": name, "value": value})
        pieces.extend((source[cursor:tag.start], opening))
        cursor = tag.start + len(tag.raw)
    return "".join([*pieces, source[cursor:]])


def fresh(fragment, suffix, *, ids=True):
    """New identities for a copy, with the references between its elements kept."""
    tags = _spans(fragment).tags
    known = {value for tag in tags for name, value in tag.attrs if name == "id" and value} if ids else set()

    def change(tag, attrs):
        edits = {}
        for name, value in attrs.items():
            if not value:
                continue
            if name == "data-vid" or (name == "id" and ids):
                edits[name] = value + suffix
            elif name in _REFERENCES and known:
                renamed = " ".join(part + suffix if part in known else part for part in value.split())
                if renamed != value:
                    edits[name] = renamed
            elif name == "href" and value.startswith("#") and value[1:] in known:
                edits[name] = value + suffix
        return edits
    copy = edit_tags(fragment, change)
    # A lens filter belongs to one piece: the copy's filter points at the copy, under its own name.
    for tag in tags:
        key = dict(tag.attrs).get("data-canvas-lens")
        owner = key and next((attr for other in tags for attr, value in other.attrs
                              if value == key and (attr == "data-vid" or attr == "id" and ids)), None)
        if not owner:
            continue
        filter_id = lens_filter_id(key)
        copy = copy.replace(f'data-canvas-lens="{key}"', f'data-canvas-lens="{key}{suffix}"')
        copy = re.sub(rf"(?<=url\(#){filter_id}(?=\))", filter_id + suffix, copy)
        copy = re.sub(rf'(?<=id="){filter_id}(?=")', filter_id + suffix, copy)
        for spelled in (f'[{owner}="{key}"]', f"#{key}"):
            copy = copy.replace(f"{spelled} {{", f"{spelled.replace(key, key + suffix)} {{")
    return copy


def _rename_main(fragment):
    """Only one `main` per page: the block's own becomes a plain division its styles still recognise."""
    edits = []
    for tag in _spans(fragment).tags:
        if tag.name != "main":
            continue
        opening = re.sub(r"^<main\b", "<div data-block-main", tag.raw, flags=re.I)
        edits.append((tag.start, tag.start + len(tag.raw), opening))
        if tag.end:
            closing = fragment.rfind("</", tag.start, tag.end)
            edits.append((closing, tag.end, "</div>"))
    for start, end, text in sorted(edits, reverse=True):
        fragment = fragment[:start] + text + fragment[end:]
    return fragment


def _uses(markup, root, scripts, ancestors=()):
    uses = Uses(ancestors=list(ancestors))
    for tag in _spans(markup).tags:
        uses.tags.add(tag.name)
        for name, value in tag.attrs:
            uses.attrs.setdefault(name.lower(), set()).add(value or "")
            if name == "class":
                uses.classes.update((value or "").split())
            elif name == "id" and value:
                uses.ids.add(value)
    for script in scripts:
        uses.words.update(re.findall(r"--[\w-]+|[A-Za-z_][\w-]*", script))
    uses.root_classes = set((root.get("class") or "").split())
    uses.root_attrs = {name.lower(): value or "" for name, value in root.items()}
    return uses


def _recolour(markup):
    """Literal colours written on the elements themselves follow the same rules as the sheets."""
    palette = Palette()

    def change(tag, attrs):
        style = attrs.get("style") or ""
        if "/* canvas-" in style:
            return {}
        result = recolour_declarations(style, palette) if style else ""
        for name in ("fill", "stroke"):
            ink = drawn_ink(attrs.get(name) or "")
            if ink and not re.search(rf"(^|;)\s*{name}\s*:", style):
                result = f"{result.rstrip().rstrip(';')};{name}:{ink}".lstrip(";")
        return {"style": result} if result != style else {}
    return edit_tags(markup, change)


def build(files, page, *, key, name, framework="own", project_colours=True, status=False, ancestors=(), notice=None,
          utility_body=False):
    """One page (or a cut of it) as an insertable element. `files` holds its layout and assets."""
    layout = files["layout.html"]
    parsed = _spans(layout)
    root, sheets, scripts, modules = {}, [], [], []
    width, layout_kept = None, False
    for tag in parsed.tags:
        attrs = dict(tag.attrs)
        if tag.name in {"html", "body"}:
            kept = {k: v for k, v in attrs.items() if k.startswith(("data-", "dir")) or k == "class"}
            if utility_body:
                # Padding and centring belonged to the demonstration page; a row and a natural width are the block's.
                names = (kept.pop("class", None) or "").split() if tag.name == "body" else (kept.pop("class", None) and [])
                names = names or []
                width = next((_WIDTHS[item] for item in names if item in _WIDTHS), width)
                arranged = [item for item in names if _ROW.match(item) or width and item.startswith("justify-")]
                if arranged:
                    kept["class"] = " ".join(arranged)
                    layout_kept = True
            if "class" in kept and root.get("class"):
                kept["class"] = root["class"] + " " + (kept["class"] or "")
            root.update(kept)
        elif tag.name == "link" and "stylesheet" in (attrs.get("rel") or ""):
            path = (attrs.get("href") or "").split("?")[0].lstrip("/")
            if files.get(path) and path != CSS_FILE:
                sheets.append(files[path])
        elif tag.name == "style" and not any(k.startswith("data-canvas") for k in attrs):
            sheets.append(_text(layout, tag))
        elif tag.name == "script" and not any(k.startswith("data-canvas") for k in attrs):
            scripts.append((attrs, _text(layout, tag)))
    inner = _spans(page)
    cut = []
    for tag in inner.tags:
        if tag.name not in {"script", "style"} or tag.end is None or tag.parent and tag.parent[0] == "svg":
            continue
        cut.append((tag.start, tag.end))
        text = _text(page, tag)
        if tag.name == "style":
            sheets.append(text)
            continue
        declared = _BODY_ATTRIBUTES.match(text)
        if declared:
            try:
                root.update({k: str(v) for k, v in json.loads(declared[1]).items() if k != "style"})
            except ValueError:
                pass
            continue
        scripts.append((dict(tag.attrs), text))
    markup = _rename_main(_without(page, cut)).strip()
    if project_colours:
        markup = _recolour(markup)
    folder = f"assets/blocks/{framework}/"
    placed, tags, inline = {}, [], []
    for attrs, text in scripts:
        source = (attrs.get("src") or "").split("?")[0].lstrip("/")
        if source:
            if source not in files:
                continue
            if attrs.get("type") == "module":
                modules.append(source)
            else:
                placed[folder + Path(source).name] = files[source]
                tags.append(f'<script defer src="/{folder}{Path(source).name}"></script>')
        elif attrs.get("type") in {None, "", "text/javascript", "application/javascript"} and text.strip():
            inline.append(text.strip())
    if modules:
        # Modules import their neighbours by relative path.
        for path, text in files.items():
            if path.startswith("assets/") and path.endswith(".js"):
                placed[folder + Path(path).name] = text
        tags += [f'<script type="module" src="/{folder}{Path(source).name}"></script>' for source in modules]
    if inline:
        own = f"assets/blocks/{key}.js"
        placed[own] = _SCRIPT_HEAD + "\n;\n".join("{" + text + "}" for text in inline) + _SCRIPT_TAIL
        tags.append(f'<script defer src="/{own}"></script>')
    uses = _uses(markup, root, [*inline, *(files[m] for m in modules), *placed.values()] if placed else [], ancestors)
    uses.root_layout = layout_kept
    css = portable_css(sheets, uses, key, project_colours=project_colours, status=status, narrow=bool(width))
    attrs = "".join(f' {k}="{escape(v or "", quote=True)}"' for k, v in root.items() if k != "data-vid")
    if width:
        attrs += f' style="inline-size:min(100%,{width}rem)"'
    html = (f'<div data-vid="block" data-block="{key}" data-canvas-name="{escape(name, quote=True)}"{attrs}>\n'
            f'{markup}{"".join(tags)}</div>')
    if notice:
        placed[f"licenses/{framework}.txt"] = notice
    return Prepared(key, name, html, css, placed)


# ------------------------------------------------------------- library

def _without_caption(page):
    """Widgets came on a page of their own, under a heading that named the example. The widget has its own title."""
    tags = [tag for tag in _spans(page).tags if tag.name not in {"script", "style"}]
    for index, tag in enumerate(tags[:-1]):
        if tag.name == "h1" and tag.end and index and tags[index - 1].name == "main":
            following = next((item for item in tags[index + 1:] if item.start >= tag.end), None)
            if following is not None:
                return page[:tag.start] + page[tag.end:]
    return page


def library_block(root, identifier, *, lang="es", project_colours=True):
    from .template_catalog import catalog
    from .template_catalog.block_names_en import in_english

    record = catalog.load_record(root, identifier)
    provenance = record["provenance"]
    if provenance["license_status"] != "verified":
        raise AppError("license_unverified", "La licencia de este bloque está por comprobar." if lang == "es"
                       else "The licence of this block has not been verified.", status=409)
    files = catalog.content(root, record, "original", sample="es" if lang == "es" else "original")
    notice = None
    if record["origin"] == "imported":
        notice = (files.get("ATTRIBUTION.txt", "").strip() + "\n\n" + files.get("LICENSE", "").strip()).strip() + "\n"
    framework = re.sub(r"[^a-z0-9-]+", "-", record.get("framework") or record["id"].split("-")[0])
    key = record["id"] + ("" if project_colours else "-original")
    page = files["pages/index.html"]
    if "reference-pattern" in page:
        page = _without_caption(page)
    return build(files, page, key=key, name=record["name"] if lang == "es" else in_english(record["name"]), framework=framework,
                 project_colours=project_colours, status=record["category"] in _STATUS_CATEGORIES, notice=notice,
                 utility_body=framework == "tailwind")


# ------------------------------------------------------------- pieces

class Pieces:
    """The person's own pieces: cuts of their applications, kept with the styles they need."""

    def __init__(self, root):
        self.root = Path(root)

    def _folder(self, identifier):
        if not re.fullmatch(r"[a-f0-9]{12}|" + CLIPBOARD, identifier or ""):
            raise LookupError("Pieza desconocida / Unknown piece")
        return self.root / identifier

    def read(self, identifier):
        try:
            return json.loads((self._folder(identifier) / "piece.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise LookupError("Pieza desconocida / Unknown piece") from None

    def list(self):
        rows = []
        for path in self.root.glob("*/piece.json"):
            if path.parent.name == CLIPBOARD:
                continue
            try:
                rows.append(self.card(json.loads(path.read_text(encoding="utf-8"))))
            except (OSError, ValueError, KeyError):
                continue
        return sorted(rows, key=lambda row: -row["created_ts"])

    @staticmethod
    def card(piece):
        return {**{k: piece[k] for k in ("id", "name", "created_ts", "project_id", "project_name", "tag")},
                "thumbnail": f"/design/api/canvas-pieces/{piece['id']}/thumbnail?v={int(piece['created_ts'])}"}

    def save(self, piece):
        folder = self._folder(piece["id"])
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("thumbnail*"):
            old.unlink(missing_ok=True)
        stage = folder / f".piece-{uuid4().hex}.tmp"
        stage.write_text(json.dumps(piece, ensure_ascii=False), encoding="utf-8")
        stage.replace(folder / "piece.json")
        return self.card(piece)

    def rename(self, identifier, name):
        piece = self.read(identifier)
        name = name.strip()[:120]
        if not name:
            raise ValueError("Escribe un nombre / Enter a name")
        return self.save({**piece, "name": name})

    def delete(self, identifier):
        self.read(identifier)
        shutil.rmtree(self._folder(identifier))
        return {"deleted": identifier}

    def prepare(self, identifier, *, project_id=None, revision_layout=None, project_colours=True):
        piece = self.read(identifier)
        if project_id and piece["project_id"] == project_id and revision_layout == piece["files"]["layout.html"]:
            return Prepared(CLIPBOARD, piece["name"], piece["html"], plain=True)
        key = f"pieza-{piece['key']}" + ("" if project_colours else "-original")
        files = {path: unpacked(text, piece.get("media")) for path, text in piece["files"].items()}
        return build(files, unpacked(piece["html"], piece.get("media")), key=key, name=piece["name"], framework=f"own-{piece['key']}",
                     project_colours=project_colours, ancestors=piece.get("ancestors", ()))


def _wording(html):
    """What a piece says, short enough to name it."""
    first = next(iter(_spans(html).tags), None)
    if first is not None and dict(first.attrs).get("data-canvas-name"):
        return dict(first.attrs)["data-canvas-name"]
    text = re.sub(r"<(script|style|svg)\b.*?</\1\s*>|<[^>]*>", " ", html, flags=re.S | re.I)
    text = re.sub(r"\s+", " ", unescape(text)).strip()
    return text if len(text) <= 48 else text[:48].rsplit(" ", 1)[0] + "…"


def cut(project, page, nodes, *, name=None, identifier=None):
    """A piece from the current source of a project: the elements, their outer chain and the sheets they use."""
    files = project["files"]
    fragments, chain, tag_name = [], [], None
    for node in nodes:
        tag = page.locate(node)
        if tag.end is None and tag.name not in _VOID:
            raise ValueError("La etiqueta requiere un cierre explícito / The element needs an explicit closing tag")
        source = page.files[node.file]
        fragments.append(source[tag.start:tag.end or tag.start + len(tag.raw)])
        if tag_name is None:
            tag_name = tag.name
            for outer in page.parse(node.file).tags:
                if outer.start < tag.start and outer.end and outer.end > tag.start:
                    attrs = dict(outer.attrs)
                    chain.append((outer.name, (attrs.get("class") or "").split(), attrs.get("id") or ""))
    layout = files["layout.html"]
    if nodes[0].file != "layout.html":
        shell = [(t.name, (dict(t.attrs).get("class") or "").split(), dict(t.attrs).get("id") or "")
                 for t in _spans(layout).tags if t.name not in {"html", "body"}
                 and t.end and t.start < layout.find("{{content}}") < t.end]
        chain = shell + chain
    html = "\n".join(fragments)
    spec = json.loads(files["project.json"])
    for marker in set(_MARKER.findall(html)):
        if marker not in {"name", "description"}:
            raise ValueError("Esta pieza se genera con los datos del proyecto y no se puede llevar a otro / "
                             "Project data generates this piece, so it cannot be copied elsewhere")
        html = html.replace("{{" + marker + "}}", escape(str(spec.get(marker) or "")))
    head = _spans(layout)
    linked = {(dict(t.attrs).get(a) or "").split("?")[0].lstrip("/") for t in head.tags for a in ("href", "src")}
    kept = {path: text for path, text in files.items() if path in linked and path.endswith((".css",))}
    key = uuid4().hex[:8]
    return {"id": identifier or uuid4().hex[:12], "key": key, "name": (name or "").strip()[:120] or _wording(html) or tag_name,
            "tag": tag_name, "created_ts": time.time(), "project_id": project["id"], "project_name": project["name"],
            "html": html, "ancestors": chain, "files": {"layout.html": layout, **kept}}


# ------------------------------------------------------------- project files

def install(files, prepared, taken_ids):
    """(markup to insert, changed shared files) for one insertion into a project with `files`."""
    suffix = "-" + uuid4().hex[:6]
    ids = {value for tag in _spans(prepared.html).tags for name, value in tag.attrs if name == "id" and value}
    clash = bool(ids & taken_ids)
    html = fresh(prepared.html, suffix, ids=clash)
    if prepared.plain:
        return html, {}
    if clash:
        html = html.replace(f'data-block="{prepared.key}"', f'data-block="{prepared.key}" data-block-ids="{suffix}"', 1)
    changes = {path: text for path, text in prepared.files.items() if files.get(path) != text}
    sheet = files.get(CSS_FILE) or _HEADER
    section = f"/* block {prepared.key} */{prepared.css}/* end {prepared.key} */\n"
    present = re.search(rf"/\* block {re.escape(prepared.key)} \*/.*?/\* end {re.escape(prepared.key)} \*/\n?", sheet, re.S)
    sheet = sheet[:present.start()] + section + sheet[present.end():] if present else sheet + section
    if sheet != files.get(CSS_FILE):
        changes[CSS_FILE] = sheet
    return html, changes


def link(layout):
    """The layout with the blocks sheet after the project's own."""
    if CSS_FILE in layout:
        return layout
    position = re.search(r"</head\s*>", layout, re.I)
    at = position.start() if position else 0
    return layout[:at] + f'<link rel="stylesheet" href="/{CSS_FILE}">' + layout[at:]


def prune(files, changed):
    """Sheet sections no page uses after a removal. Scripts stay: undo and other revisions may want them."""
    sheet = files.get(CSS_FILE)
    if not sheet:
        return {}
    pages = "\n".join({**files, **changed}[name] for name in files if name.endswith(".html"))
    kept = _SECTION.sub(lambda match: match[0] if f'data-block="{match[1]}"' in pages else "", changed.get(CSS_FILE, sheet))
    return {CSS_FILE: kept} if kept != changed.get(CSS_FILE, sheet) else {}


def house_piece(identifier, project, *, lang="es"):
    """A piece of the family's design system. The theme comes with the first one, unless the project already wears it."""
    from . import house

    found = house.piece(identifier)
    worn = house.THEME_FILE in project["files"].get("layout.html", "")
    name = found["es" if lang == "es" else "en"]
    link = "" if worn else f'<link rel="stylesheet" href="/{house.THEME_FILE}">'
    markup = f'<div class="h" data-vid="block" data-block="hoard" data-canvas-name="{escape(name, quote=True)}">\n{link}{found["html"]}</div>'
    files = {} if house.THEME_FILE in project["files"] else {house.THEME_FILE: house.fonts_inside()}
    return Prepared("hoard", name, markup, "", files)


class BlockSource:
    """Resolves the `block` of an insert operation."""

    def __init__(self, data_dir):
        self.catalog = Path(data_dir) / "app-template-catalog"
        self.pieces = Pieces(Path(data_dir) / "canvas-pieces")

    def prepare(self, identifier, project, *, colours="project", lang="es"):
        if identifier.startswith("hoard:"):
            return house_piece(identifier, project, lang=lang)
        if identifier.startswith("linked:"):
            from .sites import linked

            key = identifier.removeprefix("linked:")
            design = project["files"].get(linked.path(key))
            if design is None:
                raise LookupError("Esta pieza enlazada ya no existe / This linked piece no longer exists")
            return Prepared(CLIPBOARD, key, linked.write(design, piece=key, copy=linked.new_copy()), plain=True)
        own = identifier.removeprefix("mine:")
        if identifier == CLIPBOARD or own != identifier:
            return self.pieces.prepare(own, project_id=project["id"], revision_layout=project["files"]["layout.html"],
                                       project_colours=colours == "project")
        return library_block(self.catalog, identifier, lang=lang, project_colours=colours == "project")


_listing = {}
# What a page is usually made of comes first; the small parts and empty frames come last.
_FIRST = ("secciones de portada", "funciones destacadas", "tarjetas de producto", "testimonios", "llamadas a la accion",
          "precios", "equipo", "estadisticas", "pie", "preguntas frecuentes", "colecciones de productos",
          "tarjetas de articulos", "acceso", "formulario", "tabla", "tarjetas", "cabecera", "navegacion", "reservas",
          "calendario", "mapa", "reproductor", "estudio creativo", "galeria", "dialogo", "cronologias")
_LAST = {"cuadriculas", "separadores", "indicadores de carga", "barras de progreso", "avatares", "casillas", "etiquetas",
         "seleccion exclusiva", "interruptores", "grupos de botones", "galeria de marcas", "bloques de codigo"}
_ALIASES = (
    (r"pies? de paginas?|footers?", "pie"), (r"opiniones|resenas|testimonials?|reviews?", "testimonios"),
    (r"hero|portada", "secciones de portada"), (r"planes|tarifas|pricing", "precios"), (r"faqs?", "preguntas frecuentes"),
    (r"log ?in|sign ?in|inicio de sesion", "inicio sesion"), (r"team|personas", "equipo"), (r"logos?|marcas|clientes", "galeria marcas"),
    (r"features?|caracteristicas|ventajas", "funciones destacadas"), (r"cta|call to action", "llamadas accion"),
    (r"stats|numeros|cifras|metricas", "estadisticas"), (r"header|cabeceras?", "cabecera"), (r"timeline", "cronologias"),
    (r"nav|menu", "menu"), (r"blog|articulos|noticias", "articulos"), (r"productos?|tienda", "producto"),
)


def _plain(query):
    import unicodedata

    text = "".join(c for c in unicodedata.normalize("NFD", query.lower()) if not unicodedata.combining(c))
    text = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text)).strip()
    for pattern, words in _ALIASES:
        text = re.sub(rf"\b(?:{pattern})\b", words, text)
    return text


def _cards(root):
    """Every verified catalogue block as a small card, best of each family first. Cached per edition of the catalogue."""
    from .template_catalog import catalog
    from .template_catalog.block_names_en import in_english
    from .template_catalog.groups import clean_category, fold, group_of

    try:
        stamp = (str(root), (root / "entries").stat().st_mtime_ns)
    except FileNotFoundError:
        stamp = (str(root), 0)
    if _listing.get("stamp") != stamp:
        rows = [row for row in catalog.records(root)
                if row["kind"] == "block" and row["provenance"]["license_status"] == "verified"]
        rows.sort(key=lambda row: (row.get("framework") != "tailwind", -((row.get("quality") or {}).get("score") or 0),
                                   row["name"]))
        turns, ordered = {}, []
        for row in rows:
            category = fold(clean_category(row["category"]))
            turns[category] = turns.get(category, 0) + 1
            rank = _FIRST.index(category) if category in _FIRST else len(_FIRST)
            ordered.append(((category in _LAST, turns[category], rank), row, group_of(row)))
        ordered.sort(key=lambda item: item[0])
        _listing.update(stamp=stamp, rows=[row for _, row, _ in ordered], cards={
            row["id"]: {"id": row["id"], "name": row["name"], "name_en": in_english(row["name"]), "group": group, "category": clean_category(row["category"]),
                        "description": row["description"], "features": row.get("features", []),
                        "thumbnail": f"{catalog.PREFIX}/{row['id']}/thumbnail"} for _, row, group in ordered})
    return _listing["rows"], _listing["cards"]


def browse(root, q="", group=None, limit=40, offset=0):
    """Library blocks that can be inserted, with the size of each family for the current search."""
    from .template_catalog import catalog
    from .template_catalog.groups import GROUPS

    rows, cards = _cards(root)
    if q.strip():
        order, exact = catalog.lexical(rows, _plain(q))
        found = [cards[id] for id in order if not exact or id in exact]
    else:
        found = list(cards.values())
    from .house import piece_cards
    # The family pieces wear the family theme, so they appear only for whoever asks for them by name.
    asked = group == "hoard" or bool(re.search(r"\b(hoard|familia|family)\b", _plain(q).lower()))
    pieces = piece_cards(re.sub(r"(?i)\b(familia|family)\b", "hoard", q)) if asked else []
    found = [*pieces, *found]
    counts = {"hoard": len(pieces)}
    for card in found[len(pieces):]:
        counts[card["group"]] = counts.get(card["group"], 0) + 1
    groups = [{"id": id, "name": es, "name_en": en, "count": counts[id]} for id, es, en in (("hoard", "Familia Hoard", "Hoard family"), *GROUPS) if counts.get(id)]
    if group:
        found = [card for card in found if card["group"] == group]
    return {"blocks": found[offset:offset + limit], "total": len(found), "offset": offset, "limit": limit, "groups": groups}


def piece_thumbnail(services, source, identifier):
    """A picture of a saved piece in its own colours, rendered once per save."""
    from .template_catalog.render import fit_block
    from PIL import Image
    from tempfile import TemporaryDirectory

    piece = source.read(identifier)
    folder = source.root / identifier
    target = folder / f"thumbnail-{int(piece['created_ts'])}.webp"
    if target.is_file():
        return target
    layout = piece["files"]["layout.html"]
    html = layout.replace("{{content}}", piece["html"])
    for marker in set(_MARKER.findall(html)):
        html = html.replace("{{" + marker + "}}", "")
    html = re.sub(r'<link\b[^>]*href="/?([^"?]+)[^"]*"[^>]*>', lambda m: (
        "<style>" + piece["files"][m[1]] + "</style>") if m[1] in piece["files"] else "", html)
    with TemporaryDirectory(prefix="capture-", dir=folder) as scratch:
        page = Path(scratch) / "index.html"
        page.write_text(html, encoding="utf-8")
        capture = services.browser.capture(html=html, page_path=page, widths=[960], full_page=False, wait_ms=0,
                                           out_dir=Path(scratch))
        with Image.open(capture["files"][0]["path"]) as shot:
            image = fit_block(shot.convert("RGB"))
            image.thumbnail((600, 450), Image.Resampling.LANCZOS)
            stage = Path(scratch) / "thumbnail.webp"
            image.save(stage, "WEBP", quality=83)
        stage.replace(target)
    return target

"""Apply canvas operations to literal source spans, retaining the project's own history."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import tinycss2
from pydantic import BaseModel, Field
from typing import Literal

from . import canvas_blocks
from .app_source_map import _HTML, _VOID, _attribute_edit, source_position, source_tag
from .canvas_components import component_markup, material_plan, shape_style
from .canvas_glass import effects_head, lens_filter_id, lens_head, lens_markup
from .canvas_motion import ATTRIBUTE, apply_motion, sync_head
from .canvas_responsive import adapt
from .canvas_textures import texture_style
from .canvas_images import ImageEdit, apply_image
from .hoard_link.agentkit import AppError
from .sites.media import carried


class ElementRef(BaseModel):
    selector: str = ""
    vsrc: str | None = None
    tag: str = ""
    revision: str | None = None
    box: dict[str, float] | None = None
    vgen: str | None = None
    expired: bool = False
    fill: str | None = None
    radius: str | None = None
    label: str | None = Field(None, max_length=200)


Reference = str | ElementRef
# Elements that cannot hold a whole block.
_TIGHT = frozenset("p h1 h2 h3 h4 h5 h6 a button label span strong em b i small code select option textarea svg ul ol dl "
                   "table thead tbody tfoot tr summary legend caption figcaption".split())


class Operation(BaseModel):
    op: Literal[
        "style",
        "responsive",
        "image",
        "material",
        "texture",
        "light",
        "motion",
        "shape",
        "scroll",
        "position",
        "move",
        "resize",
        "insert",
        "relocate",
        "duplicate",
        "delete",
        "anchor",
        "align",
        "distribute",
    ]
    image: ImageEdit | None = None
    max_width: Literal[480, 768, 1024] | None = Field(None, description="Inclusive breakpoint in px for responsive.")
    enabled: bool = Field(True, strict=True, description="Set false to remove a responsive preset at this width.")
    styles: dict[str, str | None] = Field(default_factory=dict)
    value: str | None = None
    variant: str | None = None
    params: dict[str, float | str] = Field(default_factory=dict)
    x: float = 0
    y: float = 0
    width: float | Literal["flexible", "fill", "content"] | None = None
    height: float | Literal["flexible", "fill", "content"] | None = None
    component: str | None = None
    block: str | None = Field(None, max_length=160, description="For insert: library block ID, mine:<piece ID> or clip.")
    colors: Literal["project", "original"] = "project"
    label: str | None = None
    to: Reference | None = None
    placement: Literal["before", "after", "inside", "section"] = Field(
        "inside", description="section: after the page section that holds the target (insert only).")
    edge: Literal["left", "right", "top", "bottom", "center-x", "center-y"] = "top"
    axis: Literal["x", "y"] = "x"


class OperationsBody(BaseModel):
    expected_revision: str | None = Field(None, description="Reject the whole batch when the saved source has changed.")
    targets: list[Reference] = Field(default_factory=list)
    operations: list[Operation] = Field(min_length=1)
    lang: Literal["es", "en"] = "en"


def _number(value):
    if not math.isfinite(value):
        raise ValueError("Indica una medida finita / Supply a finite measurement")
    return f"{round(value, 3):g}"


def _attribute(source, tag, name, value):
    return _attribute_edit(source, tag, {"kind": "attribute", "name": name, "value": value})


def _key(selector):
    if selector.startswith("#") and len(selector) > 1:

        def css_character(match):
            value = match[1].strip()
            return chr(int(value, 16)) if re.fullmatch(r"[a-fA-F0-9]{1,6}", value) else match[1]

        return "id", re.sub(r"\\([a-fA-F0-9]{1,6}\s?|.)", css_character, selector[1:])
    match = re.fullmatch(r"""\[(data-vid|id)=(["'])(.*?)\2\]""", selector)
    if match:
        return match[1], re.sub(r'\\(["\\])', r"\1", match[3])
    return None


@dataclass(frozen=True)
class Node:
    file: str
    attr: str
    value: str

    @property
    def selector(self):
        return f"[{self.attr}={json.dumps(self.value, ensure_ascii=False)}]"


def _node_end(tag):
    if tag.end is not None:
        return tag.end
    if tag.name in _VOID or tag.raw.rstrip().endswith("/>"):
        return tag.start + len(tag.raw)
    raise ValueError("La etiqueta requiere un cierre explícito / The element needs an explicit closing tag")


def _style(source, tag, changes):
    before = dict(tag.attrs).get("style") or ""
    if not changes:
        return source
    for name in changes:
        if not re.fullmatch(r"(?:--)?[a-z][a-z0-9-]*", name):
            raise ValueError("Nombre de propiedad no válido / Invalid style property")
    declarations = tinycss2.parse_declaration_list(before, skip_whitespace=False, skip_comments=False)
    important = {d.lower_name for d in declarations if d.type == "declaration" and d.important}
    chunks = []
    for declaration in declarations:
        if declaration.type == "declaration" and declaration.name.lower() in changes:
            continue
        chunks.append(declaration.serialize())
        if declaration.type == "declaration":
            chunks.append(";")
    for name, value in changes.items():
        if value is not None:
            parsed = tinycss2.parse_declaration_list(
                f"{name}:{value}", skip_whitespace=True, skip_comments=True
            )
            if len(parsed) != 1 or parsed[0].type != "declaration":
                raise ValueError("Valor de estilo no válido / Invalid style value")
            priority = " !important" if name in important and not parsed[0].important else ""
            chunks.append(f"{name}:{value}{priority};")
    return _attribute(source, tag, "style", "".join(chunks).strip() or None)


class SourcePage:
    """Index the latest text after each splice, without serialising the parsed HTML."""

    def __init__(self, files, baseline):
        self.files = {name: content for name, content in files.items() if name.endswith(".html")}
        self.shared = dict(files)
        self.assets = {}
        self.baseline = baseline
        self.cache = {}

    def parse(self, name):
        source = self.files[name]
        cached = self.cache.get(name)
        if cached is None or cached.source is not source:
            self.cache[name] = _HTML(source)
        return self.cache[name]

    def pages(self):
        """The files that are shown. The design of a linked piece (`pieces/`) repeats the names of its copies."""
        return [name for name in self.files if not name.startswith("pieces/")]

    def one_piece(self, matches):
        """The same element of a linked piece, once in each page: an edit of any of them is an edit of all."""
        if len({name for name, _ in matches}) < len(matches):
            return False
        holders = set()
        for name, tag in matches:
            around = [item for item in self.parse(name).tags if item.start <= tag.start and item.end and item.end > tag.start]
            holders.add(next((dict(item.attrs)["data-piece"] for item in reversed(around) if dict(item.attrs).get("data-piece")), None))
        return len(holders) == 1 and None not in holders

    def matching(self, attr, value, filenames):
        return [
            (name, tag)
            for name in filenames
            for tag in self.parse(name).tags
            if dict(tag.attrs).get(attr) == value
        ]

    def bind(self, ref):
        if isinstance(ref, str):
            ref = ElementRef(selector=ref)
        if ref.expired or ref.vgen:
            raise ValueError("Selecciona un elemento de la plantilla / Select an authored template element")
        filename = source_position(ref.vsrc)[0] if ref.vsrc else None
        names = [filename] if filename in self.files else self.pages()
        key = _key(ref.selector)
        if key:
            matches = self.matching(*key, names)
            if len(matches) == 1 or self.one_piece(matches):
                return Node(matches[0][0], *key)
            raise ValueError(
                "El selector no identifica un único elemento / Selector must identify one element"
            )
        if not ref.vsrc or not ref.revision or filename not in self.files:
            raise ValueError(
                "Indica un selector estable o selecciona un elemento / Supply a stable selector or select an element"
            )
        _, line, col = source_position(ref.vsrc)
        base = self.baseline(ref.revision).get(filename)
        if base is None:
            raise ValueError("Falta el fichero de origen / Source file missing")
        old = source_tag(base, line, col, ref.tag)
        alias = "v-" + hashlib.sha256(f"{ref.revision}/{ref.vsrc}".encode()).hexdigest()[:16]
        aliases = self.matching("data-vid", alias, names)
        if len(aliases) == 1:
            return Node(filename, "data-vid", alias)
        source = self.files[filename]
        parsed = self.parse(filename)
        # Match an unchanged prefix or suffix, even if a neighbouring identical control moved.
        offset = old.start
        stop = offset + len(old.raw)
        # A newly inserted lookalike may share the same opening tag. Prefer
        # a unique unchanged fragment, then use unchanged surrounding text.
        fragment = base[offset : _node_end(old)] if old.end is not None else old.raw
        location = source.find(fragment)
        if location < 0 or source.find(fragment, location + 1) >= 0:
            candidates = set()
            if source[:stop] == base[:stop]:
                candidates.add(offset)
            if source.endswith(base[offset:]):
                candidates.add(len(source) - (len(base) - offset))
            if len(candidates) != 1:
                raise ValueError("Vuelve a elegir el elemento que cambió / Select the changed element again")
            location = candidates.pop()
        tag = next((item for item in parsed.tags if item.start == location and item.raw == old.raw), None)
        if tag is None:
            raise ValueError("El elemento cambió / Element changed")
        attrs = dict(tag.attrs)
        for attr in ("data-vid", "id"):
            if attrs.get(attr) and len(self.matching(attr, attrs[attr], names)) == 1:
                return Node(filename, attr, attrs[attr])
        self.files[filename] = _attribute(source, tag, "data-vid", alias)
        return Node(filename, "data-vid", alias)

    def locate(self, node):
        matches = self.matching(node.attr, node.value, [node.file])
        if len(matches) != 1:
            raise ValueError("El elemento ya no existe o es ambiguo / Element is missing or ambiguous")
        return matches[0][1]

    def styles(self, node, changes):
        self.files[node.file] = _style(self.files[node.file], self.locate(node), changes)

    def scroll(self, node, mode):
        if mode not in {"auto", "scroll", "visible", "hidden"}:
            raise ValueError("Desplazamiento desconocido / Unknown scrolling mode")
        authored = dict(self.locate(node).attrs).get("style") or ""
        dimensions = {d.lower_name: tinycss2.serialize(d.value).strip()
                      for d in tinycss2.parse_declaration_list(authored) if d.type == "declaration"}
        limit = "var(--canvas-scroll-limit, min(60vh, 24rem))"
        changes = {"overflow": mode}
        if mode in {"auto", "scroll"} and not any(
            name in dimensions for name in ("height", "max-height", "block-size", "max-block-size")
        ):
            changes["max-height"] = limit
        elif mode in {"visible", "hidden"} and dimensions.get("max-height") == limit:
            changes["max-height"] = None
        self.styles(node, changes)

    def attribute(self, node, name, value):
        source = self.files[node.file]
        self.files[node.file] = _attribute(source, self.locate(node), name, value)

    def attach_anchor(self, node, destination, edge):
        if destination:
            target = destination
            visited = {node}
            while target:
                if target in visited:
                    raise ValueError("Anclaje circular / Circular anchor")
                visited.add(target)
                previous = dict(self.locate(target).attrs).get("data-canvas-anchor")
                target = self.bind(previous) if previous else None
            script = (
                Path(__file__)
                .with_name("preview_scripts")
                .joinpath("canvas-anchor-runtime.js")
                .read_text(encoding="utf-8")
            )
            host = node.file if node.file.startswith("public/") else "layout.html"
            source = self.files[host]
            if not any(
                t.name == "script" and "data-canvas-anchors" in dict(t.attrs) for t in self.parse(host).tags
            ):
                position = re.search(r"</head\s*>", source, re.I)
                at = position.start() if position else len(source)
                self.files[host] = (
                    source[:at]
                    + '<script type="module" data-canvas-anchors>'
                    + script
                    + "</script>"
                    + source[at:]
                )
        self.attribute(node, "data-canvas-anchor", destination.selector if destination else None)
        self.attribute(node, "data-canvas-edge", edge if destination else None)

    def set_lens(self, node, lens):
        """Replace the lens filter kept next to the piece (inside it, or after it for void elements)."""
        while current := self.matching("data-canvas-lens", node.value, [node.file]):
            tag = current[0][1]
            source = self.files[node.file]
            self.files[node.file] = source[: tag.start] + source[_node_end(tag):]
        if not lens:
            return
        markup = lens_markup(node.selector, node.value, lens["width"], lens["height"], lens["radius"], lens["params"])
        tag = self.locate(node)
        inside = not (tag.name in _VOID or tag.name in {"script", "style", "textarea", "title"} or tag.end is None)
        self.insert(node, "inside" if inside else "after", markup)
        self.ensure_head(node, "data-canvas-lens-runtime", lens_head())

    def ensure_head(self, node, marker, markup):
        """One copy of a small runtime in the page head (the layout when there is one)."""
        host = node.file if node.file.startswith("public/") else "layout.html"
        if host not in self.files:
            host = node.file
        if any(t.name == "script" and marker in dict(t.attrs) for t in self.parse(host).tags):
            return
        source = self.files[host]
        position = re.search(r"</head\s*>", source, re.I)
        at = position.start() if position else 0
        self.files[host] = source[:at] + markup + source[at:]

    def ensure_effects(self, node):
        """One style/script pair in the page head drives the aurora keyframes and the pointer light."""
        host = node.file if node.file.startswith("public/") else "layout.html"
        if host not in self.files:
            host = node.file
        if any(t.name == "style" and "data-canvas-effects" in dict(t.attrs) for t in self.parse(host).tags):
            return
        source = self.files[host]
        position = re.search(r"</head\s*>", source, re.I)
        at = position.start() if position else 0
        self.files[host] = source[:at] + effects_head() + source[at:]

    def move(self, node, dx, dy):
        if not dx and not dy:
            return
        attrs = dict(self.locate(node).attrs)
        declarations = tinycss2.parse_declaration_list(
            attrs.get("style") or "", skip_whitespace=True, skip_comments=True
        )
        values = {
            d.name: tinycss2.serialize(d.value).strip() for d in declarations if d.type == "declaration"
        }
        authored = values.get("translate", "none")
        if "--canvas-x" in authored or "--canvas-y" in authored:
            translate = authored
        else:
            parts = (
                [
                    t.serialize()
                    for t in tinycss2.parse_component_value_list(authored)
                    if t.type not in {"whitespace", "comment"}
                ]
                if authored != "none"
                else []
            )
            x, y = (parts + ["0px", "0px"])[:2]
            translate = f"calc({x} + var(--canvas-x, 0px)) calc({y} + var(--canvas-y, 0px))"
            if len(parts) == 3:
                translate += " " + parts[2]
        changes = {"translate": translate}
        for name, delta in [("--canvas-x", dx), ("--canvas-y", dy)]:
            if delta:
                old = values.get(name, "0px")
                changes[name] = _number(float(old.removesuffix("px")) + delta) + "px"
        self.styles(node, changes)

    def insert(self, destination, placement, fragment):
        tag = self.locate(destination)
        source = self.files[destination.file]
        if placement == "inside":
            if tag.name in _VOID or tag.name in {"script", "style", "textarea", "title"} or tag.end is None:
                raise ValueError(
                    "Suelta antes o después de este elemento / Drop before or after this element"
                )
            offset = source.rfind("</", tag.start + len(tag.raw), tag.end)
        else:
            offset = tag.start if placement == "before" else _node_end(tag)
        self.files[destination.file] = source[:offset] + fragment + source[offset:]

    def named(self, filename, tag):
        """A stable reference to a parsed tag, giving it an identity when it has none."""
        attrs = dict(tag.attrs)
        for attr in ("data-vid", "id"):
            if attrs.get(attr) and len(self.matching(attr, attrs[attr], self.pages())) == 1:
                return Node(filename, attr, attrs[attr])
        identity = "v-" + uuid4().hex[:12]
        self.files[filename] = _attribute(self.files[filename], tag, "data-vid", identity)
        return Node(filename, "data-vid", identity)

    def section(self, node=None):
        """Where a new section goes: after the one that holds `node`, or last in the page."""
        filename = node.file if node else "pages/index.html"
        tags = [tag for tag in self.parse(filename).tags if tag.name not in {"script", "style", "link", "meta", "title", "head"}]

        def is_page(tag):
            return tag.name in {"html", "body", "main"} or "data-canvas-page" in dict(tag.attrs)

        if node:
            tag = self.locate(node)
            chain = [item for item in tags if item.end and item.start <= tag.start and item.end >= _node_end(tag)]
            for index in range(len(chain) - 1, -1, -1):
                if is_page(chain[index]):
                    chain = chain[index + 1:]
                    break
            if chain:
                return self.named(filename, chain[0]), "after"
        pages = [tag for tag in tags if is_page(tag) and tag.end]
        if pages:
            return self.named(filename, pages[-1]), "inside"
        last = [tag for tag in tags if tag.top_level and (tag.end or tag.name in _VOID)]
        if not last:
            raise ValueError("Selecciona el destino / Select a destination")
        return self.named(filename, last[-1]), "after"

    def open_ground(self, node, placement):
        """The nearest spot that can hold a division: never in a paragraph, a control, a list or a table row."""
        tag = self.locate(node)
        if placement == "inside" and tag.name not in _TIGHT and tag.name not in _VOID:
            return node, placement
        tags = self.parse(node.file).tags
        parents = {(item.name, item.start): item for item in tags}
        chain = [tag]
        while chain[-1].parent:
            chain.append(parents[chain[-1].parent])
        tight = [index for index, item in enumerate(chain[1:], 1) if item.name in _TIGHT]
        if placement == "inside":
            placement = "after"
        return (self.named(node.file, chain[tight[-1]]) if tight else node), placement

    def insert_block(self, destination, placement, prepared):
        """A library block or a saved piece, with the sheet and scripts it needs. Returns the inserted elements."""
        taken = {value for name in self.pages() for tag in self.parse(name).tags
                 for attr, value in tag.attrs if attr == "id" and value}
        html, changes = canvas_blocks.install({**self.shared, **self.assets}, prepared, taken)
        self.assets.update(changes)
        tags = [tag for tag in _HTML(html).tags if tag.top_level]
        nodes = []
        for tag in tags:
            attrs = dict(tag.attrs)
            attr = next((name for name in ("data-vid", "id") if attrs.get(name)), None)
            if attr is None:
                identity = "v-" + uuid4().hex[:12]
                html = html.replace(tag.raw, _attribute(tag.raw, _HTML(tag.raw).tags[0], "data-vid", identity), 1)
                nodes.append(Node(destination.file, "data-vid", identity))
            else:
                nodes.append(Node(destination.file, attr, attrs[attr]))
        if not prepared.plain:
            destination, placement = self.open_ground(destination, placement)
        elif placement == "inside" and self.locate(destination).name in _TIGHT:
            placement = "after"
        self.insert(destination, placement, html)
        if not prepared.plain:
            host = destination.file if destination.file.startswith("public/") else "layout.html"
            host = host if host in self.files else destination.file
            self.files[host] = canvas_blocks.link(self.files[host])
        for node in nodes:
            self.carry(node)
        return nodes

    def carry(self, node):
        """The page head gets the small runtimes that the materials, light and motion of a new piece rely on."""
        tag = self.locate(node)
        inner = _HTML(self.files[node.file][tag.start:_node_end(tag)]).tags
        attrs = [dict(item.attrs) for item in inner]
        if any("data-canvas-light" in item or "canvas-aurora" in (item.get("style") or "") for item in attrs):
            self.ensure_effects(node)
        if any("data-canvas-lens" in item for item in attrs):
            self.ensure_head(node, "data-canvas-lens-runtime", lens_head())
        if any(ATTRIBUTE in item for item in attrs):
            sync_head(self, node)

    def remove(self, node):
        tag = self.locate(node)
        if tag.name in {"body", "html", "head"}:
            raise ValueError("Elige un elemento de contenido / Select a content element")
        source = self.files[node.file]
        end = _node_end(tag)
        self.files[node.file] = source[: tag.start] + source[end:]
        return source[tag.start : end]

    def relocate(self, nodes, destination, placement):
        target = self.locate(destination)
        for node in nodes:
            tag = self.locate(node)
            if node.file == destination.file and tag.start <= target.start < _node_end(tag):
                raise ValueError("El destino está dentro del origen / Destination is inside the source")
        fragment = "".join(self.remove(node) for node in nodes)
        self.insert(destination, placement, fragment)
        return [Node(destination.file, node.attr, node.value) for node in nodes]

    def outermost(self, nodes):
        ranges = [(node, self.locate(node)) for node in nodes]
        return [
            node
            for node, tag in ranges
            if not any(
                parent.file == node.file and enclosing.start < tag.start < _node_end(enclosing)
                for parent, enclosing in ranges
            )
        ]

    def duplicate(self, node):
        tag = self.locate(node)
        fragment = self.files[node.file][tag.start : _node_end(tag)]
        tags = _HTML(fragment).tags
        suffix = "-" + uuid4().hex[:8]
        ids = {value: value + suffix for tag in tags for attr, value in tag.attrs if attr == "id" and value}
        pieces = []
        cursor = 0
        identities = {
            (attr, value) for tag in tags for attr, value in tag.attrs if attr in {"id", "data-vid"}
        }
        for tag in tags:
            opening = tag.raw
            for attr, original in reversed(tag.attrs):
                value = None
                if original and attr in {"id", "data-vid"}:
                    value = original + suffix
                elif original and attr in {
                    "for",
                    "aria-labelledby",
                    "aria-describedby",
                    "aria-controls",
                    "commandfor",
                    "list",
                    "form",
                    "popovertarget",
                    "headers",
                }:
                    value = " ".join(ids.get(part, part) for part in original.split())
                elif attr == "href" and original and original.startswith("#") and original[1:] in ids:
                    value = "#" + ids[original[1:]]
                elif attr == "data-canvas-anchor" and original and (key := _key(original)) in identities:
                    value = Node(node.file, key[0], key[1] + suffix).selector
                if value and value != original:
                    opening = _attribute(opening, _HTML(opening).tags[0], attr, value)
            if opening != tag.raw:
                pieces.extend((fragment[cursor : tag.start], opening))
                cursor = tag.start + len(tag.raw)
        pieces.append(fragment[cursor:])
        copy = "".join(pieces)
        # A lens filter travels with its piece: point the copy's filter at the copy, under its own key and filter id.
        for tag in tags:
            key = dict(tag.attrs).get("data-canvas-lens")
            attr = next((a for a in ("data-vid", "id") if (a, key) in identities), None)
            if not key or not attr:
                continue
            fid = lens_filter_id(key)
            old, new = Node(node.file, attr, key), Node(node.file, attr, key + suffix)
            copy = (copy.replace(f'data-canvas-lens="{key}"', f'data-canvas-lens="{key}{suffix}"')
                    .replace(f"url(#{fid})", f"url(#{fid}{suffix})")
                    .replace(f"{old.selector} {{", f"{new.selector} {{"))
        self.insert(node, "after", copy)
        return Node(node.file, node.attr, node.value + suffix)


def _dimension(axis, value, flex_axis):
    if isinstance(value, (int, float)):
        if value < 0:
            raise ValueError("Indica un tamaño positivo / Supply a positive size")
        size = _number(value) + "px"
    else:
        size = {"fill": "100%", "flexible": "auto", "content": "fit-content"}[value]
    result = {axis: size}
    if value == "flexible":
        result.update({"flex": "1 1 auto", "min-" + axis: "0", "--canvas-flex-axis": axis})
    elif flex_axis == axis:
        result.update({"flex": None, "--canvas-flex-axis": None, "min-" + axis: None})
    return result


def _arrange(page, nodes, boxes, op):
    if len(nodes) < (3 if op.op == "distribute" else 2) or any(node not in boxes for node in nodes):
        raise ValueError(
            "Selecciona elementos visibles con sus medidas / Select visible elements with their bounds"
        )
    axis = op.axis if op.op == "distribute" else "x" if op.edge in {"left", "right", "center-x"} else "y"
    size = "w" if axis == "x" else "h"

    def shift(node, delta):
        page.move(node, delta if axis == "x" else 0, delta if axis == "y" else 0)
        boxes[node] = {**boxes[node], axis: boxes[node][axis] + delta}

    if op.op == "distribute":
        ordered = sorted(nodes, key=lambda n: boxes[n][axis])
        first, last = boxes[ordered[0]], boxes[ordered[-1]]
        gap = (last[axis] + last[size] - first[axis] - sum(boxes[n][size] for n in nodes)) / (len(nodes) - 1)
        at = first[axis] + first[size] + gap
        for node in ordered[1:-1]:
            shift(node, at - boxes[node][axis])
            at += boxes[node][size] + gap
    else:
        factor = 1 if op.edge in {"right", "bottom"} else 0.5 if op.edge.startswith("center") else 0
        positions = [boxes[node][axis] + boxes[node][size] * factor for node in nodes]
        for node, position in zip(nodes, positions):
            shift(node, positions[0] - position)


def apply_operations(projects, project_id, body, *, actor=None, author=None, blocks=None):
    """Plan a batch against the current files, then use the normal revision writer exactly once."""
    blocks = blocks or canvas_blocks.BlockSource(projects.root.parent)
    with projects.lock:
        current = projects.get(project_id)
        expected = [body.expected_revision]
        if any(op.op in {"responsive", "image"} for op in body.operations):
            expected.extend(ref.revision for ref in body.targets if isinstance(ref, ElementRef))
        if any(rev is not None and rev != current["revision"] for rev in expected):
            raise AppError("conflict", "La versión cambió. Revisa la pieza actual." if body.lang == "es"
                           else "The revision changed. Check the current element.", status=409)
        revisions = {current["revision"]: current["files"]}

        def baseline(revision):
            if revision not in revisions:
                revisions[revision] = projects.get(project_id, revision)["files"]
            return revisions[revision]

        page = SourcePage(current["files"], baseline)
        selected = [(ref, page.bind(ref)) for ref in body.targets]
        nodes = list(dict.fromkeys(node for _, node in selected))
        boxes = {
            node: ref.box
            for ref, node in selected
            if isinstance(ref, ElementRef) and ref.box and all(k in ref.box for k in ("x", "y", "w", "h"))
        }
        refs = {node: ref for ref, node in selected if isinstance(ref, ElementRef)}
        destinations = [page.bind(op.to) if op.to is not None else None for op in body.operations]
        first = nodes[0] if nodes else next((d for d in destinations if d), None)
        images = []
        for op, destination in zip(body.operations, destinations):
            if op.op in {"duplicate", "relocate", "delete"}:
                nodes = page.outermost(nodes)
            if op.op == "insert":
                target = destination or (nodes[0] if nodes else None)
                placement = op.placement
                if placement == "section" or (target is None and op.block):
                    target, placement = page.section(target)
                if target is None:
                    raise ValueError("Selecciona el destino / Select a destination")
                if op.block:
                    prepared = blocks.prepare(op.block, current, colours=op.colors, lang=body.lang)
                    nodes = page.insert_block(target, placement, prepared)
                    continue
                identity, fragment = component_markup(op.component, body.lang, op.label)
                page.insert(target, placement, fragment)
                nodes = [Node(target.file, "data-vid", identity)]
                continue
            if not nodes:
                raise ValueError("Selecciona un elemento / Select an element")
            if op.op == "relocate":
                if destination is None:
                    raise ValueError("Elige el destino / Choose a destination")
                if op.placement == "section":
                    raise ValueError("Usa before, after o inside para mover / Use before, after or inside to move")
                nodes = page.relocate(nodes, destination, op.placement)
            elif op.op == "delete":
                for node in nodes:
                    page.remove(node)
                for node in {node.file: node for node in nodes}.values():
                    sync_head(page, node)
                nodes = []
            elif op.op == "duplicate":
                nodes = [page.duplicate(node) for node in nodes]
            elif op.op in {"align", "distribute"}:
                _arrange(page, nodes, boxes, op)
            elif op.op == "image":
                receipt = apply_image(page, nodes, op.image, body.lang)
                if receipt:
                    images.append(receipt)
            elif op.op == "responsive":
                for node in nodes:
                    adapt(page, node, op)
            elif op.op == "scroll":
                for node in nodes:
                    page.scroll(node, op.value or "auto")
            elif op.op == "move":
                for node in nodes:
                    page.move(node, op.x, op.y)
                    if node in boxes:
                        boxes[node] = {
                            **boxes[node],
                            "x": boxes[node]["x"] + op.x,
                            "y": boxes[node]["y"] + op.y,
                        }
            elif op.op == "resize":
                for node in nodes:
                    declarations = tinycss2.parse_declaration_list(
                        dict(page.locate(node).attrs).get("style") or ""
                    )
                    flex_axis = next(
                        (
                            tinycss2.serialize(d.value).strip()
                            for d in declarations
                            if d.type == "declaration" and d.name == "--canvas-flex-axis"
                        ),
                        None,
                    )
                    changes = {}
                    for axis, key in (("width", "w"), ("height", "h")):
                        value = getattr(op, axis)
                        if value is not None:
                            changes.update(_dimension(axis, value, flex_axis))
                            if node in boxes and isinstance(value, (int, float)):
                                boxes[node] = {**boxes[node], key: value}
                    page.styles(node, changes)
            elif op.op == "light":
                if op.value not in {"pointer", "none"}:
                    raise ValueError("Efecto de luz desconocido / Unknown light effect")
                for node in nodes:
                    page.attribute(node, "data-canvas-light", "pointer" if op.value == "pointer" else None)
                    if op.value == "pointer":
                        page.ensure_effects(node)
            elif op.op == "motion":
                for node in nodes:
                    apply_motion(page, node, op)
            elif op.op == "texture":
                for node in nodes:
                    tag = page.locate(node)
                    if op.value != "none" and tag.name in {"img", "video", "canvas", "svg", "iframe", "picture"}:
                        raise ValueError("Elige el contenedor de la imagen / Select the image container")
                    before = dict(tag.attrs).get("style") or ""
                    after = texture_style(before, op.value, op.variant, op.params)
                    if after != before:
                        page.attribute(node, "style", after or None)
            elif op.op == "material":
                for node in nodes:
                    tag = page.locate(node)
                    before = dict(tag.attrs).get("style") or ""
                    ref = refs.get(node)
                    box = boxes.get(node)
                    radius = None
                    if ref is not None and ref.radius:
                        found = re.match(r"\s*([\d.]+)px", ref.radius)
                        radius = float(found.group(1)) if found else None
                    plan = material_plan(
                        before, op.value or "none", op.variant, op.params,
                        fill=ref.fill if ref is not None else None,
                        size=(box["w"], box["h"]) if box and box.get("w") and box.get("h") else None,
                        radius=radius,
                    )
                    if before != plan["style"]:
                        page.attribute(node, "style", plan["style"] or None)
                    page.set_lens(node, plan["lens"])
                    if plan["effects"]:
                        page.ensure_effects(node)
            elif op.op == "shape":
                for node in nodes:
                    tag = page.locate(node)
                    before = dict(tag.attrs).get("style") or ""
                    box = boxes.get(node, {})
                    dimension = max(box.get("w", 0), box.get("h", 0))
                    diameter = f"{round(dimension)}px" if dimension > 0 else None
                    after = shape_style(before, op.value, tag.name, diameter)
                    if before != after:
                        page.attribute(node, "style", after or None)
            else:
                changes = {}
                if op.op == "style":
                    changes = op.styles
                elif op.op == "position":
                    if op.value not in {"static", "relative", "absolute", "fixed", "sticky"}:
                        raise ValueError("Posición desconocida / Unknown positioning mode")
                    if op.edge not in {"left", "right", "top", "bottom"}:
                        raise ValueError("Elige un borde / Choose an edge")
                    changes = {"position": op.value}
                    if op.value in {"fixed", "sticky"}:
                        opposite = {"top": "bottom", "bottom": "top", "left": "right", "right": "left"}
                        changes.update({op.edge: "0", opposite[op.edge]: "auto"})
                elif op.op == "anchor":
                    if op.edge not in {"left", "right", "top", "bottom"}:
                        raise ValueError("Elige un borde / Choose an edge")
                    changes = {
                        "position": "absolute" if destination else "fixed",
                        **dict.fromkeys(("left", "right", "bottom", "top"), "auto"),
                        op.edge: "0",
                    }
                    if destination:
                        anchor = "--v-" + hashlib.sha256(destination.value.encode()).hexdigest()[:12]
                        page.styles(destination, {"anchor-name": anchor})
                        changes.update(
                            {
                                "position-anchor": anchor,
                                op.edge: f"var(--canvas-anchor-offset,anchor({op.edge}))",
                            }
                        )
                    else:
                        changes["position-anchor"] = None
                for node in nodes:
                    node_changes = changes
                    if op.op == "anchor":
                        page.attach_anchor(node, destination, op.edge)
                    elif (
                        op.op in {"style", "position"}
                        and "position" in changes
                        and dict(page.locate(node).attrs).get("data-canvas-anchor")
                    ):
                        old_edge = dict(page.locate(node).attrs).get("data-canvas-edge")
                        page.attach_anchor(node, None, None)
                        node_changes = {"position-anchor": None}
                        if old_edge in {"top", "bottom", "left", "right"}:
                            node_changes[old_edge] = None
                        node_changes.update(changes)
                    page.styles(node, node_changes)
        files = {path: value for path, value in {**page.files, **page.assets}.items() if current["files"].get(path) != value}
        if any(op.op in {"delete", "insert"} for op in body.operations):
            files.update(canvas_blocks.prune(current["files"], files))
        target = {"selector": first.selector} if first else {}
        if body.targets and isinstance(body.targets[0], ElementRef):
            ref = body.targets[0]
            target.update({k: v for k, v in ref.model_dump(include={"vsrc", "box"}).items() if v})
        structural = any(op.op in {"relocate", "delete"} for op in body.operations)
        saved = (
            projects.update(
                project_id,
                files,
                current["revision"],
                target=target,
                actor=actor,
                author=author,
                lang=body.lang,
                **({"canvas_structure": True} if structural and actor is not None else {}),
            )
            if files
            else current
        )
        return {
            "changed": bool(files),
            "revision": saved["revision"],
            "targets": [n.selector for n in nodes],
            **({"images": images} if images else {}),
            **({"undo": saved["undo"]} if files else {}),
        }


def agent_selection(services, project_id):
    """What «this» is for an agent: the pieces selected when the turn under way was sent, whatever the person selects
    meanwhile. With no such turn, the live selection; out of Select mode, the one pinned with the last turn."""
    from .canvas_intents import selection_now, turn_selection

    held = turn_selection(project_id)
    return _as_served(services, project_id, held) if held else selection_now(services, project_id, pin_it=False)


def _as_served(services, project_id, held):
    """A turn's selection on the revision served now: the turn's first edit already named its pieces in the source."""
    projects = services.app_projects
    with projects.lock:
        current = projects.get(project_id)
        if held["revision"] == current["revision"]:
            return held
        page = SourcePage(current["files"], lambda revision: projects.get(project_id, revision)["files"])
        try:
            nodes = [page.bind(ElementRef.model_validate({**item, "revision": item.get("revision") or held["revision"]}))
                     for item in held["selection"]]
        except (ValueError, LookupError):
            return held         # the operation itself says why the piece cannot be found
    projects.canvas.wait_for_revision(project_id, current["revision"], timeout=3)
    reply = projects.canvas.measure(project_id, [node.selector for node in nodes])
    found = reply["result"]["selection"] if reply["ok"] else []
    fresh = len(found) == len(nodes) and all(item.get("revision") == current["revision"] for item in found)
    return {"selection": found, "revision": current["revision"]} if fresh else held


def selected_refs(services, project_id, author=None):
    """What is selected in the open preview, as targets."""
    from .preview_inspector import read_selection

    person = (author or {}).get("kind") == "person"
    snapshot = read_selection(services, project_id) if person else agent_selection(services, project_id)
    return [
        ElementRef.model_validate({**item, "revision": item.get("revision") or snapshot.get("revision"),
                                   "fill": (item.get("computed") or {}).get("backgroundColor"),
                                   "radius": (item.get("computed") or {}).get("borderRadius")})
        for item in snapshot["selection"]
    ]


def copy_piece(services, project_id, targets, *, name=None, clipboard=False, author=None):
    """Cut the targets out of the current source into the person's pieces, or into the canvas clipboard."""
    projects = services.app_projects
    targets = targets or selected_refs(services, project_id, author)
    with projects.lock:
        current = projects.get(project_id)
        revisions = {current["revision"]: current["files"]}

        def baseline(revision):
            if revision not in revisions:
                revisions[revision] = projects.get(project_id, revision)["files"]
            return revisions[revision]

        page = SourcePage(current["files"], baseline)
        nodes = page.outermost(list(dict.fromkeys(page.bind(ref) for ref in targets)))
        if not nodes:
            raise ValueError("Selecciona un elemento / Select an element")
        label = name or next((ref.label for ref in targets if isinstance(ref, ElementRef) and ref.label), None)
        piece = canvas_blocks.cut(current, page, nodes, name=label,
                                  identifier=canvas_blocks.CLIPBOARD if clipboard else None)
        piece["media"] = carried({"piece.html": piece["html"], **piece["files"]}, projects.media_folder(project_id))
    return canvas_blocks.BlockSource(services.config.data_dir).pieces.save(piece)


def operate(services, project_id, body, *, actor=None, author=None):
    """Resolve the live selection and its geometry before entering the source transaction."""
    targets = body.targets
    if not targets and not (body.operations[0].op == "insert" and (
            body.operations[0].to or (body.operations[0].block and (author or {}).get("kind") == "person"))):
        targets = selected_refs(services, project_id, author)
    arrange = any(op.op in {"align", "distribute"} for op in body.operations)
    if arrange:
        missing = [
            ref if isinstance(ref, str) else ref.selector
            for ref in targets
            if isinstance(ref, str) or not ref.box
        ]
        if missing:
            reply = services.app_projects.canvas.measure(project_id, missing)
            if not reply["ok"]:
                raise ValueError(reply["error"]["message"])
            measured = {
                item["selector"]: ElementRef.model_validate(item) for item in reply["result"]["selection"]
            }
            targets = [measured.get(ref if isinstance(ref, str) else ref.selector, ref) for ref in targets]
    return apply_operations(
        services.app_projects,
        project_id,
        body.model_copy(update={"targets": targets}),
        actor=actor,
        author=author,
    )

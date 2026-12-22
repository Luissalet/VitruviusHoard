"""Cut the difference between two versions of a project file into changes a person can judge one by one.

A page is compared as a tree: one change per element whose tag changed, per text, per element added, taken out or moved. A
stylesheet is compared rule by rule and any other file by lines. Every change is a span of the old text and what goes there,
so applying all of them gives the new file.
"""

from __future__ import annotations

import re
from bisect import bisect_left
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Optional

import tinycss2

from .app_source_map import _HTML, _VOID
from .look.repair import prelude, rules

Cut = dict[str, Any]
_SPACE = re.compile(r"\s*\Z")


@dataclass
class Piece:
    """An element of the page, or a run of text between two."""

    start: int
    end: int
    name: str = ""                      # "" for text
    open_end: int = 0                   # where the opening tag ends
    attrs: dict[str, Optional[str]] = field(default_factory=dict)
    items: list["Piece"] = field(default_factory=list)


def tree(source: str) -> Piece:
    """The page as nested pieces with their spans. Unclosed elements end where their parent does."""
    tags = _HTML(source).tags
    root = Piece(0, len(source), "#page", 0)
    stack = [root]
    starts = [t.start for t in tags]
    for i, tag in enumerate(tags):
        while len(stack) > 1 and stack[-1].end <= tag.start:
            stack.pop()
        open_end = tag.start + len(tag.raw)
        if tag.end is not None:
            end = tag.end
        elif tag.name in _VOID or tag.raw.rstrip().endswith("/>"):
            end = open_end
        else:                                                   # left open: up to a sibling of its kind or the parent's close
            parent = stack[-1]
            close = source.rfind("</", tag.start, parent.end) if parent is not root else -1
            end = close if close >= open_end else parent.end
            for j in range(i + 1, len(tags)):
                if starts[j] >= end:
                    break
                if tags[j].name == tag.name and tags[j].parent == tag.parent:
                    end = starts[j]
                    break
        piece = Piece(tag.start, min(end, stack[-1].end), tag.name, open_end, {k: v for k, v in tag.attrs})
        stack[-1].items.append(piece)
        if end > open_end:
            stack.append(piece)
    _fill(root, source)
    return root


def _fill(node: Piece, source: str) -> None:
    """Add the text between elements, comments included, so that the pieces of a node cover its inside."""
    inner_end = node.end
    if node.name != "#page" and node.items is not None:
        close = source.rfind("</", node.open_end, node.end)
        if close >= 0 and re.match(r"</" + re.escape(node.name) + r"\s*>", source[close:node.end], re.I):
            inner_end = close
    at, out = node.open_end, []
    for item in node.items:
        if item.start > at:
            out.append(Piece(at, item.start))
        out.append(item)
        at = max(at, item.end)
    if inner_end > at and node.end > node.open_end:
        out.append(Piece(at, inner_end))
    node.items = out
    for item in out:
        if item.name:
            _fill(item, source)


def _key(piece: Piece) -> str:
    return str(piece.attrs.get("data-vid") or piece.attrs.get("id") or "")


def _words(source: str, piece: Piece) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", source[piece.start:piece.end])).strip()


def _alike(a: Piece, b: Piece, before: str, after: str) -> float:
    if a.name != b.name:
        return 0.0
    if _key(a) and _key(b):
        return 1.0 if _key(a) == _key(b) else 0.0
    left, right = _words(before, a)[:400], _words(after, b)[:400]
    words = SequenceMatcher(None, left, right, autojunk=False).ratio() if left or right else 1.0
    look = SequenceMatcher(None, before[a.start:a.open_end][:300], after[b.start:b.open_end][:300], autojunk=False).ratio()
    return words * 0.6 + look * 0.4


def html_cuts(before: str, after: str) -> list[Cut]:
    out: list[Cut] = []
    _compare(tree(before), tree(after), before, after, out)
    out.sort(key=lambda c: (c["start"], c["end"]))
    return _moves(out, before)


def _compare(old: Piece, new: Piece, before: str, after: str, out: list[Cut]) -> None:
    if old.name != "#page" and before[old.start:old.open_end] != after[new.start:new.open_end]:
        out.append({"start": old.start, "end": old.open_end, "after": after[new.start:new.open_end], "what": "tag", "name": old.name})
    if before[old.open_end:old.end] == after[new.open_end:new.end]:
        return
    a, b = old.items, new.items
    left = [before[i.start:i.end] for i in a]
    right = [after[i.start:i.end] for i in b]
    if not a and not b:
        return
    head = 0
    while head < min(len(a), len(b)) and left[head] == right[head]:
        head += 1
    tail = 0
    while tail < min(len(a), len(b)) - head and left[-1 - tail] == right[-1 - tail]:
        tail += 1
    _run(a[head:len(a) - tail], b[head:len(b) - tail], a[head - 1].end if head else old.open_end, before, after, out)


def _run(a: list[Piece], b: list[Piece], at: int, before: str, after: str, out: list[Cut]) -> int:
    """A stretch where the two versions differ: pair what is the same thing, then say what came and what went."""
    pairs = _pairs(a, b, before, after)
    back = {j: i for i, j in pairs.items()}
    i = j = 0
    while i < len(a) or j < len(b):
        if i < len(a) and i in pairs and pairs[i] == j:
            old, new = a[i], b[j]
            if old.name:
                _compare(old, new, before, after, out)
            elif before[old.start:old.end] != after[new.start:new.end]:
                _text(old, new, before, after, out)
            at, i, j = old.end, i + 1, j + 1
            continue
        if i < len(a) and i not in pairs:
            gone = a[i]
            if gone.name or _solid(before, gone):
                out.append({"start": gone.start, "end": gone.end, "after": "", "what": "delete" if gone.name else "text", "name": gone.name})
            at, i = gone.end, i + 1
            continue
        if j < len(b) and j not in back:
            come = b[j]
            text = after[come.start:come.end]
            if come.name or text.strip():
                lead = after[b[j - 1].start:b[j - 1].end] if come.name and j and not b[j - 1].name and (j - 1) not in back and not after[b[j - 1].start:b[j - 1].end].strip() else ""
                out.append({"start": at, "end": at, "after": lead + text, "what": "insert" if come.name else "text", "name": come.name})
            j += 1
            continue
        j += 1 if j < len(b) else 0
        i += 1 if j >= len(b) and i < len(a) else 0
    return at


def _pairs(a: list[Piece], b: list[Piece], before: str, after: str) -> dict[int, int]:
    """Which piece of one version is which of the other, in order: by name first, by likeness between those, and the text of
    each gap at the end."""
    named_ = {_key(p): j for j, p in enumerate(b) if p.name and _key(p)}
    same = [(i, named_[_key(p)]) for i, p in enumerate(a) if p.name and _key(p) in named_ and b[named_[_key(p)]].name == p.name]
    left, right = ([i for i, p in enumerate(side) if p.name and not _key(p)] for side in (a, b))
    twins = SequenceMatcher(None, [before[a[i].start:a[i].end] for i in left], [after[b[j].start:b[j].end] for j in right], autojunk=False)
    same = sorted([*same, *((left[m.a + k], right[m.b + k]) for m in twins.get_matching_blocks() for k in range(m.size))])
    best: list[list[tuple[int, int]]] = []                       # the longest run that keeps the order: the rest moved
    for pair in same:
        chain = max((c for c in best if c[-1][1] < pair[1]), key=len, default=[])
        best.append([*chain, pair])
    fixed = list(max(best, key=len, default=[]))

    def between(found: list[tuple[int, int]]) -> list[tuple[range, range]]:
        edges = [(-1, -1), *found, (len(a), len(b))]
        return [(range(x[0] + 1, y[0]), range(x[1] + 1, y[1])) for x, y in zip(edges, edges[1:])]

    for left, right in between(fixed):
        low = right.start
        for i in left:
            if not a[i].name or (_key(a[i]) and _key(a[i]) in named_):
                continue
            score, back = max(((_alike(a[i], b[j], before, after), -j) for j in range(low, right.stop) if b[j].name), default=(0.0, 0))
            if score > 0.45:
                fixed.append((i, -back))
                low = -back + 1
    fixed.sort()
    out = dict(fixed)
    for left, right in between(fixed):
        for solid in (True, False):
            mine = [i for i in left if not a[i].name and _solid(before, a[i]) == solid]
            yours = [j for j in right if not b[j].name and _solid(after, b[j]) == solid]
            for i, j in zip(mine, yours):
                if all((x < i) == (y < j) for x, y in out.items()):
                    out[i] = j
    return out


def _solid(source: str, piece: Piece) -> bool:
    return bool(source[piece.start:piece.end].strip())


def _text(old: Piece, new: Piece, before: str, after: str, out: list[Cut]) -> None:
    left, right = before[old.start:old.end], after[new.start:new.end]
    head = len(left) - len(left.lstrip())
    tail = len(left) - len(left.rstrip()) if left.strip() else 0
    if left.strip() == right.strip():
        return
    out.append({"start": old.start + head, "end": old.end - tail, "after": right.strip(), "what": "text", "name": ""})


def _moves(cuts: list[Cut], before: str) -> list[Cut]:
    """An element that went from one place and came in another is one change that covers both places."""
    for i, gone in enumerate(cuts):
        if gone["what"] != "delete":
            continue
        source = before[gone["start"]:gone["end"]]
        key = re.search(r'\bdata-vid="([^"]+)"|\bid="([^"]+)"', source[:source.find(">") + 1])
        for j, come in enumerate(cuts):
            if come["what"] != "insert" or j == i:
                continue
            fresh = come["after"].strip()
            other = re.search(r'\bdata-vid="([^"]+)"|\bid="([^"]+)"', fresh[:fresh.find(">") + 1])
            if fresh != source.strip() and not (key and other and key.group(0) == other.group(0)):
                continue
            first, last = min(i, j), max(i, j)
            start, end = cuts[first]["start"], max(c["end"] for c in cuts[first:last + 1])
            joined = {"start": start, "end": end, "after": splice(before[start:end], [(c["start"] - start, c["end"] - start, c["after"]) for c in cuts[first:last + 1]]),
                      "what": "move", "name": gone["name"], "moved": source}
            return _moves([*cuts[:first], joined, *cuts[last + 1:]], before)
    return cuts


def splice(text: str, spans: list[tuple[int, int, str]]) -> str:
    out, at = [], 0
    for start, end, value in sorted(spans, key=lambda s: (s[0], s[1])):
        out += [text[at:start], value]
        at = max(at, end)
    return "".join([*out, text[at:]])


# ---------------------------------------------------------------------------------------------------- stylesheets and the rest

def css_cuts(before: str, after: str, base: int = 0) -> list[Cut]:
    a, b = rules(before), rules(after)
    left, right = [before[s:e] for s, e in a], [after[s:e] for s, e in b]
    out: list[Cut] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, left, right, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        fresh = {j: prelude(right[j]) for j in range(j1, j2)}
        at = a[i1][0] if i1 < len(a) else len(before)
        used: set[int] = set()
        for i in range(i1, i2):
            name = prelude(left[i])
            j = next((j for j in fresh if j not in used and fresh[j] == name and name), None)
            start, end = a[i]
            lead = len(left[i]) - len(left[i].lstrip())
            if j is None:
                out.append({"start": base + start, "end": base + end, "after": "", "what": "rule", "name": name})
            else:
                used.add(j)
                inner = re.match(r"\s*@(?:media|supports|layer|container)\b", left[i])
                if inner and "{" in left[i] and "{" in right[j]:
                    x, y = left[i].index("{") + 1, right[j].index("{") + 1
                    out += [{**c, "name": f"{name} {c['name']}"} for c in css_cuts(left[i][x:-1], right[j][y:-1], base + start + x)]
                elif left[i].strip() != right[j].strip():
                    out.append({"start": base + start + lead, "end": base + end, "after": right[j].strip(), "what": "rule", "name": name})
            at = end
        for j in range(j1, j2):
            if j not in used and right[j].strip():
                out.append({"start": base + at, "end": base + at, "after": right[j] if right[j][:1].isspace() else "\n" + right[j], "what": "rule", "name": fresh[j]})
    return sorted(out, key=lambda c: (c["start"], c["end"]))


def line_cuts(before: str, after: str) -> list[Cut]:
    a, b = before.splitlines(keepends=True), after.splitlines(keepends=True)
    starts = [0]
    for line in a:
        starts.append(starts[-1] + len(line))
    return [{"start": starts[i1], "end": starts[i2], "after": "".join(b[j1:j2]), "what": "lines", "name": ""}
            for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if tag != "equal"]


def cuts(filename: str, before: str, after: str) -> list[Cut]:
    lower = filename.lower()
    if lower.endswith(".html"):
        found = html_cuts(before, after)
        joined = splice(before, [(c["start"], c["end"], c["after"]) for c in found])
        # Blanks aside, the changes must rebuild the page; when a broken page defeats the tree, its lines still do.
        if re.sub(r"\s+", "", joined) == re.sub(r"\s+", "", after):
            return found
        return line_cuts(before, after)
    if not lower.endswith(".css"):
        return line_cuts(before, after)
    found = css_cuts(before, after)
    return [{"start": 0, "end": len(before), "after": after, "what": "dress", "name": filename.rsplit("/", 1)[-1]}] if dressed(found, before) else found


def dressed(found: list[Cut], before: str) -> bool:
    """Whether a whole sheet puts the family theme on. Its rules only make sense together, so the person decides them as one change."""
    worn = [c for c in found if c["after"].count("--hoard-") > before[c["start"]:c["end"]].count("--hoard-")]
    return len(found) > 3 and len(worn) > 0.6 * len(found)


# ---------------------------------------------------------------------------------------------------- saying what changes

ELEMENTS = {
    "button": ("Botón", "Button"), "a": ("Enlace", "Link"), "h1": ("Título", "Title"), "h2": ("Título", "Heading"), "h3": ("Título", "Heading"), "h4": ("Título", "Heading"),
    "p": ("Texto", "Text"), "span": ("Texto", "Text"), "strong": ("Texto", "Text"), "small": ("Texto", "Text"), "img": ("Imagen", "Image"), "picture": ("Imagen", "Image"),
    "video": ("Vídeo", "Video"), "input": ("Campo", "Field"), "textarea": ("Campo", "Field"), "select": ("Desplegable", "Dropdown"), "label": ("Etiqueta", "Label"),
    "section": ("Sección", "Section"), "main": ("Página", "Page"), "header": ("Cabecera", "Header"), "footer": ("Pie", "Footer"), "nav": ("Navegación", "Navigation"),
    "ul": ("Lista", "List"), "ol": ("Lista", "List"), "li": ("Elemento de la lista", "List item"), "form": ("Formulario", "Form"), "table": ("Tabla", "Table"),
    "tr": ("Fila", "Row"), "svg": ("Dibujo", "Drawing"), "figure": ("Figura", "Figure"), "article": ("Bloque", "Block"), "aside": ("Lateral", "Side panel"),
    "body": ("Página", "Page"), "style": ("Estilos", "Styles"), "script": ("Guion", "Script"), "link": ("Enlace a recursos", "Resource link"),
}
PROPERTIES = {
    "background": ("fondo", "background"), "background-color": ("fondo", "background"), "background-image": ("imagen de fondo", "background image"), "color": ("color del texto", "text colour"),
    "border": ("borde", "border"), "border-color": ("borde", "border"), "border-radius": ("esquinas", "corners"), "box-shadow": ("sombra", "shadow"), "text-shadow": ("sombra del texto", "text shadow"),
    "padding": ("relleno", "padding"), "margin": ("margen", "margin"), "gap": ("separación", "gap"), "width": ("ancho", "width"), "height": ("alto", "height"), "max-width": ("ancho máximo", "max width"),
    "min-height": ("alto mínimo", "min height"), "max-height": ("alto máximo", "max height"), "font-size": ("tamaño de letra", "type size"), "font-weight": ("grosor de letra", "weight"),
    "font-family": ("tipografía", "typeface"), "line-height": ("interlineado", "line height"), "letter-spacing": ("espacio entre letras", "letter spacing"), "text-transform": ("mayúsculas", "case"), "-webkit-text-fill-color": ("color del texto", "text colour"), "transition": ("transición", "transition"), "transform": ("posición al pasar", "hover position"),
    "outline": ("marca de foco", "focus mark"), "font-variant-numeric": ("cifras", "figures"),
    "text-align": ("alineación", "alignment"), "display": ("disposición", "layout"), "flex-direction": ("disposición", "layout"), "align-items": ("alineación", "alignment"),
    "justify-content": ("reparto", "distribution"), "grid-template-columns": ("columnas", "columns"), "position": ("posición", "position"), "top": ("posición", "position"), "left": ("posición", "position"),
    "right": ("posición", "position"), "bottom": ("posición", "position"), "opacity": ("opacidad", "opacity"), "transform": ("transformación", "transform"), "transition": ("transición", "transition"),
    "backdrop-filter": ("cristal", "glass"), "filter": ("filtro", "filter"), "overflow": ("desplazamiento", "scrolling"), "animation": ("movimiento", "motion"), "translate": ("posición", "position"),
}
_QUIET = {"data-vid", "data-vsrc", "data-vgen"}


def declarations(style: Optional[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for d in tinycss2.parse_declaration_list(style or "", skip_comments=True, skip_whitespace=True):
        if d.type == "declaration":
            out[d.lower_name] = tinycss2.serialize(d.value).strip() + (" !important" if d.important else "")
    return out


def _first_tag(markup: str) -> tuple[str, dict[str, Optional[str]]]:
    tags = _HTML(markup).tags
    return (tags[0].name, dict(tags[0].attrs)) if tags else ("", {})


def _caption(markup: str, attrs: dict[str, Optional[str]]) -> str:
    markup = re.sub(r"\{\{[^{}]*\}\}", " ", markup)                              # a slot of the layout says nothing to a person
    title = re.search(r"<h([1-6])\b[^>]*>(.*?)</h\1>", markup, re.S | re.I)
    text = attrs.get("aria-label") or attrs.get("alt") or attrs.get("placeholder") or (re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", title.group(2))).strip() if title else "") or re.sub(r"\s+", " ", re.sub(r"<(style|script)\b.*?</\1>|<[^>]*>", " ", markup, flags=re.S | re.I)).strip()
    return text[:47] + "…" if len(text) > 48 else text


def named(name: str, attrs: dict[str, Optional[str]], markup: str, lang: str) -> str:
    """«Botón «Entrar»», the way the canvas names pieces."""
    at = 0 if lang == "es" else 1
    kind = ELEMENTS.get(name, ("Bloque", "Block"))[at]
    if name in ("div", "article", "section") and re.search(r"\bcard\b|tarjeta", str(attrs.get("class") or ""), re.I):
        kind = ("Tarjeta", "Card")[at]
    text = _caption(markup, attrs)
    return kind + (f" «{text}»" if text and lang == "es" else f" “{text}”" if text else "")


def tag_changes(before: str, after: str) -> list[dict[str, Any]]:
    """What changes between two opening tags: ``{"property", "before", "after"}`` for styles, ``{"attribute", …}`` for the rest."""
    _, old = _first_tag(before)
    _, new = _first_tag(after)
    out: list[dict[str, Any]] = []
    for name in dict.fromkeys([*old, *new]):
        if name in _QUIET or old.get(name) == new.get(name):
            continue
        if name == "style":
            left, right = declarations(old.get(name)), declarations(new.get(name))
            out += [{"property": p, "before": left.get(p), "after": right.get(p)} for p in dict.fromkeys([*left, *right]) if left.get(p) != right.get(p)]
        else:
            out.append({"attribute": name, "before": old.get(name) if name in old else None, "after": new.get(name) if name in new else None})
    return out


def noun(change: dict[str, Any], lang: str = "es") -> str:
    """The name of a property or an attribute as a person would say it."""
    return _noun(change, 0 if lang == "es" else 1)


def _noun(change: dict[str, Any], at: int) -> str:
    if "property" in change:
        p = change["property"]
        if p.startswith("--"):
            return ("material", "material")[at] if p.startswith("--canvas") else p[2:]
        for name in (p, p.rsplit("-", 1)[0], p.split("-")[0]):
            if name in PROPERTIES:
                return PROPERTIES[name][at]
        return p
    a = change["attribute"]
    if a.startswith("data-canvas"):
        return ("movimiento", "motion")[at] if "motion" in a else ("efecto", "effect")[at]
    return {"class": ("estilo", "style"), "href": ("destino", "target"), "src": ("imagen", "image"), "alt": ("descripción", "description")}.get(a, (a, a))[at]


def label(cut: Cut, filename: str, before: str, inside: str = "", lang: str = "es") -> str:
    """One line that says what the change is, without the code."""
    at = 0 if lang == "es" else 1
    old, new, what = before[cut["start"]:cut["end"]], cut["after"], cut.get("what")
    if what == "rule":
        name = cut.get("name") or filename
        verb = (("Nueva regla", "New rule") if not old else ("Quitar la regla", "Remove the rule") if not new else ("Estilo", "Style"))[at]
        return f"{verb} {name}"[:160]
    if what == "dress":
        return f"{('Vestir', 'Dress')[at]} {cut['name']} {('con el tema de la familia', 'in the family theme')[at]}"
    if what == "lines":
        return f"{('Cambio en', 'Change in')[at]} {filename.rsplit('/', 1)[-1]}"
    if what == "text":
        if inside and old.strip() and new.strip():
            return f"{inside}: {('texto', 'text')[at]}"[:160]
        verb = (("Añadir texto", "Add text") if not old.strip() else ("Quitar texto", "Remove text") if not new.strip() else ("Texto", "Text"))[at]
        where = f" {('de', 'of')[at]} {inside[0].lower() + inside[1:]}" if inside else ""
        return (verb + where)[:160]
    if what == "tag":
        changes = tag_changes(old, new)
        nouns = list(dict.fromkeys(_noun(c, at) for c in changes))
        piece = inside or named(*_first_tag(old), "", lang)
        return (piece + (": " + ", ".join(nouns[:4]) + ("…" if len(nouns) > 4 else "") if nouns else ""))[:160]
    markup = str(cut.get("moved") or old) if what == "move" else old if what == "delete" else new
    name, attrs = _first_tag(markup)
    piece = named(name, attrs, markup, lang)
    verb = {"insert": ("Añadir", "Add"), "delete": ("Quitar", "Remove"), "move": ("Mover", "Move")}[what][at]
    return f"{verb} {piece[0].lower() + piece[1:]}"[:160]


_SAID = {"añadir": "add", "quitar": "remove", "mover": "move", "nueva regla": "new rule", "quitar la regla": "remove the rule", "estilo": "style", "vestir": "dress", "con el tema de la familia": "in the family theme", "cambio en": "change in", "añadir texto": "add text",
         "quitar texto": "remove text", "texto": "text", "de": "of", "material": "material", "movimiento": "motion", "efecto": "effect", "destino": "target", "imagen": "image", "descripción": "description", "tarjeta": "card",
         **{es: en for es, en in PROPERTIES.values()}, **{es.lower(): en.lower() for es, en in ELEMENTS.values()}, "título": "heading"}
_SPOKEN = re.compile(r"(?<![\w.#/-])(" + "|".join(sorted(map(re.escape, _SAID), key=len, reverse=True)) + r")(?![\w-])", re.I)


def in_english(label: str) -> str:
    """A label kept in Spanish, said in English. What it quotes from the page and the names of rules and files stay as they are."""
    def say(found: re.Match) -> str:
        word = _SAID[found.group(1).lower()]
        return word[0].upper() + word[1:] if found.group(1)[0].isupper() else word
    parts = re.split(r"(«[^»]*»?)", label)
    return "".join("“" + p[1:].rstrip("»") + "”" if p.startswith("«") else _SPOKEN.sub(say, p) for p in parts)


def enclosing(source: str, start: int, end: int, *, self_too: bool = False) -> list[Piece]:
    """From the page down to the element that holds the span (or is it, with ``self_too``)."""
    here, path = tree(source), []
    while True:
        path.append(here)
        inner = next((i for i in here.items if i.name and i.start <= start and end <= i.end and i.end > start
                      and (self_too or not (i.start == start and i.end == end)) and (start >= i.open_end or (self_too and start == i.start))), None)
        if inner is None:
            return path
        here = inner
        if self_too and here.start == start:
            return [*path, here]


def with_labels(filename: str, before: str, found: list[Cut], lang: str = "es") -> list[Cut]:
    out = []
    page = tree(before) if filename.lower().endswith(".html") else None
    for cut in found:
        inside = ""
        if page is not None and cut.get("what") in ("tag", "text"):
            path = enclosing(before, cut["start"], cut["end"], self_too=cut["what"] == "tag")
            holder = path[-1]
            if holder.name != "#page":
                inside = named(holder.name, holder.attrs, before[holder.open_end:holder.end], lang)
        out.append({**cut, "label": label(cut, filename, before, inside, lang)})
    return out


def line_of(starts: list[int], offset: int) -> int:
    return bisect_left(starts, offset + 1)

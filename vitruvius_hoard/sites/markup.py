"""Small reads and splices over authored HTML, shared by the pages, linked pieces and content of a site.

Everything here keeps the bytes it does not have to change: a page that goes through a site operation keeps its own
indentation, quotes and comments."""

from __future__ import annotations

import re
from functools import lru_cache
from html import escape, unescape

from ..app_source_map import _HTML, _VOID, _attribute_edit

BLOCKS = frozenset("address article aside blockquote details dialog div dl fieldset figure footer form h1 h2 h3 h4 h5 h6 header "
                   "hr li main nav ol p pre section table ul video audio picture img canvas iframe input select textarea".split())
HTML_SUFFIX = ".html"


@lru_cache(maxsize=3000)
def parsed(source):
    return _HTML(source)


def attributes(tag):
    return {name: value or "" for name, value in tag.attrs}


def end_of(tag):
    if tag.end is not None:
        return tag.end
    return tag.start + len(tag.raw)


def whole(tag):
    """The element has both ends in the source, or needs only one."""
    return tag.end is not None or tag.name in _VOID or tag.raw.rstrip().endswith("/>")


def inner_span(source, tag):
    if tag.end is None:
        return None
    return tag.start + len(tag.raw), source.rfind("</", tag.start + len(tag.raw), tag.end)


def splice(source, edits):
    pieces, cursor = [], 0
    for start, end, text in sorted(edits):
        pieces.extend((source[cursor:start], text))
        cursor = end
    pieces.append(source[cursor:])
    return "".join(pieces)


def retag(opening, changes):
    """An opening tag with other attributes. A value of None takes the attribute away."""
    for name, value in changes.items():
        opening = _attribute_edit(opening, _HTML(opening).tags[0], {"kind": "attribute", "name": name, "value": value})
    return opening


def root(source):
    """The single element a fragment is made of."""
    tags = [tag for tag in parsed(source).tags if tag.top_level]
    if not tags:
        raise ValueError("La pieza no tiene ningún elemento / The piece has no element")
    return tags[0]


def children(tags, tag):
    return [item for item in tags if item.parent == (tag.name, tag.start)]


def chain(tags, tag):
    """The element and what holds it, inside out."""
    by_start = {item.start: item for item in tags}
    found = [tag]
    while found[-1].parent and found[-1].parent[1] in by_start:
        found.append(by_start[found[-1].parent[1]])
    return found


_BREAK = re.compile(r"<br\s*/?>", re.I)
_CLOSING_BLOCK = re.compile(r"</(?:p|div|li|h[1-6])\s*>\s*(?=<)", re.I)
_TAG = re.compile(r"<(script|style)\b.*?</\1\s*>|<!--.*?-->|<[^>]*>", re.S | re.I)


def plain(fragment):
    """The words of a fragment, one line per line break or paragraph."""
    text = _CLOSING_BLOCK.sub("\n\n", _BREAK.sub("\n", fragment))
    text = unescape(_TAG.sub("", text)).replace("\xa0", " ")
    return "\n".join(re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in text.strip().split("\n")).strip()


def words(value):
    """Text as HTML content. Template markers stay visible as typed."""
    return re.sub(r"\{\{(\w+)\}\}", r"&#123;&#123;\1}}", escape(str(value), quote=False))


def slug(text, fallback="pagina"):
    import unicodedata

    value = "".join(c for c in unicodedata.normalize("NFKD", str(text or "").lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", value).strip("-")[:60].strip("-") or fallback


def unique(value, taken):
    if value not in taken:
        return value
    number = 2
    while f"{value}-{number}" in taken:
        number += 1
    return f"{value}-{number}"


def route_of(filename):
    """The address of a page file: pages/tienda/index.html is /tienda."""
    parts = filename.removeprefix("pages/").removesuffix(HTML_SUFFIX).split("/")
    if parts[-1] == "index":
        parts.pop()
    return "/" + "/".join(parts)


def path_of(href):
    """The page an address of this site points at, without its section or query; None for anything outside."""
    value = (href or "").strip()
    if not value.startswith("/") or value.startswith("//"):
        return None
    path = re.split(r"[?#]", value, maxsplit=1)[0]
    if path.endswith("/index.html"):
        path = path[:-len("index.html")]
    path = path.removesuffix(HTML_SUFFIX)
    return path.rstrip("/") or "/"

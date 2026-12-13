"""Spanish sample copy for imported templates that came with English text.

The catalogue is Vitruvius's own and Spanish first: a block or page imported from an English source shows its sample
copy in Spanish in the library, the canvas, thumbnails and new projects. The authored English stays available: a
project created with ``lang="en"`` keeps it, and ``sample_es.json`` only maps exact visible strings (text nodes and
readable attributes), so markup, classes, code samples and anything not listed are left untouched."""

from functools import lru_cache
from html import escape, unescape
import json
from pathlib import Path
import re

HERE = Path(__file__).parent
#: Elements whose text is code or never shown as prose.
SKIP = {"script", "style", "svg", "code", "pre", "kbd", "samp", "textarea", "title"}
#: Attributes a person reads or hears.
ATTRS = ("placeholder", "alt", "aria-label", "title", "value", "aria-placeholder", "data-tooltip", "label")
_TAG = re.compile(r"(<!--.*?-->|<[^>]+>)", re.S)
_NAME = re.compile(r"^</?\s*([a-zA-Z][\w-]*)")
_ATTR = re.compile(r'(\s(?:' + "|".join(re.escape(a) for a in ATTRS) + r')\s*=\s*")([^"]*)(")', re.I)
_SPACE = re.compile(r"\s+")


@lru_cache(maxsize=1)
def table():
    return json.loads((HERE / "sample_es.json").read_text(encoding="utf-8"))


def key(text):
    return _SPACE.sub(" ", unescape(text)).strip()


def pieces(html):
    """(kind, piece, skipped) for every tag and text run, in order; text inside SKIP elements is marked skipped."""
    depth = 0
    for part in _TAG.split(html):
        if not part:
            continue
        if part.startswith("<"):
            match = _NAME.match(part)
            name = match[1].lower() if match else ""
            if name in SKIP and not part.startswith("<!--"):
                if part.startswith("</"):
                    depth = max(0, depth - 1)
                elif not part.rstrip().endswith("/>"):
                    depth += 1
            yield "tag", part, depth > 0
        else:
            yield "text", part, depth > 0


#: English openings followed by placeholder Latin in some blocks: the opening is translated, the Latin stays.
PREFIXES = {"Use this space for the details readers need. ": "Usa este espacio para los detalles que necesita quien lee. "}


def _lookup(text, words):
    found = words.get(text)
    if found:
        return found
    for english, spanish_text in PREFIXES.items():
        if text.startswith(english):
            return spanish_text + text[len(english):]
    return None


def _swap_text(part, words):
    found = _lookup(key(part), words)
    if not found:
        return part
    lead = part[:len(part) - len(part.lstrip())]
    trail = part[len(part.rstrip()):]
    return lead + escape(found, quote=False) + trail


def _swap_attrs(tag, words):
    if tag.startswith(("<meta", "<link", "<!--")):
        return tag
    return _ATTR.sub(lambda m: m[1] + escape(words.get(key(m[2]), unescape(m[2]))) + m[3]
                     if key(m[2]) in words else m[0], tag)


def spanish(html, words=None):
    """The same markup with every listed English string in Spanish."""
    words = table() if words is None else words
    out = []
    for kind, part, skipped in pieces(html):
        if kind == "tag":
            out.append(_swap_attrs(part, words))
        else:
            out.append(part if skipped else _swap_text(part, words))
    return "".join(out)


def localize(files):
    """Pages and layout with Spanish sample copy, and ``lang="es"`` on a layout that said English. Returns
    ``(files, changed)``; untouched files are the same objects."""
    words = table()
    out, changed = dict(files), False
    for path, value in files.items():
        if not path.endswith(".html") or not isinstance(value, str):
            continue
        new = spanish(value, words)
        if new != value:
            out[path], changed = new, True
    if changed and "layout.html" in out:
        out["layout.html"] = re.sub(r'(<html\b[^>]*\slang=")en(?:-[A-Za-z]+)?(")', r"\1es\2", out["layout.html"], count=1)
    return out, changed

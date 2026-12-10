"""Stable source annotations shared by authored and imported pages."""

from collections import Counter
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import re
import unicodedata


def slug(value):
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")


class Elements(HTMLParser):
    """Preserve the source bytes apart from the persistent element attributes."""

    excluded = {"html", "head", "body", "title", "meta", "link", "style", "script", "template",
                "path", "use", "g", "circle", "rect", "line", "defs", "stop", "polygon", "polyline"}

    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.lines = [0, *(match.end() for match in re.finditer("\n", source))]
        self.edits = []
        self.counts = Counter()
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in self.excluded:
            return
        attrs = dict(attrs)
        label = attrs.get("data-vid") or attrs.get("id") or attrs.get("name") or attrs.get("aria-label") or tag
        key = slug(label)[:48] or tag
        self.counts[key] += 1
        identifier = key if self.counts[key] == 1 else f"{key}-{self.counts[key]}"
        while identifier in self.counts and identifier != key:
            identifier += "-node"
        if identifier != key:
            self.counts[identifier] = 1
        line, column = self.getpos()
        start = self.lines[line - 1] + column
        original = self.get_starttag_text()
        opening = re.sub(r"""\sdata-vid(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?""", "", original, flags=re.I)
        tagged = re.sub(r"\s*(/?>)$", lambda end: f' data-vid="{escape(identifier)}"{end[1]}', opening)
        self.edits.append((start, start + len(original), tagged))

    handle_startendtag = handle_starttag


def annotate(source):
    parsed = Elements(source)
    parts = []
    position = 0
    for start, end, opening in parsed.edits:
        parts.extend((source[position:start], opening))
        position = end
    parts.append(source[position:])
    return "".join(parts)


def fingerprint(source):
    source = re.sub(r"<!--.*?-->", "", source, flags=re.S)
    return sha256(re.sub(r"\s+", " ", source).strip().encode()).hexdigest()

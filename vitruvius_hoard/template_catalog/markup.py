"""Stable source annotations shared by authored and imported pages."""

from collections import Counter
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import re
import unicodedata


ATTRIBUTE = re.compile(r"""\s+(?P<name>[^\s=/>]+)(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?""")
VALID_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
STATE_FLAGS = {"autoplay", "checked", "controls", "default", "disabled", "formnovalidate", "hidden", "loop",
               "multiple", "muted", "novalidate", "open", "playsinline", "readonly", "required", "selected", "webkitdirectory"}
INTERACTION_STATE = STATE_FLAGS | {"aria-checked", "aria-controls", "aria-describedby", "aria-errormessage",
                                   "aria-expanded", "aria-invalid", "aria-keyshortcuts", "aria-labelledby", "aria-live",
                                   "aria-orientation", "aria-pressed",
                                   "aria-selected", "aria-valuemax", "aria-valuemin", "aria-valuenow", "aria-valuetext",
                                   "tabindex"}
SUBMITTED_FIELDS = {"button", "input", "option", "select", "textarea"}
FIELD_BEHAVIOR = {"accept", "autocomplete", "capture", "enterkeyhint", "form", "inputmode", "list", "max", "maxlength", "min", "minlength",
                  "name", "pattern", "step", "value"}
TABLE_BEHAVIOR = {"aria-sort", "colspan", "headers", "rowspan", "scope"}
LINK_BEHAVIOR = {"download", "href", "target", "type"}
SUBMIT_BEHAVIOR = {"action", "enctype", "formaction", "formenctype", "formmethod", "formtarget", "method", "target", "type"}
MEDIA_BEHAVIOR = {"controlslist", "preload", "src"}
TRACK_BEHAVIOR = {"kind", "label", "src", "srclang"}
PREFORMATTED = {"pre", "textarea"}


def slug(value):
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")


class Elements(HTMLParser):
    """Preserve the source bytes apart from the persistent element attributes."""

    excluded = {"html", "head", "body", "title", "meta", "link", "style", "script", "template",
                "path", "use", "g", "circle", "rect", "line", "defs", "stop", "polygon", "polyline"}

    def __init__(self, source):
        super().__init__(convert_charrefs=False)
        self.lines = [0, *(match.end() for match in re.finditer("\n", source))]
        self.tags = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in self.excluded:
            return
        line, column = self.getpos()
        self.tags.append((self.lines[line - 1] + column, self.get_starttag_text(), tag, dict(attrs)))

    handle_startendtag = handle_starttag


def annotate(source, *, namespace=""):
    parsed = Elements(source)
    parts = []
    position = 0
    reserved = {attrs["data-vid"] for _, _, _, attrs in parsed.tags
                if VALID_ID.fullmatch(attrs.get("data-vid") or "")}
    used = set()
    counts = Counter()
    for start, original, tag, attrs in parsed.tags:
        identifier = attrs.get("data-vid")
        preserved = identifier in reserved and identifier not in used
        if not preserved:
            label = identifier or attrs.get("id") or attrs.get("name") or attrs.get("aria-label") or tag
            key = slug(label)[:48] or tag
            identifier = key
            while identifier in reserved or identifier in used:
                counts[key] += 1
                identifier = f"{key}-{counts[key] + 1}"
        opening = original
        if namespace or not preserved:
            clean = ATTRIBUTE.sub(lambda match: "" if match["name"].lower() == "data-vid" else match[0], original)
            opening = re.sub(r"\s*(/?>)$", lambda end: f' data-vid="{escape(namespace + identifier)}"{end[1]}', clean)
        used.add(identifier)
        parts.extend((source[position:start], opening))
        position = start + len(original)
    parts.append(source[position:])
    return "".join(parts)


class PageShape(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.canonical = []
        self.tags = []
        self.text = []
        self.skip = None
        self.preformatted = []
        self.implicit_option = False

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.skip = tag
        if self.skip:
            return
        if tag == "option":
            self.implicit_option = all(name != "value" for name, _ in attrs)
        elif tag in {"select", "optgroup", "datalist"}:
            self.implicit_option = False
        if tag in PREFORMATTED:
            self.preformatted.append(tag)
        behavior = [(name, self.attribute_value(name, value)) for name, value in attrs if name.startswith("on")
                    or name in INTERACTION_STATE
                    or (tag in SUBMITTED_FIELDS and name in FIELD_BEHAVIOR)
                    or (tag in {"th", "td"} and name in TABLE_BEHAVIOR)
                    or (tag in {"audio", "video"} and name in MEDIA_BEHAVIOR)
                    or (tag == "track" and name in TRACK_BEHAVIOR)
                    or (tag in {"label", "output"} and name == "for")
                    or (tag == "optgroup" and name == "label")
                    or (tag in {"a", "area"} and name in LINK_BEHAVIOR)
                    or (tag in {"button", "input", "select", "form"} and name in SUBMIT_BEHAVIOR)]
        self.tags.append(repr((tag, sorted(behavior))) if behavior else tag)
        stable = []
        for name, value in attrs:
            if name in {"data-vid", "data-vsrc"}:
                continue
            if name == "class":
                value = " ".join(sorted((value or "").split()))
            stable.append((name, self.attribute_value(name, value)))
        self.canonical.append(repr((tag, sorted(stable))))

    @staticmethod
    def attribute_value(name, value):
        value = value or ""
        return "" if name in STATE_FLAGS and value.lower() == name else value

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.skip:
            if self.skip == tag:
                self.skip = None
            return
        if self.preformatted and self.preformatted[-1] == tag:
            self.preformatted.pop()
        if tag in {"option", "select", "optgroup", "datalist"}:
            self.implicit_option = False
        self.canonical.append("/" + tag)
        self.tags.append("/" + tag)

    def handle_data(self, data):
        if self.skip or not (data.strip() or self.preformatted):
            return
        if self.preformatted:
            snapshot = repr(("literal", data.replace("\r\n", "\n").replace("\r", "\n")))
            self.canonical.append(snapshot)
            self.tags.append(snapshot)
        else:
            normalized = " ".join(data.split())
            self.canonical.append(normalized)
            if self.implicit_option:
                self.tags.append(repr(("option value", normalized)))
        self.text.extend(slug(data).split("-"))


def page_shape(source):
    parsed = PageShape()
    parsed.feed(source)
    parsed.close()
    checksum = sha256("\n".join(parsed.canonical).encode()).hexdigest()
    structure = sha256("/".join(parsed.tags).encode()).hexdigest()
    return checksum, structure, set(filter(None, parsed.text))

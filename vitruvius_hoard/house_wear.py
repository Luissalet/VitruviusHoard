"""The stylesheets of an application, said again with the family theme.

A page written by hand has its own paper, its own ink, its own titles. ``wear`` reads each declaration with what it is for (a surface,
the ink on it, a line, a control, a title) and writes the variable of the theme that has that same job. Nothing is invented: a colour
that is only data (``fill``, a picture, a gradient over a photograph) and the layout stay as they are. No model."""

from __future__ import annotations

import colorsys
import math
import re
from typing import Any, Iterable, Optional

from .look.repair import _hex, _lab, _rgb, declarations, prelude, rules

Colour = tuple[float, float, float, float]
_IN = r"(?:[^()]|\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))*"
_NAMED = {"white": "#ffffff", "black": "#000000", "gray": "#808080", "grey": "#808080", "silver": "#c0c0c0", "lightgray": "#d3d3d3", "lightgrey": "#d3d3d3", "darkgray": "#a9a9a9", "dimgray": "#696969",
          "whitesmoke": "#f5f5f5", "snow": "#fffafa", "ivory": "#fffff0", "beige": "#f5f5dc", "red": "#ff0000", "crimson": "#dc143c", "tomato": "#ff6347", "orange": "#ffa500", "gold": "#ffd700",
          "yellow": "#ffff00", "green": "#008000", "teal": "#008080", "blue": "#0000ff", "navy": "#000080", "purple": "#800080", "pink": "#ffc0cb", "brown": "#a52a2a"}
_COLOUR = re.compile(rf"#[0-9a-f]{{3,8}}\b|\b(?:rgba?|hsla?|oklch|oklab|hwb|lab|lch|color-mix|color)\({_IN}\)|\bvar\(\s*--[\w-]+\s*(?:,{_IN})?\)|(?<![\w-])(?:{'|'.join(_NAMED)})(?![\w-])", re.I)
_VAR = re.compile(r"var\(\s*(--[\w-]+)", re.I)
_NUMBER = re.compile(r"(-?\d*\.?\d+)(px|rem|em|pt|%|vw|vh|vmin|vmax|ch)?(?![\w%])")

BUTTON = re.compile(r"(^|[\s>+~,(])button(?![\w-])|\bbtn|[.#_-]button|\bcta\b|[.-]cta\b|\[type=[\"']?(submit|button)|\[role=[\"']?button|\.(chip|pill|tag)(?![\w-])", re.I)
FIELD = re.compile(r"(^|[\s>+~,(])(input|select|textarea)(?![\w-])|[.-](input|field|control)(?![\w-])", re.I)
MAIN = re.compile(r"primary|principal|[.-]main(?![\w-])|\bcta\b|[.-]cta\b|submit|accent|buy|checkout", re.I)
ON = re.compile(r"(?<!in)active|selected|current|checked|pressed|is-on\b|\.on\b|aria-(current|selected|pressed)|progress|meter|::selection|\bdot\b|marker|legend|swatch", re.I)
DANGER = re.compile(r"danger|error|invalid|delete|remove|destroy|overdue|critical", re.I)
GOOD = re.compile(r"success|\bok\b|done|good|positive|valid(?!ate)|paid|available", re.I)
LOOSE = re.compile(r"dialog|modal|menu|popover|popup|toast|dropdown|tooltip|drawer|sheet|palette", re.I)
SCRIM = re.compile(r"overlay|backdrop|scrim|veil", re.I)
FRAME = re.compile(r"(^|[\s>+~,(.#])(header|footer|aside|nav|main|topbar|sidebar|toolbar)", re.I)
TITLE = re.compile(r"(^|[\s>+~,(])h[1-6](?![\w-])|title|heading|brand|logo|display", re.I)
PROSE = re.compile(r"article|prose|story|reading|excerpt|blockquote|chapter", re.I)
BROAD = re.compile(r"hero|banner|landing|(^|[\s>+~,(.])(section|header|footer|main|aside|nav|card|panel|tile|box|wrap|container|content)(?![\w-])", re.I)
PAGE = re.compile(r"^(:root|html|body)([\[.:][^\s>+~]*)*$", re.I)
CELL = re.compile(r"(^|[\s>+~,(])t[hd](?![\w-])", re.I)
CODE = re.compile(r"(^|[\s>+~,(])(code|pre|kbd|samp|output)(?![\w-])|code|mono|terminal|console|editor|hash|json|log(?![a-z])", re.I)
ICONS = re.compile(r"icon|material|awesome|glyph", re.I)

PATTERNS = {"button": BUTTON, "field": FIELD, "title": TITLE, "cell": CELL}
_KIND = {"button": "button", "input": "field", "select": "field", "textarea": "field", "td": "cell", "th": "cell", **{f"h{n}": "title" for n in range(1, 7)}}

SPACE = re.compile(r"^(padding|margin|gap|row-gap|column-gap|grid-gap)(-(top|right|bottom|left|block|inline)(-(start|end))?)?$")
CORNER = re.compile(r"^border(-(top|bottom|start|end)-(left|right|start|end))?-radius$")
EDGE = re.compile(r"^(border|outline|column-rule)(-(top|right|bottom|left|block|inline)(-(start|end))?)?(-color)?$")


def colour(text: str) -> Optional[Colour]:
    """What a written colour is, or None when it is not one that can be known here."""
    text = text.strip().lower()
    text = _NAMED.get(text, text)
    if text.startswith("#"):
        digits = text[1:]
        if len(digits) in (3, 4):
            digits = "".join(d * 2 for d in digits)
        if len(digits) not in (6, 8):
            return None
        rgb = _rgb("#" + digits[:6])
        return (*rgb, int(digits[6:], 16) / 255 if len(digits) == 8 else 1.0) if rgb else None  # type: ignore[misc]
    found = re.fullmatch(r"(rgba?|hsla?|oklch|oklab)\((.*)\)", text, re.S)
    if not found or "var(" in text:
        return None
    parts = [p for p in re.split(r"[\s,/]+", found.group(2).strip()) if p]
    if len(parts) < 3:
        return None
    try:
        number = lambda p, whole=1.0: float(p[:-1]) / 100 * whole if p.endswith("%") else float(re.sub(r"(deg|none)$", "", p) or 0)  # noqa: E731
        alpha = min(1.0, number(parts[3])) if len(parts) > 3 else 1.0
        if found.group(1).startswith("rgb"):
            return tuple(min(1.0, number(p, 255) / 255) for p in parts[:3]) + (alpha,)  # type: ignore[return-value]
        if found.group(1).startswith("hsl"):
            r, g, b = colorsys.hls_to_rgb(number(parts[0]) / 360 % 1, number(parts[2]), number(parts[1]))
            return (r, g, b, alpha)
        L, x, y = number(parts[0]), number(parts[1], 0.4), number(parts[2], 0.4)
        if found.group(1) == "oklch":
            x, y = x * math.cos(math.radians(y)), x * math.sin(math.radians(y))
        rgb = _rgb(_hex((L, x, y)))
        return (*rgb, alpha) if rgb else None  # type: ignore[misc]
    except ValueError:
        return None


def token(name: str) -> str:
    return f"var(--hoard-{name})"


def kinds(pages: Iterable[str]) -> dict[str, str]:
    """What each class and id is put on, when it is always the same kind of thing."""
    seen: dict[str, set[str]] = {}
    for page in pages:
        for tag, attrs in re.findall(r"<([a-z][a-z0-9]*)\b([^<>]*)", page, re.I):
            tag = tag.lower()
            kind = "button" if re.search(r"""role=["']?button|type=["']?(submit|button)""", attrs) else "" if re.search(r"""type=["']?(checkbox|radio|range|hidden|file|color)""", attrs) else _KIND.get(tag, "")
            for name, value in re.findall(r"""\b(class|id)\s*=\s*["']([^"'{}$]*)["']""", attrs):
                for word in value.split():
                    seen.setdefault(("." if name == "class" else "#") + word, set()).add(kind)
    return {name: next(iter(found)) for name, found in seen.items() if len(found) == 1 and "" not in found}


class Wardrobe:
    """What the sheets of one application say together: its variables, its paper and how big its text is."""

    def __init__(self, sheets: Iterable[str], bridged: Optional[dict[str, str]] = None, scheme: str = "dark", pages: Iterable[str] = ()):
        self.bridged, self.scheme, self.kinds = bridged or {}, scheme, kinds(pages)
        self.vars: dict[str, str] = {}
        self.uses: dict[str, set[str]] = {}
        self.has_main = False
        sheets = list(sheets)
        self.art: set[str] = set()
        paper = size = root = ""
        for selector, prop, value in (d for s in sheets for d in self._all(s)):
            if prop.startswith("--"):
                self.vars.setdefault(prop, value)
            for name in _VAR.findall(value):
                self.uses.setdefault(name, set()).add(prop)
            if self.on(selector, "button") and MAIN.search(selector):
                self.has_main = True
            for part in selector.split(","):
                part = part.strip()
                if not re.fullmatch(r":root|html|body", part, re.I):
                    continue
                if prop in ("background", "background-color") and not (paper and part != "body"):
                    paper = value
                if prop in ("font-size", "font"):
                    if part == "body":
                        size = value
                    else:
                        root = value
        #: the names of what carries a picture or a drawing: the ink on it was chosen for it
        self.art = {name for s in sheets for selector, prop, value in self._all(s) if prop in ("background", "background-image") and (re.search(r"url\((?![\"']?data:image/svg)", value) or self.drawn(value, selector))
                    for part in selector.split(",") for name in re.findall(r"[.#][\w-]+", re.split(r"[\s>+~]+", part.strip())[-1])}
        first = _COLOUR.search(paper)
        self.paper = (self.known(first.group(0)) if first else None) or (1.0, 1.0, 1.0, 1.0)
        self.light = _lab(self.paper[:3])[0]
        self.rem = 16.0
        self.rem = self._size_of(root) or 16.0
        self.body = self.rem
        self.body = self._size_of(size) or self.rem

    def _all(self, css: str, outer: str = "") -> Iterable[tuple[str, str, str]]:
        for s, e in rules(css):
            text = css[s:e]
            if "{" not in text:
                continue
            head = prelude(text)
            if re.match(r"@(font-face|property|(-\w+-)?keyframes|page|import)", head, re.I):
                continue
            body = _body(text)
            if not head.startswith("@"):
                head = _full(outer, head)
            if head.startswith("@"):
                yield from self._all(body, outer) if "{" in body else ((outer, p, v) for _, _, p, v in declarations(body))
                continue
            yield from ((head, p, v) for _, _, p, v in declarations(body))
            if "{" in body:
                yield from self._all(_nested(body), head)

    def on(self, selector: str, kind: str) -> bool:
        """Whether a rule dresses buttons, fields, titles or cells: by how it is written, or by where the pages put that name."""
        if PATTERNS[kind].search(selector):
            return True
        for part in selector.split(","):
            last = re.split(r"[\s>+~]+", re.sub(r":[\w-]+\([^()]*\)|\[[^\]]*\]", "", part).strip())[-1]
            if any(self.kinds.get(name) == kind for name in re.findall(r"[.#][\w-]+", last)):
                return True
        return False

    # ---- values

    def text(self, value: str) -> str:
        """The value with its variables followed."""
        for _ in range(6):
            found = _VAR.search(value)
            if not found:
                break
            whole = re.compile(rf"var\(\s*{re.escape(found.group(1))}\s*(?:,({_IN}))?\)").search(value)
            if not whole:
                break
            known = self.vars.get(found.group(1), whole.group(1) or "")
            if not known or f"var({found.group(1)}" in known.replace(" ", ""):
                break
            value = value.replace(whole.group(0), known)
        return value.strip()

    def known(self, written: str) -> Optional[Colour]:
        return colour(self.text(written))

    def pixels(self, text: str) -> Optional[float]:
        """A length in px. One that depends on the window answers with the biggest it can be."""
        text = self.text(text)
        found = [(float(n), u or "") for n, u in _NUMBER.findall(text)]
        scale = {"px": 1.0, "pt": 4 / 3, "rem": self.rem, "em": self.__dict__.get("body", self.rem), "%": self.__dict__.get("body", self.rem) / 100}
        sizes = [n * scale[u] for n, u in found if u in scale]
        if sizes:
            return max(sizes)
        return 40.0 if any(u in ("vw", "vh", "vmin", "vmax") for _, u in found) else None

    def _size_of(self, value: str) -> Optional[float]:
        if not value:
            return None
        found = _FONT.match(value) if " " in value.strip() else None
        text = found.group(2) if found else value
        return self.pixels(text) if re.search(r"\d", self.text(text)) else None

    def drawn(self, value: str, selector: str) -> bool:
        """Whether a gradient is a drawing (stripes, a grid of a plot, a landscape) or the shade that lets a text be read on a picture."""
        if "gradient(" not in value or "url(" in value or PAGE.match(selector) or BUTTON.search(selector):
            return False
        colours = [c for m in _COLOUR.finditer(value) if (c := colour(m.group(0)))]
        if re.search(r"::?(before|after)", selector):
            return "transparent" in value and any(c[3] > 0.4 and math.hypot(*_lab(c[:3])[1:]) < 0.055 for c in colours)
        return not BROAD.search(selector) and ("repeating-" in value or re.search(r"[\d.]px\s*,\s*transparent\s+[\d.]+px", value) is not None or len({c[:3] for c in colours}) > 2)

    def on_art(self, selector: str) -> bool:
        return bool(self.art) and any(name in self.art for name in re.findall(r"[.#][\w-]+", selector))

    # ---- what each colour is for

    def _shade(self, c: Colour) -> tuple[float, bool]:
        """(how far it is from the paper, whether it has a colour of its own)"""
        L, a, b = _lab(c[:3])
        return abs(L - self.light), math.hypot(a, b) > 0.055

    def surface(self, c: Colour, selector: str) -> str:
        away, vivid = self._shade(c)
        button, hover = self.on(selector, "button"), ":hover" in selector
        if c[3] < 0.02:
            return "transparent"
        if SCRIM.search(selector):
            return token("velo")
        if self.on(selector, "field") and not button and not ON.search(selector):
            return token("campo")
        if PAGE.match(selector.split(",")[0].strip()):
            return token("base")
        if vivid or (button and away > 0.4):
            if DANGER.search(selector):
                return token("peligro" if button and c[3] > 0.5 else "peligro-velo")
            if c[3] < 0.5 or (vivid and away < 0.13):
                return token("acento-velo" if ON.search(selector) else "pasar")
            if button and self.has_main and not MAIN.search(selector) and not ON.search(selector):
                return token("tecla-alta" if hover else "tecla")
            if button or ON.search(selector):
                return token("acento-alto" if hover else "acento")
            return token("alza")
        if button:
            return token("tecla-alta" if hover else "tecla")
        if hover or c[3] < 0.5:
            return token("elegido" if ON.search(selector) else "pasar")
        if ON.search(selector):
            return token("elegido")
        return token("pozo" if away > 0.4 else "base" if away < 0.012 else "alza")

    def ink(self, c: Colour, selector: str, on_accent: bool = False) -> str:
        if on_accent:
            return token("sobre-acento")
        away, vivid = self._shade(c)
        if vivid:
            if DANGER.search(selector):
                return token("peligro-tinta")
            if GOOD.search(selector):
                return token("bien")
            if ON.search(selector):
                return token("acento-tinta")
            return token("tinta" if self.on(selector, "title") or away > 0.5 or re.search(r"(^|[\s>+~,(])a(?![\w-])", selector) else "tinta-2")
        if away < 0.2 or away > 0.55 or self.on(selector, "title"):
            return token("tinta")
        return token("tinta-2" if away > 0.36 else "tinta-3")

    def line(self, c: Colour, selector: str) -> str:
        if c[3] < 0.02:
            return "transparent"
        if DANGER.search(selector):
            return token("peligro")
        if ":focus" in selector or (ON.search(selector) and self._shade(c)[1]):
            return token("acento")
        if self.on(selector, "button"):
            return token("borde")
        return token("linea" if self.on(selector, "field") or FRAME.search(selector) else "linea-suave")

    def variable(self, name: str, c: Colour) -> str:
        """The one job of a colour variable, for whoever still reads it (a script, a style on the element)."""
        if name in self.bridged:
            return self.bridged[name]
        away, vivid = self._shade(c)
        if re.search(r"on-(primary|accent|brand)|(primary|accent|brand)-(ink|fg|text|contrast|foreground)", name):
            return token("sobre-acento")
        if re.search(r"danger|error|critical", name):
            return token("peligro")
        if re.search(r"line|border|rule|divider|stroke|hair|edge", name):
            return token("linea-suave")
        if vivid:
            return token("acento")
        if re.search(r"muted|subtle|secondary|soft-(ink|text)|dim", name) and away > 0.25:
            return token("tinta-2")
        return token("tinta" if away > 0.55 else "tinta-2" if away > 0.3 else "base" if away < 0.012 else "alza")

    # ---- one declaration

    def paint(self, value: str, job: Any) -> str:
        """Each colour of a value, by the job it has there. A variable that already gives that answer keeps its name."""
        def one(found: re.Match[str]) -> str:
            written = found.group(0)
            if "--hoard-" in written:
                return written
            if written.lower().startswith("color-mix"):
                mixed = next((self.known(m.group(0)) for m in _COLOUR.finditer(written[10:]) if self.known(m.group(0))), None)
                return job((*mixed[:3], 0.3)) if mixed else written
            c = self.known(written)
            if c is None:
                return written
            wanted = job(c)
            name = _VAR.match(written)
            return written if name and self.variable(name.group(1), c) == wanted else wanted
        return _COLOUR.sub(one, value)

    def size(self, text: str, selector: str = "") -> str:
        if "--hoard-" in text or not re.search(r"\d|var\(", text):
            return text
        name = re.fullmatch(r"var\(\s*(--[\w-]+)\s*\)", text.strip())
        if name and name.group(1) in self.vars:
            return text                                                          # its definition carries the size
        px = self.pixels(text)
        if not px:
            return text
        ratio = px / self.body
        return token("f4" if ratio >= 1.6 else "f3" if ratio >= 1.12 else "f2" if ratio >= 0.92 else "f1" if ratio >= 0.8 else "f0")

    def family(self, text: str, selector: str = "") -> str:
        whole = self.text(text)
        if "--hoard-" in text or text.lower() in ("inherit", "initial", "unset") or ICONS.search(whole) or (text.startswith("var(") and not re.search(r"serif|mono|[\"',]", whole)):
            return text
        if re.search(r"mono|courier|consol|menlo", whole, re.I):
            return token("mono" if not selector or CODE.search(selector) else "sans")
        plain = re.sub(r"sans-serif", "", whole, flags=re.I)
        serif = re.search(r"serif|georgia|times|garamond|palatino|baskerville|charter|playfair|fraunces|lora|didot", plain, re.I)
        if self.on(selector, "title"):
            return token("display")
        return token("serif" if serif and PROSE.search(selector) else "sans")

    def radius(self, value: str, selector: str, body: dict[str, str]) -> str:
        same = body.get("width") and body.get("width") in (body.get("height"), body.get("min-height"))
        if same and re.search(r"50%|\d{3,}px", self.text(value)) or "--hoard-" in value:
            return value
        most = max([self.pixels(p) or 0 for p in value.split("/")[0].split()] or [0])
        if "%" in value:
            most = 99
        if re.search(r"(^|\s)0(\s|$)", value) and most:                         # some corners straight on purpose: keep which
            return re.sub(r"[\d.]+(px|rem|em|%)", token("r3"), value)
        if not most:
            return value
        control = self.on(selector, "button") or self.on(selector, "field")
        return token("r1" if most <= 3 else "r2" if control or most <= 8 else "r4" if LOOSE.search(selector) else "r3")

    def space(self, value: str, selector: str, prop: str) -> str:
        if "--hoard-" in value:
            return value
        if prop == "padding" and self.on(selector, "button") and re.search(r"\d", value) and not re.fullmatch(r"0(px)?", value):
            return "4px 14px"
        if prop == "padding" and self.on(selector, "cell") and "0" != value:
            return "6px 8px"

        def one(found: re.Match[str]) -> str:
            text = found.group(0)
            if "%" in text or text.startswith(("var", "calc", "-")):
                return text
            px = self.pixels(text) or 0
            return text if px <= 24 else "24px"
        return re.sub(rf"(?:clamp|min|max|calc|var)\({_IN}\)|-?\d*\.?\d+(?:px|rem|em|vw|vh|%)", one, value)

    def definition(self, name: str, value: str) -> str:
        if name in self.bridged or "--hoard-" in value:
            return value
        c = colour(value)
        uses = self.uses.get(name, set())
        if c:
            return self.variable(name, c)
        if uses & {"box-shadow", "filter"} and re.search(r"\dpx", value):
            return "none"
        if uses & {"font-family", "font"} and re.search(r"serif|mono|[\"']", value):
            return self.family(value, "")
        if "font-size" in uses and re.search(r"\d", value):
            return self.size(value)
        if any(CORNER.match(u) for u in uses) and re.fullmatch(r"[\d.]+(px|rem|em)", value):
            return self.radius(value, "", {})
        if uses and all(SPACE.match(u) for u in uses) and re.search(r"\d", value) and "var(" not in value:
            return self.space(value, "", "gap")
        return self.paint(value, lambda found: self.variable(name, found)) if "gradient" in value else value

    def declare(self, selector: str, body: dict[str, str], prop: str, value: str) -> Optional[str]:
        """The value the theme gives to this declaration; None takes it away."""
        clipped = "text" in (body.get("background-clip", ""), body.get("-webkit-background-clip", ""))
        if prop.startswith("--"):
            return self.definition(prop, value)
        if prop in ("background", "background-color", "background-image"):
            if clipped:
                return "none" if prop != "background-color" else "transparent"
            if "gradient(" in value or (value.startswith("var(") and "gradient(" in self.text(value)):
                if "url(" in value or "mask" in prop or self.drawn(value, selector):
                    return value
                inside = [c for m in _COLOUR.finditer(self.text(value)) if (c := self.known(m.group(0))) and c[3] > 0.1]
                if prop == "background-image" or not inside or re.search(r"\b1px\b", value):
                    return "none" if prop == "background-image" else token("base") if PAGE.match(selector) else "none"
                strong = next((c for c in inside if self._shade(c)[1] and c[3] > 0.5), inside[0])
                return self.surface(strong, selector)
            return value if "url(" in value else self.paint(value, lambda c: self.surface(c, selector))
        if prop in ("color", "-webkit-text-fill-color", "caret-color"):
            if clipped:
                return token("tinta") if prop == "color" else "currentcolor"
            if self.on_art(selector) and "--hoard-" not in value and self.known(value) and not self.on(selector, "button"):
                return self.text(value)                                          # its own ink, whatever the theme makes of the variable
            return self.paint(value, lambda c: self.ink(c, selector, self.lit(selector, body)))
        if prop == "accent-color":
            return token("acento")
        if CORNER.match(prop):
            return self.radius(value, selector, body)
        if EDGE.match(prop):
            stripe = re.search(r"(^|\s)([3-9]|\d\d)px", value) and re.search(r"-(left|right|inline)", prop)
            value = re.sub(r"(^|\s)([3-9]|\d\d)px", r"\g<1>1px", value) if stripe else value
            return self.paint(value, lambda c: token("acento") if prop.startswith("outline") else self.line(c, selector))
        if prop == "text-shadow":
            return "none"
        if prop == "box-shadow":
            if value in ("none", "inherit") or "--hoard-" in value:
                return value
            if LOOSE.search(selector) or body.get("position") in ("fixed", "absolute"):
                return token("s3")
            return self.paint(value, lambda c: self.line(c, selector)) if "inset" in value and "," not in _COLOUR.sub("", value) else "none"
        if prop == "font":
            found = _FONT.match(value)
            if not found:
                return value
            title = self.on(selector, "title")
            before = re.sub(r"\b(\d{3}|bold|bolder|lighter|normal)\b", lambda m: _weight(m.group(0)), found.group(1))
            if title:                                                            # titles share one weight, that of the display serif
                before = "700 "
            high = _high(found.group(3) or "", title)
            return f"{before}{self.size(found.group(2), selector)}{'/' + high if high else ''} {self.family(found.group(4), selector)}"
        if prop == "font-size":
            return value if PAGE.match(selector) and not re.search(r"\bbody\b", selector) else self.size(value, selector)
        if prop == "font-family":
            return self.family(value, selector)
        if prop == "font-weight":
            return "700" if re.search(r"(^|[\s>+~,(])h[1-6](?![\w-])", selector) and re.fullmatch(r"\d{3}|normal|lighter|bold(er)?", value) else _weight(value)
        if prop == "font-style" and self.on(selector, "title"):
            return "normal"
        if prop == "line-height":
            return _high(value, self.on(selector, "title")) or value
        if prop == "letter-spacing":
            return "normal" if re.search(r"[1-9]", self.text(value)) else value
        if prop == "text-transform":
            return "none" if value in ("uppercase", "capitalize") else value
        if prop in ("font-variant", "font-variant-caps") and "caps" in value:
            return "normal"
        if SPACE.match(prop):
            return self.space(value, selector, prop)
        if prop in ("height", "min-height") and (self.on(selector, "button") or self.on(selector, "field")) and "textarea" not in selector and "check" not in selector:
            px = self.pixels(value) if re.search(r"\d", value) else None
            return token("alto") if px and 28 < px <= 72 and not body.get("width") == value else value
        if prop == "transform" and ":hover" in selector and re.search(r"translate|scale", value):
            return None
        return value

    def lit(self, selector: str, body: dict[str, str]) -> bool:
        """Whether this rule paints its own surface with the accent."""
        value = body.get("background-color") or body.get("background") or ""
        if not value or "url(" in value:
            return False
        new = self.declare(selector, {}, "background", value) or ""
        return re.search(r"--hoard-(acento(-alto)?|peligro)\)", new if "--hoard-" in new else self._answers(new)) is not None

    def _answers(self, value: str) -> str:
        name = re.fullmatch(r"var\(\s*(--[\w-]+)\s*\)", value.strip())
        c = self.known(value) if name else None
        return self.variable(name.group(1), c) if name and c else ""

    # ---- a sheet

    def wear(self, css: str, outer: str = "") -> str:
        out = []
        for s, e in rules(css):
            text = css[s:e]
            head = prelude(text)
            if "{" not in text or re.match(r"@(font-face|property|(-\w+-)?keyframes|page|import)", head, re.I):
                out.append(text)
                continue
            start, close = _edges(text)
            body = text[start:close]
            if head.startswith("@"):
                body = self.wear(body, outer) if "{" in body else self._rule(outer, body)
            else:
                body = self._rule(_full(outer, head), body)
            out.append(text[:start] + body + text[close:])
        return "".join(out)

    def _rule(self, selector: str, body: str) -> str:
        found = declarations(body)
        said = {p: re.sub(r"\s*!important$", "", v) for _, _, p, v in found}
        lit = self.lit(selector, said)
        for s, e, prop, value in reversed(found):
            plain = re.sub(r"\s*!important$", "", value)
            new = self.declare(selector, said, prop, plain)
            if new == plain:
                continue
            text = body[s:e]
            tail = ";" if text.endswith(";") else ""
            gap = " " if re.match(r"[\w-]+\s*:\s", text) else ""
            body = body[:s] + ("" if new is None else f"{prop}:{gap}{new}{value[len(plain):]}{tail}") + body[e:]
        if lit and "color" not in said:
            end = len(body.rstrip())
            body = body[:end] + ("" if not body.strip() or body[:end].endswith((";", "}")) else ";") + f"color:{token('sobre-acento')}" + body[end:]
        return self._nested_rules(selector, body) if "{" in body else body

    def _nested_rules(self, selector: str, body: str) -> str:
        out, at = [], 0
        for found in re.finditer(r"(?:^|(?<=[;{}]))\s*[^;{}]+\{", body):
            if found.start() < at:
                continue
            depth, i = 0, found.end() - 1
            while i < len(body):
                depth += {"{": 1, "}": -1}.get(body[i], 0)
                i += 1
                if not depth:
                    break
            out += [body[at:found.start()], self.wear(body[found.start():i], selector)]
            at = i
        return "".join(out) + body[at:]


_FONT = re.compile(rf"^\s*((?:(?:italic|oblique|normal|small-caps|bold|bolder|lighter|\d{{3}})\s+)*)((?:clamp|min|max|calc|var)\({_IN}\)|[\d.]+(?:px|rem|em|pt|%|vw)|(?:x+-)?(?:small|large)|medium)(?:\s*/\s*([\w.%-]+|(?:var|calc)\({_IN}\)))?\s+(.+)$", re.S)


def _full(outer: str, head: str) -> str:
    """The selector of a rule written inside another."""
    return head if not outer else head.replace("&", outer) if "&" in head else f"{outer} {head}"


def _weight(value: str) -> str:
    if value in ("bold", "bolder"):
        return "600"
    if re.fullmatch(r"\d{3}", value):
        return "600" if int(value) >= 600 else "400" if int(value) < 400 else value
    return value


def _high(value: str, title: bool) -> str:
    if not value or value.startswith(("var", "calc")) or value in ("normal", "inherit"):
        return value
    if re.fullmatch(r"[\d.]+", value):
        return value if 1.25 <= float(value) <= 1.6 or float(value) == 0 else "1.3" if title or float(value) < 1.25 else "1.5"
    return "1.3" if title else "1.45"


def _edges(text: str) -> tuple[int, int]:
    clean = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), text, flags=re.S)
    return clean.index("{") + 1, max(text.rfind("}"), clean.index("{") + 1)


def _body(text: str) -> str:
    start, close = _edges(text)
    return text[start:close]


def _nested(body: str) -> str:
    """Only the rules written inside another one."""
    return "".join(m.group(0) for m in re.finditer(r"(?:^|(?<=[;{}]))\s*[^;{}]+\{[^{}]*\}", body))


STYLE = re.compile(r"(<style\b[^>]*>)(.*?)(</style\s*>)", re.I | re.S)


def wear(files: dict[str, str], bridged: Optional[dict[str, str]] = None, scheme: str = "dark") -> dict[str, str]:
    """The stylesheets of these files, and the ones inside their pages, with the values of the theme. Only what changes."""
    sheets = {n: t for n, t in files.items() if n.endswith(".css") and "/hoard-" not in "/" + n}
    pages = {n: t for n, t in files.items() if n.endswith(".html") and "<style" in t.lower()}
    room = Wardrobe([*sheets.values(), *(m.group(2) for t in pages.values() for m in STYLE.finditer(t))], bridged, scheme, [t for n, t in files.items() if n.endswith((".html", ".js")) and "/hoard-" not in "/" + n])
    out = {n: room.wear(t) for n, t in sheets.items()}
    out.update({n: STYLE.sub(lambda m: m.group(1) + room.wear(m.group(2)) + m.group(3), t) for n, t in pages.items()})
    return {n: t for n, t in out.items() if t != files[n]}

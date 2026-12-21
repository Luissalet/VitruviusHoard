"""Scope, prune and recolour the CSS of a library block so it can live inside somebody else's page.

A library block arrives with a whole framework sheet written for a page of its own. `portable_css` keeps the rules the
fragment can use, binds them to the block with `@scope`, turns page breakpoints into container ones (a block answers to
the room it was dropped in) and, on request, expresses its colours through the project's paper, ink and accent."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import tinycss2

# Document-level layout that belonged to the demonstration page, not to the block.
_PAGE_BOX = re.compile(
    r"(min-|max-)?(height|width|block-size|inline-size)$|overflow|position$|display$|grid|place-|align-|justify-|flex|"
    r"gap$|margin|padding|inset|top$|left$|right$|bottom$|scroll-|container|-webkit-tap")
# Filling the window made sense when the block was the whole page.
_VIEWPORT_HEIGHT = re.compile(r"(?<![\w.])(?:[6-9]\d|1\d\d)(?:\.\d+)?[sdl]?v(?:h|b)\b")
_WORD = re.compile(r"[A-Za-z_][\w-]*")
_VARIABLE = re.compile(r"--[\w-]+")
_WIDTH_QUERY = re.compile(
    r"\(\s*(?:(?:min|max)-width\s*:[^()]+|width\s*[<>]=?[^()]+|[\d.]+(?:px|rem|em)\s*[<>]=?\s*width(?:\s*[<>]=?[^()]+)?)\)")
_STATUS_HUES = ((15, 42), (42, 112), (125, 168))    # red, amber to yellow, green: they say something on their own
_ACCENT_NAMES = re.compile(r"--[\w-]*(brand|primary|accent)")
# Replaced elements and drawings take their size and paint from attributes, which a reset would erase.
_KEEPS_ATTRIBUTES = frozenset("img video audio canvas iframe picture source object embed svg path g circle rect line polyline "
                              "polygon ellipse text tspan defs use stop lineargradient radialgradient clippath mask pattern "
                              "symbol title desc filter feimage script style main html body br wbr".split())
_STATUS_NAMES = re.compile(r"--[\w-]*(red|orange|amber|yellow|lime|green|emerald|danger|warning|success|error)[\w-]*$")
_STATE_ATTRS = re.compile(r"aria-|data-|(hidden|open|disabled|checked|selected|popover|inert|readonly|required|multiple)$")
_CONTROL_PSEUDO = (
    (re.compile(r"::?-?[\w-]*(datetime|date-and-time|calendar-picker|spin-button|search|file-(selector|upload)|clear-button)"), {"input"}),
    (re.compile(r"::?-?[\w-]*(placeholder|autofill)"), {"input", "textarea"}),
    (re.compile(r"::?-?[\w-]*(progress|meter)"), {"progress", "meter"}),
    (re.compile(r"::?-?[\w-]*(slider|range)"), {"input"}),
    (re.compile(r"::?-?[\w-]*(details-marker|marker)"), {"summary", "li"}),
    (re.compile(r"::backdrop"), {"dialog"}),
    (re.compile(r"::?-moz-(focus-inner|ui-invalid)"), {"button", "input", "select", "textarea"}),
)
_NO_RECOLOUR = re.compile(r"shadow|filter|mask|^content$|^src$|font-family")


@dataclass
class Uses:
    """What the fragment contains, plus the names its scripts could add later."""
    tags: set = field(default_factory=set)
    classes: set = field(default_factory=set)
    ids: set = field(default_factory=set)
    words: set = field(default_factory=set)
    attrs: dict = field(default_factory=dict)       # attribute name -> values present
    root_classes: set = field(default_factory=set)
    root_attrs: dict = field(default_factory=dict)
    root_layout: bool = False                       # the page's body arranged the fragment itself (a row of buttons)
    # Outer elements of the original page, outermost first: (tag, classes, id)
    ancestors: list = field(default_factory=list)


def _split(tokens, separator=","):
    parts, current = [], []
    for token in tokens:
        if token.type == "literal" and token.value == separator:
            parts.append(current)
            current = []
        else:
            current.append(token)
    parts.append(current)
    return parts


def _trim(tokens):
    tokens = [t for t in tokens if t.type != "comment"]
    while tokens and tokens[0].type == "whitespace":
        tokens = tokens[1:]
    while tokens and tokens[-1].type == "whitespace":
        tokens = tokens[:-1]
    return tokens


def _compounds(tokens):
    """[(combinator before it, tokens)], or None for a nesting selector."""
    result, current, combinator = [], [], ""
    for token in _trim(tokens):
        if token.type == "whitespace" or (token.type == "literal" and token.value in ">+~"):
            if current:
                result.append((combinator, current))
                current, combinator = [], " "
            if token.type == "literal":
                combinator = token.value
            continue
        current.append(token)
    if current:
        result.append((combinator, current))
    return result


@dataclass
class _Compound:
    combinator: str
    type: str | None
    classes: list
    ids: list
    attrs: list
    page: bool          # html, body, :root or :host
    rest: list          # spelled simple selectors, without the type
    usable: bool = True
    pseudo_only: bool = False
    names_root: bool = False        # :is(.page-class, …), where the block's own root is one of the choices


def _attribute_matches(block, attrs):
    tokens = [t for t in block.content if t.type not in {"whitespace", "comment"}]
    if not tokens or tokens[0].type != "ident":
        return False
    name = tokens[0].value.lower()
    if name not in attrs:
        return False
    if len(tokens) == 1:
        return True
    value = getattr(tokens[-1], "value", "")
    operator = "".join(getattr(t, "value", "") for t in tokens[1:-1])
    actual = attrs[name] or ""
    return {"=": actual == value, "~=": value in actual.split(), "*=": value in actual,
            "^=": actual.startswith(value), "$=": actual.endswith(value)}.get(operator, True)


class _Selectors:
    def __init__(self, uses):
        self.uses = uses

    def _analyse(self, combinator, tokens):
        uses = self.uses
        result = _Compound(combinator, None, [], [], [], False, [])
        index = 0
        while index < len(tokens):
            token = tokens[index]
            following = tokens[index + 1] if index + 1 < len(tokens) else None
            if token.type == "ident" and index == 0 or token.type == "literal" and token.value == "*":
                name = token.value.lower()
                if name in {"html", "body"}:
                    result.page = True
                else:
                    result.type = name
            elif token.type == "literal" and token.value == "." and following is not None and following.type == "ident":
                result.classes.append(following.value)
                result.rest.append("." + following.serialize())
                index += 1
            elif token.type == "hash":
                result.ids.append(token.value)
                result.rest.append(token.serialize())
            elif token.type == "[] block":
                result.attrs.append(token)
                result.rest.append(token.serialize())
            elif token.type == "literal" and token.value == ":":
                colons = ":"
                if following is not None and following.type == "literal" and following.value == ":":
                    colons, index = "::", index + 1
                    following = tokens[index + 1] if index + 1 < len(tokens) else None
                if following is None:
                    result.usable = False
                    break
                index += 1
                if following.type == "ident" and colons == ":" and following.value.lower() in {"root", "host"}:
                    result.page = True
                elif following.type == "function" and following.lower_name == "host":
                    result.page = True
                elif following.type == "function":
                    spelled = self._function(following)
                    if following.lower_name in {"is", "where"} and self._names_root(following):
                        result.names_root = True
                    if spelled is None:
                        result.usable = False
                    else:
                        result.rest.append(colons + spelled)
                else:
                    spelled = colons + following.serialize()
                    if any(test.match(spelled) and not tags & uses.tags for test, tags in _CONTROL_PSEUDO):
                        result.usable = False
                    result.rest.append(spelled)
            elif token.type == "literal" and token.value == "&":
                result.rest.insert(0, "&")
            else:
                result.rest.append(token.serialize())
            index += 1
        if result.type == "main":
            result.type = None
            result.rest.insert(0, "[data-block-main]")
        elif result.type not in {None, "*"} and result.type not in uses.tags:
            result.usable = False
        known = uses.root_classes if result.page else uses.classes
        if any(name not in known and name not in uses.words for name in result.classes):
            result.usable = False
        if not result.page and any(name not in uses.ids for name in result.ids):
            result.usable = False
        if not result.page and any(not self._attribute_possible(attr) for attr in result.attrs):
            result.usable = False
        if result.page and any(not _attribute_matches(attr, uses.root_attrs) for attr in result.attrs):
            result.usable = False
        result.pseudo_only = result.usable and (result.type == "*" or bool(result.rest)) and result.type in {None, "*"} and all(
            part in {":before", ":after", "::before", "::after"} for part in result.rest)
        return result

    def _names_root(self, token):
        for part in _split(token.arguments):
            words = [t for t in _trim(part)]
            if (len(words) == 2 and words[0].type == "literal" and words[0].value == "." and words[1].type == "ident"
                    and words[1].value in self.uses.root_classes):
                return True
        return False

    def _attribute_possible(self, block):
        tokens = [t for t in block.content if t.type not in {"whitespace", "comment"}]
        name = tokens[0].value.lower() if tokens and tokens[0].type == "ident" else ""
        values = self.uses.attrs.get(name)
        if values is None:
            return bool(_STATE_ATTRS.match(name)) and (name in self.uses.words or not name.startswith("data-")
                                                       or any(name[5:].replace("-", "") == w.lower() for w in self.uses.words))
        return any(_attribute_matches(block, {name: value}) for value in values) or (
            name not in {"type", "class"} and bool(_STATE_ATTRS.match(name)))

    def _function(self, token):
        name = token.lower_name
        if name in {"is", "where", "matches", "-webkit-any", "-moz-any"}:
            kept = [spelled for part in _split(token.arguments) for spelled in self.spell(part, nested=True)]
            return f"{token.name}({','.join(kept)})" if kept else None
        if name in {"not", "has"}:
            text = re.sub(r"(?<![\w.#-])main(?![\w-])", "[data-block-main]", tinycss2.serialize(token.arguments))
            return f"{token.name}({text})"
        return token.serialize()

    def _outside(self, compound, position):
        """Index of the next ancestor of the original page this compound can stand for, or None."""
        for index in range(position, len(self.uses.ancestors)):
            tag, classes, identifier = self.uses.ancestors[index]
            if compound.type not in {None, "*", tag} or any(c not in classes for c in compound.classes):
                continue
            if any(i != identifier for i in compound.ids):
                continue
            return index + 1
        return None

    @staticmethod
    def _join(compounds):
        text = ""
        for index, item in enumerate(compounds):
            body = ("" if item.type is None else item.type) + "".join(item.rest)
            if item.type == "*" and item.rest:
                body = "".join(item.rest)
            lead = item.combinator if index or item.combinator in {">", "+", "~"} else ""
            text += lead + (body or "*")
        return text

    def spell(self, tokens, nested=False):
        compounds = [self._analyse(*item) for item in _compounds(tokens)]
        if not compounds:
            return []
        page = []
        while compounds and compounds[0].page:
            page.append(compounds.pop(0))
        if any(item.page for item in compounds) or any(not item.usable for item in page):
            return []
        if page:
            rest = "".join(part for item in page for part in item.rest)
            root = (":scope" if len(page) == 1 and not page[0].classes and not page[0].attrs else ":where(:scope)") + rest
            if nested:
                root = ":scope" + rest
            if not compounds:
                return [root]
            if all(item.usable for item in compounds):
                lead = "" if compounds[0].combinator in {">", "+", "~"} else " "
                return [root + lead + self._join(compounds)]
            return []
        result = []
        usable = all(item.usable for item in compounds)
        if usable:
            weightless = not nested and all(item.type in {None, "*"} and all(part.startswith(":where(") for part in item.rest)
                                            for item in compounds)
            # A framework's `*` reset has to outweigh the ground laid under it, and the host's own tag rules.
            result.append(self._join(compounds) + (":not(_)" if weightless else ""))
        first = compounds[0]
        if not nested and all(item.usable for item in compounds[1:]):
            # A bare selector never reaches the block's own root, which stands for the page it came from.
            on_root = (first.pseudo_only and len(compounds) == 1) or (
                first.names_root and first.type is None and not first.classes + first.attrs + first.ids) or (
                first.type is None and first.classes + first.attrs and not first.ids
                and all(name in self.uses.root_classes for name in first.classes)
                and all(_attribute_matches(attr, self.uses.root_attrs) for attr in first.attrs))
            if on_root:
                body = "" if first.names_root else "".join(first.rest)
                rest = self._join(compounds[1:]) if len(compounds) > 1 else ""
                lead = " " if len(compounds) > 1 and compounds[1].combinator == " " else ""
                result.append(":where(:scope)" + body + lead + rest)
        if result:
            return result
        # Rules that needed an outer element of the page a piece was cut from.
        position = 0
        for cut, item in enumerate(compounds[:-1], 1):
            position = self._outside(item, position) if self.uses.ancestors else None
            if position is None:
                return result
            tail = compounds[cut:]
            if all(other.usable for other in tail):
                if tail[0].combinator in {"+", "~"}:
                    return result
                lead = ":scope" + (">" if tail[0].combinator == ">" else " ")
                tail[0].combinator = ""
                result.append(lead + self._join(tail))
                return result
        return result


# ----------------------------------------------------------------- colours

def _linear(value):
    return value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4


def _oklch(r, g, b):
    r, g, b = (_linear(max(0.0, min(1.0, v))) for v in (r, g, b))
    l = (.4122214708 * r + .5363325363 * g + .0514459929 * b) ** (1 / 3)
    m = (.2119034982 * r + .6806995451 * g + .1073969566 * b) ** (1 / 3)
    s = (.0883024619 * r + .2817188376 * g + .6299787005 * b) ** (1 / 3)
    light = .2104542553 * l + .7936177850 * m - .0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + .4505937099 * s
    c = .0259040371 * l + .7827717662 * m - .8086757660 * s
    return light, math.hypot(a, c), math.degrees(math.atan2(c, a)) % 360


def _number(token, percent=1.0):
    if token.type == "number":
        return token.value
    if token.type == "percentage":
        return token.value / 100 * percent
    if token.type == "dimension" and token.lower_unit in {"deg", "turn", "rad"}:
        return token.value * {"deg": 1, "turn": 360, "rad": 180 / math.pi}[token.lower_unit]
    if token.type == "ident" and token.lower_value == "none":
        return 0.0
    return None


def colour(token):
    """(lightness, chroma, hue, alpha) of a literal colour token, or None."""
    if token.type == "hash":
        text = token.value
        if not re.fullmatch(r"[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8}", text):
            return None
        if len(text) < 6:
            text = "".join(c * 2 for c in text)
        parts = [int(text[i:i + 2], 16) / 255 for i in range(0, len(text), 2)]
        return (*_oklch(*parts[:3]), parts[3] if len(parts) > 3 else 1.0)
    if token.type == "ident" and token.lower_value in {"white", "black"}:
        return (1.0 if token.lower_value == "white" else 0.0, 0.0, 0.0, 1.0)
    if token.type != "function" or token.lower_name not in {"rgb", "rgba", "hsl", "hsla", "oklch", "oklab"}:
        return None
    arguments = [t for t in token.arguments if t.type not in {"whitespace", "comment"}
                 and not (t.type == "literal" and t.value in ",/")]
    if not 3 <= len(arguments) <= 4:
        return None
    alpha = _number(arguments[3]) if len(arguments) == 4 else 1.0
    name = token.lower_name.rstrip("a") if token.lower_name != "oklab" else "oklab"
    if name == "rgb":
        values = [_number(t, 255) for t in arguments[:3]]
        if None in values or alpha is None:
            return None
        return (*_oklch(*(v / 255 for v in values)), alpha)
    values = [_number(arguments[0]), _number(arguments[1], .4 if name.startswith("okl") else 1),
              _number(arguments[2], .4 if name == "oklab" else 1)]
    if None in values or alpha is None:
        return None
    if name == "oklch":
        return (*values, alpha)
    if name == "oklab":
        return (values[0], math.hypot(*values[1:]), math.degrees(math.atan2(values[2], values[1])) % 360, alpha)
    hue, saturation, light = values[0] % 360, values[1], values[2]
    chroma = (1 - abs(2 * light - 1)) * saturation
    second = chroma * (1 - abs((hue / 60) % 2 - 1))
    base = light - chroma / 2
    r, g, b = [(chroma, second, 0), (second, chroma, 0), (0, chroma, second),
               (0, second, chroma), (second, 0, chroma), (chroma, 0, second)][int(hue // 60) % 6]
    return (*_oklch(r + base, g + base, b + base), alpha)


def _chromatic(light, chroma):
    return chroma > (.015 if light > .9 else .035 if light > .8 else .06)


def _status(hue):
    return any(low <= hue <= high for low, high in _STATUS_HUES)


PAPER, INK, ACCENT = "--block-paper", "--block-ink", "--block-accent"


class Palette:
    """Spell the block's literal colours as mixes of the project's three, keeping each original as the fallback."""

    def __init__(self, keep_status=True):
        self.keep_status = keep_status

    def spell(self, token, name=""):
        parsed = colour(token)
        if parsed is None:
            return None
        light, chroma, hue, alpha = parsed
        original = token.serialize()
        if alpha <= 0:
            return None
        if _chromatic(light, chroma):
            if self.keep_status and not _ACCENT_NAMES.match(name) and (
                    _STATUS_NAMES.search(name) or (not name.startswith("--color-") and _status(hue))):
                return self._status(original, light, chroma, hue) if alpha >= .995 else None
            mixed = self._accent(light)
        else:
            if alpha < .95 and light < .25:
                return None         # a veil or a shadow, not a surface
            mixed = self._neutral(light)
        return mixed if alpha >= .995 else f"color-mix(in oklab,{mixed} {round(alpha * 100, 1):g}%,transparent)"

    @staticmethod
    def _status(original, light, chroma, hue):
        """Red stays red; on a dark page its tints turn deep and its inks turn pale."""
        if light > .75:
            return f"light-dark({original},oklch({'.45 .1' if chroma > .12 else '.33 .07'} {hue:.0f}))"
        if light < .55:
            return f"light-dark({original},oklch(.85 .12 {hue:.0f}))"
        return None

    @staticmethod
    def _neutral(light):
        share = round(100 * max(0.0, min(1.0, (1 - light) / .8)))
        if share <= 1:
            return f"var({PAPER},#fff)"
        if share >= 97:
            return f"var({INK},#111827)"
        return f"color-mix(in oklab,var({INK},#111827) {share}%,var({PAPER},#fff))"

    @staticmethod
    def _accent(light):
        accent = f"var({ACCENT},#4f46e5)"
        if .46 <= light <= .62:
            return accent
        if light > .62:
            share = round(100 * min(.94, (light - .55) / .45))
            return f"color-mix(in oklab,var({PAPER},#fff) {share}%,{accent})"
        share = round(100 * min(.8, (.54 - light) / .4))
        return f"color-mix(in oklab,var({INK},#111827) {share}%,{accent})"


def _spell(tokens, name, palette, rem=1.0):
    result = []
    for token in tokens:
        if token.type == "function" and token.lower_name != "url":
            spelled = palette and palette.spell(token, name)
            if palette and token.lower_name == "color-mix":
                # Between a warm paper and an accent, polar spaces wander through hues that belong to neither.
                arguments = [t for t in token.arguments if t.type != "comment"]
                comma = next((i for i, t in enumerate(arguments) if t.type == "literal" and t.value == ","), None)
                if comma:
                    result.append("color-mix(in oklab" + _spell(arguments[comma:], name, palette, rem) + ")")
                    continue
            if spelled:
                result.append(spelled)
            else:
                result.append(token.name + "(" + _spell(token.arguments, name, palette, rem) + ")")
        elif token.type in {"hash", "ident"}:
            result.append(palette and palette.spell(token, name) or token.serialize())
        elif token.type == "() block":
            result.append("(" + _spell(token.content, name, palette, rem) + ")")
        elif token.type == "dimension" and token.lower_unit == "rem" and rem != 1.0:
            result.append(f"{round(token.value * rem, 4):g}rem")
        else:
            result.append(token.serialize())
    return "".join(result)


def drawn_ink(value):
    """A drawing's dark fill, spelled so that it stays visible on a dark page; None when it needs no help."""
    tokens = _trim(tinycss2.parse_component_value_list(value))
    parsed = colour(tokens[0]) if len(tokens) == 1 else None
    if parsed is None or parsed[0] > .42 or parsed[3] < .95:
        return None
    return f"light-dark({value.strip()},color-mix(in oklab,var({INK},#111827) 88%,{value.strip()}))"


def recolour_declarations(text, palette):
    """A `style` attribute with the project's colours."""
    chunks = []
    for item in tinycss2.parse_declaration_list(text, skip_comments=False, skip_whitespace=False):
        if item.type == "declaration" and not _NO_RECOLOUR.search(item.lower_name):
            value = _spell(item.value, item.lower_name, palette)
            chunks.append(f"{item.name}:{value.strip()}{' !important' if item.important else ''};")
        else:
            chunks.append(item.serialize() + (";" if item.type == "declaration" else ""))
    return "".join(chunks)


def accent_families(css):
    """How often a sheet paints with accent and with status colours, and how many status hues it tells apart."""
    counts = {"accent": 0, "status": 0}
    hues = set()

    def visit(tokens):
        for token in tokens:
            parsed = colour(token)
            if parsed and parsed[3] > 0 and _chromatic(parsed[0], parsed[1]):
                counts["status" if _status(parsed[2]) else "accent"] += 1
                hues.update(index for index, (low, high) in enumerate(_STATUS_HUES) if low <= parsed[2] <= high)
            for child in (getattr(token, "arguments", None), getattr(token, "content", None)):
                if child:
                    visit(child)
    visit(tinycss2.parse_component_value_list(css))
    return {**counts, "status_hues": len(hues)}


# ----------------------------------------------------------------- sheets

@dataclass
class _Rule:
    selectors: list
    declarations: list          # (name, tokens, important)
    nested: list
    root: bool = False


@dataclass
class _Group:
    prelude: str
    rules: list


class _Sheet:
    def __init__(self, uses, project_colours, narrow=False):
        self.uses, self.project, self.narrow = uses, project_colours, narrow
        self.selectors = _Selectors(uses)
        self.layers, self.order = {}, []
        self.hoisted = []
        self.rem = 1.0              # the sheet's own root size, since rem keeps meaning the host page's

    def read(self, css):
        loose = self._rules(tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True), "")
        self.layers.setdefault(None, []).extend(loose)

    def _layer(self, name):
        if name not in self.order:
            self.order.append(name)
        return self.layers.setdefault(name, [])

    def _rules(self, rules, layer):
        result = []
        for rule in rules:
            if rule.type == "qualified-rule":
                built = self._style(rule)
                if built:
                    result.append(built)
            elif rule.type == "at-rule":
                built = self._at(rule, layer)
                if built:
                    result.append(built)
        return result

    def _style(self, rule):
        spelled = list(dict.fromkeys(text for part in _split(rule.prelude) for text in self.selectors.spell(part)))
        if not spelled:
            return None
        if re.fullmatch(r"(html|:root|:host)(,(html|:root|:host))*", re.sub(r"\s", "", tinycss2.serialize(rule.prelude)).lower()):
            for name, value, _ in self._block(rule.content)[0]:
                size = [t for t in value if t.type not in {"whitespace", "comment"}]
                if name == "font-size" and len(size) == 1:
                    if size[0].type == "percentage":
                        self.rem = size[0].value / 100
                    elif size[0].type == "dimension" and size[0].lower_unit == "px":
                        self.rem = size[0].value / 16
            page_size = True
        else:
            page_size = False
        root = all(re.fullmatch(r"(:scope|:where\(:scope\))[^\s>+~]*", text) and "::" not in text for text in spelled)
        declarations, nested = self._block(rule.content, root)
        if page_size:
            declarations = [item for item in declarations if item[0] != "font-size"]
        return _Rule(spelled, declarations, nested, root) if declarations or nested else None

    def _block(self, content, root=False):
        declarations, nested = [], []
        for item in tinycss2.parse_blocks_contents(content, skip_comments=True, skip_whitespace=True):
            if item.type == "declaration":
                name = item.lower_name if not item.name.startswith("--") else item.name
                if root and not name.startswith("--") and ((_PAGE_BOX.match(name) and not self.uses.root_layout) or (
                        self.project and re.match(r"background|font-family|font$|color-scheme", name))):
                    continue
                if name in {"min-height", "height", "min-block-size", "block-size"} and _VIEWPORT_HEIGHT.search(
                        tinycss2.serialize(item.value)):
                    continue
                declarations.append((name, item.value, item.important))
            elif item.type == "qualified-rule":
                inner, deeper = self._block(item.content)
                if inner or deeper:
                    nested.append(_Rule([tinycss2.serialize(item.prelude).strip()], inner, deeper))
            elif item.type == "at-rule" and item.content is not None:
                inner, deeper = self._block(item.content)
                if inner or deeper:
                    nested.append(_Group(self._prelude(item), [_Rule([], inner, deeper)]))
        return declarations, nested

    def _prelude(self, rule):
        text = tinycss2.serialize(rule.prelude).strip()
        if rule.lower_at_keyword == "media" and not self.narrow:
            plain = re.sub(r"^(only\s+)?(screen|all)\s+and\s+", "", text)
            if plain and not re.sub(r"\band\b", "", _WIDTH_QUERY.sub("", plain)).strip():
                return "@container " + plain
        return f"@{rule.at_keyword} {text}".strip()

    def _at(self, rule, layer):
        name = rule.lower_at_keyword
        if name == "layer":
            names = [tinycss2.serialize(part).strip() for part in _split(rule.prelude)]
            if rule.content is None:
                for item in names:
                    self._layer(f"{layer}.{item}".strip("."))
                return None
            key = f"{layer}.{names[0]}".strip(".")
            if names[0] != "properties":            # registered properties already carry these defaults
                bucket = self._layer(key)
                bucket.extend(self._rules(tinycss2.parse_rule_list(rule.content, skip_comments=True, skip_whitespace=True), key))
            return None
        if name in {"keyframes", "-webkit-keyframes", "property", "font-face", "counter-style"} and rule.content is not None:
            self.hoisted.append((name, tinycss2.serialize(rule.prelude).strip(), rule))
            return None
        if name in {"media", "supports", "container", "starting-style", "scope"} and rule.content is not None:
            inner = self._rules(tinycss2.parse_rule_list(rule.content, skip_comments=True, skip_whitespace=True), layer)
            return _Group(self._prelude(rule), inner) if inner else None
        return None

    def rules(self):
        return [rule for name in self.order for rule in self.layers[name]] + self.layers.get(None, [])


def _walk(rules):
    for rule in rules:
        if isinstance(rule, _Group):
            yield from _walk(rule.rules)
        else:
            yield rule
            yield from _walk(rule.nested)


def _needed_variables(rules, words):
    defined, needed = {}, {word for word in words if word.startswith("--")}
    for rule in _walk(rules):
        for name, value, _ in rule.declarations:
            found = set(_VARIABLE.findall(tinycss2.serialize(value)))
            if name.startswith("--"):
                defined.setdefault(name, set()).update(found)
            else:
                needed |= found
    pending = list(needed)
    while pending:
        for name in defined.get(pending.pop(), ()):
            if name not in needed:
                needed.add(name)
                pending.append(name)
    return needed


def _write(rules, needed, palette, rem=1.0):
    text = []
    for rule in rules:
        if isinstance(rule, _Group):
            inner = _write(rule.rules, needed, palette, rem)
            if inner:
                text.append(f"{rule.prelude}{{{inner}}}")
            continue
        body = []
        for name, value, important in rule.declarations:
            if name.startswith("--") and name not in needed:
                continue
            spelled = _spell(value, name, None if _NO_RECOLOUR.search(name) else palette, rem).strip()
            body.append(f"{name}:{spelled}{'!important' if important else ''}")
        inner = ";".join(body)
        nested = _write(rule.nested, needed, palette, rem)
        if not inner and not nested:
            continue
        content = inner + (";" if inner and nested else "") + nested
        text.append(content if not rule.selectors else f"{','.join(rule.selectors)}{{{content}}}")
    return "".join(text)


def _ground(uses):
    """Start from the browser's own styles: what the host page says about its tags stays outside the block."""
    tags = sorted(uses.tags - _KEEPS_ATTRIBUTES - {"div", "span"})
    plain = [tag for tag in tags if not re.fullmatch(r"h[1-6]", tag) and re.fullmatch(r"[a-z][\w-]*", tag)]
    headings = [tag for tag in tags if re.fullmatch(r"h[1-6]", tag)]
    return (f"{','.join(plain)}{{all:revert}}" if plain else "") + (
        f"{','.join(headings)}{{all:revert;font-family:var(--vt-heading,inherit)}}" if headings else "")


def portable_css(sheets, uses, key, *, project_colours=True, status=False, isolate=True, narrow=False):
    """The block's own rules, ready for a page that has others. `sheets` come in cascade order.

    A block adapts to the room it is given, except a `narrow` one: its width is its own and says nothing about the screen.
    """
    reader = _Sheet(uses, project_colours, narrow)
    for css in sheets:
        reader.read(css)
    rules = reader.rules()
    needed = _needed_variables(rules, uses.words)
    palette = None
    if project_colours:
        counts = accent_families(_write(rules, needed, None))
        palette = Palette(keep_status=status or counts["accent"] > 0 or counts["status_hues"] > 1)
    body = _write(rules, needed, palette, reader.rem)
    if body and isolate:
        body = _ground(uses) + body
    mentioned = set(_WORD.findall(body)) | uses.words
    hoisted = []
    for name, prelude, rule in reader.hoisted:
        if name == "property" and prelude not in body:
            continue
        if "keyframes" in name and prelude.strip("\"'") not in mentioned:
            continue
        content = tinycss2.serialize(rule.content)
        if name == "font-face":
            family = re.search(r"font-family\s*:\s*[\"']?([^;\"']+)", content)
            if not family or family[1].strip() not in body or not re.search(r"url\([\"']?data:", content):
                continue
        hoisted.append(f"@{rule.at_keyword}{' ' + prelude if prelude else ''}{{{content}}}")
    return "".join(dict.fromkeys(hoisted)) + (f'@scope ([data-block~="{key}"]){{{body}}}' if body else "")

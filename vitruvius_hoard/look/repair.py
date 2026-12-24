"""From a measured fault to the exact line that fixes it.

``questions`` asks the page which rule writes each measured value, ``plan`` turns the answers into edits (file, selector, property, before
and after, with the measure that justifies each one) and ``edit`` writes one of them into a stylesheet. No model: a fault that needs judgement
(equal cards, a brochure phrase) is not touched and stays in the report."""

from __future__ import annotations

import math
import re
from typing import Any, Iterable, Optional

BACK, RADIUS, FACE, SIZE = ["background-image", "background"], ["border-top-left-radius", "border-radius"], ["font-family", "font"], ["font-size", "font"]
#: rule -> (properties to look for, whether the value may come from a parent)
WHERE: dict[str, tuple[list[str], bool]] = {
    "gradient-text": (BACK, False), "gradient": (BACK, False), "grey-gradient": (BACK, False), "grid-backdrop": (BACK, False), "floating-shadow": (["box-shadow"], False),
    "pill": (RADIUS, False), "big-radius": (RADIUS, False), "off-radius": (RADIUS, False), "huge-type": (SIZE, True), "off-scale": (SIZE, True),
    "caps": (["text-transform"], True), "wide-tracking": (["letter-spacing"], True), "serif-title": (FACE, True), "mono-ornament": (FACE, True), "off-font": (FACE, True),
    "contrast": (["color"], True), "endless-motion": (["animation-name", "animation"], False), "slow-transition": (["transition-duration", "transition"], False),
    "blob": (["filter", "background"], False),
}
EVERY = ("hover-lift", "transition-all")
TEXT = ("emoji", "middot", "long-dash", "explaining-subtitle")
NEW_RULE = ("small-target", "invisible-focus", "raw-control", "figures-left", "sideways-scroll")
FIXABLE = frozenset([*WHERE, "glow", "side-stripe", *EVERY, *TEXT, *NEW_RULE])


def questions(hits: list[dict[str, Any]], each: int = 24) -> list[dict[str, Any]]:
    """What to ask ``origin.js``: one question per fault that a declaration can fix, few per kind."""
    out, seen = [], {}
    for i, h in enumerate(hits):
        rule, got = h["rule"], h.get("got") or {}
        if rule in EVERY:
            out.append({"i": i, "every": rule})
            continue
        if h.get("el") is None or rule not in FIXABLE:
            continue
        key = (rule, h.get("sel"))
        if seen.get(key) or sum(1 for k in seen if k[0] == rule) >= each:
            continue
        seen[key] = 1
        layer = got.get("layer") or ""
        if rule == "glow":
            prop = {"drop-shadow": "filter"}.get(got.get("prop") or "", got.get("prop") or "box-shadow")
            props, inherit = [prop], prop == "text-shadow"
        elif rule == "side-stripe":
            side = got.get("side") or "left"
            props, inherit = [f"border-{side}-width", f"border-{side}", "border"], False
        else:
            props, inherit = WHERE.get(rule, ([], False))
        out.append({"i": i, "el": h["el"], "props": props, "inherit": inherit, **({"pseudo": layer} if layer else {})})
    return out


def attach(hits: list[dict[str, Any]], answers: Iterable[dict[str, Any]]) -> None:
    for a in answers or []:
        hits[a["i"]]["at"] = {k: v for k, v in a.items() if k != "i" and v is not None}


# ---- colour

def _rgb(value: str) -> Optional[tuple[float, float, float]]:
    m = re.fullmatch(r"#([0-9a-f]{6})(?:[0-9a-f]{2})?", str(value or "").strip().lower())
    return tuple(int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4)) if m else None  # type: ignore[return-value]


def _lab(c: tuple[float, float, float]) -> tuple[float, float, float]:
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
    l, m, s = (math.copysign(abs(v) ** (1 / 3), v) for v in (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b, 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b, 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b))
    return 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s


def _hex(lab: tuple[float, float, float]) -> str:
    L, a, b = lab
    l, m, s = ((L + 0.3963377774 * a + 0.2158037573 * b) ** 3, (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, (L - 0.0894841775 * a - 1.291485548 * b) ** 3)
    out = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)
    return "#" + "".join(f"{round(255 * min(1, max(0, 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))):02x}" for v in out)


def between(a: str, b: str) -> Optional[str]:
    x, y = _rgb(a), _rgb(b)
    if not x or not y:
        return a if x else b if y else None
    p, q = _lab(x), _lab(y)
    return _hex(tuple((i + j) / 2 for i, j in zip(p, q)))  # type: ignore[arg-type]


def _light(c: tuple[float, float, float]) -> float:
    r, g, b = (x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    x, y = sorted((_light(_rgb(a) or (0, 0, 0)), _light(_rgb(b) or (1, 1, 1))), reverse=True)
    return (x + 0.05) / (y + 0.05)


def readable(ink: str, paper: str, wants: float = 4.5) -> Optional[str]:
    """The same ink, only as much lighter or darker as it takes to be read on that paper."""
    c, p = _rgb(ink), _rgb(paper)
    if not c or not p:
        return None
    L, a, b = _lab(c)
    up = _light(p) < 0.18
    for step in range(1, 101):
        to = L + (1 - L) * step / 100 if up else L * (1 - step / 100)
        keep = 1 - step / 140  # colour fades as it nears white or black
        found = _hex((to, a * keep, b * keep))
        if _contrast(found, paper) >= wants + 0.08:
            return found
    return "#ffffff" if up else "#000000"


# ---- what to write

def _wants(rule: str, got: dict[str, Any], at: dict[str, Any], limits: dict[str, Any]) -> Optional[dict[str, str]]:
    house = bool((limits.get("system") or {}).get("prefix") == "--hoard-")
    if rule in ("gradient", "grey-gradient"):
        a, b = got.get("from") or "", got.get("to") or ""  # two hues: the first is the one that names the colour; two tones of one: the middle
        flat = a if rule == "gradient" and _rgb(a) and _rgb(b) and math.dist(_lab(_rgb(a))[1:], _lab(_rgb(b))[1:]) > 0.12 else between(a, b)  # type: ignore[arg-type]
        return {"background": flat} if flat else None
    if rule == "gradient-text":
        return {"background": "none", "-webkit-text-fill-color": "currentcolor", "color": "inherit"}
    if rule == "grid-backdrop":
        return {"background-image": "none"}
    if rule == "glow":
        return {{"drop-shadow": "filter"}.get(got.get("prop") or "", got.get("prop") or "box-shadow"): "none"}
    if rule == "floating-shadow":
        return {"box-shadow": "none"}
    if rule == "blob":
        return {"display": "none"}
    if rule in ("pill", "big-radius", "off-radius"):
        r, h = float(got.get("radius") or 0), float(got.get("height") or 28)
        if house:
            scale = [(6, "radius-sm"), (8, "radius"), (10, "radius-lg")]
            return {"border-radius": f"var(--hoard-{('radius-sm' if h <= 24 else 'radius') if rule == 'pill' else min(scale, key=lambda s: abs(s[0] - r))[1]})"}
        return {"border-radius": f"{4 if h <= 20 else 6}px" if rule == "pill" else f"{limits.get('radius') or 12:g}px"}
    if rule == "side-stripe":
        return {f"border-{got.get('side') or 'left'}-width": "0"}
    if rule in ("huge-type", "off-scale"):
        if house:
            size = float(got.get("size") or 14)
            return {"font-size": f"var(--hoard-{min([(12, 'f0'), (13, 'f1'), (14, 'f2'), (16, 'f3'), (22, 'f4')], key=lambda s: abs(s[0] - size))[1]})"}
        return {"font-size": f"{limits.get('type') or 32:g}px"} if rule == "huge-type" else None
    if rule == "caps":
        return {"text-transform": "none", "letter-spacing": "normal"} if got.get("via") == "css" else None
    if rule == "wide-tracking":
        return {"letter-spacing": "normal"}
    if rule in ("serif-title", "mono-ornament", "off-font"):
        return {"font-family": "var(--hoard-font-sans)" if house else "inherit"}
    if rule == "contrast":
        ink = readable(got.get("ink") or "", got.get("ground") or "", float(got.get("need") or 4.5))
        return {"color": ink} if ink else None
    if rule == "endless-motion":
        return {"animation": "none"}
    if rule == "slow-transition":
        return {"transition-duration": "180ms"}
    if rule == "transition-all":
        return {"transition-property": "color, background-color, border-color, box-shadow, opacity"}
    if rule == "hover-lift":
        return {at.get("prop") or "transform": "none"}
    return None


def _new_rule(rule: str, site: dict[str, Any], limits: dict[str, Any]) -> Optional[tuple[list[str], str, dict[str, str]]]:
    sel, got = site.get("sel") or "", site.get("got") or {}
    if not sel:
        return None
    if rule == "small-target":
        w, h = (got.get("size") or [0, 0])[:2]
        tap = f"{max(40, int(limits.get('tap') or 40))}px"
        inline = str((site.get("at") or {}).get("display") or "").startswith("inline") and "flex" not in str((site.get("at") or {}).get("display"))
        return ["@media (max-width:760px)"], sel, {**({"display": "inline-flex", "align-items": "center", "justify-content": "center"} if inline else {}), **({"min-height": tap} if h < 40 else {}), **({"min-width": tap} if w < 40 else {})}
    if rule == "invisible-focus":
        return [], ", ".join(f"{s.strip()}:focus-visible" for s in sel.split(",")), {"outline": "2px solid " + ("var(--hoard-accent)" if (limits.get("system") or {}).get("prefix") == "--hoard-" else "currentcolor"), "outline-offset": "2px"}
    if rule == "raw-control":
        return [], sel, {"font": "inherit", "color": "inherit"}
    if rule == "figures-left" and got.get("table") and got.get("cols"):
        return [], ", ".join(f"{got['table']} :is(td, th):nth-child({c})" for c in got["cols"][:8]), {"text-align": "right", "font-variant-numeric": "tabular-nums"}
    if rule == "sideways-scroll":  # a wide table scrolls inside its own box and a picture shrinks; anything else is for a person
        kind = re.split(r"[#.:\s\[]", sel.split(" ")[-1])[0]
        if kind == "table":
            return ["@media (max-width:760px)"], sel, {"display": "block", "max-width": "100%", "overflow-x": "auto"}
        if kind in ("img", "video", "svg", "canvas"):
            return [], sel, {"max-width": "100%", "height": "auto"}
    return None


_EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2B55\uFE0F\u200D]+\\s*")


def _said(rule: str, text: str) -> Optional[str]:
    if rule == "emoji":
        out = _EMOJI.sub("", text).strip()
    elif rule == "middot":
        out = re.sub(r"\s+·\s+", ", ", text)
    elif rule == "long-dash":
        out = re.sub(r"\s+[—–]\s+", ": " if len(re.findall(r"\s[—–]\s", text)) == 1 else ", ", text)
    else:
        return None
    return out if out and out != text else None


def plan(report: dict[str, Any], limits: dict[str, Any], rules: Iterable[str] = ()) -> list[dict[str, Any]]:
    """The edits a report asks for, one per place in the source. ``set`` holds the new declarations and ``was`` the old one of each."""
    only = set(rules or ())
    edits: dict[tuple, dict[str, Any]] = {}

    def put(key: tuple, base: dict[str, Any], finding: dict[str, Any], site: dict[str, Any], new: dict[str, str], was: dict[str, str]) -> None:
        e = edits.setdefault(key, {**base, "set": {}, "was": {}, "why": [], "places": 0})
        e["set"].update({k: v for k, v in new.items() if k not in e["set"]})
        e["was"].update(was)
        e["places"] += int(site.get("n") or 1)
        reason = {"rule": finding["rule"], "title": finding["title"], "measured": site.get("measured") or "", "got": site.get("got") or {}}
        if reason not in e["why"]:
            e["why"].append(reason)

    for finding in report.get("findings") or []:
        rule = finding["rule"]
        if rule not in FIXABLE or (only and rule not in only):
            continue
        for site in finding["sites"]:
            at, got = site.get("at") or {}, site.get("got") or {}
            if rule in TEXT:
                text = site.get("text") or ""
                new = _said(rule, text)
                if rule == "explaining-subtitle" and text or new:
                    edits.setdefault(("text", rule, text), {"kind": "remove" if new is None else "text", "text": text, "new": new, "sel": site.get("sel"), "why": [{"rule": rule, "title": finding["title"], "measured": site.get("measured") or "", "got": got}], "places": 1})
                continue
            if rule in NEW_RULE:
                made = _new_rule(rule, site, limits)
                if made and made[2]:
                    media, sel, new = made
                    put(("new", tuple(media), sel), {"kind": "new", "file": "", "media": media, "selector": sel}, finding, site, new, {})
                continue
            for one in at.get("every") or ([at["at"]] if at.get("at") else []):
                new = _wants(rule, got, one, limits)
                if not new:
                    continue
                if one.get("inline"):
                    put(("inline", site.get("sel"), at.get("src")), {"kind": "inline", "sel": site.get("sel"), "src": at.get("src"), "text": site.get("text") or ""}, finding, site, new, {one["prop"]: one["value"]})
                else:
                    put(("css", one["file"], tuple(one.get("media") or []), one["selector"], one.get("inside") or ""),
                        {"kind": "css", "file": one["file"], "media": one.get("media") or [], "selector": one["selector"], **({"inside": one["inside"]} if one.get("inside") else {}), **({"important": True} if one.get("important") else {})},
                        finding, site, new, {one["prop"]: one["value"]})
    for e in edits.values():  # a new ground changes what the ink needs: keep the ink and move the ground away from it
        ground, ink = e.get("set", {}).get("background"), next((w["got"].get("ink") for w in e["why"] if w["rule"] == "contrast"), None)
        if ground and ink and _rgb(ground) and "color" in e["set"]:
            del e["set"]["color"]
            e["set"]["background"] = ground if _contrast(ink, ground) >= 4.58 else readable(ground, ink) or ground
    out = list(edits.values())
    for i, e in enumerate(out, 1):
        e["n"] = i
    return out


def as_text(edits: list[dict[str, Any]], lang: str = "es") -> str:
    es = lang == "es"
    if not edits:
        return "Nada que se arregle con una regla." if es else "Nothing a rule can fix."
    lines, last = [], None
    for e in edits:
        where = e.get("file") or ("(texto)" if es else "(text)") if e["kind"] in ("text", "remove") else e.get("file") or ("(regla nueva)" if es else "(new rule)") if e["kind"] != "inline" else "style="
        if where != last:
            lines.append(where)
            last = where
        why = "; ".join(f"{w['title']}, {w['measured']}" if w["measured"] else w["title"] for w in e["why"][:3])
        if e["kind"] == "text":
            lines.append(f"  «{e['text']}» -> «{e['new']}»   [{why}]")
        elif e["kind"] == "remove":
            lines.append(f"  {'quitar' if es else 'remove'} «{e['text']}»   [{why}]")
        else:
            head = " ".join([*e.get("media", []), e.get("selector") or e.get("sel") or ""])
            old = "; ".join(f"{k}: {v}" for k, v in e["was"].items())
            lines.append(f"  {head}\n    " + (f"{old}\n    -> " if old else "") + "; ".join(f"{k}: {v}" for k, v in e["set"].items()) + f"\n    [{why}]")
    return "\n".join(lines)


# ---- writing it

def rules(source: str) -> list[tuple[int, int]]:
    """The top-level statements of a stylesheet, with the blank and the comments before each one."""
    out, at, i, depth, n = [], 0, 0, 0, len(source)
    while i < n:
        c = source[i]
        if source.startswith("/*", i):
            i = source.find("*/", i + 2)
            i = n if i < 0 else i + 2
            continue
        if c in "\"'":
            i += 1
            while i < n and source[i] != c:
                i += 2 if source[i] == "\\" else 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth = max(0, depth - 1)
            if not depth:
                out.append((at, i + 1))
                at = i + 1
        elif c == ";" and not depth:
            out.append((at, i + 1))
            at = i + 1
        i += 1
    if at < n:
        out.append((at, n))
    return out


def prelude(rule: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"/\*.*?\*/", "", rule, flags=re.S).split("{", 1)[0]).strip()


def _key(text: str) -> str:
    text = re.sub(r"\s*([>+~,:()])\s*", r"\1", re.sub(r"\s+", " ", text.strip())).replace("'", '"').lower()
    return re.sub(r"::(before|after)", r":\1", re.sub(r'\[([\w-]+)([~|^$*]?=)([^"\]]+)\]', r'[\1\2"\3"]', text))


def _find(css: str, path: list[str], base: int = 0) -> list[tuple[int, int]]:
    """Every place where the nested preludes of ``path`` are written, as (start of the body, end of the body)."""
    found = []
    for s, e in rules(css):
        text = css[s:e]
        if "{" not in text or _key(prelude(text)) != _key(path[0]):
            continue
        clean = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), text, flags=re.S)
        inner = clean.index("{") + 1
        close = text.rfind("}")
        if len(path) == 1:
            found.append((base + s + inner, base + s + close))
        else:
            found += _find(text[inner:close], path[1:], base + s + inner)
    return found


def declarations(body: str) -> list[tuple[int, int, str, str]]:
    """(start, end, property, value) of each declaration of a rule's body; what is nested is skipped."""
    out, i, at, depth, n = [], 0, 0, 0, len(body)
    while i <= n:
        c = body[i] if i < n else ";"
        if body.startswith("/*", i):
            i = body.find("*/", i + 2)
            i = n if i < 0 else i + 2
            continue
        if c in "\"'" and i < n:
            i += 1
            while i < n and body[i] != c:
                i += 2 if body[i] == "\\" else 1
        elif c in "({":
            depth += 1
        elif c in ")}":
            depth -= 1
            if c == "}" and not depth:
                at = i + 1
        elif c == ";" and not depth:
            text = re.sub(r"/\*.*?\*/", "", body[at:i], flags=re.S)
            name, sep, value = text.partition(":")
            if sep and re.fullmatch(r"[\w-]+", name.strip()):
                lead = len(body[at:i]) - len(body[at:i].lstrip())
                out.append((at + lead, i + 1 if i < n else len(body.rstrip()), name.strip().lower(), value.strip()))
            at = i + 1
        i += 1
    return out


_COVERS = {"background": {"background", "background-image"}, "border-radius": {"border-radius", "border-top-left-radius", "border-top-right-radius", "border-bottom-left-radius", "border-bottom-right-radius"},
           "animation": {"animation", "animation-name"}, "font-family": {"font-family"}}


def write(body: str, new: dict[str, str], important: bool = False) -> str:
    """The body with those declarations: each one takes the place of the last it replaces, or goes at the end."""
    mark = " !important" if important else ""
    for name, value in new.items():
        gone = [d for d in declarations(body) if d[2] in _COVERS.get(name, {name})]
        if name == "background" and gone:  # what a shorthand says besides the gradient (position, repeat) goes with it
            gone = [d for d in gone if d[2] in ("background", "background-image")]
        if gone:
            s, e, _, _ = gone[-1]
            tail = ";" if body[s:e].endswith(";") else ""
            body = body[:s] + f"{name}:{' ' if ': ' in body[s:e] else ''}{value}{mark}{tail}" + body[e:]
            for s, e, _, _ in reversed(gone[:-1]):
                body = body[:s].rstrip(" ") + body[e:].lstrip(" ")
            continue
        end = len(body.rstrip())
        kept, blank = body[:end], body[end:]
        lines = re.findall(r"\n([ \t]*)\S", body)
        gap = f"\n{lines[-1]}" if lines else " " if re.search(r";\s", kept) or kept[:1] == " " else ""
        colon = ": " if re.search(r":\s", kept) or not kept.strip() else ":"
        body = kept + ("" if not kept.strip() or kept.endswith((";", "}")) else ";") + gap + f"{name}{colon}{value}{mark}" + (";" if lines or kept.endswith(";") else "") + blank
    return body


def edit(css: str, change: dict[str, Any]) -> Optional[str]:
    """The stylesheet with one planned change, or None when the rule is not written here."""
    if change["kind"] == "new":
        inside = f"{change['selector']} {{ {'; '.join(f'{k}: {v}' for k, v in change['set'].items())} }}"
        for media in reversed(change.get("media") or []):
            inside = f"{media} {{ {inside} }}"
        return css.rstrip("\n") + "\n" + inside + "\n"
    path = [*(change.get("media") or []), *([change["inside"]] if change.get("inside") else []), change["selector"]]
    places = _find(css, path)
    if not places:
        return None
    writes = [p for p in places if any(d[2] in change["was"] or any(w.startswith(d[2]) for w in change["was"]) for d in declarations(css[p[0]:p[1]]))]
    start, end = (writes or places)[-1]
    return css[:start] + write(css[start:end], change["set"], bool(change.get("important"))) + css[end:]

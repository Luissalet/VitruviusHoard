"""Per-piece motion: entrances, hover, loops and scroll effects saved as plain attributes of the piece.

A piece keeps the names of its effects in `data-canvas-motion` (one per family) and their values in one block of its
style attribute. One small style/script pair in the page head plays them, so they travel with the exported page. The
saved page is always the finished state: no script, reduced motion, print and captures show every piece in place.
"""

from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path

from .canvas_components import _preset_style
from .canvas_glass import ACCENT, declarations
from .craft.motion_rules import rule

ATTRIBUTE = "data-canvas-motion"
RUNTIME = "data-canvas-motion-runtime"
CASCADE = "cascade"


def _ms(rule_id):
    """Range and middle of a duration rule, in ms."""
    value = rule(rule_id)["value"]
    low, high = (value.get("min_ms"), value.get("max_ms")) if "min_ms" in value else (
        value["min_s"] * 1000, value["max_s"] * 1000)
    return int(low), int(high), int(round((low + high) / 2, -1))


ENTRANCE, PRESS, HOVER = _ms("motion.duration.entrance"), _ms("motion.duration.micro"), _ms("motion.duration.ui")
EASE = {"enter": rule("motion.ease.enter")["value"]["css"], "move": rule("motion.ease.move")["value"]["css"]}

_ENTER = {"duration": ENTRANCE[2], "delay": 0, "intensity": 50, "stagger": 90}
EFFECTS = {
    **{name: {"family": "enter", **_ENTER} for name in ("rise", "from-left", "from-right", "zoom", "focus")},
    **{name: {"family": "enter", **{k: v for k, v in _ENTER.items() if k != "intensity"}} for name in ("fade", "wipe")},
    "lift": {"family": "hover", "duration": HOVER[2], "intensity": 50},
    "tilt": {"family": "hover", "intensity": 50},
    "shine": {"family": "hover", "duration": ENTRANCE[2], "intensity": 50},
    "press": {"family": "hover", "duration": PRESS[2], "intensity": 50},
    "underline": {"family": "hover", "duration": HOVER[2]},
    "float": {"family": "loop", "duration": 4000, "intensity": 50},
    "pulse": {"family": "loop", "duration": 1800, "intensity": 50},
    "marquee": {"family": "loop", "duration": 24000},
    "drift": {"family": "loop", "duration": 9000},
    "parallax": {"family": "scroll", "intensity": 50},
    "grow": {"family": "scroll", "intensity": 50},
    "progress": {"family": "scroll"},
}
FAMILIES = ("enter", "hover", "loop", "scroll")
LIMITS = {
    "enter": {"duration": ENTRANCE[:2], "delay": (0, 2000), "intensity": (0, 100), "stagger": (30, 400)},
    "hover": {"duration": (PRESS[0], ENTRANCE[1]), "intensity": (0, 100)},
    "loop": {"duration": (800, 60000), "intensity": (0, 100)},
    "scroll": {"intensity": (0, 100)},
}
_UNIT = {"duration": "ms", "delay": "ms", "stagger": "ms", "intensity": ""}
# Effects that need to draw or move something inside the piece.
_INSIDE = {"shine", "underline", "marquee", "drift", CASCADE}
_REPLACED = {"img", "video", "canvas", "svg", "iframe", "picture", "input", "select", "textarea", "hr", "br", "embed", "object"}
_INLINE = "a,span,strong,em,b,i,small,label,code,time,abbr"
# Text blocks move as one line in a marquee; anything else becomes a row of its children.
_TEXT = "p,h1,h2,h3,h4,h5,h6,a,span,strong,em,b,i,small,label,blockquote,figcaption,button"


def names(tag):
    return [name for name in (dict(tag.attrs).get(ATTRIBUTE) or "").split() if name in EFFECTS or name == CASCADE]


def _current(tag):
    """What the piece has now: {family: {"effect": name, "params": {...}}} and whether its children enter in turn."""
    found, css = {}, declarations(dict(tag.attrs).get("style") or "")
    tokens = names(tag)
    for name in tokens:
        if name == CASCADE:
            continue
        family = EFFECTS[name]["family"]
        params = {}
        for key in LIMITS[family]:
            match = re.match(r"-?[\d.]+", css.get(f"--canvas-motion-{family}-{key}", ""))
            if match and key in EFFECTS[name]:
                params[key] = float(match.group())
        found[family] = {"effect": name, "params": params}
    return found, CASCADE in tokens and "enter" in found


def _value(family, key, base, change):
    """A number, or a string that moves the current value: "+200", "-200" or a share such as "+35%"."""
    text = str(change).strip() if isinstance(change, str) else None
    moved = re.fullmatch(r"([+-]\d+(?:\.\d+)?)(%?)", text) if text else None
    if moved:
        number = base * (1 + float(moved[1]) / 100) if moved[2] else base + float(moved[1])
    else:
        try:
            number = float(change)
        except (TypeError, ValueError):
            number = math.nan
    if not math.isfinite(number):
        raise ValueError("Indica un valor finito / Supply a finite value")
    low, high = LIMITS[family][key]
    return round(min(high, max(low, number)))


def _params(family, name, kept, changes):
    unknown = set(changes) - set(LIMITS[family])
    if unknown:
        raise ValueError(f"Ajuste de movimiento desconocido: {', '.join(sorted(unknown))} / "
                         f"Unknown motion setting: {', '.join(sorted(unknown))}")
    values = {}
    for key in LIMITS[family]:
        if key not in EFFECTS[name]:
            continue
        base = kept.get(key, EFFECTS[name][key])
        values[key] = _value(family, key, base, changes[key]) if key in changes else round(base)
    return values


def _has_children(source, tag):
    inner = source[tag.start + len(tag.raw):tag.end or tag.start + len(tag.raw)]
    return bool(re.search(r"<[a-zA-Z]|\{\{", inner))


def motion_plan(source, tag, op):
    """The new `data-canvas-motion` and style attributes of one piece for a `motion` operation."""
    authored = dict(tag.attrs).get("style") or ""
    families, cascade = _current(tag)
    value, variant = op.value, op.variant
    if value == "none":
        if variant in (None, "all"):
            families, cascade = {}, False
        elif variant == CASCADE:
            cascade = False
        elif variant in FAMILIES:
            families.pop(variant, None)
        else:
            raise ValueError("Familia de movimiento desconocida / Unknown motion family")
    elif value is None:
        targets = [variant] if variant else [family for family in families if set(op.params) & set(LIMITS[family])]
        if variant not in (None, *FAMILIES) or not op.params:
            raise ValueError("Indica un efecto de movimiento / Name a motion effect")
        usable = [family for family in targets if family in families
                  and set(op.params) & set(EFFECTS[families[family]["effect"]])]
        if not usable:
            raise ValueError("Esta pieza no tiene un movimiento que ajustar / This piece has no motion to adjust")
        for family in usable:
            name = families[family]["effect"]
            wanted = {key: change for key, change in op.params.items() if key in LIMITS[family]}
            families[family]["params"] = _params(family, name, families[family]["params"], wanted)
    else:
        if value == CASCADE:
            value, variant = families.get("enter", {}).get("effect", "rise"), CASCADE
        if value not in EFFECTS:
            raise ValueError("Movimiento desconocido / Unknown motion effect")
        family = EFFECTS[value]["family"]
        if variant not in (None, CASCADE, "single") or (variant and family != "enter"):
            raise ValueError("La cascada solo acompaña a una entrada / Only an entrance can cascade")
        before = families.get(family)
        # An entrance keeps its timing when only its shape changes; other effects each have their own tempo.
        kept = before["params"] if before and (family == "enter" or before["effect"] == value) else {}
        families[family] = {"effect": value, "params": _params(family, value, kept, op.params)}
        if family == "enter" and variant:
            cascade = variant == CASCADE
    cascade = cascade and "enter" in families
    chosen = [families[family]["effect"] for family in FAMILIES if family in families]
    if cascade:
        chosen.insert(1, CASCADE)
    base = _preset_style(authored, "motion", "none", {})
    if not chosen:
        return None, base
    if tag.name in _REPLACED and _INSIDE & set(chosen):
        raise ValueError("Este efecto necesita un contenedor: elige la pieza que contiene la imagen o el campo / "
                         "This effect needs a container: select the piece around the image or field")
    if cascade and not _has_children(source, tag):
        raise ValueError("La cascada mueve las piezas de dentro: elige su contenedor / "
                         "A cascade moves the pieces inside: select their container")
    styles = {}
    for family in FAMILIES:
        if family not in families:
            continue
        styles[f"--canvas-motion-{family}"] = families[family]["effect"]
        params = families[family]["params"] or _params(family, families[family]["effect"], {}, {})
        for key, number in params.items():
            if key != "stagger" or cascade:
                styles[f"--canvas-motion-{family}-{key}"] = f"{number:g}{_UNIT[key]}"
    if "drift" in chosen and any("url(" in value for name, value in declarations(base).items() if name.startswith("background")):
        raise ValueError("Elige una pieza sin imagen de fondo / Choose a piece without a background image")
    return " ".join(chosen), _preset_style(base, "motion", " ".join(chosen), styles)


# ---- what the page carries

def _any(*effects, prefix=""):
    return ":is(" + ",".join(f"{prefix}[{ATTRIBUTE}~={name}]" for name in effects) + ")"


def _style():
    on = f"html[{ATTRIBUTE}-state]"
    entering = _any(*(name for name, effect in EFFECTS.items() if effect["family"] == "enter"))
    line = f":is([{ATTRIBUTE}~=underline]:not(:has(a)),[{ATTRIBUTE}~=underline] a,a[{ATTRIBUTE}~=underline])"
    row, drift = f"[{ATTRIBUTE}~=marquee]", f"[{ATTRIBUTE}-ground]"
    demo = f"[{ATTRIBUTE}-demo]"
    rules = [
        # Only until the script starts, so an entrance does not flash first. The script sets the state itself.
        f"html[{ATTRIBUTE}-state=boot] {entering}:not([{ATTRIBUTE}~={CASCADE}]),"
        f"html[{ATTRIBUTE}-state=boot] [{ATTRIBUTE}~={CASCADE}]>*{{opacity:0!important}}",
        f":where({on} :is({_INLINE})[{ATTRIBUTE}]:not([{ATTRIBUTE}=underline]),{on} [{ATTRIBUTE}~={CASCADE}]>:is({_INLINE}))"
        "{display:inline-block}",
        f":where({on} {_any('shine', 'drift')},{line}){{position:relative}}",
        f"html[{ATTRIBUTE}-clip]{{overflow-x:clip}}",
        f"{on} [{ATTRIBUTE}~=progress]{{transform-origin:0 50%}}",
        f"{on} {row}{{overflow-x:clip;white-space:nowrap}}",
        f"{on} {row}:not(:is({_TEXT})){{display:flex!important;flex-wrap:nowrap!important;justify-content:space-between!important}}",
        f":where({on} {row}){{column-gap:2.5rem}}",
        f"{on} {row}>*{{flex:none;max-width:min(80vw,24rem)}}",
        f"{row}>[{ATTRIBUTE}-row]{{display:inline-block;max-width:none}}",
        f"html[{ATTRIBUTE}-state=held] {row}:not({demo}){{overflow-x:auto;scrollbar-width:none}}",
        # The script marks the pieces it can slide: with their own gradient, or with this one over a flat fill.
        f"{on} [{ATTRIBUTE}-ground=tint]{{background-image:linear-gradient(120deg,color-mix(in srgb,{ACCENT} 46%,transparent),"
        f"transparent 50%,color-mix(in srgb,color-mix(in srgb,{ACCENT} 45%,#a855f7) 42%,transparent))!important}}",
        f"{on} {drift}{{isolation:isolate;background-size:200% 200%!important;background-position:0 0!important}}",
        f"{on} {drift}::before{{content:\"\";position:absolute;inset:0;z-index:-1;border-radius:inherit;background:inherit;"
        "background-size:200% 200%!important;background-position:100% 100%!important;opacity:0;pointer-events:none}",
        f"{line}{{text-decoration:none}}",
        f"{line}::after{{content:\"\";position:absolute;left:0;right:0;bottom:-.08em;height:max(1px,.07em);"
        "background:currentColor;transform:scaleX(0);transform-origin:100% 50%;pointer-events:none;"
        f"transition:transform var(--canvas-motion-hover-duration,{HOVER[2]}ms) {EASE['enter']}}}",
        f"{line}:is(:hover,:focus-visible)::after,{demo}{line}::after,{demo} a::after"
        "{transform:scaleX(1);transform-origin:0 50%}",
    ]
    return "@media screen and (prefers-reduced-motion:no-preference){" + "".join(rules) + "}"


@lru_cache(maxsize=1)
def motion_head():
    source = (Path(__file__).with_name("preview_scripts") / "canvas-motion-runtime.js").read_text(encoding="utf-8")
    lines = (line.strip() for line in source.splitlines())
    script = "\n".join(line for line in lines if line and not line.startswith("//"))
    script = script.replace("__MOTION__", json.dumps({"ease": EASE, "effects": EFFECTS}, separators=(",", ":")))
    return (f"<style {RUNTIME}>{_style()}</style><script {RUNTIME}>{script}</script>")


def _drop_head(page, host):
    from .canvas_operations import _node_end
    while found := [tag for tag in page.parse(host).tags if RUNTIME in dict(tag.attrs)]:
        source = page.files[host]
        page.files[host] = source[:found[0].start] + source[_node_end(found[0]):]


def sync_head(page, node):
    """One current copy of the runtime while some piece moves, none when the last one stops."""
    host = node.file if node.file.startswith("public/") or "layout.html" not in page.files else "layout.html"
    shared = [host] if host == node.file else [name for name in page.files if not name.startswith("public/")]
    moving = any(names(tag) for name in shared for tag in page.parse(name).tags)
    head = motion_head()
    if moving and head in page.files[host]:
        return
    _drop_head(page, host)
    if moving:
        source = page.files[host]
        position = re.search(r"</head\s*>", source, re.I)
        at = position.start() if position else 0
        page.files[host] = source[:at] + head + source[at:]


def apply_motion(page, node, op):
    tag = page.locate(node)
    attribute, style = motion_plan(page.files[node.file], tag, op)
    before = dict(tag.attrs)
    if attribute != before.get(ATTRIBUTE):
        page.attribute(node, ATTRIBUTE, attribute)
    if style != (before.get("style") or ""):
        page.attribute(node, "style", style or None)
    sync_head(page, node)


# ---- what the open preview reports

def reported(raw):
    """Validate the motion of a selected piece as the inspector describes it."""
    if not isinstance(raw, dict):
        return None
    item = {}
    for family in FAMILIES:
        name = raw.get(family)
        if isinstance(name, str) and EFFECTS.get(name, {}).get("family") == family:
            item[family] = name
            params = (raw.get("params") or {}).get(family) if isinstance(raw.get("params"), dict) else None
            if isinstance(params, dict):
                item.setdefault("params", {})[family] = {
                    key: value for key, value in params.items()
                    if key in LIMITS[family] and isinstance(value, (int, float)) and not isinstance(value, bool)}
    if item and raw.get(CASCADE) is True:
        item[CASCADE] = True
    return item or None

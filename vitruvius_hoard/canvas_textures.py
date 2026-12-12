"""Reversible, offline ink patterns for flat Canvas surfaces."""

import re
from urllib.parse import quote, unquote

from .canvas_components import _preset_style
from .canvas_glass import declarations
from .craft import textures

# Reuse the library artwork as alpha masks. The full recipes also set overflow,
# positioning and an opaque base colour, none of which belong on an edited piece.
_GRID = """<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">
<path d="M.5 0V100M0 .5H100" stroke="black"/>
<path d="M20 0V100M40 0V100M60 0V100M80 0V100M0 20H100M0 40H100M0 60H100M0 80H100"
 stroke="black" opacity=".48"/></svg>"""
_PATTERNS = {"blueprint": _GRID, "waves": textures.WAVE, "contour": textures.CONTOUR, "graphite": textures.SPECKS}
INKS = {"dark": "#101d2e", "light": "#ffffff"}


def texture_settings(name, variant, params):
    if name not in _PATTERNS or variant not in (None, *INKS):
        raise ValueError("Textura o tinta desconocida / Unknown texture or ink")
    opacity = params.get("opacity", 12)
    if set(params) - {"opacity"} or not isinstance(opacity, (float, int)) or not 1 <= opacity <= 25 or int(opacity) != opacity:
        raise ValueError("Usa una intensidad entera del 1 al 25 / Use an integer opacity from 1 to 25")
    return {"name": name, "ink": variant or "dark", "opacity": int(opacity)}


def _tile(name, ink, opacity):
    source = _PATTERNS[name]
    if source.startswith('url("data:image/svg+xml,'):
        source = unquote(source.split(",", 1)[1][:-2])
    root, _, content = source.partition(">")
    svg = (f'{root} id="vt-{name}-{ink}-{opacity}">'
           f'<mask id="ink" mask-type="alpha">{content.removesuffix("</svg>")}</mask>'
           f'<rect width="100%" height="100%" fill="{INKS[ink]}" opacity="{opacity / 100:g}" '
           'mask="url(#ink)"/></svg>')
    return f'url("data:image/svg+xml,{quote(svg, safe="")}")'


def texture_style(authored, name, variant, params):
    base = _preset_style(authored, "texture", "none", {})
    if name == "none":
        return base
    settings = texture_settings(name, variant, params)
    styles = declarations(base)
    if styles.get("background-image", "none") != "none" or re.search(
            r"url\(|gradient\(|image-set\(", styles.get("background", ""), re.I):
        raise ValueError("Elige un fondo liso sin imagen ni degradado / Choose a flat fill without an image or gradient")
    return _preset_style(base, "texture", name, {
        "--canvas-texture-ink": settings["ink"],
        "--canvas-texture-opacity": str(settings["opacity"]),
        "background-image": _tile(**settings),
        "background-repeat": "repeat",
        "background-size": "auto",
    })

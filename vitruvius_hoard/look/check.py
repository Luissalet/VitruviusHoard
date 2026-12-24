"""Does this screen look generated? Concrete faults with their place, measured in the DOM and in the picture. No model.

    python -m vitruvius_hoard.look http://127.0.0.1:5191 --width 1440,390 --scheme dark,light
    python check.py shot.png                      # a picture alone: fewer checks, same answer
    from check import check_page; check_page(page) # inside a Playwright script that already opened the screen

It needs Playwright (URL and HTML) and Pillow; numpy adds the picture checks. Nothing here imports the rest of the app, so the
folder can be copied and run on its own.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any, Iterable, Optional

HERE = Path(__file__).resolve().parent
PROBE = (HERE / "probe.js").read_text(encoding="utf-8")
ORIGIN = (HERE / "origin.js").read_text(encoding="utf-8")
try:
    from . import repair
except ImportError:  # the folder running on its own
    import repair  # type: ignore[no-redef]
PROFILES: dict[str, dict] = json.loads((HERE / "limits.json").read_text(encoding="utf-8"))

# rule: (level, weight, es title, es fix, en title, en fix)
RULES: dict[str, tuple[str, int, str, str, str, str]] = {
    "gradient-text": ("fail", 12, "Texto con degradado", "Un color plano del sistema.", "Gradient text", "One flat colour from the system."),
    "gradient": ("fail", 9, "Degradado de relleno", "Relleno plano; la profundidad sale del tono y del borde.", "Gradient fill", "Flat fill; depth comes from tone and edge."),
    "grey-gradient": ("warn", 3, "Degradado gris en una superficie", "Superficie plana del sistema.", "Grey gradient on a surface", "Flat system surface."),
    "no-system": ("warn", 6, "La pantalla no carga el tema", "Carga hoard-theme.css y pon class=\"h\" en <body>.", "The screen does not load the theme", "Load hoard-theme.css and put class=\"h\" on <body>."),
    "off-token": ("warn", 5, "Color fuera del tema", "Usa la variable --hoard-* que toque; si el color es un dato, data-look=\"data\".", "Colour outside the theme", "Use the right --hoard-* variable; if the colour is data, data-look=\"data\"."),
    "off-scale": ("warn", 5, "Tamaño de letra fuera de la escala", "Usa --hoard-f0 a --hoard-f4.", "Type size outside the scale", "Use --hoard-f0 to --hoard-f4."),
    "off-font": ("warn", 5, "Tipografía que no es la del tema", "font-family: var(--hoard-font-sans); los títulos, var(--hoard-font-serif).", "Typeface that is not the theme's", "font-family: var(--hoard-font-sans); titles, var(--hoard-font-serif)."),
    "off-radius": ("warn", 3, "Radio fuera de la escala", "3 insignia, 5 control, 7 menú, 11 ventana suelta.", "Radius outside the scale", "3 badge, 5 control, 7 menu, 11 loose window."),
    "accent-area": ("fail", 6, "Demasiado acento", "El acento solo en la acción principal y lo elegido.", "Too much accent", "Accent only on the main action and what is selected."),
    "middot": ("fail", 4, "Datos unidos con « · »", "Columnas, comas o dos líneas.", "Facts joined with “ · ”", "Columns, commas or two lines."),
    "long-dash": ("fail", 4, "Frase con guion largo", "Dos frases, dos puntos o una coma.", "Sentence with a long dash", "Two sentences, a colon or a comma."),
    "filler": ("fail", 5, "Dato de relleno", "Datos que parezcan de una persona.", "Filler data", "Data that could be a person's."),
    "serif-title": ("fail", 5, "Serif en un título de interfaz", "La letra del sistema; la serif, solo para textos que se leen.", "Serif in an interface title", "The system face; serif only for reading."),
    "mono-ornament": ("warn", 4, "Letra de ancho fijo de adorno", "Solo para código, rutas y cifras que se alinean.", "Decorative monospace", "Only for code, paths and aligned figures."),
    "loose-rows": ("fail", 6, "Filas demasiado altas", "Fila de 30 px (36 con miniatura).", "Rows too tall", "30 px rows (36 with a thumbnail)."),
    "empty-hole": ("warn", 4, "Hueco vacío en mitad del contenido", "Junta los bloques o enseña algo ahí.", "Empty hole in the middle of the content", "Bring the blocks together or show something there."),
    "all-centred": ("fail", 5, "Todo centrado", "A la izquierda; las cifras, a la derecha.", "Everything centred", "Left-aligned; figures to the right."),
    "figures-left": ("warn", 3, "Cifras sin alinear a la derecha", "Clase h-num en la columna.", "Figures not right-aligned", "Class h-num on the column."),
    "colour-dots": ("fail", 5, "Puntos de color delante de las líneas", "Una insignia con palabra, solo si cambia lo que harías.", "Coloured dots before each line", "A badge with a word, only if it changes what you would do."),
    "prose-on-glass": ("warn", 4, "Texto largo sobre cristal", "Lo que se lee, sobre una superficie opaca.", "Long text on glass", "What is read goes on an opaque surface."),
    "unnamed-icon": ("fail", 6, "Icono sin nombre", "aria-label o title.", "Icon without a name", "aria-label or title."),
    "invisible-focus": ("fail", 5, "Foco que no se ve", "Un contorno de 2px con el color de acento en :focus-visible.", "Focus that cannot be seen", "A 2px outline in the accent colour on :focus-visible."),
    "dead-button": ("fail", 9, "Botón que no hace nada", "Dale su acción o quítalo.", "Button that does nothing", "Give it its action or remove it."),
    "glow": ("fail", 9, "Halo de color", "Quita la sombra de color; marca el estado con el tono o el borde.", "Coloured glow", "Drop the coloured shadow; show state with tone or edge."),
    "blob": ("fail", 9, "Mancha difuminada de fondo", "Quítala.", "Blurred blob in the background", "Remove it."),
    "grid-backdrop": ("fail", 7, "Cuadrícula o trama decorativa de fondo", "Quítala; un fondo liso.", "Decorative grid or pattern behind the page", "Remove it; a plain surface."),
    "floating-shadow": ("warn", 3, "Sombra flotante en algo que no flota", "Sombra solo en lo que está por encima (menús, diálogos).", "Floating shadow on something that does not float", "Shadow only on what sits above (menus, dialogs)."),
    "pill": ("fail", 6, "Píldora", "Texto con su tono, o el radio del sistema; sin cápsula.", "Pill", "Plain text with its tone, or the system radius; no capsule."),
    "big-radius": ("warn", 4, "Esquinas demasiado redondas", "Usa el radio del sistema.", "Corners too round", "Use the system radius."),
    "mixed-radii": ("warn", 3, "Demasiados radios distintos", "Dos o tres radios en toda la app.", "Too many different radii", "Two or three radii across the app."),
    "side-stripe": ("fail", 6, "Filete de color en un lado", "Marca el estado con el tono del texto o un punto, no con una banda.", "Coloured stripe on one side", "Show state with the text tone or a dot, not a band."),
    "icon-tile": ("fail", 6, "Icono dentro de un cuadrito", "El icono suelto, o nada.", "Icon inside a little tile", "The icon on its own, or none."),
    "equal-cards": ("fail", 9, "Tarjetas iguales en cuadrícula", "Una lista o tabla densa, o tamaños según lo que pesa cada cosa.", "Identical cards in a grid", "A dense list or table, or sizes that follow what matters."),
    "figure-tiles": ("fail", 9, "Fila de cifras grandes con su etiqueta", "Las cifras en una línea de texto o dentro del contenido al que pertenecen.", "Row of big figures with labels", "Put the figures in a line of text or inside what they describe."),
    "box-in-box": ("fail", 6, "Cajas dentro de cajas", "Separa con espacio o una línea; deja una sola caja.", "Boxes inside boxes", "Separate with space or a line; keep one box."),
    "glass-on-glass": ("warn", 4, "Cristal sobre cristal", "Una sola capa de cristal; lo de dentro, sin desenfoque.", "Glass on glass", "One glass layer; what is inside has no blur."),
    "too-much-glass": ("warn", 4, "Demasiadas superficies de cristal", "Cristal solo en lo que flota por encima del contenido.", "Too many glass surfaces", "Glass only on what floats above the content."),
    "emoji": ("fail", 7, "Emoji en la interfaz", "Un icono de línea del sistema, o la palabra.", "Emoji in the interface", "A line icon from the system, or the word."),
    "huge-type": ("fail", 7, "Letra enorme", "Baja al tamaño de título del sistema; la jerarquía sale del peso y el tono.", "Oversized type", "Use the system title size; hierarchy comes from weight and tone."),
    "caps": ("fail", 5, "Mayúsculas decorativas", "Escribe la etiqueta normal, sin text-transform.", "Decorative capitals", "Write the label normally, without text-transform."),
    "wide-tracking": ("warn", 3, "Letras separadas de adorno", "letter-spacing: 0 en texto pequeño.", "Decorative letter spacing", "letter-spacing: 0 on small text."),
    "explaining-subtitle": ("fail", 6, "Subtítulo que explica la pantalla", "Quítalo, o cámbialo por un dato (cuántos, cuándo).", "Subtitle that explains the screen", "Remove it, or replace it with a fact (how many, when)."),
    "explaining-text": ("warn", 3, "Texto explicativo en la interfaz", "Si es ayuda, a un aviso al pasar o a los ajustes; si es contenido, márcalo con data-look=\"content\".", "Explanatory text in the interface", "If it is help, move it to a tooltip or settings; if it is content, mark it with data-look=\"content\"."),
    "slogan": ("fail", 6, "Frase de catálogo", "Di qué es o qué hace, sin adorno.", "Brochure phrase", "Say what it is or does, plainly."),
    "many-sizes": ("warn", 4, "Demasiados tamaños de letra", "Reduce a los de la escala.", "Too many type sizes", "Reduce to the scale."),
    "many-weights": ("warn", 3, "Demasiados pesos de letra", "Dos o tres pesos.", "Too many font weights", "Two or three weights."),
    "many-families": ("warn", 4, "Demasiadas familias tipográficas", "Una para la interfaz y, si hace falta, otra de ancho fijo.", "Too many typefaces", "One for the interface and, if needed, a monospace."),
    "centred-stack": ("fail", 6, "Pila centrada de título, frase y botón", "Alinéalo a la izquierda donde irá el contenido, con la acción al lado.", "Centred stack of title, sentence and button", "Align it left where the content will be, with the action beside it."),
    "content-low": ("warn", 5, "El contenido empieza demasiado abajo", "Sube la lista o el lienzo; cabecera en una sola línea.", "Content starts too low", "Move the list or canvas up; one-line header."),
    "many-primaries": ("fail", 5, "Varios botones principales en la misma zona", "Uno relleno por zona.", "Several primary buttons in the same area", "One filled button per area."),
    "many-accents": ("fail", 7, "Más de un color de acento", "Un acento; verde, ámbar y rojo solo para estados pequeños. Si el color es un dato, data-look=\"data\".", "More than one accent colour", "One accent; green, amber and red only for small states. If the colour is data, data-look=\"data\"."),
    "stock-violet": ("warn", 6, "Violeta de serie como color principal", "Usa el acento de la app.", "Stock violet as the main colour", "Use the app's accent."),
    "endless-motion": ("fail", 6, "Movimiento que no acaba", "Que se mueva solo al cambiar algo.", "Motion that never ends", "Move only when something changes."),
    "slow-transition": ("warn", 3, "Transición lenta", "Entre 120 y 240 ms.", "Slow transition", "Between 120 and 240 ms."),
    "transition-all": ("warn", 2, "transition: all", "Nombra las propiedades que cambian.", "transition: all", "Name the properties that change."),
    "hover-lift": ("fail", 5, "Se levanta o crece al pasar el ratón", "Cambia el tono, no el sitio ni el tamaño.", "Lifts or grows on hover", "Change the tone, not the place or the size."),
    "sideways-scroll": ("fail", 10, "La página se desplaza de lado", "min-width: 0 en los hijos flexibles y overflow propio en lo ancho.", "The page scrolls sideways", "min-width: 0 on flexible children and their own overflow for wide things."),
    "off-screen": ("fail", 8, "Se sale de la pantalla", "Deja que encoja o que pase a otra línea.", "Runs off the screen", "Let it shrink or wrap."),
    "cut-text": ("fail", 7, "Texto cortado", "Que la caja crezca con el texto, o puntos suspensivos con el texto completo en title.", "Text cut off", "Let the box grow, or use an ellipsis with the full text in title."),
    "ellipsis-no-title": ("warn", 2, "Texto recortado sin forma de leerlo entero", "Pon el texto completo en title.", "Truncated text with no way to read it whole", "Put the full text in title."),
    "overlap": ("fail", 8, "Textos encimados", "Dales sitio propio.", "Text on top of text", "Give each its own space."),
    "small-target": ("fail", 5, "Botón demasiado pequeño para el dedo", "Amplía la zona táctil.", "Target too small for a finger", "Enlarge the touch area."),
    "raw-control": ("fail", 6, "Control del navegador sin estilo", "font: inherit y los tokens del sistema.", "Unstyled browser control", "font: inherit and the system tokens."),
    "leaked-value": ("fail", 9, "Valor interno a la vista", "Trata el dato que falta.", "Internal value on screen", "Handle the missing value."),
    "raw-key": ("fail", 8, "Clave sin traducir a la vista", "Añade el texto en los dos idiomas.", "Untranslated key on screen", "Add the text in both languages."),
    "untranslated": ("fail", 5, "Texto en el otro idioma", "Pásalo por los textos de la app.", "Text in the other language", "Route it through the app's strings."),
    "contrast": ("fail", 8, "Texto con poco contraste", "Sube el tono del texto hasta 4,5:1 (3:1 si es grande).", "Low text contrast", "Raise the text tone to 4.5:1 (3:1 when large)."),
    "busy-behind": ("warn", 4, "Texto sobre un fondo con dibujo", "Cristal más opaco o un fondo liso debajo.", "Text over a busy background", "More opaque glass or a plain surface under it."),
    "ramp": ("warn", 5, "Degradado o luz visible en la imagen", "Si no es un reflejo del sistema, déjalo plano.", "Gradient or light visible in the picture", "If it is not a system highlight, make it flat."),
    "equal-boxes": ("warn", 6, "Cajas iguales en fila", "Una lista densa, o tamaños según lo que pesa cada cosa.", "Equal boxes in a row", "A dense list, or sizes that follow what matters."),
}
LEVELS = {"fail": 0, "warn": 1}
WORDS = {
    "es": {"fail": "FALLO", "warn": "REVISA", "clean": "limpia", "some": "le quedan señales", "generated": "parece generada", "dark": "oscuro", "light": "claro", "more": "y {n} más"},
    "en": {"fail": "FAULT", "warn": "CHECK", "clean": "clean", "some": "some signs left", "generated": "looks generated", "dark": "dark", "light": "light", "more": "and {n} more"},
}


def limits(over: Optional[dict] = None) -> dict[str, Any]:
    """The limits of a profile (``{"profile": "hoard" | "app" | "page", …}``) with whatever else is given on top."""
    over = dict(over or {})
    return {**PROFILES[over.pop("profile", None) or "app"], **over}


# ------------------------------------------------------------------------------------------------ what was measured, in words

def _n(v: Any) -> str:
    if isinstance(v, float):
        return f"{v:.3g}"
    return str(v)


def measured(rule: str, g: dict, lang: str) -> str:
    es = lang == "es"
    get = g.get
    try:
        if rule in ("gradient", "gradient-text", "ramp"):
            return f"{get('from')} → {get('to')}" + (f" {get('layer')}" if get("layer") else "")
        if rule == "glow":
            return f"{get('prop')} {get('color')} α{get('alpha')}" + (f" {_n(get('blur'))}px" if get("blur") else "")
        if rule == "blob":
            return f"blur {_n(get('blur'))}px"
        if rule == "floating-shadow":
            return f"{_n(get('blur'))}px α{get('alpha')}"
        if rule == "pill":
            return (f"radio {get('radius')} en {get('height')} px de alto" if es else f"radius {get('radius')} on {get('height')}px height")
        if rule == "big-radius":
            return f"radio {get('radius')} px" if es else f"radius {get('radius')}px"
        if rule == "mixed-radii":
            return ", ".join(map(str, get("values", []))) + " px"
        if rule == "side-stripe":
            return f"{_n(get('width'))}px {get('color')}"
        if rule == "icon-tile":
            return f"{get('size')} px × {get('n')}"
        if rule in ("equal-cards", "figure-tiles", "equal-boxes"):
            w, h = get("size", [0, 0])
            return (f"{get('n')} de {w}×{h} px, {get('per_row')} por fila" if es else f"{get('n')} of {w}×{h}px, {get('per_row')} per row")
        if rule == "box-in-box":
            return (f"{get('levels')} niveles: " if es else f"{get('levels')} levels: ") + " > ".join(get("chain", [])[-4:])
        if rule == "glass-on-glass":
            return ("dentro de " if es else "inside ") + str(get("inside"))
        if rule == "emoji":
            return str(get("char"))
        if rule in ("huge-type", "too-much-glass", "many-sizes", "many-weights", "content-low", "slow-transition", "many-primaries"):
            have = get("size") or get("n") or get("y") or get("ms")
            unit = " px" if rule in ("huge-type", "content-low") else (" ms" if rule == "slow-transition" else "")
            tail = f": {', '.join(map(_n, get('sizes') or get('weights') or get('labels') or []))}" if (get("sizes") or get("weights") or get("labels")) else ""
            return f"{_n(have)}{unit} ({'máx.' if es else 'max'} {_n(get('max'))}){tail}"
        if rule == "off-token":
            use = {"fill": "relleno", "text": "texto"}.get(get("as"), get("as")) if es else get("as")
            return f"{get('color')} α{get('alpha')} ({use}), {get('uses')} " + ("usos" if es else "uses")
        if rule == "off-scale":
            return f"{_n(get('size'))} px, {get('uses')} " + ("usos" if es else "uses") + (" (escala " if es else " (scale ") + ", ".join(map(_n, get("scale", []))) + ")"
        if rule in ("off-font", "serif-title", "mono-ornament"):
            return str(get("font"))
        if rule == "off-radius":
            return f"{_n(get('radius'))} px, {get('uses')} " + ("usos" if es else "uses")
        if rule == "accent-area":
            return f"{_n(get('share'))} % (" + ("máx." if es else "max") + f" {_n(get('max'))} %)"
        if rule == "loose-rows":
            return (f"{get('height')} px de alto, {get('seen')} a la vista de {get('n')}" if es else f"{get('height')}px tall, {get('seen')} in view of {get('n')}")
        if rule == "figures-left":
            return f"{get('n')} " + ("cifras a la izquierda" if es else "figures on the left")
        if rule == "empty-hole":
            return f"{get('height')} px"
        if rule == "all-centred":
            return f"{get('n')} " + ("de" if es else "of") + f" {get('of')}"
        if rule == "unnamed-icon":
            return "×".join(map(str, get("size", []))) + " px"
        if rule == "grey-gradient":
            return f"{get('from')} → {get('to')}"
        if rule == "no-system":
            return str(get("needs"))
        if rule == "invisible-focus":
            return "sin cambio al enfocar" if es else "no change on focus"
        if rule == "dead-button":
            return "sin cambio en la página ni petición" if es else "no change in the page, no request"
        if rule == "caps":
            return f"{get('via')} {_n(get('size'))}px"
        if rule == "wide-tracking":
            return f"{get('em')}em"
        if rule == "explaining-subtitle":
            return (f"{get('words')} palabras bajo «{get('under')}»" if es else f"{get('words')} words under “{get('under')}”")
        if rule == "explaining-text":
            return f"{get('chars')} " + ("caracteres" if es else "characters")
        if rule == "slogan":
            return f"«{get('match')}»" if es else f"“{get('match')}”"
        if rule == "many-families":
            return ", ".join(get("families", []))
        if rule == "centred-stack":
            names = {"icon": "icono", "title": "título", "text": "frase", "button": "botón"} if es else {}
            return " + ".join(names.get(p, p) for p in get("parts", []))
        if rule == "many-accents":
            return (f"{get('other')} además de {get('main')}, {get('uses')} usos" if es else f"{get('other')} besides {get('main')}, {get('uses')} uses")
        if rule == "stock-violet":
            return str(get("color"))
        if rule == "endless-motion":
            return f"{get('name')} {get('ms')}ms ∞"
        if rule == "transition-all":
            return f"{get('n')} " + ("elementos" if es else "elements")
        if rule == "hover-lift":
            return ", ".join(r.split("{", 1)[-1].rstrip("}") if "{" in r else r for r in get("rules", [])[:2])
        if rule == "sideways-scroll":
            return f"+{get('px')} px: " + ", ".join(get("culprits", [])[:3])
        if rule == "off-screen":
            return f"+{get('px')} px"
        if rule == "cut-text":
            return f"{get('px')} px ({get('axis')})"
        if rule == "ellipsis-no-title":
            return f"{get('hidden')} % " + ("oculto" if es else "hidden")
        if rule == "overlap":
            return (f"con «{get('with')}»" if es else f"with “{get('with')}”")
        if rule == "small-target":
            return f"{'×'.join(map(str, get('size', [])))} px ({'mín.' if es else 'min'} {_n(get('min'))})"
        if rule == "raw-control":
            return str(get("control")) + (f" {get('font')}" if get("font") else "")
        if rule in ("leaked-value", "raw-key"):
            return str(get("value"))
        if rule == "contrast":
            r = f"{get('ratio'):.2f}"
            return f"{r.replace('.', ',') if es else r}:1 ({get('ink')} / {get('ground')})"
        if rule == "busy-behind":
            return f"σ {_n(get('noise'))}"
    except Exception:  # noqa: BLE001 — a missing number must not hide the fault
        pass
    return ", ".join(f"{k} {_n(v)}" for k, v in g.items() if not isinstance(v, (list, dict)))


# ------------------------------------------------------------------------------------------------ the picture

def _np():
    try:
        import numpy
        return numpy
    except ImportError:
        return None


def _lum(c: Iterable[float]) -> float:
    v = [x / 255 for x in c]
    v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def ratio(a: Iterable[float], b: Iterable[float]) -> float:
    x, y = _lum(a), _lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def _hex(c: Iterable[float]) -> str:
    return "#" + "".join(f"{max(0, min(255, int(round(float(v))))):02x}" for v in c)


def _oklch(np, a):
    v = a / 255.0
    v = np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    r, g, b = v[..., 0], v[..., 1], v[..., 2]
    l = np.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b)
    m = np.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b)
    s = np.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s
    return L, np.hypot(A, B), (np.degrees(np.arctan2(B, A)) + 360) % 360


def picture_text(np, img, texts: list[dict]) -> list[dict]:
    """Contrast of every text against what is really painted behind it, glass and pictures included."""
    H, W = img.shape[:2]
    out: list[dict] = []
    for t in texts:
        x, y, w, h = t["box"]
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
        if x1 - x0 < 3 or y1 - y0 < 4:
            continue
        if t["alpha"] < 0.05:
            continue  # painted by its background: gradient-text already says so
        crop = img[y0:y1, x0:x1].reshape(-1, 3).astype(np.float32)
        key = (crop[:, 0].astype(int) >> 3) * 1024 + (crop[:, 1].astype(int) >> 3) * 32 + (crop[:, 2].astype(int) >> 3)
        vals, counts = np.unique(key, return_counts=True)
        ground = crop[key == vals[counts.argmax()]].mean(axis=0)
        ink = np.array(t["ink"], np.float32) * t["alpha"] + ground * (1 - t["alpha"])
        far = float(np.linalg.norm(ink - ground))
        if far < 1:
            seen = True
        else:
            seen = float(np.linalg.norm(crop - ink, axis=1).min()) < far * 0.55
        if not seen:
            continue  # something covers it, or it is not painted yet
        big = t["fs"] >= 24 or (t["fs"] >= 18.66 and t["fw"] >= 700)
        need = 3.0 if big else 4.5
        r = float(ratio(ink, ground))
        place = {"sel": t["sel"], "text": t["text"], "box": t["box"], "el": t.get("el")}
        if r < need - 0.05 and not t.get("content"):
            out.append({"rule": "contrast", **place, "got": {"ratio": round(r, 2), "need": need, "ink": _hex(ink), "ground": _hex(ground)}})
        # What is painted behind, with the letters left out: only pixels on the far side of the ink count.
        toward = (crop - ground) @ ((ink - ground) / max(far, 1e-3))
        behind = crop[(toward < far * 0.25)].mean(axis=1)
        noise = float(behind.std()) if len(behind) > 40 else 0.0
        if noise > 16 and not t.get("content"):
            out.append({"rule": "busy-behind", **place, "got": {"noise": round(noise, 1)}})
    return out


def ramps(np, img, skip: list[list[int]], cell: int = 8) -> list[dict]:
    """Areas whose colour slides smoothly: fills with a gradient, halos, light spots. Pictures and glass are passed in ``skip``."""
    H, W = (img.shape[0] // cell) * cell, (img.shape[1] // cell) * cell
    if H < cell * 12 or W < cell * 12:
        return []
    b = img[:H, :W].reshape(H // cell, cell, W // cell, cell, 3).astype(np.float32)
    mean, flat = b.mean(axis=(1, 3)), b.std(axis=(1, 3)).max(axis=-1) < 2.4
    mask = np.zeros(flat.shape, bool)
    for axis in (0, 1):
        m, f = (mean, flat) if axis == 0 else (mean.transpose(1, 0, 2), flat.T)
        hit = np.zeros(f.shape, bool)
        d = np.diff(m, axis=0)
        calm = f[1:] & f[:-1] & (np.abs(d).max(axis=-1) < 5)
        for c in range(3):
            dc = d[..., c]
            for col in np.nonzero((calm & (np.abs(dc) >= 0.12)).sum(axis=0) >= 9)[0]:
                v, ok = dc[:, col].tolist(), calm[:, col].tolist()
                i, n = 0, len(v)
                while i < n:
                    if not ok[i] or abs(v[i]) < 0.12:
                        i += 1
                        continue
                    up, j, total, idle = v[i] > 0, i, 0.0, 0
                    while j < n and ok[j] and idle < 3 and (abs(v[j]) < 0.12 or (v[j] > 0) == up):
                        idle = idle + 1 if abs(v[j]) < 0.12 else 0
                        total += v[j]
                        j += 1
                    if j - i >= 9 and abs(total) >= 12:
                        hit[i:j + 1, col] = True
                    i = max(j, i + 1)
        mask |= hit if axis == 0 else hit.T
    for x, y, w, h in skip:
        mask[max(0, y // cell):max(0, (y + h) // cell + 1), max(0, x // cell):max(0, (x + w) // cell + 1)] = False
    out = []
    for cells in _blobs(np, mask, 70):
        ys, xs = cells[:, 0], cells[:, 1]
        px = mean[ys, xs]
        L, C, Hh = _oklch(np, px)
        lo, hi = px[L.argmin()], px[L.argmax()]
        out.append({"rule": "ramp", "sel": "", "text": "", "box": [int(xs.min() * cell), int(ys.min() * cell), int((xs.max() - xs.min() + 1) * cell), int((ys.max() - ys.min() + 1) * cell)],
                    "got": {"from": _hex(lo), "to": _hex(hi), "chroma": round(float(C.max()), 3)}})
    return sorted(out, key=lambda r: -r["box"][2] * r["box"][3])[:6]


def _blobs(np, mask, least: int) -> list:
    todo, out = mask.copy(), []
    H, W = mask.shape
    for y0, x0 in zip(*np.nonzero(mask)):
        if not todo[y0, x0]:
            continue
        todo[y0, x0] = False
        stack, cells = [(int(y0), int(x0))], []
        while stack:
            y, x = stack.pop()
            cells.append((y, x))
            for yy, xx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= yy < H and 0 <= xx < W and todo[yy, xx]:
                    todo[yy, xx] = False
                    stack.append((yy, xx))
        if len(cells) >= least:
            out.append(np.array(cells))
    return out


def equal_boxes(np, img, cell: int = 4) -> list[dict]:
    """Rows of three or more equal boxes, found in the picture alone."""
    a = img[::cell, ::cell].astype(int)
    key = (a[..., 0] // 3) * 65536 + (a[..., 1] // 3) * 256 + a[..., 2] // 3
    vals, counts = np.unique(key, return_counts=True)
    rects = []
    for v in vals[counts.argsort()[::-1]][1:14]:
        for c in _blobs(np, key == v, 260):
            y0, x0, y1, x1 = c[:, 0].min(), c[:, 1].min(), c[:, 0].max(), c[:, 1].max()
            w, h = x1 - x0 + 1, y1 - y0 + 1
            if len(c) > 0.45 * w * h and w * cell > 90 and h * cell > 48 and w * cell < img.shape[1] * 0.6:
                rects.append((int(x0) * cell, int(y0) * cell, int(w) * cell, int(h) * cell))
    out, used = [], set()
    for i, r in enumerate(rects):
        same = [j for j, s in enumerate(rects) if j not in used and abs(s[2] - r[2]) <= 8 and abs(s[3] - r[3]) <= 8]
        row = [j for j in same if abs(rects[j][1] - r[1]) <= 8]
        if len(same) >= 3 and len(row) >= 3:
            used |= set(same)
            x0, y0 = min(rects[j][0] for j in same), min(rects[j][1] for j in same)
            x1, y1 = max(rects[j][0] + rects[j][2] for j in same), max(rects[j][1] + rects[j][3] for j in same)
            out.append({"rule": "equal-boxes", "sel": "", "text": "", "box": [x0, y0, x1 - x0, y1 - y0], "got": {"n": len(same), "size": [r[2], r[3]], "per_row": len(row)}})
    return out


def picture_hues(np, img) -> list[dict]:
    a = img[::3, ::3].reshape(-1, 3).astype(np.float32)
    L, C, Hh = _oklch(np, a)
    on = (C > 0.075) & (L > 0.15) & (L < 0.97)
    out = []
    if not on.any():
        return out
    hist, _ = np.histogram(Hh[on], bins=24, range=(0, 360))
    left = hist.astype(float)
    while left.max() > len(a) * 0.0008 and len(out) < 8:
        k = int(left.argmax())
        near = [(k - 1) % 24, k, (k + 1) % 24]
        pick = on & np.isin((Hh // 15).astype(int) % 24, near)
        out.append({"hue": k * 15 + 7, "hex": _hex(np.median(a[pick], axis=0)), "share": round(float(left[near].sum()) / len(a), 4)})
        left[near] = 0
    return out


def detail_share(np, img) -> float:
    c = 16
    H, W = (img.shape[0] // c) * c, (img.shape[1] // c) * c
    if not H or not W:
        return 0.0
    b = img[:H, :W].mean(axis=2).reshape(H // c, c, W // c, c)
    return round(float((b.std(axis=(1, 3)) > 3).mean()), 3)


def look_at_picture(path: Path, lang: str = "es", limits_: Optional[dict] = None) -> dict:
    """A capture alone: gradients, halos, equal boxes, colours at work and how much of it carries something."""
    from PIL import Image
    np = _np()
    if np is None:
        raise RuntimeError("numpy is needed to measure a picture")
    img = np.asarray(Image.open(path).convert("RGB"))
    hits = ramps(np, img, []) + equal_boxes(np, img)
    hues = picture_hues(np, img)
    state = lambda h: 10 <= h <= 45 or 55 <= h <= 100 or 130 <= h <= 170  # noqa: E731
    extra = [h for h in hues[1:] if not (state(h["hue"]) and h["share"] < 0.004)]
    if len(extra) >= 2:
        hits += [{"rule": "many-accents", "sel": "", "text": "", "box": None, "got": {"main": hues[0]["hex"], "other": h["hex"], "uses": f"{h['share'] * 100:.1f} %"}} for h in extra[:3]]
    if hues and 270 < hues[0]["hue"] < 320 and hues[0]["share"] > 0.004:
        hits.append({"rule": "stock-violet", "sel": "", "text": "", "box": None, "got": {"color": hues[0]["hex"]}})
    screen = {"width": int(img.shape[1]), "height": int(img.shape[0]), "scheme": "", "hits": hits, "hues": hues, "detail": detail_share(np, img[:1200]), "shot": str(path), "stats": {}}
    return report([screen], lang=lang, source=str(path), only_picture=True)


# ------------------------------------------------------------------------------------------------ a page

def check_page(page, *, scheme: str = "", root: Optional[str] = None, ignore: str = "", lang: str = "es", limits_: Optional[dict] = None,
               out: Optional[Path] = None, name: str = "", full: bool = True) -> dict:
    """Measure the page as it is now (Playwright, sync). Returns one screen; pass a list of them to ``report``."""
    cfg = {"limits": limits(limits_), "root": root, "ignore": ignore, "lang": lang}
    data = page.evaluate(PROBE, cfg)
    tall = min(int(data["page"]["doc"][1]), 6000)
    shot = page.screenshot(type="png", animations="disabled", **({"clip": {"x": 0, "y": 0, "width": data["page"]["width"], "height": tall}, "full_page": True} if full else {}))
    off = set(cfg["limits"].get("off") or [])
    data["hits"] = [h for h in data["hits"] if h["rule"] not in off]
    screen = {"width": data["page"]["width"], "height": data["page"]["height"], "scheme": scheme, "hits": data["hits"], "hues": data["hues"], "stats": data["stats"],
              "page": data["page"], "name": name}
    np = _np()
    if np is not None:
        import io
        from PIL import Image
        im = Image.open(io.BytesIO(shot)).convert("RGB")
        img = np.asarray(im)
        screen["detail"] = detail_share(np, img[: data["page"]["height"]])
        screen["hits"] = screen["hits"] + picture_text(np, img, data["texts"])
        known = [h["box"] for h in data["hits"] if h["rule"] in ("gradient", "glow", "blob", "grid-backdrop", "floating-shadow") and h.get("box")]
        pad = [[b[0] - 60, b[1] - 60, b[2] + 120, b[3] + 120] for b in known]
        if not root:
            chroma = float(cfg["limits"].get("gradient_chroma") or 0.035)
            screen["hits"] += [r for r in ramps(np, img, data["media"] + pad) if r["got"]["chroma"] > chroma + 0.01]
    try:
        repair.attach(screen["hits"], page.evaluate(ORIGIN, repair.questions(screen["hits"])))
    except Exception:  # noqa: BLE001 — a page that will not say where its styles are still gets its report
        pass
    if out:
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        stem = re.sub(r"[^\w-]+", "-", "-".join(x for x in (name, str(screen["width"]), scheme) if x)) or "screen"
        screen["shot"] = str(out / f"{stem}.jpg")
        marked = annotate(shot, screen["hits"], out / f"{stem}-marks.jpg")
        from PIL import Image
        import io
        Image.open(io.BytesIO(shot)).convert("RGB").save(screen["shot"], quality=82)
        if marked:
            screen["marks"] = str(marked)
    return screen


def annotate(shot: bytes, hits: list[dict], path: Path) -> Optional[Path]:
    """The capture with a numbered frame on each fault. The numbers match the order of ``report``'s findings."""
    import io
    from PIL import Image, ImageDraw
    boxes = [(h["rule"], h["box"]) for h in hits if h.get("box")]
    if not boxes:
        return None
    im = Image.open(io.BytesIO(shot)).convert("RGB")
    d = ImageDraw.Draw(im)
    order = {r: i + 1 for i, r in enumerate(sorted({r for r, _ in boxes}, key=lambda r: (LEVELS[RULES[r][0]], -RULES[r][1], r)))}
    seen: dict[str, int] = {}
    for rule, (x, y, w, h) in boxes:
        seen[rule] = seen.get(rule, 0) + 1
        if seen[rule] > 14:
            continue
        c = (255, 70, 60) if RULES[rule][0] == "fail" else (255, 176, 32)
        d.rectangle([x, y, x + max(2, w) - 1, y + max(2, h) - 1], outline=c, width=2)
        d.rectangle([x, max(0, y - 13), x + 7 * len(str(order[rule])) + 7, max(0, y - 13) + 13], fill=c)
        d.text((x + 4, max(0, y - 13) + 1), str(order[rule]), fill=(0, 0, 0))
    im.save(path, quality=80)
    return path


def report(screens: list[dict], *, lang: str = "es", source: str = "", skip: Iterable[str] = (), only_picture: bool = False, limits_: Optional[dict] = None) -> dict:
    """Join the faults of every width and scheme, one entry per kind of fault and place."""
    lang = lang if lang in WORDS else "es"
    ti, fi = (2, 3) if lang == "es" else (4, 5)
    skip = set(skip or ())
    groups: dict[str, dict] = {}
    for s in screens:
        where = " ".join(x for x in (s.get("name") or "", str(s["width"]), WORDS[lang].get(s.get("scheme") or "", s.get("scheme") or "")) if x)
        for h in s["hits"]:
            rule = h["rule"]
            if rule in skip or rule not in RULES:
                continue
            level, weight = RULES[rule][:2]
            g = groups.setdefault(rule, {"rule": rule, "level": level, "weight": weight, "title": RULES[rule][ti], "fix": RULES[rule][fi], "count": 0, "screens": [], "_sites": {}})
            if where not in g["screens"]:
                g["screens"].append(where)
            key = (h.get("sel") or "", (h.get("text") or "")[:40] if rule in ("slogan", "explaining-subtitle", "explaining-text", "untranslated", "leaked-value", "raw-key", "contrast") else "")
            site = g["_sites"].setdefault(key, {"sel": h.get("sel") or "", "text": h.get("text") or "", "box": h.get("box"), "screen": where, "measured": measured(rule, h.get("got") or {}, lang), "got": h.get("got") or {}, "n": 0})
            if h.get("at") and "at" not in site:
                site["at"] = h["at"]
            if site["screen"] == where:
                site["n"] += 1
    findings = []
    for g in groups.values():
        sites = sorted(g.pop("_sites").values(), key=lambda s: -s["n"])
        g["count"] = sum(s["n"] for s in sites)
        g["sites"] = sites
        findings.append(g)
    findings.sort(key=lambda g: (LEVELS[g["level"]], -g["weight"], g["rule"]))
    score = min(100, round(sum(g["weight"] * (1 + 0.25 * min(4, math.log2(max(1, g["count"])))) for g in findings)))
    fails = [g for g in findings if g["level"] == "fail"]
    verdict = "clean" if not fails and score < 12 else ("generated" if score >= 45 or len(fails) >= 6 else "some")
    return {"ok": True, "source": source, "verdict": verdict, "verdict_text": WORDS[lang][verdict], "score": score, "faults": len(fails), "checks": len(findings) - len(fails), "findings": findings,
            "fixes": repair.plan({"findings": findings}, limits(limits_)), "only_picture": only_picture, "screens": [{k: s.get(k) for k in ("name", "width", "height", "scheme", "detail", "hues", "stats", "shot", "marks", "page") if s.get(k) is not None} for s in screens]}


def as_text(rep: dict, lang: str = "es", sites: int = 4) -> str:
    w = WORDS[lang if lang in WORDS else "es"]
    head = f"{rep['source']}: {rep['verdict_text']} · {rep['score']}/100 · " + (f"{rep['faults']} fallos, {rep['checks']} por revisar" if lang == "es" else f"{rep['faults']} faults, {rep['checks']} to check")
    lines = [head]
    for i, f in enumerate(rep["findings"], 1):
        lines.append(f"{i}. {w[f['level']]} {f['title']} ({f['rule']}) ×{f['count']} · {', '.join(f['screens'][:4])}")
        for s in f["sites"][:sites]:
            place = s["sel"] or "—"
            text = f" «{s['text'][:60]}»" if s["text"] else ""
            at = f" en {s['box'][0]},{s['box'][1]} {s['box'][2]}×{s['box'][3]}" if s.get("box") and lang == "es" else (f" at {s['box'][0]},{s['box'][1]} {s['box'][2]}×{s['box'][3]}" if s.get("box") else "")
            lines.append(f"   {place}{text}{at} · {s['measured']}" + (f" ×{s['n']}" if s["n"] > 1 else ""))
        if len(f["sites"]) > sites:
            lines.append("   " + w["more"].format(n=len(f["sites"]) - sites))
        lines.append(f"   → {f['fix']}")
    marks = [s["marks"] for s in rep["screens"] if s.get("marks")]
    if marks:
        lines.append(("Marcadas: " if lang == "es" else "Marked: ") + " ".join(marks))
    return "\n".join(lines)


BUTTONS = """([root, ignore]) => [...document.querySelectorAll('button,[role=button],summary')].filter(b => b.offsetParent !== null && !b.disabled && b.getAttribute('aria-disabled') !== 'true'
  && (!root || b.closest(root)) && !(ignore && b.closest(ignore)) && !b.closest('[data-look=content]')).map(b => { const r = b.getBoundingClientRect(); let s = b.tagName.toLowerCase(); if (b.id) s += '#' + b.id; for (const c of [...b.classList].slice(0, 2)) s += '.' + c;
  return { sel: s, text: (b.getAttribute('aria-label') || b.textContent || b.title || '').trim().slice(0, 60), box: [r.x + scrollX, r.y + scrollY, r.width, r.height].map(Math.round), on: ['aria-pressed', 'aria-selected', 'aria-current', 'aria-checked'].some(a => /^(true|page)$/.test(b.getAttribute(a) || '')) }; })"""
PRESS = """async ([i, root, ignore]) => { const b = [...document.querySelectorAll('button,[role=button],summary')].filter(b => b.offsetParent !== null && !b.disabled && b.getAttribute('aria-disabled') !== 'true' && (!root || b.closest(root)) && !(ignore && b.closest(ignore)) && !b.closest('[data-look=content]'))[i];
  if (!b) return null; const snap = () => location.href + document.documentElement.outerHTML + [...document.querySelectorAll('input,textarea,select')].map(e => e.value + e.checked).join() + [...document.querySelectorAll('*')].reduce((n, e) => n + e.scrollTop, scrollY) + (document.activeElement?.tagName || '');
  const a = snap(); b.click(); await new Promise(r => setTimeout(r, 260)); return a !== snap(); }"""


def press_all(page, most: int, root: Optional[str] = None, ignore: str = "") -> list[dict]:
    """Press every button of the screen, one at a time from the same starting point. Nothing is written: requests other than reads are cut, and
    trying one counts as doing something."""
    asked: list[str] = []
    page.route("**/*", lambda route: route.fallback() if route.request.method in ("GET", "HEAD", "OPTIONS") else (asked.append(route.request.url), route.abort())[1])
    page.on("dialog", lambda d: (asked.append("dialog"), d.dismiss()))
    page.on("popup", lambda p: (asked.append("popup"), p.close()))
    page.on("download", lambda d: asked.append("download"))
    page.on("filechooser", lambda f: asked.append("file"))
    page.on("request", lambda q: asked.append(q.url) if q.resource_type in ("fetch", "xhr") else None)
    here, out, dirty = page.url, [], False
    buttons = page.evaluate(BUTTONS, [root, ignore])[:most]
    for i, b in enumerate(buttons):
        try:
            if dirty:
                page.goto("about:blank")
                page.goto(here, wait_until="load", timeout=20000)
                page.wait_for_timeout(500)
                now = page.evaluate(BUTTONS, [root, ignore])
                if i >= len(now) or now[i]["text"] != b["text"]:
                    continue
            asked.clear()
            changed = page.evaluate(PRESS, [i, root, ignore])
            dirty = bool(changed) or bool(asked)
            if changed is False and not asked and not b["on"]:
                out.append({"rule": "dead-button", "sel": b["sel"], "text": b["text"], "box": b["box"], "got": {}})
        except Exception:  # noqa: BLE001 — it navigated or closed: it did something
            dirty = True
    return out


SETTLE = "() => Promise.race([Promise.all([document.fonts ? document.fonts.ready : 0, ...document.getAnimations().filter(a => { const t = a.effect && a.effect.getComputedTiming(); return t && t.iterations !== Infinity; }).map(a => a.finished.catch(() => 0))]), new Promise(r => setTimeout(r, 1500))]).then(() => true)"
SET_SCHEME = """(s) => { const r = document.documentElement; for (const k of ['data-theme', 'data-scheme', 'data-color-scheme', 'data-mode']) if (r.hasAttribute(k)) r.setAttribute(k, s);
  if (r.classList.contains('dark') || r.classList.contains('light')) { r.classList.remove('dark', 'light'); r.classList.add(s); } }"""


# The pages the menu of an application leads to. A button counts only when it looks like the one marked as the current page, and never one that makes or removes.
SECTIONS = r"""() => {
  const asked = performance.getEntriesByType('navigation')[0]?.name || '';
  const out = [], seen = new Set([location.href, asked, asked.replace(/#.*$/, '')]);  // the name of the application leads back to the first page
  const shown = (e) => { const b = e.getBoundingClientRect(); return b.width > 8 && b.height > 8 && getComputedStyle(e).visibility !== 'hidden'; };
  const name = (e) => (e.innerText || e.getAttribute('aria-label') || e.title || '').trim().split('\n')[0].slice(0, 60);
  for (const e of document.querySelectorAll(':is(nav, aside, header, [role=navigation]) a[href]')) {
    const url = new URL(e.href, location.href);
    if (url.origin !== location.origin || e.target === '_blank' || e.hasAttribute('download') || seen.has(url.href) || !shown(e) || !name(e)) continue;
    if (url.pathname.includes('/api/') || (/\.\w{2,5}$/.test(url.pathname) && !/\.html?$/.test(url.pathname))) continue;
    seen.add(url.href); out.push({ title: name(e), url: url.href });
  }
  if (out.length < 2) for (const now of document.querySelectorAll(':is(nav, aside, [role=tablist]) button:is([aria-current=page], [aria-current=true], [aria-selected=true], [aria-pressed=true])')) {
    for (const e of now.closest('nav, aside, [role=tablist]').querySelectorAll('button')) {
      const text = name(e);
      if (e === now || e.disabled || e.className !== now.className && e.getAttribute('role') !== 'tab' || !shown(e) || !text || seen.has(text) || /^[+\d]|nuev|crear|añadir|borrar|quitar|new|create|add|delete|remove/i.test(text)) continue;
      seen.add(text); out.push({ title: text, click: text });
    }
  }
  return out.slice(0, 40);
}"""


def check(target: str, *, widths: Iterable[int] = (1440, 390), schemes: Iterable[str] = ("dark",), height: int = 0, wait: int = 900, click: Iterable[str] = (), root: Optional[str] = None,
          ignore: str = "", lang: str = "es", script: str = "", skip: Iterable[str] = (), limits_: Optional[dict] = None, out: Optional[Path] = None, name: str = "", html: Optional[str] = None,
          browser=None, prepare=None, locale: str = "", headers: Optional[dict] = None, press: bool = False) -> dict:
    """Open ``target`` (URL, HTML file or picture) at each width and scheme and measure it."""
    path = Path(target) if target and not re.match(r"^[a-z]+://", target) else None
    if path is not None and path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
        return look_at_picture(path, lang, limits_)
    if browser is not None:
        return _with(browser, target, path, html, widths, schemes, height, wait, click, root, ignore, lang, script, skip, limits_, out, name, locale, headers, prepare, press)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        try:
            return _with(b, target, path, html, widths, schemes, height, wait, click, root, ignore, lang, script, skip, limits_, out, name, locale, headers, prepare, press)
        finally:
            b.close()


def _with(browser, target, path, html, widths, schemes, height, wait, click, root, ignore, lang, script, skip, limits_, out, name, locale, headers, prepare=None, press=False) -> dict:
    screens, sections = [], []
    for width in widths:
        for scheme in schemes:
            ctx = browser.new_context(viewport={"width": int(width), "height": int(height) or (844 if int(width) <= 520 else 900)}, color_scheme=scheme, locale=locale or ("es-ES" if lang == "es" else "en-GB"),
                                      has_touch=int(width) <= 520, extra_http_headers=headers or None)
            try:
                if prepare is not None:
                    prepare(ctx)
                page = ctx.new_page()
                if html is not None:
                    page.set_content(html, wait_until="load")
                else:
                    page.goto(path.resolve().as_uri() if path is not None else target, wait_until="load", timeout=45000)
                try:
                    page.wait_for_load_state("networkidle", timeout=4000)
                except Exception:  # noqa: BLE001 — a live page never goes idle
                    pass
                page.evaluate(SET_SCHEME, scheme)
                if script:
                    page.evaluate(script)
                for c in click or ():
                    loc = page.locator(c).first if re.search(r"[#.\[>=]", c) else page.get_by_text(c, exact=True).first
                    loc.click(timeout=5000)
                    page.wait_for_timeout(350)
                page.wait_for_timeout(int(wait))
                page.evaluate(SETTLE)
                if not screens and html is None and not click:
                    sections = page.evaluate(SECTIONS)
                screens.append(check_page(page, scheme=scheme, root=root, ignore=ignore, lang=lang, limits_=limits_, out=out, name=name))
                if press and scheme == list(schemes)[0]:
                    screens[-1]["hits"] += press_all(page, int(limits(limits_).get("press") or 60), root, ignore)
            finally:
                ctx.close()
    return {**report(screens, lang=lang, source=target or "html", skip=skip, limits_=limits_), "sections": sections}


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="look", description="Does this screen look generated? Faults with their place, measured in the DOM and in the picture.")
    p.add_argument("target", nargs="+", help="URL, HTML file or picture (several allowed)")
    p.add_argument("--width", default="1440,390")
    p.add_argument("--scheme", default="dark", help="dark,light")
    p.add_argument("--height", type=int, default=0)
    p.add_argument("--wait", type=int, default=900, help="ms after loading")
    p.add_argument("--click", action="append", default=[], help="selector or exact text to click first (repeatable)")
    p.add_argument("--js", default="", help="script to run before measuring")
    p.add_argument("--root", default=None, help="measure only inside this selector")
    p.add_argument("--ignore", default="", help="leave these selectors out")
    p.add_argument("--skip", default="", help="rules to leave out, comma-separated")
    p.add_argument("--lang", default="es", choices=["es", "en"])
    p.add_argument("--out", default="", help="folder for the captures, plain and marked")
    p.add_argument("--sites", type=int, default=4)
    p.add_argument("--json", action="store_true")
    p.add_argument("--fix", action="store_true", help="say which line of which stylesheet to change for every fault a declaration fixes")
    p.add_argument("--press", action="store_true", help="also press every button and report the ones that do nothing (writes are cut)")
    p.add_argument("--sections", type=int, default=0, metavar="N", help="also check up to N of the pages the menu of each target leads to")
    p.add_argument("--profile", default="app", choices=sorted(PROFILES), help="hoard: a family app; app: any application; page: a web page")
    p.add_argument("--rules", action="store_true", help="list the rules and stop")
    if "--rules" in (argv if argv is not None else sys.argv[1:]):
        for r, v in RULES.items():
            print(f"{r:20} {v[0]:5} {v[2]} → {v[3]}")
        return 0
    a = p.parse_args(argv)
    worst, queue, seen, scores = 0, [(t, a.click, "") for t in a.target], 0, []
    many = len(a.target) > 1 or a.sections > 0
    while queue:
        t, click, section = queue.pop(0)
        seen += 1
        t0 = time.monotonic()
        widths = [int(x) for x in a.width.split(",")]
        try:  # a section reached with a button is measured where the button is in sight
            rep = check(t, widths=[max(widths)] if section and click else widths, schemes=a.scheme.split(","), height=a.height, wait=a.wait, click=click, root=a.root, ignore=a.ignore, lang=a.lang,
                        script=a.js, skip=[x for x in a.skip.split(",") if x], out=Path(a.out) if a.out else None, name=f"p{seen}" if many else "", press=a.press, limits_={"profile": a.profile})
        except Exception as error:  # noqa: BLE001 — one page of a menu that does not open does not stop the rest
            if not section:
                raise
            scores.append((section, None, str(error).splitlines()[0][:120]))
            continue
        if a.sections and not section:
            queue[0:0] = [(s.get("url") or t, [s["click"]] if s.get("click") else [], s["title"]) for s in rep.get("sections", [])[:a.sections]]
        if section:
            rep["source"] = f"{section} ({rep['source']})"
        scores.append((section or rep["source"], rep["score"], f"p{seen}"))
        rep["ms"] = round((time.monotonic() - t0) * 1000)
        print(json.dumps(rep, ensure_ascii=False, indent=1) if a.json else as_text(rep, a.lang, a.sites))
        if a.fix and not a.json:
            print("\n" + ("ARREGLOS" if a.lang == "es" else "FIXES") + f" ({len(rep.get('fixes') or [])})\n" + repair.as_text(rep.get("fixes") or [], a.lang))
        worst = max(worst, 1 if rep["faults"] else 0)
    if a.sections and not a.json:
        print("\n" + "\n".join(f"{'—' if score is None else score:>4}  {name}  {note}" for name, score, note in scores))
    return worst


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    raise SystemExit(main())

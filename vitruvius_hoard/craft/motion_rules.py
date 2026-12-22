"""Motion rules with ids: durations, easing curves and safe zones, and a check that cites them.

The same rules serve the craft library (read, a live board), CSS checks and the motion compositions of Vitruvius
(text inside the safe area of its format, readable on screen long enough, entrances neither abrupt nor sluggish).
"""
from __future__ import annotations

import html
import re

from . import pages

RULES: list[dict] = [
    {"id": "motion.duration.micro", "group": "duration", "title_es": "Microinteracción: 80–150 ms", "value": {"min_ms": 80, "max_ms": 150},
     "es": "Pulsar, marcar, cambiar de color al pasar: entre 80 y 150 ms. Más corto no se percibe; más largo parece lento.",
     "applies": "hover, press, toggle, focus ring, colour change"},
    {"id": "motion.duration.ui", "group": "duration", "title_es": "Elemento de interfaz: 150–300 ms", "value": {"min_ms": 150, "max_ms": 300},
     "es": "Abrir un menú, mostrar un aviso, expandir una fila: entre 150 y 300 ms; salir un 20–30 % más rápido que entrar.",
     "applies": "dropdown, tooltip, toast, accordion, tab"},
    {"id": "motion.duration.surface", "group": "duration", "title_es": "Superficie grande: 250–450 ms", "value": {"min_ms": 250, "max_ms": 450},
     "es": "Paneles, diálogos y cambios de página: entre 250 y 450 ms. La distancia recorrida alarga la duración, no al revés.",
     "applies": "dialog, drawer, sheet, page transition"},
    {"id": "motion.duration.entrance", "group": "duration", "title_es": "Entrada en un vídeo: 0,3–1,2 s", "value": {"min_s": 0.3, "max_s": 1.2},
     "es": "Una capa que entra en una composición tarda entre 0,3 y 1,2 s: menos es un salto, más hace esperar al espectador.",
     "applies": "motion composition layer enter"},
    {"id": "motion.duration.read", "group": "duration", "title_es": "Tiempo de lectura en pantalla", "value": {"chars_per_s": 15, "min_s": 1.5},
     "es": "Un texto se queda en pantalla al menos 1,5 s y un segundo por cada 15 caracteres, contado desde que termina de entrar.",
     "applies": "motion composition text layer"},
    {"id": "motion.duration.hold-end", "group": "duration", "title_es": "Final quieto: 1,5 s", "value": {"min_s": 1.5},
     "es": "La última escena se sostiene al menos 1,5 s después de la última entrada: el cierre necesita una pausa.",
     "applies": "motion composition last scene"},
    {"id": "motion.ease.enter", "group": "easing", "title_es": "Entrar: desaceleración", "value": {"css": "cubic-bezier(0.2, 0.7, 0.2, 1)"},
     "es": "Lo que entra llega rápido y frena (ease-out). Nunca ease-in en una entrada: arranca perezoso y choca al final.",
     "applies": "elements appearing, panels opening"},
    {"id": "motion.ease.exit", "group": "easing", "title_es": "Salir: aceleración", "value": {"css": "cubic-bezier(0.4, 0, 1, 1)"},
     "es": "Lo que sale arranca suave y acelera (ease-in), y dura menos que su entrada.",
     "applies": "elements leaving, panels closing"},
    {"id": "motion.ease.move", "group": "easing", "title_es": "Moverse en pantalla: estándar", "value": {"css": "cubic-bezier(0.4, 0, 0.2, 1)"},
     "es": "Lo que se desplaza de un sitio a otro dentro de la pantalla acelera y frena (ease-in-out).",
     "applies": "reordering, resizing, position changes"},
    {"id": "motion.ease.no-linear", "group": "easing", "title_es": "Lineal solo para lo continuo", "value": {"css": "linear"},
     "es": "linear solo para giros continuos, barras de progreso y animaciones ligadas al scroll; en un movimiento con principio y fin parece mecánico.",
     "applies": "spinners, progress, scroll timelines"},
    {"id": "motion.safe.16x9", "group": "safe", "title_es": "Zona segura 16:9", "value": {"title": [0.1, 0.1], "action": [0.05, 0.05]},
     "es": "Texto dentro del 80 % central (10 % de margen a cada lado); acción importante dentro del 90 %.",
     "applies": "landscape video, presentations"},
    {"id": "motion.safe.9x16", "group": "safe", "title_es": "Zona segura 9:16", "value": {"top": 0.12, "bottom": 0.22, "left": 0.06, "right": 0.14},
     "es": "En vertical las apps tapan arriba el perfil (12 %), abajo el texto y los botones (22 %) y a la derecha las acciones (14 %): el texto va en lo que queda.",
     "applies": "vertical video, reels, stories"},
    {"id": "motion.safe.1x1", "group": "safe", "title_es": "Zona segura 1:1", "value": {"title": [0.08, 0.08]},
     "es": "En cuadrado, 8 % de margen a cada lado para el texto; las esquinas se recortan en algunas vistas previas.",
     "applies": "square posts"},
    {"id": "motion.reduce", "group": "access", "title_es": "Movimiento reducido", "value": {},
     "es": "Con prefers-reduced-motion se quitan desplazamientos, zoom y parallax; se dejan fundidos cortos y el estado final.",
     "applies": "every animation on a page"},
]
_BY_ID = {r["id"]: r for r in RULES}
EASE_ALIASES = {"ease-out": "motion.ease.enter", "ease-in": "motion.ease.exit", "ease-in-out": "motion.ease.move", "ease": "motion.ease.move"}


_EN = {
    "motion.duration.micro": ("Micro-interaction: 80–150 ms", "Press, tick, change colour on hover: between 80 and 150 ms. Shorter is not perceived; longer feels slow."),
    "motion.duration.ui": ("Interface element: 150–300 ms", "Open a menu, show a notice, expand a row: between 150 and 300 ms; leaving is 20–30 % faster than entering."),
    "motion.duration.surface": ("Large surface: 250–450 ms", "Panels, dialogs and page changes: between 250 and 450 ms. The distance travelled lengthens the duration, not the other way round."),
    "motion.duration.entrance": ("Entrance in a video: 0.3–1.2 s", "A layer that enters a composition takes between 0.3 and 1.2 s: less is a jump, more keeps the viewer waiting."),
    "motion.duration.read": ("Reading time on screen", "A text stays at least 1.5 s and one second for every 15 characters, counted from the end of its entrance."),
    "motion.duration.hold-end": ("Still end: 1.5 s", "The last scene holds at least 1.5 s after the last entrance: the close needs a pause."),
    "motion.ease.enter": ("Enter: deceleration", "What enters arrives fast and brakes (ease-out). Never ease-in on an entrance: it starts lazily and hits the end."),
    "motion.ease.exit": ("Leave: acceleration", "What leaves starts gently and speeds up (ease-in), and lasts less than its entrance."),
    "motion.ease.move": ("Move on screen: standard", "What travels from one place to another inside the screen speeds up and brakes (ease-in-out)."),
    "motion.ease.no-linear": ("Linear only for what is continuous", "linear only for endless turns, progress bars and scroll-driven animations; in a movement with a start and an end it looks mechanical."),
    "motion.safe.16x9": ("Safe zone 16:9", "Text inside the central 80 % (10 % margin on each side); important action inside 90 %."),
    "motion.safe.9x16": ("Safe zone 9:16", "In portrait the applications cover the profile above (12 %), the text and buttons below (22 %) and the actions at the right (14 %): text goes in what is left."),
    "motion.safe.1x1": ("Safe zone 1:1", "In a square, 8 % margin on each side for text; the corners are cropped in some previews."),
    "motion.reduce": ("Reduced motion", "With prefers-reduced-motion, travel, zoom and parallax go; short fades and the final state stay."),
}
for _rule in RULES:
    _rule["title"], _rule["en"] = _EN[_rule["id"]]


def rule(rule_id: str) -> dict:
    if rule_id not in _BY_ID:
        raise LookupError("Unknown motion rule: " + rule_id)
    return _BY_ID[rule_id]


def _finding(rule_id: str, where: str, message: str, severity: str = "warning") -> dict:
    return {"rule": rule_id, "title_es": _BY_ID[rule_id]["title_es"], "where": where, "message": message, "severity": severity,
            "cite": f"[vitruvius: craft/motion-rule/{rule_id}]"}


def _format(width: int, height: int) -> str:
    ratio = width / max(1, height)
    return "motion.safe.16x9" if ratio > 1.3 else "motion.safe.9x16" if ratio < 0.8 else "motion.safe.1x1"


def _margins(rule_id: str) -> tuple[float, float, float, float]:
    v = _BY_ID[rule_id]["value"]
    if "top" in v:
        return v["left"], v["right"], v["top"], v["bottom"]
    mx, my = v["title"]
    return mx, mx, my, my


def check_composition(comp: dict) -> dict:
    """Findings for a motion composition (the same shape motion_save takes)."""
    width, height = int(comp.get("width") or 1280), int(comp.get("height") or 720)
    safe = _format(width, height)
    left, right, top, bottom = _margins(safe)
    findings = []
    scenes = comp.get("scenes") or []
    for si, scene in enumerate(scenes):
        sname = scene.get("name") or f"Escena {si + 1}"
        duration = float(scene.get("duration") or 3)
        last_arrival = 0.0
        for li, layer in enumerate(scene.get("layers") or []):
            where = f"{sname} · capa {li + 1}"
            effect = layer.get("effect", "rise")
            delay, enter = float(layer.get("delay") or 0), float(layer.get("enter") or 0.6)
            arrival = delay + (enter if effect != "none" else 0)
            last_arrival = max(last_arrival, arrival)
            if effect != "none" and not 0.3 <= enter <= 1.2:
                findings.append(_finding("motion.duration.entrance", where, f"Entra en {enter:g} s; usa entre 0,3 y 1,2 s."))
            text = str(layer.get("text") or "").strip() if layer.get("kind", "text") == "text" else ""
            if not text:
                continue
            size = int(layer.get("size") or 56)
            lines = text.splitlines() or [text]
            box_w = float(layer.get("width") or 0.8)
            widths = [len(line) * size * 0.52 / width for line in lines]  # a line wider than its box wraps inside it
            est_w = min(box_w, max(widths))
            rows = sum(max(1, -(-w // box_w)) for w in widths)
            est_h = rows * size * 1.15 / height
            x, y = float(layer.get("x", 0.5)), float(layer.get("y", 0.5))
            box = (x - est_w / 2, x + est_w / 2, y - est_h / 2, y + est_h / 2)
            eps = 0.004
            out = [name for name, bad in (("izquierda", box[0] < left - eps), ("derecha", box[1] > 1 - right + eps), ("arriba", box[2] < top - eps),
                                          ("abajo", box[3] > 1 - bottom + eps)) if bad]
            if out:
                findings.append(_finding(safe, where, f"«{text[:40]}» sale de la zona segura por {', '.join(out)} (márgenes {left:.0%}/{right:.0%}/{top:.0%}/{bottom:.0%}).", "error"))
            need = max(1.5, len(text) / 15)
            visible = duration - arrival
            if visible + 1e-6 < need:
                findings.append(_finding("motion.duration.read", where, f"«{text[:40]}» se ve {visible:.1f} s y necesita {need:.1f} s ({len(text)} caracteres)."))
        if si == len(scenes) - 1 and duration - last_arrival < 1.5:
            findings.append(_finding("motion.duration.hold-end", sname, f"El final se sostiene {duration - last_arrival:.1f} s tras la última entrada; deja al menos 1,5 s."))
    return {"format_rule": safe, "safe_margins": {"left": left, "right": right, "top": top, "bottom": bottom}, "findings": findings,
            "ok": not findings, "rules_checked": sorted({safe, "motion.duration.entrance", "motion.duration.read", "motion.duration.hold-end"})}


_TIME = re.compile(r"(\d*\.?\d+)(ms|s)\b")
_DECL = re.compile(r"\b(transition|animation)(-duration|-timing-function)?\s*:\s*([^;{}]+)", re.I)


def check_css(text: str) -> dict:
    """Durations and curves in CSS against the rules, plus the reduced-motion fallback."""
    findings = []
    moving = False
    for m in _DECL.finditer(text or ""):
        prop, value = (m.group(1) + (m.group(2) or "")).lower(), m.group(3).strip()
        line = text.count("\n", 0, m.start()) + 1
        where = f"línea {line}: {prop}: {value[:60]}"
        if value.lower() in {"none", "initial", "unset", "inherit"}:
            continue
        moving = True
        def ms(part):
            return [float(n) * (1 if unit == "ms" else 1000) for n, unit in _TIME.findall(part)]
        if prop.startswith("transition"):
            # In the shorthand the first time of each comma-separated item is its duration; the second is a delay.
            durations = [t[0] for t in (ms(p) for p in value.split(",")) if t] if prop == "transition" else ms(value)
            for ms_ in durations:
                ms_value = ms_
                if 0 < ms_value < 80:
                    findings.append(_finding("motion.duration.micro", where, f"{ms_value:g} ms no se percibe; usa al menos 80 ms."))
                elif ms_value > 450:
                    findings.append(_finding("motion.duration.surface", where, f"{ms_value:g} ms en una transición hace esperar; deja la interfaz por debajo de 450 ms."))
            if re.search(r"\blinear\b", value, re.I):
                findings.append(_finding("motion.ease.no-linear", where, "Una transición con principio y fin no va en linear.", "advisory"))
        if prop.startswith("animation") and re.search(r"\bease-in\b(?!-)", value, re.I) and re.search(r"(enter|show|open|appear|rise|reveal|fade-?in|slide-?in|zoom-?in)", value, re.I):
            findings.append(_finding("motion.ease.enter", where, "Una entrada con ease-in arranca perezosa; usa una desaceleración."))
    if moving and not re.search(r"prefers-reduced-motion", text or "", re.I):
        findings.append(_finding("motion.reduce", "hoja de estilos", "Hay transiciones o animaciones y ninguna regla para prefers-reduced-motion."))
    return {"findings": findings, "ok": not findings}


def check(composition: dict | None = None, css: str | None = None) -> dict:
    if composition is None and css is None:
        raise ValueError("Give a composition or CSS text")
    out = {}
    if composition is not None:
        out["composition"] = check_composition(composition)
    if css is not None:
        out["css"] = check_css(css)
    out["findings"] = [f for part in out.values() for f in part["findings"]]
    out["ok"] = not out["findings"]
    return out


def _curve(css: str) -> str:
    m = re.match(r"cubic-bezier\(([^)]+)\)", css)
    x1, y1, x2, y2 = [float(v) for v in m.group(1).split(",")] if m else (0, 0, 1, 1)
    p = lambda x, y: f"{10 + x * 100:.1f},{110 - y * 100:.1f}"  # noqa: E731
    return (f'<svg viewBox="0 0 120 120" class="plot" aria-hidden="true"><rect x="10" y="10" width="100" height="100" class="frame"/>'
            f'<line x1="10" y1="110" x2="{10 + x1 * 100:.1f}" y2="{110 - y1 * 100:.1f}" class="arm"/><line x1="110" y1="10" x2="{10 + x2 * 100:.1f}" y2="{110 - y2 * 100:.1f}" class="arm"/>'
            f'<path d="M{p(0, 0)} C{p(x1, y1)} {p(x2, y2)} {p(1, 1)}" class="c"/></svg>')


def board() -> dict:
    """A live board: the curves running side by side, the duration scale and the safe zones of each format."""
    eases = [r for r in RULES if r["group"] == "easing"]
    durs = [r for r in RULES if r["group"] == "duration" and "min_ms" in r["value"]]
    lanes = "".join(f'<div class="lane"><div class="lab"><b>{html.escape(r["title_es"])}</b><code>{html.escape(r["value"]["css"])}</code></div>{_curve(r["value"]["css"])}'
                    f'<div class="track"><span class="dot" style="animation-timing-function:{r["value"]["css"]}"></span></div><p>{html.escape(r["es"])}</p>'
                    f'<p class="id">{r["id"]}</p></div>' for r in eases)
    scale = "".join(f'<div class="dur"><div class="lab"><b>{html.escape(r["title_es"])}</b><span class="id">{r["id"]}</span></div><div class="ruler">'
                    f'<span class="band" style="left:{r["value"]["min_ms"] / 6:.1f}%;width:{(r["value"]["max_ms"] - r["value"]["min_ms"]) / 6:.1f}%"></span></div>'
                    f'<button type="button" class="try" data-ms="{(r["value"]["min_ms"] + r["value"]["max_ms"]) // 2}">Probar {(r["value"]["min_ms"] + r["value"]["max_ms"]) // 2} ms</button>'
                    f'<span class="box"></span></div>' for r in durs)
    frames = []
    for rid, w, h in (("motion.safe.16x9", 16, 9), ("motion.safe.9x16", 9, 16), ("motion.safe.1x1", 1, 1)):
        left, right, top, bottom = _margins(rid)
        frames.append(f'<figure class="fmt" style="aspect-ratio:{w}/{h}"><div class="safe" style="left:{left * 100:.0f}%;right:{right * 100:.0f}%;top:{top * 100:.0f}%;bottom:{bottom * 100:.0f}%">'
                      f'<span>Texto aquí</span></div><figcaption><b>{html.escape(_BY_ID[rid]["title_es"])}</b> · {html.escape(_BY_ID[rid]["es"])} <span class="id">{rid}</span></figcaption></figure>')
    css = ("body{background:#f1efe9;color:#191714}main{max-width:1180px;margin:0 auto;padding:clamp(20px,5vw,64px)}h1{font-size:clamp(48px,8vw,108px)}"
           ".lead{max-width:60ch;font-size:19px}h2{font-size:clamp(32px,4vw,52px);margin:56px 0 18px}.id{font:12px ui-monospace,monospace;color:#6a645a}"
           ".lanes{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:16px}.lane{background:#fff;border:1px solid #ddd6ca;border-radius:14px;padding:16px}"
           ".lab{display:flex;flex-direction:column;gap:2px}.lab code{font-size:12px;color:#6a645a}.plot{width:120px;height:120px;margin:10px 0}.frame{fill:none;stroke:#e4ddd0}"
           ".arm{stroke:#c9bfae;stroke-dasharray:3 3}.c{fill:none;stroke:#c2410c;stroke-width:3}"
           ".track{height:14px;border-radius:7px;background:#efe9df;position:relative;margin:6px 0 10px}.dot{position:absolute;left:0;top:-3px;width:20px;height:20px;border-radius:50%;background:#191714;"
           "animation:run 1.4s infinite alternate}@keyframes run{to{left:calc(100% - 20px)}}.lane p{font-size:15px;margin:6px 0}"
           ".dur{display:grid;grid-template-columns:minmax(180px,260px) 1fr auto 44px;gap:14px;align-items:center;padding:12px 0;border-bottom:1px solid #ddd6ca}"
           ".ruler{height:12px;background:repeating-linear-gradient(90deg,#d8d0c2 0 1px,#0000 1px 16.66%);position:relative;border-radius:6px;background-color:#efe9df}"
           ".band{position:absolute;top:0;bottom:0;background:#15803d;border-radius:6px}.try{min-height:40px;border:1px solid #191714;background:#fff;border-radius:8px;padding:0 12px;cursor:pointer}"
           ".box{width:40px;height:40px;border-radius:8px;background:#191714;transform-origin:50% 100%}.box.go{transform:translateY(-6px) scale(1.12);background:#c2410c}"
           ".fmts{display:grid;grid-template-columns:2.2fr 1fr 1.3fr;gap:18px;align-items:start}.fmt{margin:0;position:relative;background:linear-gradient(135deg,#2b3a4a,#5b4a3a);border-radius:10px;overflow:hidden}"
           ".fmt .safe{position:absolute;border:2px dashed #fff;display:grid;place-items:center;color:#fff;font-size:14px;background:#ffffff14}"
           ".fmt figcaption{position:relative;margin-top:0;padding:10px;font-size:14px;background:#fff;top:100%}.fmt{margin-bottom:120px;overflow:visible}"
           ".fmt figcaption{position:absolute;left:0;right:0;top:calc(100% + 6px);border-radius:8px}"
           "@media(max-width:760px){.dur{grid-template-columns:1fr auto 44px}.dur .ruler{grid-column:1/-1;order:3}.fmts{grid-template-columns:1fr 1fr}.fmt:first-child{grid-column:1/-1}}"
           "@media(prefers-reduced-motion:reduce){.dot{animation:none;left:50%}}")
    body = (f'<main><p class="id">[vitruvius: craft/motion-rule]</p><h1>Reglas de movimiento</h1><p class="lead">Duraciones, curvas y zonas seguras con un id cada una. '
            f'El editor de Movimiento y la herramienta craft_motion_check las citan así: <code>motion.ease.enter</code>.</p>'
            f'<h2>Curvas</h2><div class="lanes">{lanes}</div><h2>Duraciones</h2><p class="id">Regla: 0 a 600 ms · cada marca son 100 ms</p>{scale}'
            f'<h2>Zonas seguras</h2><div class="fmts">{"".join(frames)}</div></main>')
    script = ("document.querySelectorAll('.try').forEach(function(b){b.addEventListener('click',function(){var x=b.nextElementSibling,ms=+b.dataset.ms;"
              "x.style.transition='transform '+ms+'ms cubic-bezier(0.2,0.7,0.2,1),background '+ms+'ms';x.classList.toggle('go')})})")
    return pages.document("Reglas de movimiento", css, body, script, description="Duraciones, curvas y zonas seguras con id para animaciones y vídeo.")

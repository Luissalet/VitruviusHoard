"""An original two-day music programme. The exported HTML is the schedule."""
from html import escape
from math import cos, pi, sin
from pathlib import Path

from .styles import mode_for, preset_roles

HERE = Path(__file__).parent
ID = "fase"
DAYS = (
    ("Viernes 18", (
        ("18:30", "19:30", "Línea de agua", "Ambient", "Patio"),
        ("19:15", "20:30", "Vera Solar", "Electrónica", "Nave"),
        ("20:30", "21:30", "Isla Norte", "Post-rock", "Patio"),
        ("22:00", "23:45", "Cero Absoluto", "Techno", "Nave"),
    )),
    ("Sábado 19", (
        ("17:45", "18:45", "Atlas de sal", "Experimental", "Nave"),
        ("19:00", "20:00", "Seda Eléctrica", "Synth pop", "Patio"),
        ("19:30", "20:45", "Las Corrientes", "Dub", "Nave"),
        ("21:15", "23:00", "Doble Hélice", "House", "Patio"),
    )),
)


def poster(ink, paper):
    """Trace a continuous loop of offset rings in a fixed SVG coordinate space."""
    rings = []
    for i in range(144):
        t = 2 * pi * i / 144
        x = 420 + 208 * cos(t) + 56 * sin(2 * t)
        y = 316 + 123 * sin(t) - 48 * sin(2 * t)
        rx = 109 + 45 * cos(3 * t + .7)
        ry = 144 + 45 * sin(2 * t + .7)
        turn = 90 * sin(t + .2) + 20
        rings.append(f'<ellipse rx="{rx:.2f}" ry="{ry:.2f}" '
                     f'transform="translate({x:.2f} {y:.2f}) rotate({turn:.2f})"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 640">\n'
            f'<g fill="none" stroke="{ink}" stroke-width="1.85" transform="rotate(-13 420 320)">\n'
            + "\n".join(rings) + '</g>\n'
            f'<path stroke="{paper}" stroke-width="2" d="M22 30h20m-10 -10v20M798 30h20m-10 -10v20'
            'M22 610h20m-10 -10v20M798 610h20m-10 -10v20"/></svg>\n')


def _set(day, number, item):
    start, end, artist, genre, stage = map(escape, item)
    key = f"set-{day}-{number}"
    return f"""<article id="{key}">
  <div class="slot"><time>{start}</time> – <time>{end}</time></div>
  <div class="artist"><h4 id="{key}-artist">{artist}</h4><span>{genre}</span></div>
  <span class="stage">{stage}</span>
  <button type="button" class="pick" aria-pressed="false" aria-labelledby="{key}-action {key}-artist">
    <span id="{key}-action">Guardar</span>
  </button>
  <p class="clash" hidden></p>
</article>"""


def programme():
    days = []
    for day, (label, acts) in enumerate(DAYS, start=1):
        shows = "\n".join(_set(day, number, item) for number, item in enumerate(acts, start=1))
        days.append(f'<section class="day"><h3>{label}</h3>\n{shows}\n</section>')
    return """<main>
<header>
  <div class="imprint"><i aria-hidden="true"></i> Festival de música electrónica</div>
  <a href="#programa">Programa <span aria-hidden="true">↓</span></a>
</header>
<section class="poster" aria-labelledby="name">
  <div class="bill">
    <span class="series">Edición 04</span>
    <h1 id="name">Fase</h1>
    <div class="place"><p id="dates">18 y 19 de junio</p><p id="venue">La Fundición, Bilbao</p></div>
  </div>
  <img src="/assets/onda.svg" width="840" height="640" alt="Anillos entrelazados en forma de onda">
</section>
<section id="programa" aria-labelledby="schedule">
  <div class="toolbar">
    <h2 id="schedule">Programa</h2>
    <div class="filters" role="group" aria-label="Filtrar conciertos">
      <button type="button" data-day="all" aria-pressed="true">Todo</button>
      <button type="button" data-day="0" aria-pressed="false">Viernes</button>
      <button type="button" data-day="1" aria-pressed="false">Sábado</button>
      <button type="button" data-day="mine" aria-pressed="false">Mi ruta <span id="count">0</span></button>
    </div>
  </div>
  <div class="route">
    <p role="status" id="status">Guarda los conciertos que te interesan para montar tu ruta.</p>
    <button id="download" type="button" disabled>Descargar ruta</button>
  </div>
""" + "\n".join(days) + """
</section>
</main>"""


def files(record, style, body):
    tokens = preset_roles(record["preset"] if style == "original" else style, mode_for(record, style))
    return {
        "layout.html": """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fase · Programa</title>
<link rel="stylesheet" href="/assets/starter-tokens.css">
<link rel="stylesheet" href="/assets/festival.css">
<script defer src="/assets/festival.js"></script>
</head><body>{{content}}</body></html>
""",
        "pages/index.html": body + "\n",
        "assets/festival.css": (HERE / "festival.css").read_text(encoding="utf-8"),
        "assets/festival.js": (HERE / "festival.js").read_text(encoding="utf-8"),
        "assets/onda.svg": poster(tokens["--vt-primary"], tokens["--vt-fg"]),
    }

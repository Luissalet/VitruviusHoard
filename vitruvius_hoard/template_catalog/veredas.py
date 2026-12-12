"""An editable illustrated trail guide with a portable field notebook."""
from pathlib import Path

from .trail_map import landscape

HERE = Path(__file__).parent
ID = "veredas"

# The drawing, trail outlines and marker anchors share the same 860 x 680 view box.
TRAILS = (
    ("north", "A", "Mirador Alto", "4,2 km", "95 min", "Moderada", 234, 213,
     "Desde la plaza de Olmeda, el sendero sube en zigzag hasta el mirador de Peña Alba. Vuelve por los bancales.",
     (820, 830, 850, 885, 884, 917, 925, 958, 980, 1026, 1060, 1053, 1025, 996, 1010, 966, 960, 923, 874, 850, 820),
     "M391 369Q383 336 351 331T300 304C282 282 250 309 219 277Q210 268 174 262L144 238L179 215L209 233L234 213"
     "Q298 216 284 230L269 245L320 238L345 258L331 277Q430 248 381 313L391 369Z"),
    ("east", "B", "La Acequia", "3,1 km", "55 min", "Fácil", 671, 321,
     "Cruza el puente de piedra y sigue el canal entre huertos. El camino de las eras regresa a la plaza.",
     (820, 818, 827, 831, 839, 846, 847, 839, 837, 840, 849, 847, 858, 863, 862, 860, 850, 828, 822, 818, 820),
     "M468 367L515 362Q534 313 572 330L628 300L671 321Q735 290 751 336L707 361L636 376"
     "Q604 438 557 400L538 388L490 390L468 367Z"),
    ("south", "C", "Bosque del Molino", "5,0 km", "110 min", "Moderada", 308, 542,
     "Baja hasta el antiguo molino por el pinar. A la vuelta, las hayas acompañan el río hasta Olmeda.",
     (820, 812, 795, 772, 765, 766, 744, 735, 729, 712, 725, 748, 752, 731, 747, 765, 760, 799, 821, 825, 820),
     "M398 392L354 401Q321 433 289 424L246 445C175 424 172 493 207 512L280 516L308 542"
     "L350 529Q365 471 395 480L423 489Q480 462 473 423L447 414L410 411L398 392Z"),
)


def _track(trail):
    key, *_, path = trail
    return (f'<g data-track="{key}"><path class="halo" d="{path}"/>'
            f'<path class="trace" d="{path}"/></g>')


def _marker(trail):
    key, letter, _, _, _, _, x, y, *_ = trail
    return f"""<button type="button" class="pin {key}" data-route="{key}"
      style="left:{x/8.6:.3f}%;top:{y/6.8:.3f}%" aria-labelledby="name-{key}">{letter}</button>"""


def _route(trail):
    key, letter, title, length, duration, level, *_ = trail
    return f"""<li><button type="button" class="route" data-route="{key}">
    <span class="code" aria-hidden="true">{letter}</span>
    <span class="name" id="name-{key}">{title}</span>
    <span class="difficulty">{level}</span>
    <span class="metrics"><span class="distance">{length}</span><span class="time">{duration}</span>
      <span class="gain"></span></span>
  </button></li>"""


def _profile(trail):
    key, heights = trail[0], trail[-2]
    samples = " ".join(map(str, heights))
    return f"""<section data-profile="{key}" data-heights="{samples}" hidden>
    <div class="range"><span>Perfil de elevación</span><span class="extent"></span></div>
    <div class="plot">
      <svg viewBox="0 0 400 74" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 11H400M0 39H400M0 67H400" stroke="var(--vt-line)" stroke-dasharray="3 4"/>
        <polygon fill="currentColor" opacity=".14"/>
        <polyline stroke="currentColor" fill="none" stroke-width="2.5" stroke-linejoin="round"/>
      </svg>
      <span class="cursor" aria-hidden="true"></span>
      <input type="range" min="0" max="100" step="1" value="25" aria-label="Posición en la ruta">
    </div>
    <div class="row scrub"><span>Recorrer ruta ↔</span><span class="point"></span></div>
  </section>"""


def _note(trail):
    key, note = trail[0], trail[-3]
    return f'<p data-note="{key}" hidden>{note}</p>'


def guide():
    return f"""<header>
  <div class="brand">
    <svg viewBox="0 0 48 36" width="44" height="33" aria-hidden="true">
      <circle cx="33" cy="12" r="10" fill="var(--vt-primary)"/>
      <path d="M1 31L17 6L34 31ZM22 31L34 15L46 31Z" stroke="currentColor" stroke-width="2.7" fill="var(--vt-bg)" stroke-linejoin="round"/>
      <path d="M11 17L16 20L20 16L26 20M10 31L17 21L23 31" fill="none" stroke="currentColor" stroke-width="2.7"/>
    </svg>
    <span>Veredas</span>
  </div>
  <span class="edition">Guía de campo</span>
  <button type="button" id="notebook" aria-haspopup="dialog">
    <svg viewBox="0 0 20 24" width="16" height="19" aria-hidden="true">
      <path d="M3 2H17V22L10 17L3 22Z" stroke="currentColor" fill="none" stroke-width="2" stroke-linejoin="round"/>
    </svg>
    <span>Mi cuaderno</span><span id="count">0</span>
  </button>
</header>
<main>
  <div class="intro"><h1>Senderos del valle</h1><p>Olmeda · Sierra de Lumbre</p></div>
  <div class="guide">
    <figure>
      <div class="map" role="group" aria-label="Mapa ilustrado de las rutas">
        <div class="sheet">
          <img src="/assets/valle.svg" width="860" height="680" alt="Olmeda entre las cumbres, los bancales junto al río y el bosque del molino.">
          <svg class="trails" viewBox="0 0 860 680" aria-hidden="true">{"".join(map(_track, TRAILS))}</svg>
          <span id="position" aria-hidden="true"></span>
          {"".join(map(_marker, TRAILS))}
        </div>
        <svg class="north-arrow" viewBox="0 0 48 70" aria-hidden="true">
          <path d="M19 14V3L29 14V3" stroke="#1b3127" stroke-width="2" fill="none"/>
          <circle cx="24" cy="42" r="19" fill="#fff3cd" stroke="#1b3127"/>
          <path d="M24 17L32 46L24 42L16 46Z" fill="#1b3127"/>
          <path d="M24 63L17 47L24 44L31 47Z" fill="#b13b2c"/>
        </svg>
        <button type="button" id="zoom" aria-pressed="false">Acercar ruta</button>
      </div>
      <figcaption><span>Mapa ficticio · Sin escala</span><output id="map-selection" aria-live="polite"></output></figcaption>
    </figure>
    <section class="list" aria-labelledby="trails-title">
      <h2 id="trails-title">Rutas circulares</h2>
      <ul>{"".join(map(_route, TRAILS))}</ul>
    </section>
    <div class="profiles">{"".join(map(_profile, TRAILS))}</div>
    <div class="notes">
      {"".join(map(_note, TRAILS))}
      <button class="action" id="add" type="button">Añadir al cuaderno</button>
      <p class="warning" id="issue" role="status"></p>
    </div>
  </div>
</main>
<dialog id="book" aria-labelledby="book-title">
  <div class="row"><h2 id="book-title">Mi cuaderno</h2>
    <button id="close" type="button" aria-label="Cerrar cuaderno">×</button></div>
  <ol id="saved"></ol>
  <p id="empty">Elige una ruta en el mapa o en la lista y añádela al cuaderno.</p>
  <button id="restore" type="button" hidden>Deshacer retirada</button>
  <div class="row totals"><strong>Total</strong><output id="total"></output></div>
  <p class="warning" id="problem" role="status"></p>
  <button id="download" type="button" class="action">Descargar itinerario</button>
</dialog>"""


def files(body):
    return {
        "layout.html": """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Veredas · Guía de campo</title>
<link rel="stylesheet" href="/assets/starter-tokens.css">
<link rel="stylesheet" href="/assets/veredas.css">
<script defer src="/assets/veredas.js"></script>
</head><body>{{content}}</body></html>
""",
        "pages/index.html": body + "\n",
        "assets/veredas.css": (HERE / "veredas.css").read_text(encoding="utf-8"),
        "assets/veredas.js": (HERE / "veredas.js").read_text(encoding="utf-8"),
        "assets/valle.svg": landscape(),
    }

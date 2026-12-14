"""Platea, a theatre seating chart with a locally generated poster and editable performances."""
import json
from pathlib import Path

HERE = Path(__file__).parent
ID = "platea"
SHOWS = {
    "prices": [48, 35, 22],
    "performances": [
        {"label": "Vie 12 jun · 19:30", "taken": "A1 A5 A6 A7 B3 B4 B8 B9 C1 C2 C8 D4 D8 E2 E5 E6 F9 G4 G5 G6 G7 H2 H10"},
        {"label": "Sáb 13 jun · 20:00", "taken": "A3 A4 A9 B6 B7 C3 C4 C5 C6 C7 C8 D1 D2 D9 E5 E9 F4 F5 F6 F7 G2 H8"},
        {"label": "Dom 14 jun · 18:00", "taken": "A4 A5 A10 B3 C2 C5 C6 C9 D7 D8 E6 F4 F5 G7 G9 H1 H2 H3"},
    ],
}


def icon(path):
    return (f'<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">'
            f'<path d="{path}"/></svg>')


def poster():
    # A solar corona, a band of illuminated peaks and the reflection on a mountain lake.
    rays = "".join(f'<use href="#beam" transform="rotate({i * 12})"/>' for i in range(30))
    stars = "".join(f"M{(i * 313) % 1200} {3 + i * i * 7 % 122}h1" for i in range(69))
    ripples = "".join(f"M{811 - (i * 23 % 89)} {177 + i * 2}h{11 + i * 23 % 79}"
                      f"M{831 + (i * 37 % 77)} {177 + i * 2}h{2 + i * 13 % 44}" for i in range(24))
    return f"""
<svg class="art" viewBox="0 0 1200 226" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
  <defs>
    <linearGradient id="sky" x2="0" y2="1">
      <stop stop-color="#122133"/><stop offset=".45" stop-color="#643547"/>
      <stop offset=".74" stop-color="#ef6948"/><stop offset="1" stop-color="#ffbf74"/>
    </linearGradient>
    <linearGradient id="disc" x2=".28" y2="1"><stop stop-color="#fff5cf"/><stop offset="1" stop-color="#ff8941"/></linearGradient>
    <linearGradient id="lake" x2="0" y2="1"><stop stop-color="#f79555"/><stop offset=".6" stop-color="#7c3540"/>
      <stop offset="1" stop-color="#142132"/></linearGradient>
    <linearGradient id="shade"><stop stop-color="#101c29"/><stop offset=".29" stop-color="#101c29" stop-opacity=".94"/>
      <stop offset=".56" stop-color="#101c29" stop-opacity="0"/></linearGradient>
    <g id="beam">
      <path d="M0 -77V-123"/><path d="M0 -77V-96" transform="rotate(3)"/>
      <path d="M0 -77V-109" transform="rotate(6)"/><path d="M0 -77V-96" transform="rotate(9)"/>
    </g>
    <path id="pine" d="M0 -90L-5 -64l3 -3 -9 24 5 -4 -9 26 7 -6 -12 27H20L8 -27l7 6 -9 -26 5 4 -9 -24 3 3Z"/>
  </defs>
  <path fill="url(#sky)" d="M0 0H1200V226H0Z"/>
  <path d="{stars}" stroke="#fddfa4" stroke-linecap="round"/>
  <g transform="translate(823 110)">
    <g stroke="#ffcc87" opacity=".69" stroke-width=".84">{rays}</g>
    <circle r="134" fill="none" stroke="#f8c892" opacity=".48"/>
    <circle r="72" fill="url(#disc)"/>
    <circle r="65" cx="-7" cy="-6" fill="#192134"/>
    <path d="M-50 0H50M0 -50V50M-17 -17L17 17M17 -17L-17 17" stroke="#ffe2a8" stroke-width="1"/>
    <path fill="#fff3cf" d="M0 -31L5 -5L31 0L5 5L0 31L-5 5L-31 0L-5 -5Z"/>
  </g>
  <path fill="#d55540" d="M0 165L552 85L657 117 695 102 780 151 794 140 816 154 853 143 866 148 941 94 967 114 1085 55 1200 100V196H0Z"/>
  <path fill="#f6975b" d="M695 102L766 151L734 137L720 138Z M941 94L880 151L909 137L930 131Z"/>
  <path fill="#933847" d="M0 155L435 57L560 94 621 61 736 136 782 163 894 157 1007 65 1048 104 1179 21 1200 44V192H0Z"/>
  <path fill="#ee7550" d="M621 61L736 136L782 163L702 130L697 118L664 110L671 106Z M1007 65L908 147L963 126L951 124L983 110L977 108Z"/>
  <path fill="#452338" d="M0 150L532 45 687 145 729 147 822 174 888 158 970 144 1062 97 1200 41V185H0Z"/>
  <path fill="url(#lake)" d="M0 174H1200V226H0Z"/>
  <path d="{ripples}" stroke="#ffc376" stroke-width="1.4"/>
  <path fill="#171e2e" d="M0 32L403 22 563 127 742 177 661 178 788 217 720 226H0ZM1200 36L1062 142 913 178 1019 181 884 226H1200Z"/>
  <g fill="#0c1922">
    <path d="M380 0L575 169 757 226H362Z M1200 49L1115 154 1036 202 940 226H1200Z"/>
    <use href="#pine" transform="translate(559 175) scale(1.35)"/><use href="#pine" transform="translate(583 187)"/>
    <use href="#pine" transform="translate(611 197) scale(.65)"/><use href="#pine" transform="translate(644 205) scale(.42)"/>
    <use href="#pine" transform="translate(1040 208) scale(.47)"/><use href="#pine" transform="translate(1079 196) scale(.89)"/>
    <use href="#pine" transform="translate(1110 183) scale(1.5)"/><use href="#pine" transform="translate(1142 181) scale(1.1)"/>
  </g>
  <path d="M0 0H1200V226H0Z" fill="url(#shade)"/>
</svg>"""


def row(letter):
    buttons = "".join(f'<button id="{letter}{n}" class="seat" type="button" tabindex="-1" '
                      f'aria-pressed="false"><span>{n}</span></button>' for n in range(1, 11))
    return f'<div class="row"><b>{letter}</b>{buttons}<b aria-hidden="true">{letter}</b></div>'


def theatre():
    return f"""
<header>
  <div class="mark">
    <svg viewBox="0 0 44 38" width="39" height="34" fill="currentColor" aria-hidden="true">
      <path d="M15 5L22 1L29 5L22 34ZM5 11L12 6L20 35ZM0 23L3 14L17 36ZM39 11L32 6L24 35ZM44 23L41 14L27 36Z"/>
    </svg>
    <strong>Platea</strong>
  </div>
  <p id="venue">Teatro Arco · Sala principal</p>
</header>
<main data-seat-map>
  <section class="poster">
    {poster()}
    <div><p>Danza contemporánea</p><h1>Eclipse</h1><p>Dos actos · 95 minutos</p></div>
  </section>
  <div class="bill"><h2>Función</h2><div id="shows" role="group" aria-label="Función"></div></div>
  <div class="layout">
    <section class="hall" aria-label="Patio de butacas">
      <div class="hall-top">
        <h2>Butacas</h2><span id="free"></span><span id="subtotal"></span>
        <button id="undo" aria-label="Deshacer" title="Deshacer" disabled>{icon("M4 10V4m0 6h6M4 10a8 8 0 1 1 2 9")}</button>
        <button id="redo" aria-label="Rehacer" title="Rehacer" disabled>{icon("M20 10V4m0 6h-6m6 0a8 8 0 1 0-2 9")}</button>
      </div>
      <div class="plan">
        <div class="stage">Escenario</div>
        <div id="seats" role="group" aria-label="Filas A a H" aria-describedby="hint">
          {"".join(row(letter) for letter in "ABCDEFGH")}
        </div>
      </div>
      <div class="legend">
        <span><i></i>Libre</span><span><i class="taken"></i>Ocupada</span><span><i class="chosen"></i>Elegida</span>
      </div>
      <p id="tariffs"></p>
      <p id="hint">Pulsa para elegir o quitar. También puedes usar las flechas y la barra espaciadora.</p>
    </section>
    <aside aria-label="Selección">
      <div class="tools">
        <h2>Buscar juntas</h2>
        <div class="filters">
          <label>Personas<select id="group">{"".join(f'<option{" selected" if i == 2 else ""}>{i}</option>' for i in range(1, 7))}</select></label>
          <label>Filas y precio<select id="zone"></select></label>
        </div>
        <button id="find">{icon("M4 9V7a3 3 0 0 1 3-3h10a3 3 0 0 1 3 3v2M2 11h4v4h12v-4h4v9H2Z")}Proponer butacas</button>
      </div>
      <div class="ticket">
        <div class="ticket-top"><h2>Tu selección</h2><button id="clear">Vaciar</button></div>
        <div id="picks"></div>
        <p id="status" role="status"></p>
        <div class="total"><span id="count"></span><strong aria-live="polite" id="total"></strong></div>
        <button id="save">{icon("M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5")}Guardar plano SVG</button>
        <p>Simulación local sin reservas ni cobros.</p>
      </div>
    </aside>
  </div>
</main>"""


def files(body):
    settings = json.dumps(SHOWS, ensure_ascii=False, indent=2)
    return {
        "layout.html": """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Platea · Selección de butacas</title>
<link rel="stylesheet" href="/assets/starter-tokens.css">
<link rel="stylesheet" href="/assets/platea.css">
<script type="application/json" id="platea-v1">""" + settings + """</script>
<script defer src="/assets/platea.js"></script>
</head><body>{{content}}</body></html>
""",
        "pages/index.html": body + "\n",
        **{f"assets/{name}": (HERE / name).read_text(encoding="utf-8") for name in ("platea.css", "platea.js")},
    }

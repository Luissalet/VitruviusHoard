"""A local print studio. Opening a print reads only its versioned settings."""
from pathlib import Path

HERE = Path(__file__).parent
ID = "pliego"


def icon(path):
    return (f'<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f'<path d="{path}"/></svg>')


def studio():
    return f"""
<header>
  <div class="brand">
    <svg width="34" height="34" viewBox="0 0 36 36" aria-hidden="true" fill="currentColor">
      <path d="M2 5h16a13 13 0 0 1 0 26H2z"/>
      <path fill="var(--vt-panel)" d="M7 25 22 5h4L11 25z"/>
      <circle cx="23" cy="21" r="7" fill="var(--vt-primary)"/>
    </svg>
    <h1>Pliego</h1>
    <span>Taller de carteles</span>
  </div>
  <div class="history">
    <button id="undo" aria-label="Deshacer" title="Deshacer" disabled>{icon("M9 5 3 11l6 6M3 11h11a6 6 0 0 1 6 6v2")}</button>
    <button id="redo" aria-label="Rehacer" title="Rehacer" disabled>{icon("m15 5 6 6-6 6m6-6H10a6 6 0 0 0-6 6v2")}</button>
  </div>
  <button id="open">{icon("M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5")}Abrir SVG</button>
  <input id="source" type="file" accept=".svg,image/svg+xml" aria-label="Cargar cartel de Pliego" hidden>
  <div class="download">
    <button id="save">{icon("M12 3v13m-5-5 5 5 5-5M4 16v4h16v-4")}Descargar</button>
    <select id="format" aria-label="Tipo de archivo"><option>SVG</option><option>PNG</option></select>
  </div>
</header>
<main id="studio">
  <figure>
    <img id="proof" alt="Vista previa del cartel">
    <figcaption><span id="dimensions"></span><span id="status" role="status"></span></figcaption>
  </figure>
  <section class="controls" aria-label="Editar cartel">
    <div class="part">
      <div class="heading">
        <h2>Composición</h2>
        <button id="restore">{icon("M3 4v6h6M3 10a9 9 0 1 1 2 8")}Restablecer</button>
      </div>
      <div id="patterns" role="group" aria-label="Motivo"></div>
      <div class="setting">
        <label for="version">Variación</label>
        <div class="stepper">
          <button id="previous" aria-label="Variación anterior">{icon("M5 12h14")}</button>
          <input id="version" type="number" min="1" max="99" value="7" inputmode="numeric">
          <button id="next" aria-label="Variación siguiente">{icon("M5 12h14M12 5v14")}</button>
        </div>
      </div>
      <div class="setting">
        <label for="density">Densidad</label>
        <input id="density" type="range" min="1" max="9" value="5">
        <output for="density" id="reading">5</output>
      </div>
    </div>
    <div class="part">
      <div class="heading"><h2>Tintas</h2><span id="ink-name"></span></div>
      <div id="palettes" role="group" aria-label="Juego de tintas"></div>
    </div>
    <div class="part typography">
      <h2>Texto</h2>
      <label>Título<input id="headline" maxlength="24" type="text"></label>
      <label>Pie de cartel<input id="caption" maxlength="58" type="text"></label>
    </div>
    <div class="part setting">
      <label for="shape">Formato</label>
      <select id="shape">
        <option value="print">Vertical · 4:5</option><option value="square">Cuadrado · 1:1</option>
      </select>
    </div>
    <a class="collection-link" href="#collection">Ver carteles de ejemplo {icon("M12 4v16m-6-6 6 6 6-6")}</a>
    <p class="note">Guarda el SVG para volver a editar el cartel en Pliego. El PNG es una imagen final.</p>
  </section>
</main>
<section id="collection" aria-labelledby="gallery-title">
  <h2 id="gallery-title">Carteles de ejemplo</h2>
  <div class="examples">
    <article data-pattern="orbita" data-inks="tinta" data-version="7" data-density="5">
      <img alt="">
      <h3>Resonancia</h3>
      <p>Arte sonoro · 12—16 JUN · Sala Norte</p>
      <button>Usar cartel</button>
    </article>
    <article data-pattern="oleaje" data-inks="noche" data-version="13" data-density="4">
      <img alt="">
      <h3>Marea baja</h3>
      <p>Ciclo de cine · 06 JUL · La Dársena</p>
      <button>Usar cartel</button>
    </article>
    <article data-pattern="mosaico" data-inks="azul" data-version="29" data-density="3">
      <img alt="">
      <h3>Modular</h3>
      <p>Encuentro de arquitectura · 14 SEP</p>
      <button>Usar cartel</button>
    </article>
  </div>
</section>
"""


def files(body):
    return {
        "layout.html": """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pliego · Taller de carteles</title>
<link rel="stylesheet" href="/assets/starter-tokens.css">
<link rel="stylesheet" href="/assets/pliego.css">
<script defer src="/assets/printmaker.js"></script>
<script defer src="/assets/pliego.js"></script>
</head><body>{{content}}</body></html>
""",
        "pages/index.html": body + "\n",
        **{f"assets/{name}": (HERE / name).read_text(encoding="utf-8")
           for name in ("pliego.css", "printmaker.js", "pliego.js")},
    }

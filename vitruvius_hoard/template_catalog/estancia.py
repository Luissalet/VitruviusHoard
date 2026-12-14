"""An editable room planner with two projections of one measured layout."""
from pathlib import Path

HERE = Path(__file__).parent
ID = "estancia"


def icon(path):
    return (f'<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
            f'<path d="{path}"/></svg>')


def planner():
    return f"""
<header>
  <div class="brand">
    <svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true" fill="currentColor">
      <path d="M1 9 17 1v18L1 27Z"/>
      <path d="M19 1 35 9v9l-16-8Zm0 11 16 8v7l-16-8Z" opacity=".68"/>
      <path d="m3 28 15-7 15 7-15 7Z" opacity=".44"/>
    </svg>
    Estancia
  </div>
  <span class="subtitle">Planificador de interiores</span>
  <div class="history">
    <button id="undo" aria-label="Deshacer" title="Deshacer" disabled>{icon("M9 5 3 11l6 6M3 11h11a6 6 0 0 1 6 6v2")}</button>
    <button id="redo" aria-label="Rehacer" title="Rehacer" disabled>{icon("M15 5l6 6-6 6M21 11H10a6 6 0 0 0-6 6v2")}</button>
  </div>
  <button id="open">{icon("M3 18V5h7l2 3h8v3M3 19l3-8h16l-3 8Z")}Abrir</button>
  <input id="source" type="file" accept=".svg,image/svg+xml" aria-label="Abrir dibujo de Estancia" hidden>
  <button id="save">{icon("M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5")}Guardar SVG</button>
</header>
<main>
  <section class="workspace" aria-label="Distribución de la sala">
    <div class="top">
      <div>
        <h1>Salón de lectura</h1>
        <p id="area"></p>
      </div>
      <div class="views" role="group" aria-label="Vista">
        <button id="volume" aria-pressed="true">{icon("M12 2 2 7v10l10 5 10-5V7ZM2 7l10 5 10-5M12 12v10")}Volumen</button>
        <button id="plan" aria-pressed="false">{icon("M3 3h18v18H3zM3 12h10M13 3v5M13 12v4")}Planta</button>
      </div>
    </div>
    <div id="scene" tabindex="0" role="group" aria-label="Mover el mueble seleccionado" aria-describedby="hint"></div>
    <div class="foot">
      <p id="hint">Arrastra una pieza o usa las flechas para moverla 10 cm.</p>
      <button id="grid" aria-pressed="false">{icon("M3 3h18v18H3zM3 9h18M3 15h18M9 3v18M15 3v18")}Cuadrícula</button>
    </div>
    <p id="status" role="status"></p>
  </section>
  <aside>
    <section class="library">
      <div class="row"><h2>Añadir muebles</h2><span id="count"></span></div>
      <div id="shelf"></div>
    </section>
    <section class="edit">
      <div class="row"><h2><label for="pieces">Selección</label></h2><span id="size"></span></div>
      <div class="row">
        <select id="pieces"></select>
        <button id="turn" title="Girar 90°" aria-label="Girar 90 grados">{icon("M18 7a8 8 0 1 0 1.6 8M18 2v5h-5")}</button>
        <button id="remove" title="Quitar pieza" aria-label="Quitar pieza">{icon("M3 6h18M6 6l1 15h10l1-15M10 10v7m4-7v7M9 6V3h6v3")}</button>
      </div>
      <div class="row coordinates">
        <label>X <input id="x" type="number" step="10" min="0" aria-label="Posición X en centímetros"></label>
        <label>Y <input id="y" type="number" step="10" min="0" aria-label="Posición Y en centímetros"></label>
        <span>cm</span>
      </div>
      <div class="row"><span>Acabado</span><div id="finishes" role="group" aria-label="Acabado"></div></div>
    </section>
    <section class="room">
      <div class="row"><h2>Habitación</h2><label class="rug"><input id="rug" type="checkbox" checked> Alfombra</label></div>
      <div class="row">
        <label>Ancho (cm)<input type="number" id="width" min="300" max="700" step="10" value="500"></label>
        <label>Fondo (cm)<input type="number" id="depth" min="300" max="700" step="10" value="400"></label>
      </div>
      <div class="row">
        <button id="clear">Vaciar sala</button>
        <button id="reset">{icon("M4 4v6h6M4 10a8.5 8.5 0 1 1 2 8")}Restablecer</button>
      </div>
    </section>
  </aside>
</main>
<footer>Guarda el SVG para continuar en Estancia. Las medidas se ajustan a pasos de 10 cm.</footer>
"""


def files(body):
    return {
        "layout.html": """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Estancia · Planificador de interiores</title>
<link rel="stylesheet" href="/assets/starter-tokens.css">
<link rel="stylesheet" href="/assets/estancia.css">
<script type="application/json" id="estancia-v1">{}</script>
<script defer src="/assets/room-art.js"></script>
<script defer src="/assets/estancia.js"></script>
</head><body>{{content}}</body></html>
""",
        "pages/index.html": body + "\n",
        **{f"assets/{name}": (HERE / name).read_text(encoding="utf-8")
           for name in ("estancia.css", "room-art.js", "estancia.js")},
    }

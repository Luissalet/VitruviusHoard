"""An original step sequencer with locally synthesised percussion and editable WAV files."""
from pathlib import Path

HERE = Path(__file__).parent
ID = "pulso"
VOICES = (
    ("Bombo", "M2 12c4-17 6 17 10 0s6 9 10 0"),
    ("Caja", "M3 8h18v10H3z M3 13h18 M6 3l9 5m3-5-9 5"),
    ("Charles", "M4 10l8-5 8 5H4z M4 14h16m-8 0v7m-4 0h8"),
    ("Clave", "M3 17 18 2l3 3L6 20z M3 6l3-3 3 3-3 3z M12 15l3-3 6 6-3 3z"),
)


def icon(path):
    return (f'<svg aria-hidden="true" width="21" height="21" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round">'
            f'<path d="{path}"/></svg>')


def lane(row, name, path):
    keys = "".join(
        f'<button type="button" class="pad" aria-pressed="false" tabindex="{-1 if step else 0}" '
        f'aria-label="{name} · Paso {step + 1}"><span>{step + 1}</span></button>'
        for step in range(16))
    return f"""
    <section class="track" aria-labelledby="voice-{row}">
      <button class="mute" aria-pressed="false">{icon(path)}<span id="voice-{row}">{name}</span></button>
      <div class="pads">{keys}</div>
    </section>"""


def machine():
    return f"""
<header>
  <div class="identity">
    <svg aria-hidden="true" width="56" height="52" viewBox="0 0 56 52" fill="currentColor">
      <path d="M0 26 10 13v26L0 52zM15 13 25 0v39L15 52zM30 13 40 0v26L30 39zM45 13 55 0v13L45 26z"/>
    </svg>
    <div><h1>Pulso</h1><p>Caja de ritmos</p></div>
  </div>
  <div class="files">
    <input id="source" hidden type="file" accept=".wav,audio/wav">
    <button id="open">{icon("M3 19V5h6l2 3h10v3M3 19l3-8h16l-3 8H3")}Abrir WAV</button>
    <button id="save">{icon("M12 3v12m-5-5 5 5 5-5M4 16v5h16v-5")}Guardar WAV</button>
  </div>
</header>
<main data-drum-sequencer>
  <section class="display" aria-label="Forma de onda">
    <div class="readout"><span>4 / 4</span><span id="duration"></span><span>44,1 kHz</span></div>
    <div class="scope">
      <svg viewBox="0 0 1200 144" preserveAspectRatio="none" role="img" aria-label="Amplitud de la mezcla">
        <path id="peaks" stroke="currentColor" stroke-width="1.6"/>
      </svg>
      <div id="cursor" hidden></div>
    </div>
    <div class="beats" aria-hidden="true"><span>01</span><span>02</span><span>03</span><span>04</span></div>
  </section>
  <div class="controls">
    <button id="play" aria-pressed="false"><span aria-hidden="true"></span><b>Reproducir</b></button>
    <label class="tempo">BPM<input id="bpm" min="60" max="180" value="112" type="number" step="1"></label>
    <label class="swing">Swing<input id="swing" min="0" max="60" type="range" value="12"><span id="percent"></span></label>
    <label class="rhythm">Patrón<select id="pattern">
      <option value="0">Andén</option><option value="1">Bruma</option><option value="2">Salitre</option>
      <option value="custom" disabled>Propio</option>
    </select></label>
  </div>
  <section class="board" aria-labelledby="sequence">
    <div class="actions">
      <h2 id="sequence">Secuencia</h2>
      <button id="accent" aria-pressed="false">{icon("M5 6l14 6-14 6")}Acento</button>
      <button id="undo" aria-label="Deshacer" title="Deshacer" disabled>{icon("M4 4v7h7M4 11a8 8 0 1 1 3 8")}</button>
      <button id="redo" aria-label="Rehacer" title="Rehacer" disabled>{icon("M20 4v7h-7M20 11a8 8 0 1 0-3 8")}</button>
      <button id="clear">Vaciar</button>
    </div>
    {"".join(lane(row, *voice) for row, voice in enumerate(VOICES))}
    <div class="legend"><span><i></i>Golpe</span><span><i></i>Acento</span><span id="count"></span></div>
  </section>
  <p id="status" role="status"></p>
  <details>
    <summary>Ver patrón en JSON</summary>
    <label for="settings">Copia estos datos en el bloque pulso-v1 de layout.html para cambiar el patrón inicial.</label>
    <textarea id="settings" rows="4" readonly spellcheck="false"></textarea>
  </details>
</main>
<footer>
  <p>Pulsa un paso para activarlo y el nombre de la pista para silenciarla. Usa las flechas para moverte.</p>
  <p>Guarda el WAV para escuchar el bucle y volver a editarlo aquí.</p>
</footer>
"""


def files(body):
    return {
        "layout.html": """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pulso · Caja de ritmos</title>
<link rel="stylesheet" href="/assets/starter-tokens.css">
<link rel="stylesheet" href="/assets/pulso.css">
<script type="application/json" id="pulso-v1">{}</script>
<script defer src="/assets/percussion.js"></script>
<script defer src="/assets/pulso.js"></script>
</head><body>{{content}}</body></html>
""",
        "pages/index.html": body + "\n",
        **{f"assets/{name}": (HERE / name).read_text(encoding="utf-8")
           for name in ("pulso.css", "percussion.js", "pulso.js")},
    }

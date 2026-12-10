"""Editable examples adapted from pinned waveform and text comparison libraries."""

from .service_patterns import Pattern


SAMPLE_PLAYER = """
function samplePlayer(board, host, options = {}) {
  const rate = 8000;
  const duration = 4;
  const signal = new Float32Array(rate * duration);
  const bytes = new DataView(new ArrayBuffer(44 + signal.length * 2));
  bytes.setUint32(0, 0x52494646);
  bytes.setUint32(4, bytes.byteLength - 8, true);
  bytes.setUint32(8, 0x57415645);
  bytes.setUint32(12, 0x666d7420);
  bytes.setUint32(16, 16, true);
  bytes.setUint16(20, 1, true);
  bytes.setUint16(22, 1, true);
  bytes.setUint32(24, rate, true);
  bytes.setUint32(28, rate * 2, true);
  bytes.setUint16(32, 2, true);
  bytes.setUint16(34, 16, true);
  bytes.setUint32(36, 0x64617461);
  bytes.setUint32(40, signal.length * 2, true);
  const amplitudes = [0.64, 0.35, 0.78, 0.48];
  const frequencies = [165, 220, 196, 262];
  for (let index = 0; index < signal.length; index++) {
    const time = index / rate;
    const phrase = Math.floor(time);
    const envelope = Math.pow(Math.sin(Math.PI * (time % 1)), 4) * amplitudes[phrase];
    const tone = Math.sin(2 * Math.PI * time * frequencies[phrase]);
    signal[index] = tone * envelope;
    bytes.setInt16(44 + index * 2, signal[index] * 8192, true);
  }
  const styles = getComputedStyle(board);
  const themed = (token, fallback) => styles.getPropertyValue(token).trim() || fallback;
  const player = WaveSurfer.create({
    container:host, height:96, waveColor:themed("--vt-muted", "#54717a"),
    progressColor:themed("--vt-primary", "#235e69"), cursorColor:themed("--vt-primary", "#235e69"),
    barWidth:2, barGap:2, cursorWidth:2, ...options
  });
  const ready = player.loadBlob(new Blob([bytes.buffer], {type:"audio/wav"}), [signal], duration);
  return {player, ready};
}
"""


WAVESURFER = {
    "waveform-cue-player": Pattern(
        "Reproductor de onda con puntos de escucha", "reproductor",
        "Página con una forma de onda navegable, un control de posición y puntos para saltar dentro del audio.",
        "src/wavesurfer.ts", "public loadBlob(",
        """<section id="cue-player" class="review-card" data-waveform-cue-player>
<h2>Escuchar la prueba de sonido</h2><p>Usa un punto de escucha o ajusta la posición sobre una muestra de cuatro segundos.</p>
<div id="cue-waveform" class="wave-surface" aria-hidden="true"></div>
<label for="cue-position">Posición en segundos</label>
<input id="cue-position" type="range" min="0" max="4" step="0.05" value="0" disabled aria-describedby="cue-time">
<output id="cue-time" for="cue-position">0,00 / 4 s</output>
<div class="ref-actions" aria-label="Controles de reproducción">
<button id="cue-play" type="button" class="review-primary" disabled>Reproducir</button>
<button id="cue-first" type="button" data-cue="0.5" disabled>Inicio · 0,5 s</button>
<button id="cue-middle" type="button" data-cue="2.5" disabled>Contraste · 2,5 s</button></div>
<p id="cue-error" role="status" hidden></p>
</section>""",
        SAMPLE_PLAYER + """
document.addEventListener("DOMContentLoaded", () => {
  const board = document.querySelector("#cue-player");
  const host = document.querySelector("#cue-waveform");
  const position = document.querySelector("#cue-position");
  const time = document.querySelector("#cue-time");
  const toggle = document.querySelector("#cue-play");
  const cues = [...board.querySelectorAll("[data-cue]")];
  const error = document.querySelector("#cue-error");
  const format = new Intl.NumberFormat("es-ES", {minimumFractionDigits:2, maximumFractionDigits:2});
  const {player, ready} = samplePlayer(board, host);
  function showError() {
    error.hidden = false;
    error.textContent = "No se pudo reproducir la muestra.";
  }
  function showTime(value) {
    position.value = value;
    time.value = format.format(value) + " / 4 s";
  }
  ready.then(() => {
    for (const control of [position, toggle, ...cues]) control.disabled = false;
  }).catch(showError);
  player.on("timeupdate", showTime);
  player.on("play", () => { toggle.textContent = "Pausar"; });
  player.on("pause", () => { toggle.textContent = "Reproducir"; });
  player.on("finish", () => { toggle.textContent = "Reproducir"; });
  position.addEventListener("input", () => {
    player.setTime(position.valueAsNumber);
    showTime(position.valueAsNumber);
  });
  for (const cue of cues) cue.addEventListener("click", () => {
    const value = Number(cue.dataset.cue);
    player.setTime(value);
    showTime(value);
  });
  toggle.addEventListener("click", () => player.playPause().catch(showError));
});
""", kind="page", script_file="wavesurfer.min.js"),
    "waveform-audio-range": Pattern(
        "Selección de un fragmento de audio", "reproductor",
        "Bloque para marcar el inicio y el fin de un fragmento sobre una forma de onda y escuchar solo ese intervalo.",
        "src/wavesurfer.ts", "async play(start?: number, end?: number)",
        """<section id="audio-range-review" class="review-card review-compact" data-waveform-audio-range>
<h2>Recorte de muestra</h2><p>Elige los límites del fragmento y escúchalo antes de editar el resto.</p>
<div id="audio-range-surface" class="range-wave">
<div id="range-waveform" class="wave-surface" aria-hidden="true"></div>
<div id="audio-range-selection" class="range-selection" aria-hidden="true"></div>
</div>
<div class="review-grid">
<div><label for="audio-range-start">Inicio en segundos</label>
<input id="audio-range-start" type="range" min="0" max="2.75" step="0.25" value="1"></div>
<div><label for="audio-range-end">Fin en segundos</label>
<input id="audio-range-end" type="range" min="1.25" max="4" step="0.25" value="3"></div>
</div>
<output id="audio-range-summary" for="audio-range-start audio-range-end" aria-live="polite">De 1,00 a 3,00 s</output>
<button id="audio-range-play" type="button" class="review-primary" disabled>Escuchar fragmento</button>
<p id="audio-range-error" role="status" hidden></p>
</section>""",
        SAMPLE_PLAYER + """
document.addEventListener("DOMContentLoaded", () => {
  const board = document.querySelector("#audio-range-review");
  const host = document.querySelector("#range-waveform");
  const selection = document.querySelector("#audio-range-selection");
  const start = document.querySelector("#audio-range-start");
  const end = document.querySelector("#audio-range-end");
  const time = document.querySelector("#audio-range-summary");
  const toggle = document.querySelector("#audio-range-play");
  const error = document.querySelector("#audio-range-error");
  const format = new Intl.NumberFormat("es-ES", {minimumFractionDigits:2, maximumFractionDigits:2});
  const {player, ready} = samplePlayer(board, host, {interact:false});
  function showError() {
    error.hidden = false;
    error.textContent = "No se pudo reproducir el fragmento.";
  }
  function mark() {
    start.max = end.valueAsNumber - 0.25;
    end.min = start.valueAsNumber + 0.25;
    selection.style.left = 25 * start.valueAsNumber + "%";
    selection.style.width = 25 * (end.valueAsNumber - start.valueAsNumber) + "%";
    time.value = "De " + format.format(start.valueAsNumber) + " a " + format.format(end.valueAsNumber) + " s";
  }
  for (const control of [start, end]) control.addEventListener("input", () => {
    player.pause();
    mark();
  });
  mark();
  ready.then(() => { toggle.disabled = false; }).catch(showError);
  player.on("play", () => { toggle.textContent = "Pausar fragmento"; });
  player.on("pause", () => { toggle.textContent = "Escuchar fragmento"; });
  player.on("finish", () => { toggle.textContent = "Escuchar fragmento"; });
  toggle.addEventListener("click", () => {
    if (player.isPlaying()) player.pause();
    else player.play(start.valueAsNumber, end.valueAsNumber).catch(showError);
  });
});
""", script_file="wavesurfer.min.js"),
}


TEXT_REVIEW = {
    "word-revision-review": Pattern(
        "Comparador de revisiones por palabras", "documentación",
        "Página para comparar dos textos y revisar por separado las palabras añadidas y retiradas.",
        "README.md", "diffWords(oldStr, newStr",
        """<section id="word-review" class="review-card" data-word-revision-review>
<h2>Revisar el aviso de sala</h2><p>Cambia cualquiera de los borradores y compara el texto por palabras.</p>
<div class="review-grid">
<div><label for="word-before">Versión anterior</label>
<textarea id="word-before" rows="3" maxlength="1600">La Sala Norte abre el viernes a las diez.</textarea></div>
<div><label for="word-after">Versión revisada</label>
<textarea id="word-after" rows="3" maxlength="1600">La Sala Norte abre el sábado a las once.</textarea></div>
</div>
<button id="word-compare" type="button" class="review-primary">Comparar versiones</button>
<p id="word-review-status" role="status"></p>
<div class="review-grid review-changes">
<section id="word-added-panel" class="change-added"><h3>Añadido</h3><pre id="word-added"></pre></section>
<section id="word-removed-panel" class="change-removed"><h3>Retirado</h3><pre id="word-removed"></pre></section>
</div>
</section>""",
        """
document.addEventListener("DOMContentLoaded", () => {
  const before = document.querySelector("#word-before");
  const after = document.querySelector("#word-after");
  const added = document.querySelector("#word-added");
  const removed = document.querySelector("#word-removed");
  const status = document.querySelector("#word-review-status");
  function compare() {
    const changes = Diff.diffWords(before.value, after.value);
    const additions = changes.filter((change) => change.added).map((change) => change.value.trim());
    const deletions = changes.filter((change) => change.removed).map((change) => change.value.trim());
    added.textContent = additions.join("\\n") || "Sin adiciones.";
    removed.textContent = deletions.join("\\n") || "Sin supresiones.";
    status.textContent = additions.length || deletions.length
      ? "Se muestran los fragmentos que han cambiado." : "Las versiones coinciden por palabras.";
  }
  document.querySelector("#word-compare").addEventListener("click", compare);
  compare();
});
""", kind="page", script_file="diff.min.js"),
    "line-whitespace-review": Pattern(
        "Comparación de líneas sin espacios de borde", "herramientas",
        "Bloque para comparar dos textos por líneas con un conmutador que ignora los espacios al principio y al final.",
        "README.md", "ignoreWhitespace",
        """<section id="line-review" class="review-card review-compact" data-whitespace-line-review>
<h2>Revisar la sangría del listado</h2><p>Compara las líneas y decide si los espacios de borde cuentan como cambios.</p>
<div class="review-grid">
<div><label for="lines-before">Texto de partida</label>
<textarea id="lines-before" rows="3" maxlength="1600">Sala norte
  Tarima</textarea></div>
<div><label for="lines-after">Texto revisado</label>
<textarea id="lines-after" rows="3" maxlength="1600">Sala norte
    Tarima</textarea></div>
</div>
<label class="review-option" for="lines-ignore"><input id="lines-ignore" type="checkbox" checked>
Ignorar espacios al principio y al final</label>
<output id="line-review-summary" for="lines-before lines-after lines-ignore" aria-live="polite"></output>
</section>""",
        """
document.addEventListener("DOMContentLoaded", () => {
  const before = document.querySelector("#lines-before");
  const after = document.querySelector("#lines-after");
  const ignore = document.querySelector("#lines-ignore");
  const output = document.querySelector("#line-review-summary");
  function compare() {
    const changes = Diff.diffLines(before.value, after.value, {ignoreWhitespace:ignore.checked});
    let added = 0;
    let removed = 0;
    for (const change of changes) {
      if (change.added) added += change.count;
      if (change.removed) removed += change.count;
    }
    output.value = added || removed
      ? "Líneas añadidas: " + added + " · Líneas retiradas: " + removed
      : "Las líneas coinciden.";
  }
  before.addEventListener("input", compare);
  after.addEventListener("input", compare);
  ignore.addEventListener("change", compare);
  compare();
});
""", script_file="diff.min.js"),
}


REVIEW_STYLES = """
html:has(body:is(.reference-wavesurfer,.reference-jsdiff)){background:var(--vt-bg,#eef3f6);}
body:is(.reference-wavesurfer,.reference-jsdiff){background:var(--vt-bg,#eef3f6);color:var(--vt-fg,#172f3a);
font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);}
:is(.reference-wavesurfer,.reference-jsdiff) :is(h1,h2,h3){font-family:var(--vt-heading,Cambria,serif);color:inherit;}
:is(.reference-wavesurfer,.reference-jsdiff) h1{max-width:24ch;margin-bottom:1.5rem;}
.review-card{padding:clamp(1rem,3vw,2rem);background:var(--vt-panel,#f9fbfc);border:1px solid var(--vt-line,#a6bbc3);
border-radius:var(--vt-radius,12px);}
.review-compact{max-width:41rem;}
.review-card :is(h2,h3,p){margin:0 0 .75rem;}
.review-card :is(input,textarea,button){font:inherit;}
.review-card :is(button,input,textarea):focus-visible{outline:2px solid var(--vt-primary,#235e69);outline-offset:3px;}
.review-card button{padding:.5rem 1rem;border:1px solid var(--vt-primary,#235e69);border-radius:var(--vt-radius,6px);
background:transparent;color:inherit;cursor:pointer;}
.review-card button.review-primary{background:var(--vt-primary,#235e69);color:var(--vt-on-primary,#f0faf8);}
.review-card button:disabled{opacity:.55;cursor:default;}
.review-card .ref-actions{gap:.75rem;}
.review-card input[type=range]{display:block;width:100%;margin:.25rem 0 0;accent-color:var(--vt-primary,#235e69);}
.review-card textarea{display:block;width:100%;margin:.25rem 0 .75rem;padding:.75rem;resize:vertical;color:inherit;
background:var(--vt-bg,#eef3f6);border:1px solid var(--vt-muted,#51666b);border-radius:var(--vt-radius,6px);}
.review-card output{font-variant-numeric:tabular-nums;}
.review-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.75rem;}
.review-grid>*{min-width:0;}
.review-changes section{padding:.75rem;background:var(--vt-soft,#dceae8);border-radius:var(--vt-radius,8px);}
.review-changes .change-removed{background:var(--vt-bg,#eef3f6);border:1px solid var(--vt-line,#a6bbc3);}
.review-changes pre{margin:0;white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;}
.review-option{display:flex;gap:.5rem;align-items:center;min-height:44px;}
.review-option input{accent-color:var(--vt-primary,#235e69);margin:0;}
.review-card [role=status]{margin-block:.75rem;}
.wave-surface{min-height:96px;margin-bottom:.75rem;overflow:hidden;background:var(--vt-bg,#eef3f6);}
.range-wave{position:relative;margin-bottom:.75rem;}
.range-wave .wave-surface{margin:0;}
.range-selection{position:absolute;inset-block:0;left:25%;width:50%;pointer-events:none;
background:color-mix(in srgb,var(--vt-primary,#235e69) 15%,transparent);
border-inline:2px solid var(--vt-primary,#235e69);}
@media(max-width:34rem){.review-grid{grid-template-columns:1fr;}}
"""

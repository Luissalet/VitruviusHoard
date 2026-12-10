"""Editable slider and carousel examples from pinned open patterns."""

from .service_patterns import Pattern


NOUI = {
    "paper-weight-range": Pattern(
        "Intervalo con dos tiradores", "formularios",
        "Página con dos tiradores que acotan un intervalo y filtran las muestras por gramaje.",
        "src/nouislider.ts", "connect",
        """<section id="paper-range" class="guide-panel" data-two-thumb-range>
<h2>Gramaje del papel</h2><p>Acota los gramos por metro cuadrado para encontrar una muestra.</p>
<div class="range-fields">
<label for="weight-low">Mínimo</label><input id="weight-low" type="range" min="80" max="320" step="10" value="120">
<label for="weight-high">Máximo</label><input id="weight-high" type="range" min="80" max="320" step="10" value="260">
</div>
<output id="weight-window" aria-live="polite">120–260 g/m² · 2 muestras</output>
<ul id="weight-samples" class="weight-samples">
<li data-weight="100" hidden><strong>Fibra suave</strong><span>100 g/m²</span></li>
<li data-weight="160"><strong>Lino claro</strong><span>160 g/m²</span></li>
<li data-weight="240"><strong>Papel de prensa</strong><span>240 g/m²</span></li>
<li data-weight="300" hidden><strong>Cartón mate</strong><span>300 g/m²</span></li>
</ul></section>""",
        """
const low = document.querySelector("#weight-low");
const high = document.querySelector("#weight-high");
const samples = [...document.querySelectorAll("#weight-samples li")];
const windowLabel = document.querySelector("#weight-window");
function refreshWeights(moved) {
  if (low.valueAsNumber > high.valueAsNumber) moved.value = moved === low ? high.value : low.value;
  for (const sample of samples) {
    const weight = Number(sample.dataset.weight);
    sample.hidden = weight < low.valueAsNumber || weight > high.valueAsNumber;
  }
  const visible = samples.filter(sample => !sample.hidden).length;
  windowLabel.value = low.value + "–" + high.value + " g/m² · " + visible + (visible === 1 ? " muestra" : " muestras");
}
low.addEventListener("input", () => refreshWeights(low));
high.addEventListener("input", () => refreshWeights(high));
""", kind="page"),
    "marked-density-slider": Pattern(
        "Deslizador con marcas de densidad", "ajustes",
        "Bloque con un deslizador de pasos marcados que cambia el espaciado de una vista de ejemplo.",
        "src/nouislider.ts", "PipsMode",
        """<section class="guide-panel" data-slider-tick-marks>
<h2>Espacio de lectura</h2><p>Prueba tres separaciones entre las líneas de un inventario.</p>
<label for="density-step">Densidad</label>
<input id="density-step" type="range" min="0" max="2" step="1" value="1" list="density-markers" aria-valuetext="Normal">
<datalist id="density-markers"><option value="0">Compacta</option><option value="1">Normal</option><option value="2">Amplia</option></datalist>
<div class="density-labels" aria-hidden="true"><span>Compacta</span><span>Normal</span><span>Amplia</span></div>
<ul id="density-sample"><li>Mesa de corte</li><li>Mesa de plegado</li><li>Mesa de acabado</li></ul></section>""",
        """
const density = document.querySelector("#density-step");
const preview = document.querySelector("#density-sample");
const tokens = ["4px", "12px", "24px"];
density.addEventListener("input", () => {
  const step = density.valueAsNumber;
  density.setAttribute("aria-valuetext", density.list.options[step].textContent);
  preview.style.setProperty("--sample-gap", tokens[step]);
});
"""),
}


SPLIDE = {
    "synced-cover-thumbnails": Pattern(
        "Carrusel con miniaturas sincronizadas", "galería",
        "Página que cambia la muestra principal al elegir una miniatura con el ratón o con las flechas.",
        "src/js/components/Sync/Sync.ts", "function Sync",
        """<section class="guide-panel splide is-initialized" data-synced-carousel-thumbs>
<h2>Cubiertas de la colección</h2>
<div id="cover-samples" aria-live="polite">
<article class="splide__slide cover-panel linen" id="cover-linen" data-cover><h3>Lino</h3><p>Trama abierta y pliegue suave.</p></article>
<article class="splide__slide cover-panel relief" id="cover-relief" data-cover hidden><h3>Relieve</h3><p>Espiral prensada en papel grueso.</p></article>
<article class="splide__slide cover-panel board" id="cover-board" data-cover hidden><h3>Cartón</h3><p>Fibra plana con cantos visibles.</p></article>
</div>
<div class="cover-thumbs" id="cover-choices" role="group" aria-label="Miniaturas de cubiertas">
<button type="button" class="linen" id="cover-choice-linen" aria-controls="cover-linen" aria-pressed="true">Lino</button>
<button type="button" class="relief" id="cover-choice-relief" aria-controls="cover-relief" aria-pressed="false" tabindex="-1">Relieve</button>
<button type="button" class="board" id="cover-choice-board" aria-controls="cover-board" aria-pressed="false" tabindex="-1">Cartón</button>
</div></section>""",
        """
const buttons = [...document.querySelectorAll("#cover-choices button")];
function showCover(index, focus) {
  for (const [position, button] of buttons.entries()) {
    const selected = position === index;
    button.setAttribute("aria-pressed", String(selected));
    button.tabIndex = selected ? 0 : -1;
    document.getElementById(button.getAttribute("aria-controls")).hidden = !selected;
  }
  if (focus) buttons[index].focus();
}
for (const [index, button] of buttons.entries()) {
  button.addEventListener("click", () => showCover(index, false));
  button.addEventListener("keydown", event => {
    const delta = {ArrowLeft:-1, ArrowRight:1}[event.key];
    if (!delta) return;
    event.preventDefault();
    showCover((index + delta + buttons.length) % buttons.length, true);
  });
}
""", kind="page"),
    "pausable-workshop-tour": Pattern(
        "Carrusel automático con pausa", "galería",
        "Bloque con escenas que avanzan automáticamente al reproducir y se pueden pausar o recorrer a mano.",
        "src/js/components/Autoplay/Autoplay.ts", "function Autoplay",
        """<section class="guide-panel splide is-initialized" id="tour-reel" data-pausable-carousel>
<h2>Recorrido por el taller</h2>
<div id="tour-scenes" aria-live="polite">
<article class="splide__slide tour-stage" data-tour-scene><h3>Corte</h3><p>Separa los pliegos según el formato de la cubierta.</p></article>
<article class="splide__slide tour-stage" data-tour-scene hidden><h3>Plegado</h3><p>Marca el centro y junta ambas esquinas.</p></article>
<article class="splide__slide tour-stage" data-tour-scene hidden><h3>Prensado</h3><p>Revisa el canto después de retirar el peso.</p></article>
</div>
<div class="tour-actions">
<button type="button" id="reel-prev">Anterior</button>
<button type="button" id="reel-next">Siguiente</button>
<button type="button" id="reel-toggle">Reproducir</button>
</div>
<output id="scene-index" aria-live="polite">1 de 3</output></section>""",
        """
const tour = document.querySelector("#tour-reel");
const stage = document.querySelector("#tour-scenes");
const scenes = [...stage.querySelectorAll("[data-tour-scene]")];
const status = document.querySelector("#scene-index");
const play = document.querySelector("#reel-toggle");
let current = 0;
let timer = null;
function advance(delta) {
  current = (current + delta + scenes.length) % scenes.length;
  for (const [index, scene] of scenes.entries()) scene.hidden = index !== current;
  status.value = (current + 1) + " de " + scenes.length;
}
function pause() {
  clearInterval(timer);
  timer = null;
  play.textContent = "Reproducir";
  stage.setAttribute("aria-live", "polite");
  status.setAttribute("aria-live", "polite");
}
play.addEventListener("click", () => {
  if (timer !== null) {
    pause();
    return;
  }
  play.textContent = "Pausar";
  stage.setAttribute("aria-live", "off");
  status.setAttribute("aria-live", "off");
  timer = setInterval(() => advance(1), 3500);
});
for (const [selector, delta] of [["#reel-prev", -1], ["#reel-next", 1]]) {
  tour.querySelector(selector).addEventListener("click", () => {
    pause();
    advance(delta);
  });
}
"""),
}


GALLERY_CONTROL_SCOPE = """
<style>
html:has(body.reference-nouislider) {background:var(--vt-bg,#eef2f8);}
html:has(body.reference-splide) {background:var(--vt-bg,#edf3f0);}
html body.reference-nouislider,html body.reference-splide {
  margin:0;color:var(--vt-fg,#23344a);background:var(--vt-bg,#eef2f8);
  font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);
}
html body.reference-splide {background:var(--vt-bg,#edf3f0);}
.reference-pattern main {
  --control-surface:var(--vt-panel,#f8fbff);--control-line:var(--vt-line,#a6b6c8);
  --control-ink:var(--vt-primary,#2f5578);--control-soft:var(--vt-soft,#dce8f4);
}
.reference-pattern.reference-splide main {
  --control-surface:var(--vt-panel,#f9fdfb);--control-line:var(--vt-line,#a1beb2);
  --control-ink:var(--vt-primary,#275c4a);--control-soft:var(--vt-soft,#dcebe3);
}
.reference-pattern main :is(h1,h2,h3) {color:inherit;font-family:var(--vt-heading,Cambria,Georgia,serif);}
.reference-pattern main h2 {margin:0 0 .5rem;font-size:clamp(1.35rem,3vw,1.8rem);}
.reference-pattern main h3 {margin:0 0 .5rem;font-size:1.2rem;}
.reference-pattern main p {margin:.25rem 0 1rem;color:inherit;}
.reference-pattern main [hidden] {display:none!important;}
.reference-pattern .guide-panel {
  inline-size:min(100%,44rem);padding:1.25rem;border:1px solid var(--control-line);
  border-radius:var(--vt-radius,10px);background:var(--control-surface);
}
.reference-pattern .guide-panel :is(button,input):focus-visible {
  outline:2px solid currentColor;outline-offset:3px;
}
.reference-pattern .guide-panel label {font-weight:650;}
.reference-pattern .guide-panel input[type=range] {
  display:block;inline-size:100%;margin:0;accent-color:var(--control-ink);
}
.reference-pattern .range-fields {
  display:grid;grid-template-columns:4.5rem minmax(0,1fr);align-items:center;gap:.5rem;
}
.reference-pattern .weight-samples,.reference-pattern #density-sample {margin:.75rem 0 0;padding:0;list-style:none;}
.reference-pattern .weight-samples li {
  display:flex;justify-content:space-between;gap:.5rem;padding:.5rem;
  border-block-end:1px solid var(--control-line);
}
.reference-pattern .density-labels {display:flex;justify-content:space-between;gap:.5rem;font-size:.875rem;}
.reference-pattern #density-sample li {padding:var(--sample-gap,12px) .75rem;border-block-end:1px solid var(--control-line);}
.reference-pattern .cover-panel,.reference-pattern .tour-stage {
  display:flex;flex-direction:column;justify-content:flex-end;min-block-size:clamp(9rem,25vw,16rem);
  margin:1rem 0;padding:1.25rem;border:1px solid var(--control-line);
  border-radius:var(--vt-radius,8px);background:var(--control-soft);
}
.reference-pattern .cover-panel p,.reference-pattern .tour-stage p {margin-bottom:0;}
.reference-pattern .cover-panel.linen {border-inline-start:8px solid var(--control-ink);}
.reference-pattern .cover-panel.relief {border-block-start:12px double var(--control-ink);}
.reference-pattern .cover-panel.board {border-block-end:8px solid var(--control-ink);}
.reference-pattern .tour-stage:nth-child(2) {border-block-start:8px solid var(--control-ink);}
.reference-pattern .tour-stage:nth-child(3) {border-inline-start:8px solid var(--control-ink);}
.reference-pattern .cover-thumbs,.reference-pattern .tour-actions {display:flex;flex-wrap:wrap;gap:.5rem;}
.reference-pattern .guide-panel button {
  min-height:44px;border:1px solid var(--control-line);border-radius:8px;padding:.5rem .75rem;
  color:inherit;background:var(--control-surface);font:inherit;cursor:pointer;
}
.reference-pattern .cover-thumbs button {display:grid;min-inline-size:4.75rem;gap:.25rem;}
.reference-pattern .cover-thumbs button::before {
  content:"";block-size:1.75rem;border:1px solid var(--control-line);border-radius:4px;background:var(--control-soft);
}
.reference-pattern .cover-thumbs .linen::before {border-inline-start:4px solid var(--control-ink);}
.reference-pattern .cover-thumbs .relief::before {border-block-start:6px double var(--control-ink);}
.reference-pattern .cover-thumbs .board::before {border-block-end:4px solid var(--control-ink);}
.reference-pattern .cover-thumbs button[aria-pressed=true] {
  background:var(--control-ink);color:var(--vt-on-primary,#f0faf5);
}
</style>
"""

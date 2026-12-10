"""Editable examples adapted from Framework7 and Leaflet references."""

from .service_patterns import Pattern


FRAMEWORK7 = {
    "quantity-stepper": Pattern(
        "Selector de cantidades por pasos", "formularios",
        "Bloque para aumentar o reducir una cantidad, respetar los límites y calcular el total.",
        "kitchen-sink/core/pages/stepper.html", "stepper-button-minus",
        """<section class="dispatch-card units" data-quantity-stepper>
<h2>Prepara el lote</h2><p>Cada caja contiene seis muestras del mismo acabado.</p>
<label for="box-count">Cajas</label>
<div class="dispatch-stepper">
<button type="button" data-count="down" aria-label="Reducir cajas">−</button>
<input id="box-count" type="number" min="1" max="12" step="1" value="3">
<button type="button" data-count="up" aria-label="Aumentar cajas">+</button>
</div>
<output id="sample-total" for="box-count" data-automatic-unit-total>18 muestras</output></section>""",
        """
const count = document.querySelector("#box-count");
const total = document.querySelector("#sample-total");
const minus = document.querySelector('[data-count="down"]');
const plus = document.querySelector('[data-count="up"]');
function updateCount() {
  const valid = count.validity.valid && count.value !== "";
  total.value = valid ? count.valueAsNumber * 6 + " muestras" : "Introduce entre 1 y 12 cajas.";
  minus.disabled = valid && count.valueAsNumber <= Number(count.min);
  plus.disabled = valid && count.valueAsNumber >= Number(count.max);
}
function changeCount(direction) {
  if (count.value === "" || !count.validity.valid) count.value = count.min;
  else if (direction > 0) count.stepUp();
  else count.stepDown();
  updateCount();
}
count.addEventListener("input", updateCount);
minus.addEventListener("click", () => changeCount(-1));
plus.addEventListener("click", () => changeCount(1));
"""),
    "swipe-archive": Pattern(
        "Bandeja con acciones al deslizar", "herramientas",
        "Bloque con filas que muestran la acción de archivar al deslizar y permiten deshacer.",
        "kitchen-sink/core/pages/swipeout.html", "swipeout-actions-right",
        """<section class="dispatch-card archive-board" data-swipe-archive>
<h2>Recibos por revisar</h2><p>Desliza la fila a la izquierda o abre sus acciones.</p>
<ul id="dispatch-list">
<li><div class="dispatch-row"><strong>Tarjetas de prueba</strong><span>08:40</span>
<button type="button" aria-controls="archive-samples" aria-expanded="false">Acciones</button></div>
<div class="archive-actions" id="archive-samples" hidden><button type="button" data-archive>Archivar</button></div></li>
<li><div class="dispatch-row"><strong>Tiras de calibración</strong><span>09:10</span>
<button type="button" aria-controls="archive-strips" aria-expanded="false">Acciones</button></div>
<div class="archive-actions" id="archive-strips" hidden><button type="button" data-archive>Archivar</button></div></li>
<li><div class="dispatch-row"><strong>Etiquetas de lote</strong><span>09:35</span>
<button type="button" aria-controls="archive-labels" aria-expanded="false">Acciones</button></div>
<div class="archive-actions" id="archive-labels" hidden><button type="button" data-archive>Archivar</button></div></li>
</ul>
<div class="archive-footer"><output id="dispatch-status" aria-live="polite">3 pendientes</output>
<button id="undo-archive" type="button" disabled>Deshacer archivo</button></div></section>""",
        """
const receipts = document.querySelector("#dispatch-list");
const status = document.querySelector("#dispatch-status");
const undo = document.querySelector("#undo-archive");
const archived = [];
let gesture = null;
function reveal(button, open) {
  button.setAttribute("aria-expanded", String(open));
  document.getElementById(button.getAttribute("aria-controls")).hidden = !open;
}
function announce() {
  status.value = receipts.children.length - archived.length + " pendientes";
  undo.disabled = !archived.length;
}
receipts.addEventListener("click", event => {
  const button = event.target.closest("button");
  if (!button) return;
  if (button.hasAttribute("aria-controls")) reveal(button, button.getAttribute("aria-expanded") !== "true");
  else if (button.hasAttribute("data-archive")) {
    const row = button.closest("li");
    reveal(row.querySelector('[aria-controls]'), false);
    row.hidden = true;
    archived.push(row);
    announce();
    undo.focus();
  }
});
receipts.addEventListener("pointerdown", event => {
  const row = event.target.closest(".dispatch-row");
  if (!row || event.target.closest("button") || !event.isPrimary || event.button !== 0) return;
  gesture = {x:event.clientX, y:event.clientY, row, id:event.pointerId};
  row.setPointerCapture(event.pointerId);
});
receipts.addEventListener("pointerup", event => {
  if (gesture?.id !== event.pointerId) return;
  const {x, y, row} = gesture;
  gesture = null;
  const delta = event.clientX - x;
  if (Math.abs(delta) > 40 && Math.abs(delta) > Math.abs(event.clientY - y)) {
    reveal(row.querySelector("[aria-controls]"), delta < 0);
  }
});
receipts.addEventListener("pointercancel", () => { gesture = null; });
undo.addEventListener("click", () => {
  const row = archived.pop();
  if (!row) return;
  row.hidden = false;
  announce();
  row.querySelector("[aria-controls]").focus();
});
"""),
    "shift-timeline": Pattern(
        "Cronología de un turno con filtros", "agenda",
        "Página con hitos ordenados por hora y filtros para ver solo las tareas de preparación o revisión.",
        "kitchen-sink/core/pages/timeline.html", "timeline-item",
        """<section class="dispatch-card shift-timeline" data-filtered-timeline>
<h2>Mesa de impresión</h2>
<div class="dispatch-filters" role="group" aria-label="Filtrar cronología">
<button type="button" data-phase="all" aria-pressed="true">Todo</button>
<button type="button" data-phase="prep" aria-pressed="false">Preparación</button>
<button type="button" data-phase="review" aria-pressed="false">Revisión</button></div>
<ol id="shift-events">
<li data-stage="prep"><time datetime="08:30">08:30</time><div><h3>Preparar los pliegos</h3><p>Separa los tamaños para la primera tirada.</p></div></li>
<li data-stage="review"><time datetime="09:10">09:10</time><div><h3>Comprobar el sangrado</h3><p>Revisa una tira de control antes de continuar.</p></div></li>
<li data-stage="prep"><time datetime="10:20">10:20</time><div><h3>Distribuir las cubiertas</h3><p>Deja un juego por mesa.</p></div></li>
<li data-stage="review"><time datetime="12:00">12:00</time><div><h3>Revisar el lote completo</h3><p>Coteja el recuento con la hoja de turno.</p></div></li>
</ol><output id="shift-count" aria-live="polite">4 hitos visibles</output></section>""",
        """
const phaseButtons = [...document.querySelectorAll("[data-phase]")];
const events = [...document.querySelectorAll("#shift-events li")];
for (const button of phaseButtons) button.addEventListener("click", () => {
  for (const other of phaseButtons) other.setAttribute("aria-pressed", String(other === button));
  const phase = button.dataset.phase;
  for (const item of events) item.hidden = phase !== "all" && item.dataset.stage !== phase;
  document.querySelector("#shift-count").value = events.filter(item => !item.hidden).length + " hitos visibles";
});
""", kind="page"),
}


LEAFLET = {
    "map-layers": Pattern(
        "Mapa esquemático con capas", "mapa",
        "Bloque con un mapa sin conexión. Permite mostrar y ocultar capas de zonas y puntos de paso.",
        "docs/examples/layers-control/index.md", "L.control.layers",
        """<section class="map-card" data-switchable-map-layers>
<h2>Tramo del Junco</h2><p>Activa las capas para preparar el recorrido de inspección.</p>
<div class="leaflet-container site-map layer-map" role="group" aria-label="Mapa del tramo del Junco">
<div class="map-water" aria-hidden="true"></div>
<div id="wetland-zones" class="map-layer">
<span class="map-label reed-bed">Juncal</span><span class="map-label sand-bank">Arenal</span>
</div>
<div id="route-points" class="map-layer">
<span class="map-pin lookout">Mirador</span><span class="map-pin bridge">Pasarela</span>
</div>
</div>
<fieldset id="map-layers"><legend>Capas visibles</legend>
<label><input type="checkbox" aria-controls="wetland-zones" checked> Zonas de ribera</label>
<label><input type="checkbox" aria-controls="route-points" checked> Puntos de paso</label>
</fieldset><output id="layer-count" aria-live="polite">2 capas visibles</output></section>""",
        """
const layerChoices = [...document.querySelectorAll("#map-layers input")];
for (const choice of layerChoices) choice.addEventListener("change", () => {
  document.getElementById(choice.getAttribute("aria-controls")).hidden = !choice.checked;
  const count = layerChoices.filter(input => input.checked).length;
  document.querySelector("#layer-count").value = count + (count === 1 ? " capa visible" : " capas visibles");
});
"""),
    "map-linked-stops": Pattern(
        "Mapa y lista de paradas enlazados", "mapa",
        "Página con marcadores que sincronizan la selección del mapa y la lista y muestran la ficha de cada parada.",
        "docs/examples/quick-start/index.md", "L.marker",
        """<section class="map-card linked-map" data-map-linked-list>
<div class="map-intro"><h2>Vuelta por el Estanque</h2><p>Consulta las tres paradas del paseo.</p></div>
<div class="map-columns">
<div class="leaflet-container site-map stop-map" role="group" aria-label="Mapa del paseo">
<div class="map-water" aria-hidden="true"></div>
<button type="button" class="map-marker west" data-stop="dock" aria-label="Embarcadero en el mapa" aria-pressed="true">1</button>
<button type="button" class="map-marker north" data-stop="shed" aria-label="Caseta en el mapa" aria-pressed="false">2</button>
<button type="button" class="map-marker east" data-stop="orchard" aria-label="Huerto en el mapa" aria-pressed="false">3</button>
</div>
<div class="stop-directory"><ol aria-label="Paradas del paseo">
<li><button type="button" data-stop="dock" aria-pressed="true">Embarcadero</button></li>
<li><button type="button" data-stop="shed" aria-pressed="false">Caseta</button></li>
<li><button type="button" data-stop="orchard" aria-pressed="false">Huerto</button></li>
</ol><div class="stop-details" aria-live="polite">
<article id="stop-dock" data-detail="dock"><h3>Embarcadero</h3><p>Inicio del paseo. La tarima tiene un banco junto a la barandilla.</p></article>
<article id="stop-shed" data-detail="shed" hidden><h3>Caseta</h3><p>Punto de descanso bajo cubierta, a seis minutos del embarcadero.</p></article>
<article id="stop-orchard" data-detail="orchard" hidden><h3>Huerto</h3><p>Última parada antes de volver por el sendero de grava.</p></article>
</div></div></div></section>""",
        """
const stops = [...document.querySelectorAll("button[data-stop]")];
const details = [...document.querySelectorAll("[data-detail]")];
for (const stop of stops) stop.addEventListener("click", () => {
  const active = stop.dataset.stop;
  for (const choice of stops) choice.setAttribute("aria-pressed", String(choice.dataset.stop === active));
  for (const detail of details) detail.hidden = detail.dataset.detail !== active;
});
""", kind="page"),
}


FIELD_SCOPE = """
<style>
html:has(body.reference-framework7) {background:var(--vt-bg,#eaf0f6);}
html:has(body.reference-leaflet) {background:var(--vt-bg,#edf1e9);}
html body.reference-framework7,html body.reference-leaflet {
  margin:0;color:var(--vt-fg,#203342);background:var(--vt-bg,#eaf0f6);
  font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);
}
html body.reference-leaflet {background:var(--vt-bg,#edf1e9);}
.reference-pattern main {
  --field-panel:var(--vt-panel,#f7fbff);--field-border:var(--vt-line,#a6b6c5);
  --field-soft:var(--vt-soft,#e2eaf3);--field-accent:var(--vt-primary,#275471);
}
.reference-pattern.reference-leaflet main {
  --field-panel:var(--vt-panel,#fbfdf8);--field-soft:var(--vt-soft,#dce8df);
  --field-accent:var(--vt-primary,#315b4a);
}
.reference-pattern main :is(h1,h2,h3) {color:inherit;font-family:var(--vt-heading,Cambria,Georgia,serif);}
.reference-pattern main h2 {margin:0 0 .5rem;font-size:clamp(1.3rem,3vw,1.7rem);}
.reference-pattern main h3 {margin:0;font-size:1.04rem;}
.reference-pattern main p {margin:.25rem 0 1rem;color:inherit;}
.reference-pattern main [hidden] {display:none!important;}
.reference-pattern :is(.dispatch-card,.map-card) {
  padding:1.25rem;border:1px solid var(--field-border);
  border-radius:var(--vt-radius,12px);background:var(--field-panel);
}
.reference-pattern main :is(button,input[type=number]) {
  inline-size:auto;min-block-size:44px;padding:.5rem .75rem;border:1px solid var(--field-border);border-radius:7px;
  color:inherit;background:var(--field-panel);font:inherit;
}
.reference-pattern main :is(button[aria-pressed=true],button[aria-expanded=true]) {
  background:var(--field-accent);color:var(--vt-on-primary,#f7fbf9);
}
.reference-pattern main button:not(:disabled) {cursor:pointer;}
.reference-pattern main button:disabled {background:var(--field-soft);opacity:.78;}
.reference-pattern main :is(button,input):focus-visible {outline:2px solid currentColor;outline-offset:3px;}
.reference-pattern .dispatch-card output,.reference-pattern .map-card output {display:block;margin-block-start:.75rem;}
.reference-pattern .units {max-inline-size:34rem;}
.reference-pattern .units label {font-weight:650;}
.reference-pattern .dispatch-stepper {display:flex;gap:.5rem;margin-top:.5rem;}
.reference-pattern .dispatch-stepper button {min-inline-size:44px;font-size:1.3rem;}
.reference-pattern .dispatch-stepper input {inline-size:5.5rem;text-align:center;}
.reference-pattern .units output {font-size:1.27rem;font-variant-numeric:tabular-nums;}
.reference-pattern .archive-board ul,.reference-pattern .shift-timeline ol {
  margin:.5rem 0 0;padding:0;list-style:none;
}
.reference-pattern .archive-board li {border-block-end:1px solid var(--field-border);}
.reference-pattern .dispatch-row {
  display:flex;gap:.5rem;align-items:center;flex-wrap:wrap;padding:.5rem .25rem;touch-action:pan-y;
}
.reference-pattern .dispatch-row span {margin-inline-start:auto;font-variant-numeric:tabular-nums;}
.reference-pattern .archive-actions {text-align:end;padding:.25rem .25rem .5rem;background:var(--field-soft);}
.reference-pattern .archive-footer {
  display:flex;gap:.75rem;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-top:.75rem;
}
.reference-pattern .archive-footer output {margin:0;}
.reference-pattern .dispatch-filters {display:flex;flex-wrap:wrap;gap:.5rem;margin-bottom:1rem;}
.reference-pattern .shift-timeline li {
  display:grid;grid-template-columns:4.2rem minmax(0,1fr);align-items:start;gap:.75rem;
  padding:.75rem .25rem;border-block-end:1px solid var(--field-border);
}
.reference-pattern .shift-timeline time {color:var(--field-accent);font-weight:650;font-variant-numeric:tabular-nums;}
.reference-pattern .shift-timeline li p {margin-bottom:0;}
.reference-pattern .site-map {
  position:relative;min-block-size:clamp(14.5rem,32vw,23rem);overflow:hidden;
  border:1px solid var(--field-border);border-radius:var(--vt-radius,10px);
  background:var(--field-soft);font:inherit;
}
.reference-pattern .site-map::before,.reference-pattern .site-map::after {
  content:"";position:absolute;inset:18% auto auto -6%;inline-size:42%;block-size:72%;
  border:1px dashed var(--field-border);border-radius:48% 60% 48% 35%;transform:rotate(-25deg);
}
.reference-pattern .site-map::after {
  inset:10% -12% auto auto;inline-size:49%;block-size:49%;transform:rotate(33deg);
}
.reference-pattern .map-water {
  position:absolute;inset:-10% 27%;background:var(--field-panel);
  border:1px solid var(--field-border);border-radius:46% 34% 54% 26%;transform:rotate(21deg);
}
.reference-pattern .map-layer {position:absolute;inset:0;}
.reference-pattern .site-map :is(.map-label,.map-pin,.map-marker) {position:absolute;transform:translate(-50%,-50%);}
.reference-pattern .site-map :is(.map-label,.map-pin) {
  padding:.25rem .55rem;border:1px solid var(--field-border);border-radius:6px;white-space:nowrap;
}
.reference-pattern .map-label {background:var(--field-panel);}
.reference-pattern .map-pin {color:var(--vt-on-primary,#f7fbf9);background:var(--field-accent);}
.reference-pattern .reed-bed {left:34%;top:33%;}
.reference-pattern .sand-bank {left:69%;top:69%;}
.reference-pattern .lookout {left:23%;top:65%;}
.reference-pattern .bridge {left:72%;top:31%;}
.reference-pattern #map-layers {
  display:flex;flex-wrap:wrap;gap:.25rem 1rem;margin:1rem 0 0;padding:.25rem .75rem;border:1px solid var(--field-border);
}
.reference-pattern #map-layers label {display:inline-flex;min-block-size:44px;align-items:center;gap:.4rem;}
.reference-pattern #map-layers input {accent-color:var(--field-accent);}
.reference-pattern .map-columns {display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:1rem;}
.reference-pattern .stop-directory ol {padding-inline-start:1.5rem;margin:0 0 1rem;}
.reference-pattern .stop-directory li+li {margin-block-start:.5rem;}
.reference-pattern .stop-details p {margin-bottom:0;}
.reference-pattern .site-map .map-marker {min-inline-size:44px;border-radius:50%;font-weight:650;}
.reference-pattern .map-marker.west {left:24%;top:65%;}
.reference-pattern .map-marker.north {left:50%;top:25%;}
.reference-pattern .map-marker.east {left:76%;top:60%;}
@media (max-width:42rem) {
  .reference-pattern .map-columns {grid-template-columns:1fr;}
  .reference-pattern .dispatch-row {justify-content:space-between;}
}
</style>
"""

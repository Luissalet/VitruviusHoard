"""Editable working examples drawn from pinned UIkit and Picnic CSS sources."""

from .service_patterns import Pattern


UIKIT = {
    "reorderable-queue": Pattern(
        "Cola de preparación reordenable", "herramientas",
        "Bloque con una cola que permite subir o bajar piezas y conserva la selección al reordenar.",
        "tests/sortable.html", "uk-sortable",
        """<section class="task-surface queue-pattern" data-sortable-queue>
<h2>Orden de preparación</h2><p>Cambia la secuencia antes de empezar el turno.</p>
<ol id="prep-queue" class="uk-list">
<li><strong>Revisar el gramaje</strong><div><button type="button" data-step="-1" aria-label="Subir Revisar el gramaje" disabled>Subir</button>
<button type="button" data-step="1" aria-label="Bajar Revisar el gramaje">Bajar</button></div></li>
<li><strong>Cortar las tiras</strong><div><button type="button" data-step="-1" aria-label="Subir Cortar las tiras">Subir</button>
<button type="button" data-step="1" aria-label="Bajar Cortar las tiras">Bajar</button></div></li>
<li><strong>Marcar las cajas</strong><div><button type="button" data-step="-1" aria-label="Subir Marcar las cajas">Subir</button>
<button type="button" data-step="1" aria-label="Bajar Marcar las cajas" disabled>Bajar</button></div></li>
</ol><output id="queue-status" aria-live="polite">3 tareas en la cola</output></section>""",
        """
const queue = document.querySelector("#prep-queue");
const status = document.querySelector("#queue-status");
queue.addEventListener("click", event => {
  const button = event.target.closest("button[data-step]");
  if (!button) return;
  const item = button.closest("li");
  const raise = button.dataset.step === "-1";
  const sibling = raise ? item.previousElementSibling : item.nextElementSibling;
  if (!sibling) return;
  if (raise) queue.insertBefore(item, sibling);
  else queue.insertBefore(sibling, item);
  const items = [...queue.children];
  for (const [index, row] of items.entries()) {
    row.querySelector('[data-step="-1"]').disabled = index === 0;
    row.querySelector('[data-step="1"]').disabled = index === items.length - 1;
  }
  status.value = item.querySelector("strong").textContent + " · posición " + (items.indexOf(item) + 1);
  (button.disabled ? item.querySelector("button:not(:disabled)") : button).focus();
});
"""),
    "review-timer": Pattern(
        "Cuenta atrás para una revisión", "herramientas",
        "Bloque con un temporizador de cuenta atrás que se puede iniciar, pausar y reiniciar.",
        "tests/countdown.html", "uk-countdown",
        """<section class="task-surface timer-pattern" data-review-countdown>
<h2>Tiempo de observación</h2><p>Mide cuánto tiempo permanece la muestra en la mesa iluminada.</p>
<label for="review-duration">Duración</label>
<select id="review-duration"><option value="30">30 segundos</option><option value="45" selected>45 segundos</option>
<option value="60">60 segundos</option></select>
<time id="review-clock" role="timer" aria-label="Tiempo restante">00:45</time>
<div class="ref-actions"><button type="button" id="start-review" class="action-primary">Iniciar</button>
<button type="button" id="pause-review" disabled>Pausar</button>
<button type="button" id="reset-review">Reiniciar</button></div>
<output id="review-timer-status" aria-live="polite">Preparado</output></section>""",
        """
const duration = document.querySelector("#review-duration");
const clock = document.querySelector("#review-clock");
const begin = document.querySelector("#start-review");
const pause = document.querySelector("#pause-review");
const status = document.querySelector("#review-timer-status");
let remaining = Number(duration.value) * 1000;
let deadline = 0;
let interval = null;
function display() {
  const seconds = Math.ceil(remaining / 1000);
  clock.textContent = String(Math.floor(seconds / 60)).padStart(2, "0") + ":" + String(seconds % 60).padStart(2, "0");
}
function stop(message) {
  clearInterval(interval);
  interval = null;
  begin.disabled = remaining === 0;
  pause.disabled = true;
  status.value = message;
}
function tick() {
  remaining = Math.max(0, deadline - performance.now());
  display();
  if (!remaining) stop("Terminado");
}
function reset() {
  remaining = Number(duration.value) * 1000;
  stop("Preparado");
  display();
}
begin.addEventListener("click", () => {
  if (interval !== null || !remaining) return;
  deadline = performance.now() + remaining;
  begin.disabled = true;
  pause.disabled = false;
  status.value = "En marcha";
  interval = setInterval(tick, 100);
});
pause.addEventListener("click", () => { tick(); if (remaining) stop("Pausado"); });
duration.addEventListener("change", reset);
document.querySelector("#reset-review").addEventListener("click", reset);
"""),
    "sticky-checklist": Pattern(
        "Guía de preparación con barra fija", "documentación",
        "Página con una barra de navegación que permanece visible al desplazarse por las secciones.",
        "tests/sticky.html", "uk-sticky",
        """<div class="sticky-guide" data-sticky-toolbar>
<nav id="guide-bar" aria-label="Secciones de preparación">
<a href="#guide-intake">Recepción</a><a href="#guide-check">Revisión</a><a href="#guide-dispatch">Entrega</a></nav>
<section id="guide-intake" class="task-surface"><h2>Recepción</h2><p>Comprueba el estado del paquete antes de abrirlo en la mesa limpia.</p>
<ul><li>Contrasta el número impreso con la ficha de entrada.</li><li>Deja la cubierta protectora durante la inspección inicial.</li></ul></section>
<section id="guide-check" class="task-surface"><h2>Revisión</h2><p>Coloca una muestra junto al pliego de referencia.</p>
<ul><li>Mide el ancho en los dos bordes.</li><li>Registra el gramaje y el tipo de acabado.</li><li>Separa las piezas que necesiten otra medición.</li></ul></section>
<section id="guide-dispatch" class="task-surface"><h2>Entrega</h2><p>Empaqueta solo las piezas cuya revisión haya terminado.</p>
<ul><li>Mantén una hoja de protección entre dos acabados distintos.</li><li>Marca la caja con el número del lote y el turno.</li></ul></section></div>""", kind="page"),
}

PICNIC = {
    "image-drop": Pattern(
        "Vista previa de una imagen local", "formularios",
        "Bloque para seleccionar o soltar una imagen PNG, JPEG o WebP y revisar su vista previa local.",
        "src/plugins/dropimage/readme.md", "dropimage",
        """<section class="task-surface cover-preview" data-local-image-preview>
<h2>Muestra de cubierta</h2><p>Selecciona una imagen o suéltala en la zona de carga.</p>
<div id="cover-drop" class="file-zone"><label for="cover-file">PNG, JPEG o WebP</label>
<input id="cover-file" type="file" accept="image/png,image/jpeg,image/webp"></div>
<output id="cover-status" aria-live="polite">Ninguna imagen seleccionada</output>
<img id="cover-image" alt="Vista previa de la cubierta seleccionada" hidden>
<button type="button" id="clear-cover" hidden>Quitar imagen</button></section>""",
        """
const picker = document.querySelector("#cover-file");
const area = document.querySelector("#cover-drop");
const image = document.querySelector("#cover-image");
const clear = document.querySelector("#clear-cover");
const status = document.querySelector("#cover-status");
let objectUrl = null;
function resetImage() {
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = null;
  image.removeAttribute("src");
  image.hidden = true;
  clear.hidden = true;
  status.value = "Ninguna imagen seleccionada";
}
async function preview(file) {
  resetImage();
  if (!file) return;
  if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
    status.value = "Selecciona un archivo PNG, JPEG o WebP.";
    return;
  }
  const candidate = URL.createObjectURL(file);
  objectUrl = candidate;
  image.src = candidate;
  try {
    await image.decode();
  } catch {
    if (objectUrl === candidate) {
      resetImage();
      status.value = "No se pudo leer la imagen.";
    }
    return;
  }
  if (objectUrl !== candidate) return;
  image.hidden = false;
  clear.hidden = false;
  status.value = file.name + " · " + image.naturalWidth + " × " + image.naturalHeight + " px";
}
picker.addEventListener("change", () => preview(picker.files[0]));
area.addEventListener("dragover", event => event.preventDefault());
area.addEventListener("drop", event => {
  event.preventDefault();
  picker.value = "";
  preview(event.dataTransfer.files[0]);
});
clear.addEventListener("click", () => { picker.value = ""; resetImage(); picker.focus(); });
"""),
    "keyboard-tabs": Pattern(
        "Ficha con pestañas de teclado", "navegación",
        "Página con pestañas que se recorren mediante flechas, Inicio y Fin.",
        "src/plugins/tabs/readme.md", "tabs",
        """<section class="task-surface tab-pattern" data-keyboard-tabs>
<div class="tab-row" role="tablist" aria-label="Ficha del papel">
<button type="button" id="tab-fibre" role="tab" aria-selected="true" aria-controls="panel-fibre">Composición</button>
<button type="button" id="tab-storage" role="tab" aria-selected="false" aria-controls="panel-storage" tabindex="-1">Conservación</button>
<button type="button" id="tab-trial" role="tab" aria-selected="false" aria-controls="panel-trial" tabindex="-1">Pruebas</button></div>
<section id="panel-fibre" role="tabpanel" aria-labelledby="tab-fibre" tabindex="0">
<h2>Composición</h2><p>Mezcla de lino y celulosa. Mantiene el acabado mate tras el plegado.</p>
<dl><dt>Gramaje</dt><dd>180 g/m²</dd><dt>Formato</dt><dd>220 × 310 mm</dd></dl></section>
<section id="panel-storage" role="tabpanel" aria-labelledby="tab-storage" tabindex="0" hidden>
<h2>Conservación</h2><p>Guarda las muestras en una carpeta plana y separa los tonos claros de los oscuros.</p></section>
<section id="panel-trial" role="tabpanel" aria-labelledby="tab-trial" tabindex="0" hidden>
<h2>Pruebas</h2><p>Comprueba el corte con una tira y registra el resultado antes de preparar el lote.</p></section></section>""",
        """
const tabs = [...document.querySelectorAll(".tab-row [role=tab]")];
function activate(index, focus) {
  for (const [position, tab] of tabs.entries()) {
    const active = position === index;
    tab.setAttribute("aria-selected", String(active));
    tab.tabIndex = active ? 0 : -1;
    document.getElementById(tab.getAttribute("aria-controls")).hidden = !active;
  }
  if (focus) tabs[index].focus();
}
for (const [index, tab] of tabs.entries()) {
  tab.addEventListener("click", () => activate(index, false));
  tab.addEventListener("keydown", event => {
    const targets = {ArrowLeft:(index - 1 + tabs.length) % tabs.length, ArrowRight:(index + 1) % tabs.length,
                     Home:0, End:tabs.length - 1};
    if (!Object.hasOwn(targets, event.key)) return;
    event.preventDefault();
    activate(targets[event.key], true);
  });
}
""", kind="page"),
    "focus-tooltip": Pattern(
        "Pista de campo al pasar o enfocar", "formularios",
        "Bloque con una pista contextual que aparece al pasar o enfocar un botón y se cierra con Escape.",
        "src/plugins/tooltip/readme.md", "tooltip",
        """<section class="task-surface tooltip-pattern" data-focus-tooltip>
<h2>Ajuste de corte</h2><p>Indica la separación entre la guía y la cuchilla.</p>
<div class="tip-field"><label for="cut-depth">Profundidad</label>
<div class="tip-anchor"><button id="depth-help" type="button" aria-describedby="depth-tip">Ayuda</button>
<p id="depth-tip" role="tooltip" hidden>Mide la separación en milímetros con la máquina detenida.</p></div></div>
<div class="measure-input"><input id="cut-depth" type="number" min="0" max="25" value="4"><span>mm</span></div></section>""",
        """
const anchor = document.querySelector(".tip-anchor");
const help = document.querySelector("#depth-help");
const tip = document.querySelector("#depth-tip");
function showTip() { tip.hidden = false; }
function hideTip() { tip.hidden = true; }
anchor.addEventListener("pointerenter", showTip);
anchor.addEventListener("pointerleave", () => { if (document.activeElement !== help) hideTip(); });
help.addEventListener("focus", showTip);
help.addEventListener("blur", hideTip);
help.addEventListener("click", showTip);
anchor.addEventListener("keydown", event => { if (event.key === "Escape") hideTip(); });
"""),
}

STARTER_SCOPE = """
<style>
html:has(body.reference-uikit) {background:var(--vt-bg,#e8f0f7);}
html:has(body.reference-picnic) {background:var(--vt-bg,#f0ede3);}
html body:is(.reference-uikit,.reference-picnic) {
  color:var(--vt-fg,#172e42);background:var(--vt-bg,#e8f0f7);
  font:1rem/1.5 var(--vt-body,"Segoe UI","Liberation Sans",sans-serif);
}
html body.reference-picnic {color:var(--vt-fg,#332e26);background:var(--vt-bg,#f0ede3);}
.reference-pattern main {
  --task-panel:var(--vt-panel,#f7fbff);--task-line:var(--vt-line,#a6bbc9);
  --task-accent:var(--vt-primary,#24577c);--task-soft:var(--vt-soft,#dce8f4);
  accent-color:var(--task-accent);
}
.reference-pattern.reference-picnic main {
  --task-panel:var(--vt-panel,#fdfbf4);--task-line:var(--vt-line,#bcb3a1);
  --task-accent:var(--vt-primary,#655232);--task-soft:var(--vt-soft,#eee4cf);
}
.reference-pattern main :is(h1,h2) {color:inherit;font-family:var(--vt-heading,"Trebuchet MS","Segoe UI",sans-serif);}
.reference-pattern main h2 {font-size:clamp(1.3rem,3vw,1.7rem);margin:0 0 .45rem;}
.reference-pattern main p {color:inherit;margin:.35rem 0 1rem;}
.reference-pattern main [hidden] {display:none!important;}
.reference-pattern .task-surface {
  min-inline-size:0;background:var(--task-panel);padding:clamp(.875rem,2.4vw,1.5rem);
  border:1px solid var(--task-line);border-radius:var(--vt-radius,12px);
}
.reference-pattern main :is(button,input,select) {
  font:inherit;color:inherit;background:var(--task-panel);
  border:1px solid var(--task-line);border-radius:7px;padding:.45rem .7rem;
}
.reference-pattern main button:not(:disabled) {cursor:pointer;}
.reference-pattern main button:disabled {background:var(--task-soft);color:var(--vt-fg,#395065);}
.reference-pattern main :is(button.action-primary,button[aria-selected=true]):not(:disabled) {
  background:var(--task-accent);color:var(--vt-on-primary,#f5faff);border-color:transparent;
}
.reference-pattern main :is(input,button,select,a,[role=tabpanel]):focus-visible {
  outline:2px solid var(--task-accent);outline-offset:3px;
}
.reference-pattern .queue-pattern ol {padding:0;margin:0;}
.reference-pattern .queue-pattern li {
  list-style:decimal inside;display:list-item;padding:.65rem .3rem;border-block-end:1px solid var(--task-line);
}
.reference-pattern .queue-pattern li>div {display:inline-flex;gap:.45rem;margin-inline-start:.55rem;flex-wrap:wrap;}
.reference-pattern .timer-pattern {max-inline-size:36rem;}
.reference-pattern .timer-pattern select {inline-size:auto;margin-inline-start:.45rem;}
.reference-pattern .timer-pattern time {
  display:block;font:600 clamp(2.5rem,9vw,4.35rem)/1.1 var(--vt-mono,"Consolas",monospace);
  font-variant-numeric:tabular-nums;margin:1.15rem 0;
}
.reference-pattern .sticky-guide nav {
  position:sticky;inset:auto;top:.35rem;z-index:2;display:flex;align-items:center;justify-content:start;
  flex-wrap:wrap;gap:.4rem .8rem;min-block-size:unset;height:auto;max-inline-size:100%;
  padding:.55rem .7rem;margin:0 0 .85rem;background:var(--task-panel);
  border:1px solid var(--task-line);border-radius:8px;
}
.reference-pattern .sticky-guide nav a {
  display:inline-flex;align-items:center;min-block-size:44px;color:var(--task-accent);text-underline-offset:.2em;
}
.reference-pattern .sticky-guide section {
  scroll-margin-top:7rem;min-block-size:clamp(18rem,36vh,25rem);margin-block-end:1rem;
}
.reference-pattern .cover-preview,.reference-pattern .tooltip-pattern {max-inline-size:39rem;}
.reference-pattern .file-zone {border:1px dashed var(--task-line);border-radius:8px;background:var(--task-soft);padding:.75rem;}
.reference-pattern .file-zone label {display:block;font-weight:650;}
.reference-pattern .file-zone input {margin-block-start:.4rem;max-inline-size:100%;}
.reference-pattern .cover-preview img {display:block;max-inline-size:100%;max-block-size:19rem;object-fit:contain;margin:.75rem 0;}
.reference-pattern .tab-row {display:flex;flex-wrap:wrap;gap:.45rem;border-block-end:1px solid var(--task-line);padding-block-end:.65rem;}
.reference-pattern .tab-pattern [role=tabpanel] {min-block-size:10rem;padding-top:1rem;}
.reference-pattern .tab-pattern dl {display:grid;grid-template-columns:max-content minmax(0,1fr);gap:.45rem 1rem;}
.reference-pattern .tab-pattern dd {margin:0;}
.reference-pattern .tab-pattern dt {font-weight:600;}
.reference-pattern .tip-field,.reference-pattern .measure-input {display:flex;align-items:center;gap:.55rem;margin-block:.6rem;}
.reference-pattern .tip-field label {font-weight:650;}
.reference-pattern .tip-anchor {position:relative;}
.reference-pattern .tip-anchor p {
  position:absolute;z-index:3;inset:calc(100% + .35rem) auto auto 0;
  inline-size:min(12rem,40vw);margin:0;padding:.65rem;
  background:var(--task-soft);color:inherit;border:1px solid var(--task-line);border-radius:7px;
}
.reference-pattern .measure-input input {inline-size:7rem;}
@media (max-width:37.5rem) {
  .reference-pattern .queue-pattern li>div {display:flex;margin:.3rem 0 0 1.15rem;}
  .reference-pattern .sticky-guide nav {gap:.4rem .6rem;}
}
</style>
"""

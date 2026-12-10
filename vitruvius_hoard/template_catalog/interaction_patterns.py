"""Editable examples grounded in pinned Clarity and Blueprint patterns."""

from .service_patterns import Pattern


CLARITY_DEMO = "projects/demo/src/app/"
BLUEPRINT_CORE = "packages/core/src/"

CLARITY = {
    "column-picker": Pattern(
        "Inventario con columnas configurables", "administración",
        "Página con una tabla de existencias y controles para mostrar u ocultar columnas sin perder las filas.",
        CLARITY_DEMO + "datagrid/hide-show-columns/hide-show.html", "clrDgHideableColumn",
        """<section class="interactive-sheet" data-column-picker>
<div class="section-heading"><h2 id="stock-title">Material en almacén</h2><p>Elige las columnas que necesitas para la revisión.</p></div>
<fieldset class="column-controls"><legend>Columnas visibles</legend>
<label><input id="show-stock" type="checkbox" data-show-column="stock" checked> Cantidad</label>
<label><input id="show-zone" type="checkbox" data-show-column="zone" checked> Ubicación</label></fieldset>
<table class="table inventory-grid" aria-labelledby="stock-title"><thead><tr>
<th scope="col">Material</th><th scope="col" data-column="stock">Cantidad</th><th scope="col" data-column="zone">Ubicación</th></tr></thead>
<tbody><tr><th scope="row">Lino mate</th><td data-column="stock">8 rollos</td><td data-column="zone">Estante A</td></tr>
<tr><th scope="row">Cartulina</th><td data-column="stock">24 pliegos</td><td data-column="zone">Cajón 4</td></tr>
<tr><th scope="row">Tinta seca</th><td data-column="stock">3 botes</td><td data-column="zone">Estante C</td></tr></tbody></table>
<output id="inventory-columns" aria-live="polite">3 columnas visibles</output></section>""",
        """
const controls = [...document.querySelectorAll("[data-show-column]")];
function updateStockColumns() {
  for (const control of controls) {
    for (const cell of document.querySelectorAll("[data-column]")) {
      if (cell.dataset.column === control.dataset.showColumn) cell.hidden = !control.checked;
    }
  }
  const visible = 1 + controls.filter(control => control.checked).length;
  document.querySelector("#inventory-columns").value = visible + (visible === 1 ? " columna visible" : " columnas visibles");
}
for (const control of controls) control.addEventListener("change", updateStockColumns);
""", kind="page"),
    "stacked-specification": Pattern(
        "Ficha con apartados de valores plegables", "documentación",
        "Bloque de propiedades agrupadas con control para desplegar o plegar todos los apartados.",
        CLARITY_DEMO + "stack-view/stack-view-angular-basic.html", "clr-stack-view",
        """<section class="interactive-sheet specification" data-collapsible-spec>
<div class="section-heading"><div><h2 id="spec-title">Pliego de impresión</h2>
<p>Características de la muestra de cubierta.</p></div><button id="spec-fold" type="button">Desplegar todo</button></div>
<div class="property-groups">
<details id="spec-support" open><summary>Soporte</summary><dl><dt>Formato</dt><dd>A5</dd><dt>Gramaje</dt><dd>180 g/m²</dd></dl></details>
<details id="spec-finish"><summary>Acabado</summary><dl><dt>Textura</dt><dd>Mate</dd><dt>Pliegue</dt><dd>Central</dd></dl></details>
<details id="spec-delivery"><summary>Entrega</summary><dl><dt>Unidades</dt><dd>12</dd><dt>Destino</dt><dd>Mesa de revisión</dd></dl></details>
</div></section>""",
        """
const sections = [...document.querySelectorAll(".specification details")];
const toggle = document.querySelector("#spec-fold");
function updateSpecLabel() {
  toggle.textContent = sections.every(section => section.open) ? "Plegar todo" : "Desplegar todo";
}
for (const section of sections) section.addEventListener("toggle", updateSpecLabel);
toggle.addEventListener("click", () => {
  const opening = sections.some(section => !section.open);
  for (const section of sections) section.open = opening;
  updateSpecLabel();
});
"""),
    "inline-signpost": Pattern(
        "Ayuda contextual junto a un campo", "formularios",
        "Bloque con ayuda contextual desplegable junto al campo. Escape cierra la ayuda y devuelve el foco.",
        CLARITY_DEMO + "signpost/signpost.demo.html", "<clr-signpost",
        """<section class="interactive-sheet field-signpost" data-inline-signpost>
<h2>Medidas de la etiqueta</h2><p>Escribe el ancho de la zona reservada al texto.</p>
<div class="field-with-help"><label for="label-width">Ancho disponible</label>
<details class="signpost" id="width-help"><summary>Ver ayuda</summary><aside>
<p>Resta el margen izquierdo y el derecho antes de medir. Una etiqueta de 60 mm con dos márgenes de 5 mm deja 50 mm.</p>
</aside></details></div>
<div class="measure-line"><input id="label-width" type="number" min="1" max="200" value="50" aria-describedby="label-unit">
<span id="label-unit">mm</span></div></section>""",
        """
const signpost = document.querySelector("#width-help");
signpost.addEventListener("keydown", event => {
  if (event.key === "Escape" && signpost.open) {
    signpost.open = false;
    signpost.querySelector("summary").focus();
  }
});
"""),
}

BLUEPRINT = {
    "tag-input": Pattern(
        "Campo para añadir y quitar etiquetas", "formularios",
        "Bloque para crear etiquetas de texto, evitar duplicadas y quitar una con su botón.",
        BLUEPRINT_CORE + "components/tag-input/tagInput.tsx", "TagInput",
        """<section class="interactive-sheet tag-form" data-editable-tags>
<h2>Clasificar una muestra</h2><p>Asigna hasta cinco etiquetas a la ficha de imprenta.</p>
<ul id="classification-tags" class="tag-list" aria-label="Etiquetas activas">
<li class="bp6-tag"><span>Mate</span><button type="button" aria-label="Quitar etiqueta Mate">Quitar</button></li>
<li class="bp6-tag"><span>Cubierta</span><button type="button" aria-label="Quitar etiqueta Cubierta">Quitar</button></li>
<li class="bp6-tag" hidden><span></span><button type="button">Quitar</button></li>
<li class="bp6-tag" hidden><span></span><button type="button">Quitar</button></li>
<li class="bp6-tag" hidden><span></span><button type="button">Quitar</button></li></ul>
<form id="classification-form"><label for="new-tag">Nueva etiqueta</label>
<div class="tag-actions"><input class="bp6-input" id="new-tag" maxlength="24" autocomplete="off" required>
<button class="bp6-button tool-primary" id="add-label" type="submit">Añadir</button></div></form>
<output id="classification-count" aria-live="polite">2 de 5 etiquetas</output></section>""",
        """
const list = document.querySelector("#classification-tags");
const slots = [...list.children];
const input = document.querySelector("#new-tag");
const counter = document.querySelector("#classification-count");
function updateTagCount() {
  counter.value = slots.filter(slot => !slot.hidden).length + " de " + slots.length + " etiquetas";
}
for (const slot of slots) {
  slot.querySelector("button").addEventListener("click", () => {
    slot.hidden = true;
    input.setCustomValidity("");
    updateTagCount();
    input.focus();
  });
}
input.addEventListener("input", () => input.setCustomValidity(""));
document.querySelector("#classification-form").addEventListener("submit", event => {
  event.preventDefault();
  const next = input.value.trim();
  const free = slots.find(slot => slot.hidden);
  const names = slots.filter(slot => !slot.hidden).map(slot => slot.querySelector("span").textContent.toLocaleLowerCase("es"));
  const error = !next ? "Escribe el nombre de la etiqueta."
    : names.includes(next.toLocaleLowerCase("es")) ? "Esa etiqueta ya está en la ficha."
    : !free ? "Quita una etiqueta para añadir otra." : "";
  input.setCustomValidity(error);
  if (error) {
    input.reportValidity();
    return;
  }
  free.querySelector("span").textContent = next;
  free.querySelector("button").setAttribute("aria-label", "Quitar etiqueta " + next);
  free.hidden = false;
  list.append(free);
  input.value = "";
  updateTagCount();
  input.focus();
});
"""),
    "note-shortcuts": Pattern(
        "Editor de notas con atajos locales", "herramientas",
        "Bloque con área de texto, vista del último borrador y atajos de teclado para guardar y recuperar la copia.",
        BLUEPRINT_CORE + "hooks/hotkeys/useHotkeys.ts", "handleKeyDown",
        """<section class="interactive-sheet shortcut-editor" data-local-hotkeys>
<h2>Nota del siguiente turno</h2>
<div class="notes-split">
<section><label for="handover-note">Borrador</label>
<textarea id="handover-note" rows="4" aria-describedby="note-shortcuts">Consulta el lápiz de prueba.
  Reserva una hoja de la serie.</textarea>
<div class="ref-actions"><button type="button" id="save-note" class="tool-primary">Guardar nota</button>
<button type="button" id="restore-note">Recuperar copia</button></div>
<p id="note-shortcuts"><kbd>Ctrl</kbd> + <kbd>Intro</kbd> guarda · <kbd>Esc</kbd> recupera</p></section>
<section aria-label="Copia guardada"><h3>Copia guardada</h3><pre id="saved-note">Consulta el lápiz de prueba.
  Reserva una hoja de la serie.</pre></section></div>
<output id="note-state" aria-live="polite"></output></section>""",
        """
const draft = document.querySelector("#handover-note");
const saved = document.querySelector("#saved-note");
const status = document.querySelector("#note-state");
function saveNote() {
  saved.textContent = draft.value;
  status.value = "Nota guardada.";
}
function restoreNote() {
  draft.value = saved.textContent;
  status.value = "Copia recuperada.";
}
document.querySelector("#save-note").addEventListener("click", saveNote);
document.querySelector("#restore-note").addEventListener("click", restoreNote);
draft.addEventListener("keydown", event => {
  if (event.ctrlKey && event.key === "Enter") {
    event.preventDefault();
    saveNote();
  } else if (event.key === "Escape") restoreNote();
});
"""),
    "collapsed-trail": Pattern(
        "Archivo con ruta de navegación plegable", "navegación",
        "Página con migas de pan que agrupan los niveles intermedios en un tramo desplegable.",
        BLUEPRINT_CORE + "components/breadcrumbs/breadcrumbs.tsx", "OverflowList",
        """<section class="interactive-sheet trail-workspace" data-breadcrumb-overflow>
<nav aria-label="Ruta de la ficha" data-breadcrumb-trail>
<ol><li><a href="#trail-root" data-trail-link>Archivo</a></li>
<li><details id="trail-ancestors"><summary>Ver niveles</summary><ol>
<li><a href="#trail-collections" data-trail-link>Colecciones</a></li>
<li><a href="#trail-today" data-trail-link>Pruebas de hoy</a></li></ol></details></li>
<li><a href="#trail-sample" data-trail-link aria-current="location">Cubierta mate</a></li></ol></nav>
<section id="trail-root" hidden><h2>Archivo</h2><p>Contiene el índice de los trabajos cerrados y de las muestras activas.</p></section>
<section id="trail-collections" hidden><h2>Colecciones</h2><p>Ordena las pruebas por familia de papel.</p></section>
<section id="trail-today" hidden><h2>Pruebas de hoy</h2><p>Comprueba las tres muestras antes del cierre del turno.</p></section>
<section id="trail-sample"><h2>Cubierta mate</h2><p>Comprueba el plegado antes de archivar el ejemplar.</p>
<dl><dt>Gramaje</dt><dd>180 g/m²</dd><dt>Serie</dt><dd>Portadas A5</dd><dt>Estado</dt><dd>Pendiente de revisión</dd></dl></section>
</section>""",
        """
const nav = document.querySelector(".trail-workspace nav");
const links = [...nav.querySelectorAll("[data-trail-link]")];
const overflow = document.querySelector("#trail-ancestors");
for (const link of links) {
  link.addEventListener("click", event => {
    event.preventDefault();
    for (const other of links) {
      const current = other.hash === link.hash;
      document.querySelector(other.hash).hidden = !current;
      if (current) other.setAttribute("aria-current", "location");
      else other.removeAttribute("aria-current");
    }
    if (overflow.contains(link)) {
      overflow.open = false;
      overflow.querySelector("summary").focus();
    }
  });
}
""", kind="page"),
}

INTERACTION_SCOPE = """
<style>
html body:is(.reference-clarity,.reference-blueprint) {
  color:var(--vt-fg,#183039);background:var(--vt-bg,#e7f2ef);
  font:1rem/1.5 var(--vt-body,"Segoe UI","Liberation Sans",sans-serif);
}
html body.reference-blueprint {color:var(--vt-fg,#292640);background:var(--vt-bg,#edecf6);}
.reference-pattern main {
  --interactive-surface:var(--vt-panel,#f8fcfb);--interactive-border:var(--vt-line,#a6bab9);
  --interactive-secondary:var(--vt-soft,#dceee9);--interactive-accent:var(--vt-primary,#205d54);
  accent-color:var(--interactive-accent);
}
.reference-pattern.reference-blueprint main {
  --interactive-surface:var(--vt-panel,#faf9ff);--interactive-border:var(--vt-line,#b9b8cb);
  --interactive-secondary:var(--vt-soft,#e9e5f6);--interactive-accent:var(--vt-primary,#484477);
}
.reference-pattern main :is(h1,h2,h3) {font-family:var(--vt-heading,"Trebuchet MS","Segoe UI",sans-serif);color:inherit;}
.reference-pattern main h2 {font-size:clamp(1.3rem,3vw,1.65rem);margin:0 0 .45rem;}
.reference-pattern main h3 {font-size:1.15rem;margin:0 0 .45rem;}
.reference-pattern main p {color:inherit;margin:.3rem 0 1rem;}
.reference-pattern main [hidden] {display:none!important;}
.reference-pattern .interactive-sheet {
  min-inline-size:0;background:var(--interactive-surface);padding:clamp(.875rem,2.4vw,1.5rem);
  border:1px solid var(--interactive-border);border-radius:12px;
}
.reference-pattern .section-heading {display:flex;align-items:start;gap:.8rem;justify-content:space-between;flex-wrap:wrap;}
.reference-pattern main :is(button,input,textarea,summary,kbd) {font:inherit;color:inherit;}
.reference-pattern main :is(button,input:not([type=checkbox]),textarea) {
  background:var(--interactive-surface);border:1px solid var(--interactive-border);border-radius:7px;padding:.45rem .7rem;
}
.reference-pattern main :is(button,summary) {cursor:pointer;}
.reference-pattern main button.tool-primary {
  background:var(--interactive-accent);color:var(--vt-on-primary,#f5fcfa);border-color:transparent;
}
.reference-pattern main :is(button,input,summary,textarea,a):focus-visible {
  outline:2px solid var(--interactive-accent);outline-offset:3px;
}
.reference-pattern .column-controls {display:flex;gap:.8rem;flex-wrap:wrap;border:0;margin:0 0 .6rem;padding:0;}
.reference-pattern .column-controls legend {font-weight:650;}
.reference-pattern .column-controls label {display:flex;align-items:center;gap:.45rem;min-block-size:44px;}
.reference-pattern .inventory-grid {width:100%;border-collapse:collapse;table-layout:fixed;color:inherit;margin:0;}
.reference-pattern .inventory-grid :is(th,td) {
  text-align:start;color:inherit;padding:.6rem;overflow-wrap:anywhere;border-block-end:1px solid var(--interactive-border);
  background:var(--interactive-surface);
}
.reference-pattern .inventory-grid thead th {background:var(--interactive-secondary);}
.reference-pattern :is(.field-signpost,.specification,.tag-form) {max-inline-size:43rem;}
.reference-pattern .specification .section-heading {display:grid;grid-template-columns:minmax(0,1fr) max-content;}
.reference-pattern .specification .section-heading p {margin-block-end:.5rem;}
.reference-pattern .specification .property-groups {margin-block-start:1rem;border-block-end:1px solid var(--interactive-border);}
.reference-pattern .specification summary {
  color:inherit;padding:.75rem;border-block-start:1px solid var(--interactive-border);
}
.reference-pattern .specification details[open] summary {font-weight:650;background:var(--interactive-secondary);}
.reference-pattern :is(.specification,.trail-workspace) dl {
  display:grid;grid-template-columns:max-content minmax(0,1fr);gap:.5rem 1rem;margin:.75rem .75rem 1rem;
}
.reference-pattern :is(.specification,.trail-workspace) dt {font-weight:600;}
.reference-pattern :is(.specification,.trail-workspace) dd {margin:0;overflow-wrap:anywhere;}
.reference-pattern .field-with-help {display:grid;grid-template-columns:minmax(0,max-content) minmax(0,1fr);align-items:start;gap:.8rem;}
.reference-pattern .field-with-help label {padding-block-start:.65rem;font-weight:650;}
.reference-pattern .field-with-help .signpost {position:static;margin:0;display:block;}
.reference-pattern .field-with-help summary {padding-block:.65rem;}
.reference-pattern .field-with-help aside {padding:.65rem;background:var(--interactive-secondary);border-radius:6px;max-inline-size:30ch;}
.reference-pattern .field-with-help aside p {margin:0;}
.reference-pattern .measure-line {display:flex;align-items:center;gap:.55rem;margin-block-start:.45rem;}
.reference-pattern .measure-line input {inline-size:7rem;}
.reference-pattern .tag-list {display:flex;flex-wrap:wrap;list-style:none;padding:0;margin:.5rem 0 1rem;gap:.5rem;}
.reference-pattern .tag-list li {
  display:flex;align-items:center;gap:.55rem;background:var(--interactive-secondary);color:inherit;min-inline-size:0;
  white-space:normal;overflow-wrap:anywhere;border-radius:8px;padding:.16rem .3rem .16rem .65rem;
}
.reference-pattern .tag-list button {padding:.25rem .4rem;}
.reference-pattern .tag-actions,.reference-pattern .notes-split {
  display:grid;grid-template-columns:minmax(0,1fr) max-content;gap:.55rem;
}
.reference-pattern .tag-actions input,.reference-pattern .notes-split textarea {inline-size:100%;min-inline-size:0;}
.reference-pattern .notes-split {grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem;}
.reference-pattern .notes-split label {display:block;font-weight:650;margin-bottom:.3rem;}
.reference-pattern .notes-split .ref-actions {margin:.55rem 0;}
.reference-pattern .notes-split :is(pre,kbd,textarea) {font-family:var(--vt-mono,"Consolas",monospace);}
.reference-pattern .notes-split pre {
  background:var(--interactive-secondary);padding:.75rem;min-block-size:7.5rem;white-space:pre-wrap;
}
.reference-pattern .notes-split kbd {background:var(--interactive-secondary);border-radius:4px;padding:.12rem .25rem;}
.reference-pattern .trail-workspace nav {display:block;block-size:auto;overflow:visible;}
.reference-pattern .trail-workspace ol {list-style:none;margin:0;padding:0;}
.reference-pattern .trail-workspace nav>ol {display:flex;gap:.4rem 1rem;align-items:start;flex-wrap:wrap;}
.reference-pattern .trail-workspace nav a {color:var(--interactive-accent);text-underline-offset:.18em;min-block-size:44px;display:inline-flex;align-items:center;}
.reference-pattern .trail-workspace summary {padding-block:.6rem;}
.reference-pattern .trail-workspace li details ol {padding-inline-start:.55rem;}
.reference-pattern .trail-workspace nav {border-block-end:1px solid var(--interactive-border);margin-block-end:1rem;}
@media (max-width:37.5rem) {
  .reference-pattern .notes-split {grid-template-columns:minmax(0,1fr);}
  .reference-pattern .specification .section-heading {grid-template-columns:minmax(0,1fr);}
  .reference-pattern .specification .section-heading button {justify-self:start;}
}
</style>
"""

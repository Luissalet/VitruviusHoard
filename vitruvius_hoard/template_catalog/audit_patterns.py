"""Editable registry, navigation and review examples from pinned design systems."""

from .service_patterns import Pattern


CARBON_COMPONENTS = "packages/react/src/components/"

CARBON = {
    "expandable-register": Pattern(
        "Registro con detalles por fila", "administración",
        "Página con una tabla de órdenes y detalles desplegables bajo cada fila.",
        CARBON_COMPONENTS + "DataTable/stories/expansion/DataTable-expansion.stories.js", "TableExpandRow",
        """<section class="review-sheet" aria-labelledby="register-title" data-expandable-rows>
<header><h2 id="register-title">Recepción de materiales</h2><p>Abre una fila para consultar su control de entrada.</p></header>
<table class="cds--data-table inspect-table" aria-labelledby="register-title">
<thead><tr><th scope="col">Lote</th><th scope="col">Material</th><th scope="col">Detalle</th></tr></thead>
<tbody><tr><th scope="row">T-021</th><td>Cartón</td><td><button type="button" id="carton-open" aria-label="Detalle de cartón" aria-expanded="false" aria-controls="carton-details">Ver</button></td></tr>
<tr id="carton-details" hidden><td colspan="3"><strong>Control de entrada</strong><p>Seis planchas de 320 g/m². La muestra coincide con la ficha de humedad.</p></td></tr>
<tr><th scope="row">T-024</th><td>Lino</td><td><button type="button" id="linen-open" aria-label="Detalle de lino" aria-expanded="false" aria-controls="linen-details">Ver</button></td></tr>
<tr id="linen-details" hidden><td colspan="3"><strong>Control de entrada</strong><p>Dos bobinas. Reserva la segunda para comprobar el color.</p></td></tr>
<tr><th scope="row">T-026</th><td>Fieltro</td><td><button type="button" id="felt-open" aria-label="Detalle de fieltro" aria-expanded="false" aria-controls="felt-details">Ver</button></td></tr>
<tr id="felt-details" hidden><td colspan="3"><strong>Control de entrada</strong><p>Cuatro piezas en caja seca. La etiqueta de muestra figura en el lateral.</p></td></tr>
</tbody></table></section>""",
        """
for (const button of document.querySelectorAll(".inspect-table button[aria-controls]")) {
  button.addEventListener("click", () => {
    const row = document.getElementById(button.getAttribute("aria-controls"));
    const opening = row.hidden;
    row.hidden = !opening;
    button.setAttribute("aria-expanded", String(opening));
    button.textContent = opening ? "Cerrar" : "Ver";
  });
}
""", kind="page"),
    "resource-tree": Pattern(
        "Explorador con árbol de recursos", "documentación",
        "Página con carpetas anidadas que se pueden plegar y panel de detalle de cada recurso.",
        CARBON_COMPONENTS + "TreeView/Treeview.stories.js", "TreeNode",
        """<section class="review-tree" data-resource-tree>
<nav class="cds--tree review-sheet" aria-labelledby="resources-title"><h2 id="resources-title">Archivo de materiales</h2>
<details open><summary>Catálogo</summary>
<details open><summary>Fichas técnicas</summary><ul>
<li><button type="button" aria-controls="resource-paper" aria-pressed="true">Papel neutro</button></li>
<li><button type="button" aria-controls="resource-fabric" aria-pressed="false">Lino lavable</button></li>
</ul></details></details>
<details><summary>Procedimientos</summary><ul>
<li><button type="button" aria-controls="resource-storage" aria-pressed="false">Almacenamiento</button></li>
</ul></details></nav>
<section class="review-sheet" aria-label="Detalle del recurso">
<article id="resource-paper"><h2>Papel neutro</h2><p>Conserva una muestra plana en la carpeta gris. La ficha admite anotaciones de gramaje.</p><p><strong>Referencia</strong> MA-12</p></article>
<article id="resource-fabric" hidden><h2>Lino lavable</h2><p>Registra el encogimiento después de dos lavados de prueba.</p><p><strong>Referencia</strong> MA-17</p></article>
<article id="resource-storage" hidden><h2>Almacenamiento</h2><p>Etiqueta la caja antes de colocarla en el estante sombreado.</p><p><strong>Referencia</strong> PR-06</p></article>
</section></section>""",
        """
const links = [...document.querySelectorAll(".review-tree button[aria-controls]")];
for (const link of links) {
  link.addEventListener("click", () => {
    for (const other of links) {
      const current = other === link;
      other.setAttribute("aria-pressed", String(current));
      document.getElementById(other.getAttribute("aria-controls")).hidden = !current;
    }
  });
}
""", kind="page"),
    "tile-selection": Pattern(
        "Tarjetas de selección exclusiva", "formularios",
        "Bloque con opciones en tarjetas de selección exclusiva y un resumen que se actualiza al elegir.",
        CARBON_COMPONENTS + "Tile/Tile.stories.js", "RadioTile",
        """<fieldset class="review-tiles" data-choice-tiles><legend>Formato de entrega</legend>
<p>Elige cómo saldrán las fichas del taller.</p>
<div class="review-tile-grid">
<label class="review-tile"><input type="radio" name="delivery-format" value="Carpeta" checked>
<strong>Carpeta</strong><span>Doce fichas ordenadas por lote.</span></label>
<label class="review-tile"><input type="radio" name="delivery-format" value="Cuaderno">
<strong>Cuaderno</strong><span>Encuadernado y listo para anotar.</span></label>
<label class="review-tile"><input type="radio" name="delivery-format" value="Estuche">
<strong>Estuche</strong><span>Tarjetas independientes para exponer.</span></label></div>
<output id="format-summary" aria-live="polite">Formato elegido: Carpeta.</output></fieldset>""",
        """
const summary = document.querySelector("#format-summary");
for (const tile of document.querySelectorAll('[name="delivery-format"]')) {
  tile.addEventListener("change", () => { summary.value = "Formato elegido: " + tile.value + "."; });
}
"""),
}

PRIMER = {
    "review-docket": Pattern(
        "Ficha de revisión con cambio de estado", "gestión",
        "Página de revisión con metadatos de una orden, checklist y acciones para aprobar o volver a borrador.",
        "src/box/box.scss", "border_box",
        """<section class="Box review-sheet review-docket" data-review-status>
<header class="Box-header"><div><h2>Orden de acabado RT-014</h2><p>Revisión de una prueba de cuaderno cosido.</p></div>
<output class="review-state" id="docket-status" aria-live="polite">Borrador</output></header>
<div class="Box-body"><h3>Datos de producción</h3><dl><dt>Material</dt><dd>Cartulina mate</dd>
<dt>Volumen</dt><dd>Doce fichas</dd><dt>Entrega</dt><dd>Turno de tarde</dd></dl></div>
<div class="Box-body"><h3>Controles de revisión</h3>
<label><input type="checkbox" id="docket-label"> La etiqueta coincide con la orden</label>
<label><input type="checkbox" id="docket-fold"> El pliegue conserva el margen previsto</label></div>
<footer class="Box-footer ref-actions">
<button type="button" class="review-primary" id="docket-approve" disabled>Aprobar orden</button>
<button type="button" id="docket-reopen" hidden>Volver a borrador</button></footer></section>""",
        """
const checks = [...document.querySelectorAll(".review-docket input[type=checkbox]")];
const approve = document.querySelector("#docket-approve");
const reopen = document.querySelector("#docket-reopen");
const status = document.querySelector("#docket-status");
function setApproval(approved) {
  status.value = approved ? "Aprobada" : "Borrador";
  for (const check of checks) check.disabled = approved;
  approve.hidden = approved;
  reopen.hidden = !approved;
  approve.disabled = !checks.every(check => check.checked);
  (approved ? reopen : approve).focus();
}
for (const check of checks) {
  check.addEventListener("change", () => { approve.disabled = !checks.every(item => item.checked); });
}
approve.addEventListener("click", () => setApproval(true));
reopen.addEventListener("click", () => setApproval(false));
""", kind="page"),
    "counted-filters": Pattern(
        "Lista de filtros con recuento", "filtros",
        "Bloque con filtros por estado y contador de elementos en cada opción.",
        "src/navigation/filter-list.scss", ".filter-list",
        """<section class="review-sheet review-filters" aria-labelledby="filter-title" data-counted-filters>
<h2 id="filter-title">Pruebas del turno</h2>
<div class="filter-layout"><ul class="filter-list" aria-label="Filtrar por estado">
<li><button type="button" data-status-filter="" aria-pressed="true">Todas <span>4</span></button></li>
<li><button type="button" data-status-filter="open" aria-pressed="false">Pendientes <span>2</span></button></li>
<li><button type="button" data-status-filter="ready" aria-pressed="false">Revisadas <span>2</span></button></li></ul>
<div><ul class="review-rows" aria-label="Pruebas"><li data-result-status="open">Plegado 140 g/m²</li>
<li data-result-status="ready">Muestra de contracubierta</li><li data-result-status="open">Gramaje de prensa</li>
<li data-result-status="ready">Ajuste de troquel</li></ul><output id="counted-status" aria-live="polite">4 pruebas visibles</output></div></div></section>""",
        """
const filters = [...document.querySelectorAll("[data-status-filter]")];
const rows = [...document.querySelectorAll("[data-result-status]")];
for (const filter of filters) {
  filter.addEventListener("click", () => {
    for (const option of filters) option.setAttribute("aria-pressed", String(option === filter));
    const status = filter.dataset.statusFilter;
    for (const row of rows) row.hidden = Boolean(status) && row.dataset.resultStatus !== status;
    const count = rows.filter(row => !row.hidden).length;
    document.querySelector("#counted-status").value = count + " pruebas visibles";
  });
}
"""),
    "page-size": Pattern(
        "Paginación con tamaño de página ajustable", "navegación",
        "Bloque con navegación anterior y siguiente y selector de resultados por página.",
        "src/pagination/pagination.scss", ".pagination",
        """<section class="review-sheet review-pagination" aria-labelledby="reports-title" data-page-size-control>
<h2 id="reports-title">Partes de impresión</h2>
<label for="items-per-page">Resultados por página</label>
<select id="items-per-page"><option value="2">2</option><option value="3">3</option><option value="6">6</option></select>
<ol class="review-rows" aria-label="Partes"><li>P-01 · Corte</li><li>P-02 · Impresión</li>
<li hidden>P-03 · Registro</li><li hidden>P-04 · Plegado</li><li hidden>P-05 · Montaje</li><li hidden>P-06 · Embalaje</li></ol>
<nav class="pagination ref-actions" aria-label="Páginas de resultados">
<button type="button" id="reports-previous" disabled>Anterior</button>
<output id="report-page" aria-live="polite">Página 1 de 3</output>
<button type="button" id="reports-next" data-show-page>Siguiente</button></nav></section>""",
        """
const perPage = document.querySelector("#items-per-page");
const items = [...document.querySelectorAll(".review-pagination ol li")];
const previous = document.querySelector("#reports-previous");
const next = document.querySelector("#reports-next");
const label = document.querySelector("#report-page");
let index = 0;
function refresh() {
  const size = Number(perPage.value);
  const pages = Math.ceil(items.length / size);
  items.forEach((item, position) => { item.hidden = Math.floor(position / size) !== index; });
  previous.disabled = index === 0;
  next.disabled = index === pages - 1;
  label.value = "Página " + (index + 1) + " de " + pages;
}
previous.addEventListener("click", () => { index--; refresh(); });
next.addEventListener("click", () => { index++; refresh(); });
perPage.addEventListener("change", () => { index = 0; refresh(); });
"""),
}

AUDIT_SCOPE = """
<style>
html body:is(.reference-carbon,.reference-primer) {
  background:var(--vt-bg,#e8eff4);color:var(--vt-fg,#152e38);
  font:1rem/1.5 var(--vt-body,"Segoe UI","Liberation Sans",sans-serif);
}
html body.reference-primer {background:var(--vt-bg,#eaf0fa);color:var(--vt-fg,#172b44);}
.reference-pattern main {
  --review-panel:var(--vt-panel,#f7fbfc);--review-border:var(--vt-line,#a6bbc5);
  --review-ink:var(--vt-primary,#215d6c);--review-soft:var(--vt-soft,#dcecf1);
  accent-color:var(--review-ink);
}
.reference-pattern.reference-primer main {
  --review-panel:var(--vt-panel,#f8fbff);--review-border:var(--vt-line,#b3c2d5);
  --review-ink:var(--vt-primary,#264f85);--review-soft:var(--vt-soft,#dbe7f6);
  --borderColor-default:var(--review-border);--bgColor-default:var(--review-panel);
}
.reference-pattern main :is(h1,h2,h3) {font-family:var(--vt-heading,"Trebuchet MS","Segoe UI",sans-serif);color:inherit;}
.reference-pattern main h2 {font-size:clamp(1.3rem,3vw,1.7rem);margin:0 0 .45rem;}
.reference-pattern main h3 {font-size:1.13rem;margin:0 0 .5rem;}
.reference-pattern main p {margin:.3rem 0 1rem;}
.reference-pattern main [hidden] {display:none!important;}
.reference-pattern .review-sheet {
  min-inline-size:0;background:var(--review-panel);padding:clamp(.875rem,2.4vw,1.5rem);
  border:1px solid var(--review-border);border-radius:12px;max-inline-size:100%;
}
.reference-pattern main :is(button,select,summary) {
  color:inherit;font:inherit;min-block-size:44px;
}
.reference-pattern main :is(button:not(:disabled),select,summary) {cursor:pointer;}
.reference-pattern main :is(button,select) {
  background:var(--review-panel);border:1px solid var(--review-border);border-radius:7px;padding:.45rem .7rem;
}
.reference-pattern main :is(button[aria-pressed=true],button.review-primary:not(:disabled)) {
  background:var(--review-ink);color:var(--vt-on-primary,#f5faff);border-color:transparent;
}
.reference-pattern main button:disabled {background:var(--review-soft);color:var(--vt-fg,#38516b);}
.reference-pattern main :is(button,input,summary,select):focus-visible {
  outline:2px solid var(--review-ink);outline-offset:3px;
}
.reference-pattern .inspect-table {width:100%;border-collapse:collapse;table-layout:fixed;color:inherit;}
.reference-pattern .inspect-table :is(th,td) {
  text-align:start;padding:.6rem;overflow-wrap:anywhere;border-block-end:1px solid var(--review-border);
  background:var(--review-panel);color:inherit;
}
.reference-pattern .inspect-table th:first-child {width:24%;}
.reference-pattern .inspect-table th:last-child {width:35%;}
.reference-pattern .inspect-table :is(thead th,td[colspan]) {background:var(--review-soft);}
.reference-pattern .inspect-table td[colspan] p {margin:.25rem 0;}
.reference-pattern .review-tree,.reference-pattern .filter-layout {
  display:grid;grid-template-columns:minmax(0,2fr) minmax(0,3fr);gap:.8rem;
}
.reference-pattern .review-tree summary {padding:.6rem .25rem;}
.reference-pattern .review-tree :is(nav,button,summary) {overflow:visible;white-space:normal;overflow-wrap:anywhere;}
.reference-pattern .review-tree details>details,.reference-pattern .review-tree details>ul {margin-inline-start:.85rem;}
.reference-pattern .review-tree ul,.reference-pattern .filter-list {list-style:none;padding-inline-start:0;margin-block:.1rem;}
.reference-pattern .review-tree li {margin-block:.35rem;}
.reference-pattern .review-tree button {text-align:start;}
.reference-pattern .review-tiles {max-inline-size:40rem;min-inline-size:0;border:0;margin:0;padding:0;}
.reference-pattern .review-tiles legend {font-size:1.35rem;font-weight:650;}
.reference-pattern .review-tile-grid {background:var(--review-panel);border:1px solid var(--review-border);border-radius:8px;overflow:hidden;}
.reference-pattern .review-tile {
  display:grid;grid-template-columns:max-content minmax(0,1fr);align-content:start;column-gap:.6rem;row-gap:.3rem;
  padding:.8rem;border-block-end:1px solid var(--review-border);cursor:pointer;
}
.reference-pattern .review-tile:last-child {border-block-end:0;}
.reference-pattern .review-tile input {min-block-size:1em;margin-block:.35em 0;}
.reference-pattern .review-tile strong {font-size:1.12rem;}
.reference-pattern .review-tile span {grid-column:2;font-size:.925rem;}
.reference-pattern .review-tile:has(:checked) {background:var(--review-soft);}
.reference-pattern .review-docket .Box-header {display:flex;align-items:start;gap:1rem;justify-content:space-between;flex-wrap:wrap;}
.reference-pattern .review-docket .Box-header,.reference-pattern .review-docket .Box-body,.reference-pattern .review-docket .Box-footer {
  padding:1rem .15rem;margin:0;border-color:var(--review-border);background:var(--review-panel);
}
.reference-pattern .review-docket .Box-body {border-top:1px solid var(--review-border);}
.reference-pattern .review-docket dl {display:grid;grid-template-columns:max-content minmax(0,1fr);gap:.35rem .85rem;}
.reference-pattern .review-docket dd {margin:0;}
.reference-pattern .review-docket label {display:flex;align-items:center;gap:.45rem;min-block-size:44px;}
.reference-pattern .review-state {background:var(--review-soft);margin:0;padding:.4rem .65rem;border-radius:6px;}
.reference-pattern .review-rows {margin:.35rem 0 .65rem;padding:0;list-style-position:inside;}
.reference-pattern .review-rows li {padding:.5rem .3rem;border-block-end:1px solid var(--review-border);}
.reference-pattern .filter-list button {display:flex;justify-content:space-between;gap:.6rem;width:100%;text-align:start;margin-bottom:.3rem;}
.reference-pattern .filter-list span {font-variant-numeric:tabular-nums;}
.reference-pattern .review-pagination select {margin-inline:.35rem;}
.reference-pattern .review-pagination nav {align-items:center;}
.reference-pattern .review-pagination output {margin:0;}
@media (max-width:38rem) {
  .reference-pattern .review-tree,.reference-pattern .filter-layout {grid-template-columns:minmax(0,1fr);}
}
</style>
"""

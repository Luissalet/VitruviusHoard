"""Editable examples adapted from pinned Shoelace and PatternFly patterns."""

from .service_patterns import Pattern


SHOELACE_DOC = "docs/pages/components/{name}.md"
PATTERNFLY_DOC = "src/patternfly/components/{name}/examples/{name}.md"

SHOELACE = {
    "split-workspace": Pattern(
        "Mesa de revisión con paneles ajustables", "herramientas",
        "Página con un panel dividido, reparto de espacio ajustable y fichas de muestras.",
        SHOELACE_DOC.format(name="split-panel"), "<sl-split-panel",
        """<section class="split-workspace" data-split-workspace>
<section class="split-list" aria-labelledby="sample-folder"><h2 id="sample-folder">Muestras del taller</h2>
<ul><li><label><input type="radio" name="sample" aria-controls="sample-linen" checked> Lino crudo</label></li>
<li><label><input type="radio" name="sample" aria-controls="sample-card"> Cartón prensado</label></li>
<li><label><input type="radio" name="sample" aria-controls="sample-silk"> Papel satinado</label></li></ul></section>
<div id="sample-review" class="split-review">
<article id="sample-linen"><h2>Lino crudo</h2><dl><dt>Gramaje</dt><dd>180 g/m²</dd><dt>Acabado</dt><dd>Mate</dd></dl>
<p>Reserva dos hojas para comprobar la absorción de la tinta.</p></article>
<article id="sample-card" hidden><h2>Cartón prensado</h2><dl><dt>Gramaje</dt><dd>320 g/m²</dd><dt>Acabado</dt><dd>Texturado</dd></dl>
<p>Corta una tira de prueba antes de doblar la cubierta.</p></article>
<article id="sample-silk" hidden><h2>Papel satinado</h2><dl><dt>Gramaje</dt><dd>140 g/m²</dd><dt>Acabado</dt><dd>Satinado</dd></dl>
<p>Deja secar la prueba en horizontal y revisa los reflejos.</p></article></div>
<label class="split-grip"><span>Reparto de espacio</span>
<input id="split-ratio" type="range" min="30" max="60" value="38" aria-controls="sample-folder sample-review"></label>
</section>""",
        """
const workspace = document.querySelector(".split-workspace");
const ratio = document.querySelector("#split-ratio");
function resizePanels() {
  workspace.style.setProperty("--split-share", ratio.value + "%");
  ratio.setAttribute("aria-valuetext", ratio.value + "% para la lista de muestras");
}
ratio.addEventListener("input", resizePanels);
resizePanels();
const samples = [...workspace.querySelectorAll('input[name="sample"]')];
for (const option of samples) {
  option.addEventListener("change", () => {
    for (const sample of samples) document.getElementById(sample.getAttribute("aria-controls")).hidden = !sample.checked;
  });
}
""", kind="page", revision="responsive-fields-2"),
    "precision-rating": Pattern(
        "Valoración con medios puntos", "formularios",
        "Bloque de valoración de una muestra con precisión de medio punto y total visible.",
        SHOELACE_DOC.format(name="rating"), "precision",
        """<section class="measure-sheet" aria-labelledby="sample-rating" data-precision-rating>
<h2 id="sample-rating">Prueba de contraste</h2><p>Valora la legibilidad de la etiqueta al verla desde el expositor.</p>
<label for="rating-value">Puntuación</label><input id="rating-value" type="range" min="0" max="5" step="0.5" value="3.5">
<output id="rating-result" for="rating-value" aria-live="polite">3,5 de 5</output></section>""",
        """
const rating = document.querySelector("#rating-value");
const score = document.querySelector("#rating-result");
const format = new Intl.NumberFormat("es-ES");
rating.addEventListener("input", () => { score.value = format.format(rating.valueAsNumber) + " de 5"; });
"""),
    "file-size": Pattern(
        "Conversor de tamaño de archivos", "herramientas",
        "Bloque que expresa un tamaño en bytes, kilobytes, megabytes o gigabytes.",
        SHOELACE_DOC.format(name="format-bytes"), "<sl-format-bytes",
        """<section class="measure-sheet" aria-labelledby="archive-size" data-format-bytes>
<h2 id="archive-size">Paquete de pruebas</h2><p>Comprueba el tamaño antes de copiar las muestras.</p>
<div class="measure-fields"><label>Bytes <input id="size-bytes" type="number" min="0" max="1000000000000" step="1" value="24000000"></label>
<label>Unidad <select id="size-unit"><option value="1">B</option><option value="1000">kB</option>
<option value="1000000" selected>MB</option><option value="1000000000">GB</option></select></label></div>
<output id="size-result" for="size-bytes size-unit" aria-live="polite">24 MB</output></section>""",
        """
const bytes = document.querySelector("#size-bytes");
const unit = document.querySelector("#size-unit");
const output = document.querySelector("#size-result");
const format = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 9 });
function convert() {
  output.value = bytes.value && bytes.validity.valid
    ? format.format(bytes.valueAsNumber / Number(unit.value)) + " " + unit.selectedOptions[0].text
    : "Introduce un número entero de bytes entre 0 y 1 billón.";
}
bytes.addEventListener("input", convert);
unit.addEventListener("change", convert);
"""),
}

PATTERNFLY = {
    "transfer-list": Pattern(
        "Selector de doble lista con filtro", "administración",
        "Bloque para filtrar y mover varias opciones entre una lista disponible y otra seleccionada.",
        PATTERNFLY_DOC.format(name="DualListSelector"), "dual-list-selector",
        """<section class="pf-v6-c-dual-list-selector kit-transfer" data-transfer-list>
<div class="kit-transfer-side"><h2 id="available-title">Material disponible</h2>
<label for="transfer-search">Filtrar material</label><input id="transfer-search" type="search">
<ul id="available-items" aria-labelledby="available-title" data-filter-list>
<li><label><input type="checkbox" id="sample-cloth"> Lino crudo</label></li>
<li><label><input type="checkbox" id="sample-clay"> Arcilla clara</label></li>
<li><label><input type="checkbox" id="sample-wood"> Chapa de haya</label></li>
<li><label><input type="checkbox" id="sample-wool"> Fieltro gris</label></li></ul></div>
<div class="kit-transfer-actions">
<button type="button" class="pf-v6-c-button pf-m-primary" id="transfer-add" disabled>Añadir</button>
<button type="button" class="pf-v6-c-button pf-m-secondary" id="transfer-remove" disabled>Quitar</button></div>
<div class="kit-transfer-side"><h2 id="selected-title">Incluido en el lote</h2>
<ul id="selected-items" aria-labelledby="selected-title"></ul>
<output id="transfer-status" aria-live="polite">0 seleccionados</output></div></section>""",
        """
const available = document.querySelector("#available-items");
const selected = document.querySelector("#selected-items");
const query = document.querySelector("#transfer-search");
const add = document.querySelector("#transfer-add");
const remove = document.querySelector("#transfer-remove");
const checked = list => [...list.querySelectorAll("li:not([hidden]) input:checked")];
function sync() {
  const pattern = query.value.trim().toLocaleLowerCase("es");
  for (const item of available.children) item.hidden = !item.textContent.toLocaleLowerCase("es").includes(pattern);
  add.disabled = !checked(available).length;
  remove.disabled = !checked(selected).length;
  const count = selected.children.length;
  document.querySelector("#transfer-status").value = count + (count === 1 ? " seleccionado" : " seleccionados");
}
function move(from, to) {
  const moved = checked(from);
  for (const checkbox of moved) {
    checkbox.checked = false;
    to.append(checkbox.closest("li"));
  }
  sync();
  if (moved[0]?.closest("li").hidden) query.focus();
  else moved[0]?.focus();
}
query.addEventListener("input", sync);
available.addEventListener("change", sync);
selected.addEventListener("change", sync);
add.addEventListener("click", () => move(available, selected));
remove.addEventListener("click", () => move(selected, available));
"""),
    "inline-name": Pattern(
        "Edición en línea con guardar y cancelar", "ajustes",
        "Bloque para editar un valor en su sitio y confirmar o cancelar sin abrir un diálogo.",
        PATTERNFLY_DOC.format(name="InlineEdit"), "inline-edit",
        """<section class="pf-v6-c-inline-edit measure-sheet" aria-labelledby="drawer-name" data-inline-setting>
<h2 id="drawer-name">Etiqueta del archivador</h2>
<div id="inline-value-row"><p id="inline-value">Muestras de cubierta</p>
<button type="button" class="pf-v6-c-button pf-m-secondary" id="inline-open" aria-controls="inline-form">Editar etiqueta</button></div>
<form id="inline-form" hidden>
<label for="inline-label">Nombre de la etiqueta</label><input id="inline-label" name="label" maxlength="42" required>
<div class="ref-actions"><button type="submit" class="pf-v6-c-button pf-m-primary">Guardar</button>
<button type="button" class="pf-v6-c-button pf-m-secondary" id="inline-cancel">Cancelar</button></div></form>
<output id="inline-status" aria-live="polite"></output></section>""",
        """
const openEdit = document.querySelector("#inline-open");
const value = document.querySelector("#inline-value");
const valueRow = document.querySelector("#inline-value-row");
const form = document.querySelector("#inline-form");
const field = document.querySelector("#inline-label");
const status = document.querySelector("#inline-status");
function closeEditor() {
  form.hidden = true;
  valueRow.hidden = false;
  openEdit.focus();
}
openEdit.addEventListener("click", () => {
  field.value = value.textContent;
  field.setCustomValidity("");
  form.hidden = false;
  valueRow.hidden = true;
  status.value = "";
  field.focus();
  field.select();
});
field.addEventListener("input", () => field.setCustomValidity(""));
form.addEventListener("submit", event => {
  event.preventDefault();
  const next = field.value.trim();
  if (!next) {
    field.setCustomValidity("Escribe un nombre antes de guardar.");
    field.reportValidity();
    return;
  }
  value.textContent = next;
  status.value = "Etiqueta actualizada.";
  closeEditor();
});
document.querySelector("#inline-cancel").addEventListener("click", closeEditor);
form.addEventListener("keydown", event => { if (event.key === "Escape") closeEditor(); });
"""),
    "grouped-notices": Pattern(
        "Centro de avisos agrupados", "avisos",
        "Página con grupos de notificaciones, contador de pendientes y la opción de marcarlas todas como leídas.",
        PATTERNFLY_DOC.format(name="NotificationDrawer"), "notification-drawer",
        """<section class="pf-v6-c-notification-drawer kit-notices" data-grouped-notices>
<header class="notice-head"><output id="notice-total" aria-live="polite">3 avisos pendientes</output>
<button type="button" class="pf-v6-c-button pf-m-secondary" id="notice-clear">Marcar todos como leídos</button></header>
<details id="notice-group-intake" open><summary>Recepción <span data-notice-count>2 pendientes</span></summary>
<ul><li data-unseen><strong>Lote de lino</strong><p>El lote de referencia está en el estante 2.</p><time datetime="10:20">10:20</time></li>
<li data-unseen><strong>Prueba de tintas</strong><p>Las tres láminas ya están secas.</p><time datetime="09:10">09:10</time></li></ul></details>
<details id="notice-group-dispatch"><summary>Salida <span data-notice-count>1 pendiente</span></summary>
<ul><li data-unseen><strong>Caja de fichas</strong><p>La caja se puede recoger después de las doce.</p><time datetime="08:50">08:50</time></li></ul></details></section>""",
        """
const clear = document.querySelector("#notice-clear");
clear.addEventListener("click", () => {
  if (clear.getAttribute("aria-disabled") === "true") return;
  for (const notice of document.querySelectorAll("[data-unseen]")) notice.removeAttribute("data-unseen");
  for (const count of document.querySelectorAll("[data-notice-count]")) count.textContent = "0 pendientes";
  document.querySelector("#notice-total").value = "No quedan avisos pendientes.";
  clear.setAttribute("aria-disabled", "true");
});
""", kind="page"),
    "quantity-stepper": Pattern(
        "Cantidad con botones de incremento", "formularios",
        "Bloque con campo numérico, unidad y botones para subir o bajar dentro del intervalo permitido.",
        PATTERNFLY_DOC.format(name="NumberInput"), "number-input--id",
        """<section class="measure-sheet" aria-labelledby="cut-count" data-quantity-stepper>
<h2 id="cut-count">Tirada de prueba</h2><p>Selecciona entre 1 y 20 hojas antes de preparar la guillotina.</p>
<label for="sheet-quantity">Cantidad de hojas</label>
<div class="pf-v6-c-number-input kit-quantity">
<button type="button" class="pf-v6-c-button pf-m-secondary" id="quantity-down" aria-label="Quitar una hoja">−</button>
<input id="sheet-quantity" type="number" min="1" max="20" step="1" value="4">
<button type="button" class="pf-v6-c-button pf-m-secondary" id="quantity-up" aria-label="Añadir una hoja">+</button>
<span class="pf-v6-c-number-input__unit">hojas</span></div>
<output id="quantity-result" for="sheet-quantity" aria-live="polite">4 hojas</output></section>""",
        """
const quantity = document.querySelector("#sheet-quantity");
const down = document.querySelector("#quantity-down");
const up = document.querySelector("#quantity-up");
const output = document.querySelector("#quantity-result");
function sync() {
  const value = quantity.valueAsNumber;
  const valid = quantity.value !== "" && quantity.validity.valid;
  down.disabled = !valid || value <= Number(quantity.min);
  up.disabled = !valid || value >= Number(quantity.max);
  output.value = !valid ? "Introduce un número entero del 1 al 20." : value + (value === 1 ? " hoja" : " hojas");
}
down.addEventListener("click", () => { quantity.stepDown(); sync(); });
up.addEventListener("click", () => { quantity.stepUp(); sync(); });
quantity.addEventListener("input", sync);
sync();
"""),
}

CONTROL_SCOPE = """
<style>
html body:is(.reference-shoelace,.reference-patternfly) {
  background-color:var(--vt-bg,#eaf2f6);color:var(--vt-fg,#172f39);
  font-family:var(--vt-body,"Segoe UI","Liberation Sans",sans-serif);font-size:1rem;line-height:1.55;
}
html body.reference-shoelace {background-color:var(--vt-bg,#edf6f1);}
.reference-pattern main :is(h1,h2) {color:inherit;font-family:var(--vt-heading,"Trebuchet MS","Segoe UI",sans-serif);}
.reference-pattern :is(.measure-sheet,.split-workspace,.kit-notices,.kit-transfer) h2 {font-size:1.375rem;}
.reference-pattern :is(.measure-sheet,.split-list,.split-review,.kit-transfer-side,.kit-notices) {
  background:var(--vt-panel,var(--kit-panel));border:1px solid var(--vt-line,var(--kit-border));
  border-radius:12px;padding:clamp(.85rem,2.4vw,1.35rem);min-inline-size:0;
}
.reference-pattern main {--kit-panel:#fff;--kit-border:#b3c9cc;--kit-accent:#146a70;
  accent-color:var(--vt-primary,var(--kit-accent));}
.reference-pattern.reference-shoelace main {
  --kit-panel:color-mix(in srgb,var(--sl-color-neutral-0) 72%,var(--sl-color-success-100));
  --kit-border:var(--sl-color-neutral-300);--kit-accent:var(--sl-color-primary-800);
}
.reference-pattern.reference-patternfly main {
  --kit-panel:#f9fbfc;--kit-border:#bfcdd2;--kit-accent:#245975;
  --pf-t--global--color--brand--default:var(--vt-primary,var(--kit-accent));
}
.reference-pattern main :is(button,input,select) {font:inherit;}
.reference-pattern main :is(button,input,select,summary):focus-visible {
  outline:2px solid var(--vt-primary,var(--kit-accent));outline-offset:3px;
}
.reference-pattern main :is(input:not([type=checkbox],[type=radio],[type=range]),select) {
  inline-size:100%;border:1px solid var(--vt-line,var(--kit-border));border-radius:7px;
  padding:.55rem .65rem;background:var(--vt-panel,var(--kit-panel));color:inherit;
}
.reference-pattern main :is(button:not(:disabled),summary,input[type=range]) {cursor:pointer;}
.reference-pattern main button {
  border-radius:7px;border:1px solid var(--vt-line,var(--kit-border));padding:.5rem .85rem;
  color:inherit;background:var(--vt-panel,var(--kit-panel));font-weight:600;
}
.reference-pattern main button[aria-pressed=true],
.reference-pattern main button.pf-m-primary:not(:disabled) {
  color:var(--vt-on-primary,#fff);background:var(--vt-primary,var(--kit-accent));border-color:transparent;
}
.reference-pattern main button:disabled,.reference-pattern main button[aria-disabled=true] {
  background:var(--vt-soft,#e9eef0);color:var(--vt-fg,#39515b);opacity:1;cursor:default;
}
.reference-pattern .measure-sheet {max-inline-size:38rem;}
.reference-pattern .measure-sheet label {display:block;font-weight:600;}
.reference-pattern :is(.measure-sheet,.split-workspace,.kit-transfer) h2 {margin:0 0 .65rem;}
.reference-pattern .measure-sheet p {margin:0 0 .9rem;}
.reference-pattern .measure-sheet output {font-variant-numeric:tabular-nums;margin:1rem 0 0;}
.reference-pattern .measure-sheet .ref-actions {margin-top:.7rem;}
.reference-pattern .measure-fields {display:grid;grid-template-columns:minmax(0,2fr) minmax(5rem,1fr);gap:.65rem;}
.reference-pattern .measure-sheet input[type=range] {width:min(100%,22rem);margin:.35rem 0 0;}
.reference-pattern .split-workspace {
  display:grid;grid-template-columns:minmax(0,var(--split-share,38%)) minmax(0,1fr);gap:.7rem;
}
.reference-pattern .split-grip {grid-column:1 / -1;display:grid;grid-template-columns:auto minmax(0,1fr);align-items:center;gap:1rem;}
.reference-pattern .split-grip input {min-inline-size:0;margin:0;}
.reference-pattern :is(.split-list,.kit-transfer,.kit-notices) ul {
  list-style:none;padding:0;margin:.15rem 0 0;display:grid;gap:.45rem;
}
.reference-pattern .split-list label {
  display:flex;align-items:center;gap:.45rem;min-block-size:44px;padding:.3rem;overflow-wrap:anywhere;cursor:pointer;
}
.reference-pattern .split-list label:has(input:checked) {background:var(--vt-soft,#dcebe3);border-radius:7px;}
.reference-pattern .split-list input[type=radio] {min-block-size:1rem;margin:0;flex:none;}
.reference-pattern .split-review {container-type:inline-size;overflow-wrap:anywhere;}
.reference-pattern .split-review dl {
  display:grid;grid-template-columns:minmax(0,max-content) minmax(0,1fr);gap:.35rem 1rem;margin:.75rem 0;
}
.reference-pattern .split-review dt {font-weight:600;}
.reference-pattern .split-review dd {margin:0;font-variant-numeric:tabular-nums;}
@container (max-width:12rem) {
  .reference-pattern .split-review h2 {font-size:clamp(.95rem,calc(.45rem + 9cqi),1.25rem);}
  .reference-pattern .split-review dl {grid-template-columns:minmax(0,1fr);row-gap:.2rem;}
  .reference-pattern .split-review dt:not(:first-child) {margin-block-start:.4rem;}
}
.reference-pattern .kit-transfer {
  display:grid;grid-template-areas:none;grid-template-columns:minmax(0,1fr) max-content minmax(0,1fr);gap:.75rem;
}
.reference-pattern .kit-transfer-side label {display:flex;align-items:center;gap:.55rem;min-height:44px;}
.reference-pattern .kit-transfer-side input[type=checkbox] {inline-size:1.15rem;block-size:1.15rem;}
.reference-pattern .kit-transfer-side li {border-block-end:1px solid var(--vt-line,var(--kit-border));}
.reference-pattern .kit-transfer-actions {display:flex;flex-direction:column;justify-content:center;gap:.4rem;}
.reference-pattern .kit-notices {max-inline-size:50rem;}
.reference-pattern .notice-head {display:flex;justify-content:space-between;align-items:center;gap:.55rem;flex-wrap:wrap;}
.reference-pattern .kit-notices summary {display:list-item;padding:.65rem .2rem;}
.reference-pattern .kit-notices summary span {margin-inline-start:.6rem;font-weight:400;}
.reference-pattern .kit-notices details {border-block-start:1px solid var(--vt-line,var(--kit-border));margin-block-start:.6rem;}
.reference-pattern .kit-notices li {padding:.25rem .4rem .65rem;}
.reference-pattern .kit-notices li[data-unseen] strong {color:var(--vt-primary,var(--kit-accent));}
.reference-pattern .kit-notices li p {margin:.3rem 0;}
.reference-pattern .kit-quantity {display:grid;grid-template-columns:44px minmax(3.9rem,6.5rem) 44px auto;
  align-items:center;gap:.45rem;}
.reference-pattern .kit-quantity button {padding:0;}
@media (max-width:37.5rem) {
  .reference-pattern .kit-transfer {grid-template-columns:minmax(0,1fr);}
  .reference-pattern .kit-transfer-actions {flex-direction:row;justify-content:start;}
}
</style>
"""

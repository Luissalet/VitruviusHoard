"""Editable examples adapted from GOV.UK Frontend and Foundation for Sites."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Pattern:
    name: str
    category: str
    description: str
    upstream: str
    marker: str
    markup: str
    script: str = ""
    kind: str = "block"
    revision: str | None = None
    script_file: str | None = None


GOVUK_PATH = "packages/govuk-frontend/src/govuk/components/{component}/template.njk"
FOUNDATION_PATH = "docs/pages/{component}.md"

GOVUK = {
    "character-count": Pattern(
        "Campo con contador de caracteres", "formularios", "Nota breve con límite y contador de caracteres mientras escribes.",
        GOVUK_PATH.format(component="character-count"), "govuk-character-count",
        """<form class="govuk-character-count" data-starter-demo>
<div class="govuk-form-group"><label class="govuk-label govuk-label--m" for="work-note">Nota para el siguiente turno</label>
<p id="work-note-hint" class="govuk-hint">Explica dónde has dejado el material.</p>
<textarea class="govuk-textarea govuk-js-character-count" id="work-note" name="note" rows="3" maxlength="160" required aria-describedby="work-note-hint work-note-count"></textarea>
<span class="govuk-hint" id="work-note-count" aria-live="polite">0 de 160 caracteres</span></div>
<button class="govuk-button">Revisar nota</button><output aria-live="polite"></output></form>""",
        """
const note = document.querySelector("#work-note");
const count = document.querySelector("#work-note-count");
note.addEventListener("input", () => { count.textContent = note.value.length + " de " + note.maxLength + " caracteres"; });
"""),
    "file-upload": Pattern(
        "Adjuntar documentos y ver los nombres", "formularios", "Selector de varios archivos con formatos aceptados y lista de adjuntos.",
        GOVUK_PATH.format(component="file-upload"), "govuk-file-upload",
        """<form data-starter-demo><div class="govuk-form-group">
<label class="govuk-label govuk-label--m" for="sample-files">Fotos o ficha de la pieza</label>
<p class="govuk-hint" id="file-hint">Puedes elegir varias imágenes o documentos PDF.</p>
<input class="govuk-file-upload" id="sample-files" name="files" type="file" accept="image/*,.pdf" multiple required aria-describedby="file-hint">
<ul class="govuk-list govuk-list--bullet" id="file-list" aria-live="polite"><li>Todavía no has elegido archivos.</li></ul></div>
<button class="govuk-button">Revisar adjuntos</button><output aria-live="polite"></output></form>""",
        """
const files = document.querySelector("#sample-files");
const list = document.querySelector("#file-list");
files.addEventListener("change", () => {
  const names = [...files.files].map(file => file.name);
  list.replaceChildren(...(names.length ? names : ["Todavía no has elegido archivos."]).map(name => {
    const item = document.createElement("li"); item.textContent = name; return item;
  }));
});
"""),
    "date-fields": Pattern(
        "Fecha en campos de día, mes y año", "formularios", "Fecha separada en tres campos con comprobación del calendario.",
        GOVUK_PATH.format(component="date-input"), "govuk-date-input",
        """<form id="inspection-date" novalidate><fieldset class="govuk-fieldset" aria-describedby="visit-date-hint">
<legend class="govuk-fieldset__legend govuk-fieldset__legend--m">¿Cuándo se revisó la pieza?</legend>
<p class="govuk-hint" id="visit-date-hint">Por ejemplo, 7 11 2026.</p>
<div class="govuk-date-input">
<div class="govuk-date-input__item"><label class="govuk-label" for="visit-day">Día</label>
<input id="visit-day" name="day" class="govuk-input govuk-input--width-2" inputmode="numeric" pattern="[0-9]{1,2}" required></div>
<div class="govuk-date-input__item"><label class="govuk-label" for="visit-month">Mes</label>
<input id="visit-month" name="month" class="govuk-input govuk-input--width-2" inputmode="numeric" pattern="[0-9]{1,2}" required></div>
<div class="govuk-date-input__item"><label class="govuk-label" for="visit-year">Año</label>
<input id="visit-year" name="year" class="govuk-input govuk-input--width-4" inputmode="numeric" pattern="[0-9]{4}" required></div>
</div></fieldset><button class="govuk-button">Comprobar fecha</button><output aria-live="polite"></output></form>""",
        """
const form = document.querySelector("#inspection-date");
form.addEventListener("submit", event => {
  event.preventDefault();
  const fields = [...form.querySelectorAll("input")];
  const [day, month, year] = fields.map(field => Number(field.value));
  const date = new Date(Date.UTC(year, month - 1, day));
  const valid = fields.every(field => field.validity.valid) && date.getUTCDate() === day
    && date.getUTCMonth() === month - 1 && date.getUTCFullYear() === year;
  for (const field of fields) field.setAttribute("aria-invalid", String(!valid));
  form.querySelector("output").value = valid
    ? new Intl.DateTimeFormat("es-ES", {dateStyle: "long", timeZone: "UTC"}).format(date)
    : "Introduce una fecha que exista en el calendario.";
});
"""),
    "linked-errors": Pattern(
        "Resumen enlazado de errores de formulario", "formularios", "Al enviar, muestra los campos pendientes arriba y enlaza cada error con su control.",
        GOVUK_PATH.format(component="error-summary"), "govuk-error-summary__list",
        """<form id="loan-request" novalidate>
<div class="govuk-error-summary" tabindex="-1" hidden aria-labelledby="sample-errors"><h2 class="govuk-error-summary__title" id="sample-errors">Revisa dos campos</h2>
<ul class="govuk-list govuk-error-summary__list">
<li data-error-for="loan-code"><a href="#loan-code">Escribe una referencia de inventario.</a></li>
<li data-error-for="loan-quantity"><a href="#loan-quantity">Indica cuántas unidades necesitas.</a></li>
</ul></div><div class="govuk-form-group"><label class="govuk-label" for="loan-code">Referencia de inventario</label>
<input class="govuk-input" name="code" id="loan-code" required></div>
<div class="govuk-form-group"><label class="govuk-label" for="loan-quantity">Unidades</label>
<input class="govuk-input govuk-input--width-3" type="number" min="1" name="quantity" id="loan-quantity" required></div>
<button class="govuk-button">Comprobar solicitud</button><output aria-live="polite"></output></form>""",
        """
const form = document.querySelector("#loan-request");
const summary = form.querySelector(".govuk-error-summary");
for (const link of summary.querySelectorAll("a")) {
  link.addEventListener("click", event => {
    event.preventDefault();
    document.getElementById(link.hash.slice(1)).focus();
  });
}
form.addEventListener("submit", event => {
  event.preventDefault();
  let errors = 0;
  for (const item of summary.querySelectorAll("[data-error-for]")) {
    const field = document.getElementById(item.dataset.errorFor);
    item.hidden = field.validity.valid;
    field.setAttribute("aria-invalid", String(!item.hidden));
    errors += Number(!item.hidden);
  }
  summary.hidden = !errors;
  summary.querySelector("h2").textContent = errors === 1 ? "Revisa un campo" : "Revisa dos campos";
  form.querySelector("output").value = errors ? "" : "Solicitud lista para revisar.";
  if (errors) summary.focus();
});
"""),
    "work-list": Pattern(
        "Lista de tareas con estado por fila", "administración", "Tareas de un expediente con estados visibles y control para marcar cada una como hecha.",
        GOVUK_PATH.format(component="task-list"), "govuk-task-list__status",
        """<ul class="govuk-task-list" id="work-list">
<li class="govuk-task-list__item"><div class="govuk-task-list__name-and-hint">
<label for="work-plan"><input id="work-plan" type="checkbox" checked> Revisar el plano</label></div>
<div class="govuk-task-list__status"><strong class="govuk-tag">Hecha</strong></div></li>
<li class="govuk-task-list__item"><div class="govuk-task-list__name-and-hint">
<label for="work-parts"><input id="work-parts" type="checkbox"> Separar las piezas</label></div>
<div class="govuk-task-list__status"><strong class="govuk-tag govuk-tag--grey">Pendiente</strong></div></li>
<li class="govuk-task-list__item"><div class="govuk-task-list__name-and-hint">
<label for="work-box"><input id="work-box" type="checkbox"> Preparar el embalaje</label></div>
<div class="govuk-task-list__status"><strong class="govuk-tag govuk-tag--grey">Pendiente</strong></div></li>
</ul><output aria-live="polite" id="work-total">1 de 3 tareas hechas</output>""",
        """
const list = document.querySelector("#work-list");
list.addEventListener("change", event => {
  const status = event.target.closest("li").querySelector(".govuk-tag");
  status.textContent = event.target.checked ? "Hecha" : "Pendiente";
  status.classList.toggle("govuk-tag--grey", !event.target.checked);
  document.querySelector("#work-total").value = list.querySelectorAll(":checked").length + " de 3 tareas hechas";
});
"""),
    "amendable-summary": Pattern(
        "Resumen de respuestas que se pueden cambiar", "formularios", "Página de revisión con las respuestas y una acción Cambiar que lleva al campo correspondiente.",
        GOVUK_PATH.format(component="summary-list"), "govuk-summary-list__actions",
        """<dl class="govuk-summary-list" id="loan-review">
<div class="govuk-summary-list__row"><dt class="govuk-summary-list__key">Pieza</dt>
<dd class="govuk-summary-list__value" id="review-piece">Mesa de corte</dd>
<dd class="govuk-summary-list__actions"><button type="button" class="govuk-link" data-summary-edit="piece">Cambiar pieza</button></dd></div>
<div class="govuk-summary-list__row"><dt class="govuk-summary-list__key">Turno</dt>
<dd class="govuk-summary-list__value" id="review-slot">Mañana</dd>
<dd class="govuk-summary-list__actions"><button type="button" class="govuk-link" data-summary-edit="slot">Cambiar turno</button></dd></div></dl>
<form id="review-edit" hidden><label class="govuk-label" for="review-value">Nueva respuesta</label>
<input class="govuk-input" id="review-value" name="value" required>
<button class="govuk-button">Aplicar cambio</button></form>
<output id="review-note" aria-live="polite"></output>""",
        """
const editor = document.querySelector("#review-edit");
const field = document.querySelector("#review-value");
let value, trigger;
for (const button of document.querySelectorAll("[data-summary-edit]")) {
  button.addEventListener("click", () => {
    trigger = button;
    value = document.getElementById("review-" + button.dataset.summaryEdit);
    field.value = value.textContent;
    editor.hidden = false;
    field.focus();
  });
}
editor.addEventListener("submit", event => {
  event.preventDefault();
  value.textContent = field.value;
  editor.hidden = true;
  trigger.focus();
  document.querySelector("#review-note").value = "Respuesta actualizada.";
});
"""),
}

FOUNDATION = {
    "paged-results": Pattern(
        "Resultados con paginación", "administración", "Lista de resultados con páginas numeradas, siguiente, anterior y página actual.",
        FOUNDATION_PATH.format(component="pagination"), "pagination-previous",
        """<ul class="no-bullet result-list" id="result-items">
<li data-result-page="1">Pliego de papel recuperado · 12 unidades</li><li data-result-page="1">Tinta al agua · 4 unidades</li>
<li data-result-page="2" hidden>Cinta de papel · 8 unidades</li><li data-result-page="2" hidden>Pincel plano · 7 unidades</li>
<li data-result-page="3" hidden>Carpeta de cartón · 3 unidades</li><li data-result-page="3" hidden>Plancha de grabado · 2 unidades</li></ul>
<nav aria-label="Páginas de resultados"><ul class="pagination">
<li class="pagination-previous"><button data-page-direction="-1" disabled>Anterior</button></li>
<li><button data-show-page="1" class="current" aria-current="page">1</button></li>
<li><button data-show-page="2">2</button></li><li><button data-show-page="3">3</button></li>
<li class="pagination-next"><button data-page-direction="1">Siguiente</button></li></ul></nav>
<output id="result-page" aria-live="polite">Página 1 de 3</output>""",
        """
const pages = [...document.querySelectorAll("[data-show-page]")];
const [previous, next] = document.querySelectorAll("[data-page-direction]");
let current = 1;
function show(page) {
  current = page;
  for (const button of pages) {
    const active = Number(button.dataset.showPage) === current;
    button.classList.toggle("current", active);
    if (active) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  for (const item of document.querySelectorAll("[data-result-page]")) item.hidden = Number(item.dataset.resultPage) !== current;
  previous.disabled = current === 1;
  next.disabled = current === pages.length;
  document.querySelector("#result-page").value = "Página " + current + " de " + pages.length;
}
for (const button of pages) button.addEventListener("click", () => show(Number(button.dataset.showPage)));
previous.addEventListener("click", () => show(current - 1));
next.addEventListener("click", () => show(current + 1));
"""),
    "controlled-range": Pattern(
        "Deslizador de intensidad con valor visible", "ajustes", "Control deslizante de un solo valor, manejable con teclado, con lectura actual en porcentaje.",
        FOUNDATION_PATH.format(component="slider"), "slider-handle",
        """<div class="callout range-panel"><label for="light-level">Intensidad de la luz de mesa</label>
<div class="slider"><input id="light-level" type="range" min="0" max="100" step="5" value="60"></div>
<output id="light-output" for="light-level">60 %</output></div>""",
        """
const level = document.querySelector("#light-level");
level.addEventListener("input", () => { document.querySelector("#light-output").value = level.value + " %"; });
"""),
    "segment-filter": Pattern(
        "Botones segmentados para filtrar estados", "administración", "Grupo de botones con filtro exclusivo y recuento de las filas visibles.",
        FOUNDATION_PATH.format(component="button-group"), "button-group",
        """<div class="button-group" role="group" aria-label="Filtrar por estado">
<button class="button" data-segment="all" aria-pressed="true">Todos</button>
<button class="button hollow" data-segment="draft" aria-pressed="false">Borrador</button>
<button class="button hollow" data-segment="ready" aria-pressed="false">Listo</button></div>
<ul class="no-bullet result-list" id="segment-results">
<li data-segment-item="draft"><strong>Diseño de cubierta</strong> <span class="label secondary">Borrador</span></li>
<li data-segment-item="ready"><strong>Ficha de materiales</strong> <span class="label">Listo</span></li>
<li data-segment-item="draft"><strong>Prueba de color</strong> <span class="label secondary">Borrador</span></li></ul>
<output aria-live="polite" id="segment-total">3 piezas</output>""",
        """
const segments = document.querySelectorAll("[data-segment]");
for (const segment of segments) segment.addEventListener("click", () => {
  for (const button of segments) {
    button.setAttribute("aria-pressed", String(button === segment));
    button.classList.toggle("hollow", button !== segment);
  }
  let count = 0;
  for (const item of document.querySelectorAll("[data-segment-item]")) {
    item.hidden = segment.dataset.segment !== "all" && item.dataset.segmentItem !== segment.dataset.segment;
    count += Number(!item.hidden);
  }
  document.querySelector("#segment-total").value = count + (count === 1 ? " pieza" : " piezas");
});
"""),
    "material-cards": Pattern(
        "Galería de materiales con fichas", "catálogo", "Cuadrícula de fichas de materiales con muestra visual, formato y enlace a su descripción.",
        FOUNDATION_PATH.format(component="card"), "card-section",
        """<div class="grid-x grid-margin-x small-up-1 medium-up-3">
<div class="cell"><article class="card"><div class="material-sample porcelain" aria-hidden="true"></div>
<div class="card-section"><h2>Porcelana</h2><p>Mate · 12 × 12 cm</p><a href="#porcelain-note">Ver porcelana</a></div></article></div>
<div class="cell"><article class="card"><div class="material-sample terracotta" aria-hidden="true"></div>
<div class="card-section"><h2>Terracota</h2><p>Porosa · 10 × 20 cm</p><a href="#terracotta-note">Ver terracota</a></div></article></div>
<div class="cell"><article class="card"><div class="material-sample slate" aria-hidden="true"></div>
<div class="card-section"><h2>Pizarra</h2><p>Lisa · 12 × 24 cm</p><a href="#slate-note">Ver pizarra</a></div></article></div></div>
<section class="sample-notes" aria-label="Propiedades de las muestras"><dl><dt id="porcelain-note">Porcelana</dt><dd>Imprime un dibujo fino con poca absorción.</dd>
<dt id="terracotta-note">Terracota</dt><dd>Deja un borde texturado al grabar.</dd>
<dt id="slate-note">Pizarra</dt><dd>Admite marcas claras de tiza lavable.</dd></dl></section>"""),
    "dismissible-notice": Pattern(
        "Aviso editorial que se puede cerrar", "avisos", "Aviso con botón de cierre y el contenido de la página debajo.",
        FOUNDATION_PATH.format(component="callout"), "close-button",
        """<aside class="callout notice-panel" aria-labelledby="notice-heading" data-dismissable>
<h2 id="notice-heading">Cambio de horario del taller</h2><p>El jueves se abre a las 10:30 por mantenimiento de la sala.</p>
<button class="close-button" aria-label="Cerrar aviso" type="button"><span aria-hidden="true">×</span></button></aside>
<section aria-labelledby="standard-hours"><h2 tabindex="-1" id="standard-hours">Horario habitual</h2>
<p>De lunes a viernes de 9:00 a 17:00.</p></section><output id="notice-state" aria-live="polite"></output>""",
        """
const notice = document.querySelector("[data-dismissable]");
notice.querySelector("button").addEventListener("click", () => {
  notice.hidden = true;
  document.querySelector("#standard-hours").focus();
  document.querySelector("#notice-state").value = "Aviso cerrado.";
});
"""),
    "breadcrumb-trail": Pattern(
        "Migas de pan con sección actual", "navegación", "Ruta con niveles enlazados, sección actual y entradas al contenido.",
        FOUNDATION_PATH.format(component="breadcrumbs"), 'class="breadcrumbs"',
        """<nav aria-label="Ruta de la sección" data-breadcrumb-trail><ul class="breadcrumbs">
<li><a href="#room">Taller</a></li><li><a href="#shelves">Estanterías</a></li>
<li aria-current="page">Papel y cartón</li></ul></nav>
<div class="grid-x grid-margin-x"><article class="cell medium-6 callout"><h2 id="room">Taller</h2>
<p>Consulta los espacios donde se guardan útiles y materiales.</p></article>
<article class="cell medium-6 callout"><h2 id="shelves">Estanterías</h2><p>El papel seco se guarda en el módulo azul.</p></article></div>"""),
}

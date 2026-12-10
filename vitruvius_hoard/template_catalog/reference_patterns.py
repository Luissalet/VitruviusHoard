
"""Editable adaptations of selected patterns in pinned open design references."""

from html import escape
import re

from .analysis_patterns import ANALYSIS_SCOPE, CHARTS, TABULATOR
from .audit_patterns import AUDIT_SCOPE, CARBON, PRIMER
from .control_patterns import CONTROL_SCOPE, PATTERNFLY, SHOELACE
from .field_patterns import FIELD_SCOPE, FRAMEWORK7, LEAFLET
from .file_mask_patterns import FILEPOND, IMASK, INPUT_STYLES
from .gallery_control_patterns import GALLERY_CONTROL_SCOPE, NOUI, SPLIDE
from .gallery_patterns import AUTHORED_STYLES as GALLERY_STYLES
from .gallery_patterns import GALLERY_SCOPE, NORDIC, PROFILE, SPECTRE
from .guided_choice_patterns import DRIVER, GUIDED_SCOPE, TOM
from .interaction_patterns import BLUEPRINT, CLARITY, INTERACTION_SCOPE
from .media_review_patterns import REVIEW_STYLES, TEXT_REVIEW, WAVESURFER
from .input_workbench_patterns import INPUT_WORKBENCH_SCOPE, KEYBOARD, PICKR
from .reading_patterns import MATERIAL, PURE, READING_SCOPE
from .service_patterns import FOUNDATION, GOVUK, Pattern
from .starter_controls import PICNIC, STARTER_SCOPE, UIKIT
from .timetable_patterns import FLATPICKR, TIMETABLE_SCOPE, TUFTE
from .viewport_patterns import PANZOOM, SPLIT, VIEWPORT_STYLES
from .workspace_patterns import BEER, TABLER, WORKSPACE_SCOPE


EMAIL = """
const address = document.querySelector("#notification-address");
const hint = document.querySelector("#notification-hint");
address.addEventListener("input", () => {
  const valid = address.validity.valid;
  address.setAttribute("aria-invalid", String(!valid));
  hint.textContent = valid ? "Correo válido." : "Escribe un correo completo.";
});
"""

PREFERENCES = """
const controls = [...document.querySelectorAll("input[role=switch]")];
for (const control of controls) {
  const key = "notice-preference-" + control.name;
  const stored = sessionStorage.getItem(key);
  if (stored !== null) control.checked = stored === "true";
  control.addEventListener("change", () => {
    sessionStorage.setItem(key, String(control.checked));
    document.querySelector("output").value = "Preferencias actualizadas.";
  });
}
"""

PROGRESS = """
const progress = document.querySelector("progress");
const label = document.querySelector("output");
document.querySelector("[data-complete]").addEventListener("click", (event) => {
  progress.value = Math.min(progress.value + 1, progress.max);
  label.value = progress.value + " de " + progress.max + " revisadas";
  event.currentTarget.disabled = progress.value === progress.max;
});
"""

STEP_CHANGE = """
const segments = [...document.querySelectorAll(".usa-step-indicator__segment")];
const steps = [...document.querySelectorAll("[data-step-panel]")];
let active = 0;
const update = () => {
  steps.forEach((step, index) => { step.hidden = active !== index; });
  segments.forEach((segment, index) => {
    segment.classList.toggle("usa-step-indicator__segment--complete", index < active);
    segment.classList.toggle("usa-step-indicator__segment--current", index === active);
    if (index === active) segment.setAttribute("aria-current", "step");
    else segment.removeAttribute("aria-current");
  });
  document.querySelector("[data-previous]").disabled = active === 0;
  document.querySelector("[data-next]").disabled = active === steps.length - 1;
  document.querySelector("#step-count").value = "Paso " + (active + 1) + " de " + steps.length;
};
document.querySelector("[data-previous]").addEventListener("click", () => { active -= 1; update(); });
document.querySelector("[data-next]").addEventListener("click", () => { active += 1; update(); });
update();
"""

VALIDATE_REFERENCE = """
const reference = document.querySelector("#sample-reference");
const text = document.querySelector("#reference-result");
const refresh = () => {
  const value = reference.value.toUpperCase();
  const checks = [/^[A-Z]{2}/.test(value), /[0-9]{4}$/.test(value)];
  document.querySelectorAll("[data-rule]").forEach((node, index) => {
    node.dataset.state = checks[index] ? "complete" : "pending";
    node.querySelector("span").textContent = checks[index] ? "Cumple" : "Pendiente";
  });
  const ready = /^[A-Z]{2}[0-9]{4}$/.test(value);
  reference.setAttribute("aria-invalid", String(reference.value.length > 0 && !ready));
  text.value = ready ? "La referencia tiene el formato esperado." : "";
};
reference.addEventListener("input", refresh);
refresh();
"""

FILTER_LIST = """
const query = document.querySelector("#subject-filter");
const records = [...document.querySelectorAll("[data-filter-item]")];
query.addEventListener("input", () => {
  const text = query.value.toLocaleLowerCase().trim();
  records.forEach((row) => { row.hidden = !row.textContent.toLocaleLowerCase().includes(text); });
  const count = records.filter((row) => !row.hidden).length;
  document.querySelector("output").value = count + (count === 1 ? " resultado" : " resultados");
});
"""

COPY_SAMPLE = """
document.querySelector("[data-copy]").addEventListener("click", async () => {
  const output = document.querySelector("output");
  try {
    await navigator.clipboard.writeText(document.querySelector("pre code").textContent);
    output.value = "Ejemplo copiado.";
  } catch {
    output.value = "Selecciona el texto del ejemplo para copiarlo.";
  }
});
"""

SUMI = {
    "email-validation": Pattern(
        "Campo de correo con validación", "formulario",
        "Campo de correo con aviso de formato que se actualiza al escribir.",
        "docs.html#forms", 'aria-invalid="true"',
        """<form data-starter-demo><label for="notification-address">Correo de avisos</label>
<input id="notification-address" name="email" type="email" value="taller" required aria-invalid="true" aria-describedby="notification-hint">
<small id="notification-hint" aria-live="polite">Escribe un correo completo.</small>
<div><button type="submit">Revisar correo</button></div><output aria-live="polite"></output></form>""", EMAIL),
    "notification-switches": Pattern(
        "Interruptores de avisos", "ajustes", "Dos interruptores para elegir avisos de actividad y recordatorios.",
        "docs.html#forms", 'role="switch"',
        """<section aria-label="Preferencias de avisos">
<label><input name="activity" type="checkbox" role="switch" checked> Cambios de actividad</label>
<label><input name="reminders" type="checkbox" role="switch"> Recordatorios de revisión</label>
<output aria-live="polite"></output></section>""", PREFERENCES),
    "reference-disclosures": Pattern(
        "Preguntas frecuentes desplegables", "ayuda", "Acordeones nativos para consultar instrucciones sin salir de la página.",
        "docs.html#disclosure", "<details",
        """<details><summary>¿Cómo reservo una mesa?</summary><p>Elige tu turno en el calendario del taller.</p></details>
<details><summary>¿Qué material puedo usar?</summary><p>Consulta las fichas y recoge las piezas del inventario.</p></details>
<details><summary>¿Dónde anoto una incidencia?</summary><p>Indica la pieza y qué ocurrió en el cuaderno de turno.</p></details>"""),
    "revision-progress": Pattern(
        "Progreso de revisión", "seguimiento", "Barra de progreso que avanza al registrar una revisión.",
        "docs.html#feedback", "<progress",
        """<div class="stack"><label for="review-progress">Fichas revisadas</label>
<progress id="review-progress" value="2" max="5"></progress>
<output aria-live="polite" for="review-progress">2 de 5 revisadas</output>
<div><button type="button" data-complete>Registrar revisión</button></div></div>""", PROGRESS),
    "equipment-table": Pattern(
        "Tabla de material de préstamo", "tabla", "Inventario compacto con cabeceras, estado y plazas disponibles.",
        "docs.html#tables", 'class="striped"',
        """<div class="ref-overflow"><table class="striped"><caption>Inventario de préstamo</caption>
<thead><tr><th scope="col">Material</th><th scope="col">Estado</th><th scope="col">Unidades</th></tr></thead>
<tbody><tr><th scope="row">Prensa</th><td>Disponible</td><td>2</td></tr>
<tr><th scope="row">Marco</th><td>En revisión</td><td>1</td></tr>
<tr><th scope="row">Rodillo</th><td>Disponible</td><td>5</td></tr></tbody></table></div>"""),
    "course-cards": Pattern(
        "Tarjetas de cursos con horario", "educación", "Dos fichas de taller con formato, horario y plazas.",
        "docs.html#cards", "<article>",
        """<div class="grid"><article><header><h2>Encuadernación</h2></header>
<p>Prepara una cubierta de cartón y cose un cuaderno breve.</p><footer>Martes, 17:00 · 8 plazas</footer></article>
<article><header><h2>Grabado en linóleo</h2></header><p>Transfiere un dibujo y prepara la primera prueba.</p>
<footer>Jueves, 17:00 · 6 plazas</footer></article></div>"""),
}

SIMPLE = {
    "reading-aside": Pattern(
        "Artículo con nota lateral", "editorial", "Bloque de lectura con una nota complementaria y jerarquía tipográfica.",
        "index.html#text__asides", "<aside>",
        """<article><aside aria-label="Nota de conservación"><p>Guarda las muestras en una carpeta sin luz directa.</p></aside>
<h2>Preparación del papel</h2><p>Revisa la dirección de la fibra antes de doblar. Haz una marca discreta en el reverso.</p>
<p>Conserva las pruebas en el orden en que salen del rodillo y apunta la cantidad de tinta de cada tirada.</p></article>"""),
    "copyable-code": Pattern(
        "Ejemplo de código para copiar", "documentación", "Banda de documentación con un comando y botón para copiar.",
        "index.html#text__code", "<pre>",
        """<p>Consulta el inventario de una estación de ejemplo.</p>
<pre><code>curl https://example.test/stations/norte</code></pre>
<button type="button" data-copy>Copiar ejemplo</button><output aria-live="polite"></output>""", COPY_SAMPLE),
    "consumption-meter": Pattern(
        "Medidor de consumo", "indicadores", "Medidor nativo con valores mínimo, máximo y zona óptima.",
        "index.html#embedded__meter", "<meter",
        """<figure><label for="litres">Consumo de la última jornada</label>
<meter id="litres" min="0" max="100" low="45" high="75" optimum="20" value="38">38 de 100</meter>
<figcaption>38 litros de la capacidad de referencia de 100 litros.</figcaption></figure>"""),
    "schedule-caption": Pattern(
        "Tabla de horarios con pie", "calendario", "Horario semanal con leyenda y encabezados por fila y columna.",
        "index.html#text__tables", "<caption",
        """<figure><div class="ref-overflow"><table><caption>Turnos de sala</caption><thead>
<tr><th scope="col">Día</th><th scope="col">Apertura</th><th scope="col">Último turno</th></tr></thead>
<tbody><tr><th scope="row">Martes</th><td>09:00</td><td>17:30</td></tr>
<tr><th scope="row">Jueves</th><td>10:00</td><td>18:30</td></tr></tbody>
</table></div><figcaption>Horarios de un centro de ejemplo.</figcaption></figure>"""),
}

USWDS = {
    "request-steps": Pattern(
        "Indicador de pasos de solicitud", "formularios", "Avance y retroceso entre los pasos de una solicitud de ejemplo.",
        "packages/usa-step-indicator/src/usa-step-indicator.twig", "usa-step-indicator__segments",
        """<div class="usa-step-indicator" aria-label="Progreso de la solicitud">
<ol class="usa-step-indicator__segments"><li class="usa-step-indicator__segment"><span class="usa-step-indicator__segment-label">Material</span></li>
<li class="usa-step-indicator__segment"><span class="usa-step-indicator__segment-label">Turno</span></li>
<li class="usa-step-indicator__segment"><span class="usa-step-indicator__segment-label">Revisión</span></li></ol></div>
<output id="step-count" aria-live="polite"></output>
<section data-step-panel="material"><h2>Material</h2><p>Elige las piezas que necesitas para el taller.</p></section>
<section data-step-panel="turno" hidden><h2>Turno</h2><p>Revisa el tiempo de uso reservado.</p></section>
<section data-step-panel="revision" hidden><h2>Revisión</h2><p>Comprueba el material seleccionado antes de solicitarlo.</p></section>
<div class="ref-actions"><button class="usa-button" data-previous type="button">Anterior</button>
<button class="usa-button" data-next type="button">Siguiente</button></div>""", STEP_CHANGE),
    "process-list": Pattern(
        "Guía de un trámite", "documentación", "Lista ordenada con los pasos de un procedimiento de préstamo.",
        "packages/usa-process-list/src/usa-process-list.twig", "usa-process-list__item",
        """<ol class="usa-process-list">
<li class="usa-process-list__item"><h2 class="usa-process-list__heading">Preparar la ficha</h2><p>Indica el número de inventario de cada pieza.</p></li>
<li class="usa-process-list__item"><h2 class="usa-process-list__heading">Reservar el turno</h2><p>Escoge la fecha y comprueba la duración.</p></li>
<li class="usa-process-list__item"><h2 class="usa-process-list__heading">Devolver el material</h2><p>Revisa las piezas con la persona de guardia.</p></li>
</ol>"""),
    "reference-checklist": Pattern(
        "Campo con lista de validación", "formularios", "Validación visible de una referencia con dos letras y cuatro cifras.",
        "packages/usa-validation/src/usa-validation.twig", "usa-checklist__item",
        """<form class="usa-form" data-starter-demo>
<label for="sample-reference" class="usa-label">Referencia de material</label>
<input id="sample-reference" class="usa-input" name="reference" aria-describedby="reference-rules" pattern="[A-Za-z]{2}[0-9]{4}" required>
<ul class="usa-checklist" id="reference-rules">
<li class="usa-checklist__item" data-rule>Empieza por dos letras. <span>Pendiente</span></li>
<li class="usa-checklist__item" data-rule>Termina en cuatro cifras. <span>Pendiente</span></li>
</ul><output id="reference-result" aria-live="polite"></output>
<button type="submit" class="usa-button">Revisar referencia</button><output aria-live="polite"></output></form>""", VALIDATE_REFERENCE),
    "request-summary": Pattern(
        "Resumen antes de solicitar", "formularios", "Recuadro de requisitos para revisar una solicitud de material.",
        "packages/usa-summary-box/src/usa-summary-box.twig", "usa-summary-box__body",
        """<div class="usa-summary-box" role="region" aria-labelledby="requirements-title"><div class="usa-summary-box__body">
<h2 class="usa-summary-box__heading" id="requirements-title">Prepara la solicitud</h2>
<div class="usa-summary-box__text"><ul class="usa-list"><li>Número de inventario de la pieza.</li>
<li>Fecha y duración de uso.</li><li>Persona responsable de la devolución.</li></ul></div></div></div>"""),
    "filterable-collection": Pattern(
        "Lista de documentos con filtro", "documentación", "Colección de fichas de consulta con búsqueda inmediata.",
        "packages/usa-collection/src/usa-collection.twig", "usa-collection__item",
        """<label class="usa-label" for="subject-filter">Filtrar documentos</label>
<input id="subject-filter" class="usa-input" type="text" inputmode="search" role="searchbox" data-filter-list>
<output aria-live="polite">3 resultados</output><ul class="usa-collection">
<li class="usa-collection__item" data-filter-item><div class="usa-collection__body"><h2 class="usa-collection__heading">Guía de montaje</h2><p class="usa-collection__description">Secuencia para preparar un panel.</p></div></li>
<li class="usa-collection__item" data-filter-item><div class="usa-collection__body"><h2 class="usa-collection__heading">Ficha de tintas</h2><p class="usa-collection__description">Datos para una tirada corta.</p></div></li>
<li class="usa-collection__item" data-filter-item><div class="usa-collection__body"><h2 class="usa-collection__heading">Manual de almacén</h2><p class="usa-collection__description">Ubicación y devolución de piezas.</p></div></li>
</ul>""", FILTER_LIST),
    "amount-prefix": Pattern(
        "Campo de importe con unidad", "finanzas", "Campo numérico con prefijo de moneda y etiqueta de ayuda.",
        "packages/usa-input-prefix-suffix/src/usa-input-prefix.twig", "usa-input-prefix",
        """<form class="usa-form" data-starter-demo><label class="usa-label" for="budget-amount">Presupuesto en euros</label>
<div class="usa-input-group"><div class="usa-input-prefix" aria-hidden="true">€</div>
<input class="usa-input" id="budget-amount" name="budget" type="number" min="0" step="0.01" value="24" required aria-describedby="budget-hint">
</div><small id="budget-hint">Importe previsto para materiales de muestra.</small>
<div><button type="submit" class="usa-button">Revisar presupuesto</button></div><output aria-live="polite"></output></form>"""),
}

PATTERNS = {
    "sumi-css": SUMI, "simple-css": SIMPLE, "uswds": USWDS,
    "govuk-frontend": GOVUK, "foundation-sites": FOUNDATION,
    "tabler": TABLER, "beercss": BEER,
    "spectre": SPECTRE, "nordic-store": NORDIC, "toolbox-profile": PROFILE,
    "pure-layouts": PURE, "materialize-css": MATERIAL,
    "shoelace": SHOELACE, "patternfly": PATTERNFLY,
    "carbon": CARBON, "primer": PRIMER,
    "clarity": CLARITY, "blueprint": BLUEPRINT,
    "uikit": UIKIT, "picnic": PICNIC,
    "framework7": FRAMEWORK7, "leaflet": LEAFLET,
    "charts-css": CHARTS, "tabulator": TABULATOR,
    "flatpickr": FLATPICKR, "tufte-css": TUFTE,
    "nouislider": NOUI, "splide": SPLIDE,
    "pickr": PICKR, "simple-keyboard": KEYBOARD,
    "driver-js": DRIVER, "tom-select": TOM,
    "filepond": FILEPOND, "imask": IMASK,
    "panzoom": PANZOOM, "split-js": SPLIT,
    "wavesurfer": WAVESURFER, "jsdiff": TEXT_REVIEW,
}
STYLESHEET = {
    "sumi-css": "sumi.min.css", "simple-css": "simple.min.css", "uswds": "uswds.min.css",
    "govuk-frontend": "govuk-frontend.min.css", "foundation-sites": "foundation.min.css",
    "tabler": "tabler.min.css", "beercss": "beer.min.css",
    "spectre": "spectre.min.css", "nordic-store": "nordic.css", "toolbox-profile": "profile.css",
    "pure-layouts": "pure.min.css", "materialize-css": "materialize.min.css",
    "shoelace": "shoelace-light.css", "patternfly": "patternfly.min.css",
    "carbon": "carbon.min.css", "primer": "primer.css",
    "clarity": "clr-ui.min.css", "blueprint": "blueprint.css",
    "uikit": "uikit.min.css", "picnic": "picnic.min.css",
    "framework7": "framework7.min.css", "leaflet": "leaflet.css",
    "charts-css": "charts.min.css", "tabulator": "tabulator.min.css",
    "flatpickr": "flatpickr.min.css", "tufte-css": "tufte.min.css",
    "nouislider": "nouislider.min.css", "splide": "splide.min.css",
    "pickr": "classic.min.css", "simple-keyboard": "index.css",
    "driver-js": "driver.css", "tom-select": "tom-select.default.min.css",
    "filepond": "filepond.min.css", "imask": "masked-fields.css",
    "panzoom": "editable-viewport.css", "split-js": "editable-viewport.css",
    "wavesurfer": "media-review.css", "jsdiff": "media-review.css",
}
AUTHORED_STYLES = {**GALLERY_STYLES, "imask": INPUT_STYLES,
                   "panzoom": VIEWPORT_STYLES, "split-js": VIEWPORT_STYLES,
                   "wavesurfer": REVIEW_STYLES, "jsdiff": REVIEW_STYLES}
SCOPE = """
<style>
body.reference-pattern{grid-template-columns:1fr;margin:0;}
body.reference-pattern>main{grid-column:1;width:min(calc(100% - 2rem),58rem);min-inline-size:0;
padding:clamp(1.25rem,5vw,3rem) 0;margin-inline:auto;}
.reference-pattern main *{box-sizing:border-box;}
.reference-pattern h1{font-size:clamp(1.85rem,5vw,3.2rem);line-height:1.15;max-width:22ch;margin:0 0 1.4rem;}
.reference-pattern h2{font-size:1.25rem;line-height:1.28;}
.reference-pattern p{max-width:62ch;}
.reference-pattern :is(button,input:not([type=checkbox]),summary){min-block-size:44px;}
.reference-pattern input[role=switch]{min-block-size:1.3rem;}
.reference-pattern label:has(input[role=switch]){min-block-size:44px;display:flex;align-items:center;gap:.65rem;}
.reference-pattern form{max-width:32rem;}
.reference-pattern :is(figure,article,aside){max-width:100%;}
.reference-pattern .ref-overflow{overflow:auto;}
.reference-pattern pre{max-width:100%;white-space:pre-wrap;overflow-wrap:anywhere;}
.reference-pattern :is(input,textarea,select){max-width:100%;}
.reference-pattern output{display:block;margin-block:.6rem;}
.reference-pattern .ref-actions{display:flex;flex-wrap:wrap;gap:.65rem;}
.reference-pattern [hidden]{display:none!important;}
</style>
"""
USWDS_SCOPE = """
<style>
body.reference-uswds{background:var(--vt-bg,#f0f3f5);color:var(--vt-fg,#1c3038);
font-family:var(--vt-body,"Segoe UI",sans-serif);}
.reference-uswds :is(h1,h2,.usa-label){color:inherit;}
.reference-uswds .usa-input{background:var(--vt-panel,#f7f9fa);color:inherit;border-color:var(--vt-muted,#475e66);}
.reference-uswds .usa-button{background:var(--vt-primary,#275666);color:var(--vt-on-primary,#f0f7f8);}
.reference-uswds .usa-button:disabled{background:var(--vt-panel,#e1edf0);color:var(--vt-muted,#475e66);}
.reference-uswds .usa-summary-box{background:var(--vt-panel,#e1edf0);border-color:var(--vt-muted,#4b6873);}
.reference-uswds .usa-step-indicator{background:transparent;}
.reference-uswds .usa-step-indicator__segment--current:after{background-color:var(--vt-primary,#275666);}
.reference-uswds .usa-step-indicator__segment-label{color:inherit;}
.reference-uswds .usa-step-indicator__segments{margin-bottom:1rem;}
.reference-uswds .usa-checklist__item::before{display:none;}
.reference-uswds .usa-checklist__item span{font-weight:600;}
.reference-uswds .usa-input-prefix{color:var(--vt-fg,#1c3038);background:var(--vt-panel,#f7f9fa);}
.reference-uswds .usa-collection__description{color:inherit;}
.reference-uswds .usa-collection__heading{margin-block:0 .4rem;}
.reference-uswds .usa-collection__item{padding-block:.8rem;margin-block:0;}
.reference-uswds :is(.usa-summary-box,.usa-step-indicator,.usa-form){border-radius:var(--vt-radius,6px);}
</style>
"""


GOVUK_SCOPE = """
<style>
body.reference-govuk-frontend{background:var(--vt-bg,#edf4f2);color:var(--vt-fg,#242f2c);font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-govuk-frontend :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);}
.reference-govuk-frontend :is(.govuk-label,.govuk-hint,.govuk-input,.govuk-button,.govuk-summary-list,.govuk-tag,.govuk-fieldset__legend){font-family:inherit;}
.reference-govuk-frontend :is(h1,h2,.govuk-label,.govuk-hint,.govuk-fieldset__legend,.govuk-error-summary,
.govuk-summary-list,.govuk-task-list__name-and-hint){color:inherit;}
.reference-govuk-frontend :is(.govuk-input,.govuk-textarea,.govuk-file-upload){
background:var(--vt-panel,#fafdfc);color:inherit;border-color:var(--vt-muted,#51615b);border-radius:var(--vt-radius,4px);}
.reference-govuk-frontend :is(.govuk-input,.govuk-textarea):focus{outline:2px solid currentColor;outline-offset:3px;box-shadow:none;}
.reference-govuk-frontend .govuk-button{background:var(--vt-primary,#14604d);color:var(--vt-on-primary,#f5fcf9);
border-radius:var(--vt-radius,4px);box-shadow:none;margin-block:.5rem;}
.reference-govuk-frontend .govuk-error-summary{background:var(--vt-panel,#fffbfa);border-radius:var(--vt-radius,4px);}
.reference-govuk-frontend :is(.govuk-link,.govuk-error-summary__list a){color:var(--vt-fg,#193c35);text-decoration:underline;}
.reference-govuk-frontend .govuk-link{padding-inline:.25rem;}
.reference-govuk-frontend .govuk-tag{background:var(--vt-soft,#dcefe5);color:var(--vt-fg,#174c3e);}
.reference-govuk-frontend .govuk-tag--grey{background:var(--vt-panel,#e8edeb);}
.reference-govuk-frontend .govuk-task-list__item{color:inherit;position:relative;padding-inline:.5rem;}
.reference-govuk-frontend .govuk-task-list label{display:flex;align-items:center;gap:.55rem;min-height:44px;}
.reference-govuk-frontend .govuk-date-input__item{margin-right:.65rem;}
.reference-govuk-frontend .govuk-file-upload{width:100%;padding:.4rem;border:1px solid;}
.reference-govuk-frontend .govuk-file-upload::file-selector-button{color:inherit;font:inherit;background:var(--vt-soft,#e9efe9);border:0;padding:.4rem;}
.reference-govuk-frontend #file-list{overflow-wrap:anywhere;}
</style>
"""

FOUNDATION_SCOPE = """
<style>
body.reference-foundation-sites{background:var(--vt-bg,#eaf2f4);color:var(--vt-fg,#213239);font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-foundation-sites :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);}
.reference-foundation-sites :is(.breadcrumbs,.label,.button){font-family:inherit;}
.reference-foundation-sites :is(h1,h2,label,.breadcrumbs li,.breadcrumbs a){color:inherit;}
.reference-foundation-sites :is(.card,.callout){background:var(--vt-panel,#f5fafb);color:inherit;
border-color:var(--vt-line,#c8caba);border-radius:var(--vt-radius,6px);}
.reference-foundation-sites .range-panel{max-width:28rem;padding:1.5rem;}
.reference-foundation-sites .range-panel .slider{margin:0;height:auto;background:none;}
.reference-foundation-sites .range-panel label{font-size:1.15rem;}
.reference-foundation-sites .range-panel output{font-size:1.35rem;}
.reference-foundation-sites input[type=range]{width:100%;accent-color:var(--vt-primary,#30634c);}
.reference-foundation-sites :is(.button,.pagination .current,.label){
background:var(--vt-primary,#2b624f);color:var(--vt-on-primary,#f5fcf9);border-radius:var(--vt-radius,4px);}
.reference-foundation-sites .button.hollow{background:transparent;color:inherit;border-color:var(--vt-muted,#596952);}
.reference-foundation-sites .label.secondary{background:var(--vt-soft,#e3e6db);color:inherit;}
.reference-foundation-sites .button-group{flex-wrap:wrap;gap:.35rem;}
.reference-foundation-sites .pagination{display:flex;flex-wrap:wrap;align-items:center;gap:.25rem;}
.reference-foundation-sites .pagination li{display:block;color:inherit;}
.reference-foundation-sites .pagination button{min-width:44px;padding:.35rem;}
.reference-foundation-sites .result-list li{padding:.75rem 0;border-bottom:1px solid var(--vt-line,#c8caba);}
.reference-foundation-sites .result-list .label{margin-inline-start:.35rem;}
.reference-foundation-sites .notice-panel{max-width:42rem;padding-inline-end:3.7rem;}
.reference-foundation-sites .close-button{color:inherit;min-width:44px;top:.35rem;right:.4rem;}
.reference-foundation-sites :is(a,button):focus-visible{outline:2px solid currentColor;outline-offset:3px;}
.reference-foundation-sites a{display:inline-flex;align-items:center;min-height:44px;text-decoration:underline;color:inherit;}
.reference-foundation-sites .material-sample{height:clamp(7rem,20vw,13rem);}
.reference-foundation-sites .porcelain{background:linear-gradient(142deg,#c8bd9e,#f8edd6 57%,#d9c6a9 58%,#e8dbc4);}
.reference-foundation-sites .terracotta{background:radial-gradient(ellipse at 38% 30%,#d29274,#b96e54 60%,#9f5739);}
.reference-foundation-sites .slate{background:linear-gradient(155deg,#606c70,#2b343a 61%,#49565a 62%,#252f34);}
.reference-foundation-sites .sample-notes{margin-top:1.75rem;}
</style>
"""

FAMILY_SCOPE = {"uswds": USWDS_SCOPE, "govuk-frontend": GOVUK_SCOPE, "foundation-sites": FOUNDATION_SCOPE,
                "shoelace": CONTROL_SCOPE, "patternfly": CONTROL_SCOPE, "carbon": AUDIT_SCOPE, "primer": AUDIT_SCOPE,
                "clarity": INTERACTION_SCOPE, "blueprint": INTERACTION_SCOPE, "uikit": STARTER_SCOPE, "picnic": STARTER_SCOPE,
                "framework7": FIELD_SCOPE, "leaflet": FIELD_SCOPE,
                "charts-css": ANALYSIS_SCOPE, "tabulator": ANALYSIS_SCOPE,
                "flatpickr": TIMETABLE_SCOPE, "tufte-css": TIMETABLE_SCOPE,
                "nouislider": GALLERY_CONTROL_SCOPE, "splide": GALLERY_CONTROL_SCOPE,
                "pickr": INPUT_WORKBENCH_SCOPE, "simple-keyboard": INPUT_WORKBENCH_SCOPE,
                "driver-js": GUIDED_SCOPE, "tom-select": GUIDED_SCOPE,
                "filepond": f"<style>{INPUT_STYLES}</style>",
                **WORKSPACE_SCOPE, **GALLERY_SCOPE, **READING_SCOPE}


def example_path(id):
    return f"patterns/{id}/index.html"


def example(id, filename):
    return PATTERNS[id][filename.split("/")[1]]


def build(id, pattern, read):
    upstream = read(pattern.upstream.split("#")[0])
    if not upstream or pattern.marker not in upstream:
        raise ValueError(f"No se encontró el patrón base de {pattern.name}.")
    extra = FAMILY_SCOPE.get(id, "")
    runtime = f'<script src="{escape(pattern.script_file)}"></script>' if pattern.script_file else ""
    script = f"<script>{pattern.script}</script>" if pattern.script else ""
    return (f'<html lang="es"><head><title>{escape(pattern.name)}</title>'
            f'<link rel="stylesheet" href="{STYLESHEET[id]}">{SCOPE}{extra}</head>'
            f'<body class="reference-pattern reference-{id}"><main><h1>{escape(pattern.name)}</h1>'
            f"{pattern.markup}</main>{runtime}{script}</body></html>")


def css_only(source, standalone=False):
    source = re.sub(r"@font-face\s*\{[^}]*\}", "", source, flags=re.I)
    if not standalone:
        return re.sub(r"url\(\s*(?:[\"'])?[^)]*\.\.[^)]*\)", 'url("")', source)
    source = re.sub(r"@import\s+[^;]+;", "", source, flags=re.I)
    return re.sub(r"url\(\s*([^\"')]+|\"[^\"]*\"|'[^']*')\s*\)",
                  lambda match: match[0] if match[1].lstrip("\"'").lower().startswith("data:") else "none",
                  source, flags=re.I)

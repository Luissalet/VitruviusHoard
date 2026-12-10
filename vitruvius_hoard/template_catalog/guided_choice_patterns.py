"""Editable tours and choice patterns adapted from pinned examples."""

from .service_patterns import Pattern


DRIVER = {
    "guided-workspace-tour": Pattern(
        "Visita guiada por controles", "onboarding",
        "Página con un recorrido de tres pasos que resalta los controles del espacio de una exposición.",
        "apps/playground/src/examples/tour.ts", "steps: basicTourSteps",
        """<section id="tour-workspace" data-guided-workspace-tour>
<header class="choice-intro">
<h2>Preparar la exposición</h2><p>Revisa las salas antes de abrirlas al público.</p>
<button id="tour-start" type="button" aria-controls="tour-guide" aria-expanded="false">Iniciar visita guiada</button>
</header>
<div class="tour-layout"><dl class="tour-stations">
<div id="tour-rooms"><dt>Salas</dt><dd>Dos espacios con acceso a nivel de calle.</dd></div>
<div id="tour-pieces"><dt>Piezas</dt><dd>Ocho obras listas para colocar.</dd></div>
<div id="tour-access"><dt>Accesos</dt><dd>Entrada lateral abierta de 10 a 14 h.</dd></div>
</dl>
<aside id="tour-guide" class="driver-popover" aria-labelledby="tour-guide-title" hidden>
<p id="tour-step">Paso 1 de 3</p><h2 id="tour-guide-title" tabindex="-1">Comprueba las salas</h2>
<p id="tour-detail">Empieza por comprobar el acceso a pie de calle.</p>
<div class="ref-actions">
<button id="tour-previous" type="button" class="choice-secondary" disabled>Anterior</button>
<button id="tour-next" type="button">Siguiente</button>
<button id="tour-close" type="button" class="choice-secondary">Cerrar</button>
</div></aside></div></section>""",
        """
const start = document.querySelector("#tour-start");
const guide = document.querySelector("#tour-guide");
const title = document.querySelector("#tour-guide-title");
const detail = document.querySelector("#tour-detail");
const progress = document.querySelector("#tour-step");
const previous = document.querySelector("#tour-previous");
const next = document.querySelector("#tour-next");
const close = document.querySelector("#tour-close");
const steps = [
  ["tour-rooms", "Comprueba las salas", "Empieza por comprobar el acceso a pie de calle."],
  ["tour-pieces", "Prepara las piezas", "Deja un hueco libre junto a la entrada para descargar las obras."],
  ["tour-access", "Abre el acceso", "Comprueba el horario de entrada antes de abrir las puertas."]
];
let index = 0;
function showStep(position) {
  index = position;
  for (const [id] of steps) document.getElementById(id).removeAttribute("data-tour-active");
  const [id, label, description] = steps[index];
  document.getElementById(id).setAttribute("data-tour-active", "");
  progress.textContent = "Paso " + (index + 1) + " de " + steps.length;
  title.textContent = label;
  detail.textContent = description;
  previous.disabled = index === 0;
  next.textContent = index === steps.length - 1 ? "Finalizar" : "Siguiente";
  title.focus();
}
function closeTour() {
  document.getElementById(steps[index][0]).removeAttribute("data-tour-active");
  guide.hidden = true;
  start.setAttribute("aria-expanded", "false");
  start.focus();
}
start.addEventListener("click", () => {
  guide.hidden = false;
  start.setAttribute("aria-expanded", "true");
  showStep(0);
});
previous.addEventListener("click", () => showStep(index - 1));
next.addEventListener("click", () => index === steps.length - 1 ? closeTour() : showStep(index + 1));
close.addEventListener("click", closeTour);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !guide.hidden) closeTour();
});
""", kind="page"),
    "field-spotlight": Pattern(
        "Campo resaltado con ayuda", "formulario",
        "Bloque que resalta y enfoca un campo concreto al abrir sus instrucciones. Escape cierra la ayuda.",
        "apps/playground/src/examples/highlight.ts", ".highlight({",
        """<section class="choice-card" id="spotlight-card" data-field-spotlight>
<h2>Registro de sala</h2><p>Apunta el código que figura en la hoja de montaje.</p>
<div id="spotlight-target" class="spotlight-target">
<label for="spotlight-code">Código de sala</label>
<input id="spotlight-code" type="text" value="AZ-04" maxlength="12" autocomplete="off">
<p id="spotlight-hint" hidden>Usa dos letras, un guion y el número que figura en la puerta.</p>
</div>
<button id="spotlight-toggle" type="button" aria-expanded="false" aria-controls="spotlight-hint">Ver dónde se indica el código</button>
</section>""",
        """
const toggle = document.querySelector("#spotlight-toggle");
const target = document.querySelector("#spotlight-target");
const field = document.querySelector("#spotlight-code");
const hint = document.querySelector("#spotlight-hint");
function setHelp(open) {
  hint.hidden = !open;
  target.toggleAttribute("data-tour-active", open);
  toggle.setAttribute("aria-expanded", String(open));
  toggle.textContent = open ? "Cerrar ayuda" : "Ver dónde se indica el código";
  if (open) {
    field.setAttribute("aria-describedby", hint.id);
    field.focus();
  } else {
    field.removeAttribute("aria-describedby");
    toggle.focus();
  }
}
toggle.addEventListener("click", () => setHelp(hint.hidden));
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !hint.hidden) setHelp(false);
});
"""),
}


TOM = {
    "grouped-search": Pattern(
        "Selector de grupos con búsqueda", "formulario",
        "Bloque para buscar opciones agrupadas sin distinguir tildes y elegir un destino.",
        "src/tom-select.ts", "'optgroup_header'",
        """<section id="choice-search-card" class="choice-card" data-grouped-option-search>
<h2>Enviar a un taller</h2><p>Busca un espacio o elige uno de la lista.</p>
<label for="choice-search">Buscar taller</label>
<input id="choice-search" type="search" autocomplete="off" placeholder="Ej. cerámica" aria-controls="workshop-groups">
<output id="choice-results" class="choice-caption" aria-live="polite">6 talleres disponibles</output>
<div id="workshop-groups" class="choice-list ts-dropdown">
<fieldset id="workshop-materials"><legend class="optgroup-header">Materiales</legend>
<button id="workshop-ceramics" class="option choice-secondary" type="button" data-selectable aria-pressed="false">Cerámica</button>
<button id="workshop-textiles" class="option choice-secondary" type="button" data-selectable aria-pressed="false">Textil</button>
<button id="workshop-metal" class="option choice-secondary" type="button" data-selectable aria-pressed="false">Metal</button></fieldset>
<fieldset id="workshop-media"><legend class="optgroup-header">Medios</legend>
<button id="workshop-prints" class="option choice-secondary" type="button" data-selectable aria-pressed="false">Grabado</button>
<button id="workshop-audio" class="option choice-secondary" type="button" data-selectable aria-pressed="false">Sonido</button>
<button id="workshop-photo" class="option choice-secondary" type="button" data-selectable aria-pressed="false">Fotografía</button></fieldset>
</div>
<output id="workshop-selection" aria-live="polite">Selecciona un taller para indicar el destino.</output>
</section>""",
        r"""
const search = document.querySelector("#choice-search");
const groups = [...document.querySelectorAll("#workshop-groups fieldset")];
const status = document.querySelector("#choice-results");
const selection = document.querySelector("#workshop-selection");
const options = [...document.querySelectorAll("#workshop-groups button")];
const fold = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
search.addEventListener("input", () => {
  const query = fold(search.value);
  let total = 0;
  for (const group of groups) {
    let count = 0;
    for (const option of group.querySelectorAll("button")) {
      option.hidden = !fold(option.textContent).includes(query);
      if (!option.hidden) count++;
    }
    group.hidden = count === 0;
    total += count;
  }
  status.value = total === 1 ? "1 taller disponible" : total + " talleres disponibles";
});
for (const option of options) {
  option.addEventListener("click", () => {
    for (const other of options) other.setAttribute("aria-pressed", String(other === option));
    selection.value = "Destino: " + option.textContent;
  });
}
"""),
    "limited-multiselect": Pattern(
        "Selección múltiple con límite", "reserva",
        "Página para elegir hasta tres actividades. El cupo restante se actualiza al seleccionar o retirar una opción.",
        "src/defaults.ts", "maxItems:",
        """<section id="choice-limit-card" data-limited-option-selection>
<header class="choice-intro"><h2>Tu jornada de talleres</h2>
<p id="choice-limit-hint">Combina hasta tres sesiones. Puedes quitar una para recuperar su plaza.</p>
<output id="choice-limit-status" aria-live="polite">0 de 3 sesiones · 3 plazas libres</output>
</header>
<div id="session-groups" class="choice-list" aria-describedby="choice-limit-hint">
<fieldset id="session-morning"><legend class="optgroup-header">Por la mañana</legend>
<label id="session-inks"><input type="checkbox" name="session" value="inks"><span><strong>Mezcla de tintas</strong><small>10:00 · 45 min</small></span></label>
<label id="session-binding"><input type="checkbox" name="session" value="binding"><span><strong>Encuadernación</strong><small>10:30 · 60 min</small></span></label>
<label id="session-prints"><input type="checkbox" name="session" value="prints"><span><strong>Estampación manual</strong><small>11:45 · 45 min</small></span></label>
</fieldset>
<fieldset id="session-afternoon"><legend class="optgroup-header">Por la tarde</legend>
<label id="session-clay"><input type="checkbox" name="session" value="clay"><span><strong>Modelado en arcilla</strong><small>15:00 · 75 min</small></span></label>
<label id="session-weave"><input type="checkbox" name="session" value="weave"><span><strong>Trama y color</strong><small>16:15 · 45 min</small></span></label>
<label id="session-paper"><input type="checkbox" name="session" value="paper"><span><strong>Papel reciclado</strong><small>17:30 · 60 min</small></span></label>
</fieldset></div></section>""",
        """
const choices = [...document.querySelectorAll("input[name=session]")];
const status = document.querySelector("#choice-limit-status");
const limit = 3;
function updateLimit() {
  const count = choices.filter((choice) => choice.checked).length;
  const free = limit - count;
  for (const choice of choices) choice.disabled = free === 0 && !choice.checked;
  status.value = count + " de " + limit + " sesiones · " + (free === 1 ? "1 plaza libre" : free + " plazas libres");
}
for (const choice of choices) choice.addEventListener("change", updateLimit);
updateLimit();
""", kind="page"),
}


GUIDED_SCOPE = """
<style>
html:has(body:is(.reference-driver-js,.reference-tom-select)){background:var(--vt-bg,#eef2f6);}
body:is(.reference-driver-js,.reference-tom-select){background:var(--vt-bg,#eef2f6);color:var(--vt-fg,#162f39);
font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);}
:is(.reference-driver-js,.reference-tom-select) :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);color:inherit;}
:is(.reference-driver-js,.reference-tom-select) h1{max-width:26ch;margin-bottom:1.5rem;}
:is(.reference-driver-js,.reference-tom-select) h2{margin:0 0 .5rem;}
:is(.reference-driver-js,.reference-tom-select) p{margin:0 0 1rem;}
:is(.choice-card,.choice-intro,.tour-stations>div,.choice-list fieldset){
background:var(--vt-panel,#f8fafc);border:1px solid var(--vt-line,#a6b8bf);border-radius:var(--vt-radius,12px);padding:1rem;}
.choice-card{max-width:38rem;padding:clamp(1rem,4vw,2rem);}
.choice-intro{margin-bottom:1.5rem;padding:clamp(1rem,4vw,2rem);border-top:4px solid var(--vt-primary,#20635f);}
:is(.reference-driver-js,.reference-tom-select) :is(button,input){font:inherit;}
:is(.reference-driver-js,.reference-tom-select) button{padding:.5rem 1rem;border:1px solid var(--vt-primary,#20635f);
border-radius:var(--vt-radius,8px);background:var(--vt-primary,#20635f);color:var(--vt-on-primary,#f0faf8);cursor:pointer;}
:is(.reference-driver-js,.reference-tom-select) button.choice-secondary{background:transparent;color:inherit;}
:is(.reference-driver-js,.reference-tom-select) button:disabled{opacity:.55;cursor:default;}
:is(.reference-driver-js,.reference-tom-select) :is(button,input,[tabindex]):focus-visible{
outline:2px solid var(--vt-primary,#20635f);outline-offset:3px;}
:is(.reference-driver-js,.reference-tom-select) input:is([type=text],[type=search]){
display:block;width:100%;margin:.5rem 0 0;padding:.5rem .75rem;color:inherit;background:var(--vt-bg,#eef2f6);
border:1px solid var(--vt-muted,#51666b);border-radius:var(--vt-radius,8px);}
.tour-layout,.choice-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1rem;align-items:start;}
.tour-stations{display:grid;gap:.75rem;margin:0;}
.tour-layout:has(#tour-guide[hidden]){grid-template-columns:1fr;}
.tour-layout:has(#tour-guide[hidden]) .tour-stations{grid-template-columns:repeat(3,minmax(0,1fr));}
.tour-stations dt,.choice-list legend{font-weight:700;}
.tour-stations dd{margin:.25rem 0 0;}
.reference-driver-js .driver-popover{position:relative;z-index:auto;display:block;margin:0;width:100%;max-width:none;padding:1rem;
font:inherit;color:inherit;background:var(--vt-soft,#dcebea);border:1px solid var(--vt-line,#a6b8bf);
border-radius:var(--vt-radius,12px);box-shadow:none;}
#tour-step,.choice-caption{color:var(--vt-muted,#51666b);font-variant-numeric:tabular-nums;}
.spotlight-target{margin:1rem 0;padding:.75rem;border-radius:var(--vt-radius,8px);}
.spotlight-target p{margin:.75rem 0 0;}
.reference-driver-js [data-tour-active]{outline:2px solid var(--vt-primary,#20635f);outline-offset:2px;background:var(--vt-soft,#dcebea);}
.choice-list fieldset{margin:0;min-inline-size:0;}
.choice-list .optgroup-header{padding:0 .25rem;background:transparent;color:inherit;}
.reference-tom-select .ts-dropdown{position:static;z-index:auto;margin:0;background:transparent;border:0;box-shadow:none;}
.reference-tom-select .ts-dropdown .option{width:100%;margin-block:.25rem;padding:.5rem .75rem;text-align:start;
border-color:var(--vt-line,#a6b8bf);}
.reference-tom-select .ts-dropdown .option[aria-pressed=true]{background:var(--vt-soft,#dcebea);border-color:var(--vt-primary,#20635f);}
.choice-list label{display:flex;align-items:center;gap:.75rem;min-height:44px;padding:.5rem .25rem;cursor:pointer;}
.choice-list label+label{border-top:1px solid var(--vt-line,#a6b8bf);}
.choice-list label:has(input:checked){background:var(--vt-soft,#dcebea);}
.choice-list label:has(input:disabled){opacity:.58;cursor:default;}
.reference-tom-select .choice-list input{min-block-size:auto;accent-color:var(--vt-primary,#20635f);margin:0;}
.choice-list small{display:block;color:var(--vt-muted,#51666b);}
@media(max-width:40rem){.tour-layout,.choice-list,.tour-layout:has(#tour-guide[hidden]) .tour-stations{grid-template-columns:1fr;}}
</style>
"""

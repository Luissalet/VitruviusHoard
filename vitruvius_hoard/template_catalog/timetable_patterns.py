"""Editable scheduling and editorial examples from pinned open patterns."""

from .service_patterns import Pattern


def range_days():
    cells = []
    for day in range(7, 21):
        tab = ' tabindex="-1"' if day != 7 else ""
        cells.append(
            f'<button type="button" class="flatpickr-day" id="visit-day-{day}" data-day="{day}"'
            f' aria-label="{day} de junio" aria-pressed="false"{tab}>{day}</button>'
        )
    return "\n".join(cells)


FLATPICKR = {
    "visit-date-range": Pattern(
        "Calendario de inicio y fin", "agenda",
        "Página con un calendario para elegir las fechas de inicio y fin de una estancia.",
        "src/types/options.ts", '"range"',
        """<section id="visit-calendar" class="schedule-card" data-calendar-date-range>
<h2>Reserva de la sala</h2><p>Elige el primer y el último día entre el 7 y el 20 de junio de 2032.</p>
<div class="range-grid" aria-hidden="true"><span>Lun</span><span>Mar</span><span>Mié</span><span>Jue</span><span>Vie</span><span>Sáb</span><span>Dom</span></div>
<div class="range-grid range-days" role="group" aria-label="Días disponibles">
""" + range_days() + """</div>
<div class="schedule-status"><output id="visit-dates" aria-live="polite">Elige el primer día.</output>
<button id="clear-visit" type="button" disabled>Borrar intervalo</button></div></section>""",
        """
const schedule = document.querySelector("#visit-calendar");
const days = [...schedule.querySelectorAll("[data-day]")];
const status = document.querySelector("#visit-dates");
const clear = document.querySelector("#clear-visit");
const offsets = {ArrowLeft:-1, ArrowRight:1, ArrowUp:-7, ArrowDown:7};
let first = null;
let last = null;
function setTabStop(day) {
  for (const button of days) button.tabIndex = button === day ? 0 : -1;
}
function displayRange() {
  for (const button of days) {
    const day = Number(button.dataset.day);
    button.setAttribute("aria-pressed", String(first !== null && day >= first && day <= (last ?? first)));
  }
  clear.disabled = first === null;
  if (first === null) status.value = "Elige el primer día.";
  else if (last === null) status.value = "Inicio: " + first + " de junio. Elige el último día.";
  else status.value = "Del " + first + " al " + last + " de junio.";
}
for (const [index, button] of days.entries()) {
  button.addEventListener("focus", () => setTabStop(button));
  button.addEventListener("keydown", event => {
    if (!Object.hasOwn(offsets, event.key)) return;
    event.preventDefault();
    days[Math.min(days.length - 1, Math.max(0, index + offsets[event.key]))].focus();
  });
  button.addEventListener("click", () => {
    const selected = Number(button.dataset.day);
    if (first === null || last !== null) {
      first = selected;
      last = null;
    } else {
      last = Math.max(first, selected);
      first = Math.min(first, selected);
    }
    displayRange();
  });
}
clear.addEventListener("click", () => {
  first = last = null;
  displayRange();
  days[0].focus();
});
""", kind="page"),
    "inspection-week": Pattern(
        "Selector de semana numerada", "agenda",
        "Bloque para elegir una semana por su número y ver las fechas que abarca.",
        "src/plugins/weekSelect/weekSelect.ts", "weekSelect",
        """<section class="schedule-card" data-numbered-week-picker>
<h2>Turno de inspección</h2><p>Asigna los lotes a una semana completa de junio.</p>
<fieldset id="inspection-weeks" class="week-options"><legend>Semana ISO</legend>
<label><input name="week" type="radio" data-start="7" data-end="13" value="24" checked><strong>Semana 24</strong><span>7–13 junio</span></label>
<label><input name="week" type="radio" data-start="14" data-end="20" value="25"><strong>Semana 25</strong><span>14–20 junio</span></label>
<label><input name="week" type="radio" data-start="21" data-end="27" value="26"><strong>Semana 26</strong><span>21–27 junio</span></label>
</fieldset><output id="week-summary" aria-live="polite">Semana 24 · del 7 al 13 de junio de 2032</output></section>""",
        """
document.querySelector("#inspection-weeks").addEventListener("change", event => {
  const input = event.target;
  document.querySelector("#week-summary").value =
    "Semana " + input.value + " · del " + input.dataset.start + " al " + input.dataset.end + " de junio de 2032";
});
"""),
}


TUFTE = {
    "linked-footnote-article": Pattern(
        "Artículo con notas y enlaces de vuelta", "documentación",
        "Página de lectura con notas enlazadas. Permite saltar a cada nota y volver al punto del texto.",
        "index.html", 'id="sidenotes"',
        """<article class="reading-card" data-linked-footnotes>
<h2>Cómo conservar las muestras</h2>
<p>La carpeta debe cerrar sin comprimir las fibras. Si la cubierta pesa más que el interior, apoya el lomo sobre la balda <a id="sheet-note-link" href="#sheet-note" aria-label="Ir a la nota 1">[1]</a>.</p>
<p>Marca cada balda antes de sacar las muestras para revisión. Las piezas encoladas pueden descansar en una bandeja aparte <a id="glue-note-link" href="#glue-note" aria-label="Ir a la nota 2">[2]</a>.</p>
<section class="reading-notes" aria-labelledby="sample-notes-heading"><h3 id="sample-notes-heading">Notas</h3>
<ol><li id="sheet-note" tabindex="-1">Usa una plancha liviana de apoyo cuando el acabado sea flexible. <a href="#sheet-note-link" aria-label="Volver a la llamada de la nota 1">Volver</a></li>
<li id="glue-note" tabindex="-1">La bandeja se deja en el estante ventilado hasta el siguiente turno. <a href="#glue-note-link" aria-label="Volver a la llamada de la nota 2">Volver</a></li></ol></section></article>""",
        """
const reading = document.querySelector("[data-linked-footnotes]");
reading.addEventListener("click", event => {
  const link = event.target.closest('a[href^="#"]');
  if (link) requestAnimationFrame(() => document.getElementById(link.hash.slice(1))?.focus());
});
""", kind="page"),
    "epigraph-with-source": Pattern(
        "Cita editorial con fuente desplegable", "documentación",
        "Bloque para introducir un capítulo con un epígrafe y consultar su procedencia junto a la cita.",
        "index.html", 'class="epigraph"',
        """<section class="reading-card" data-epigraph-source>
<h2>Cuaderno de taller</h2>
<div class="epigraph"><blockquote>
<p>El papel recién cortado conserva el gesto de la hoja grande. La prueba consiste en plegarlo una sola vez.</p>
<footer><cite>Apuntes de encuadernación</cite></footer>
</blockquote></div>
<details id="epigraph-source"><summary>Ver procedencia</summary>
<p>Cuaderno de ensayos, serie de pruebas sobre pliegues, anotación de la mesa de corte.</p>
</details></section>""", ""),
}


TIMETABLE_SCOPE = """
<style>
html:has(body.reference-flatpickr) {background:var(--vt-bg,#eaf2fa);}
html:has(body.reference-tufte-css) {background:var(--vt-bg,#eff1f4);}
html body.reference-flatpickr,html body.reference-tufte-css {
  margin:0;padding:0;max-width:none;width:auto;color:var(--vt-fg,#1e3341);
  background:var(--vt-bg,#eaf2fa);font:1rem/1.5 var(--vt-body,"Segoe UI",sans-serif);
}
html body.reference-tufte-css {background:var(--vt-bg,#eff1f4);}
.reference-pattern main {
  --reader-panel:var(--vt-panel,#f7fcff);--reader-line:var(--vt-line,#a6bbce);
  --reader-accent:var(--vt-primary,#215984);--reader-soft:var(--vt-soft,#dceaf7);
}
.reference-pattern.reference-tufte-css main {
  --reader-panel:var(--vt-panel,#fbfdff);--reader-line:var(--vt-line,#aab7bf);
  --reader-accent:var(--vt-primary,#30566a);--reader-soft:var(--vt-soft,#e2eaf1);
}
.reference-pattern main :is(h1,h2,h3) {color:inherit;font-family:var(--vt-heading,Cambria,Georgia,serif);}
.reference-pattern main h2 {margin:0 0 .5rem;font-size:clamp(1.35rem,3vw,1.8rem);}
.reference-pattern main h3 {margin:0 0 .5rem;font-size:1.15rem;}
.reference-pattern main :is(article,section) {padding:0;}
.reference-pattern main p {margin:.25rem 0 1rem;font:inherit;width:auto;color:inherit;}
.reference-pattern main :is(.schedule-card,.reading-card) {
  border:1px solid var(--reader-line);padding:1.25rem;background:var(--reader-panel);
  border-radius:var(--vt-radius,10px);inline-size:min(100%,46rem);
}
.reference-pattern main :is(button,input,summary,a,li[tabindex]):focus-visible {
  outline:2px solid currentColor;outline-offset:3px;
}
.reference-pattern .schedule-card {max-inline-size:38rem;}
.reference-pattern .range-grid {
  display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:.25rem;
  text-align:center;align-items:center;font-variant-numeric:tabular-nums;
}
.reference-pattern .range-grid span {font-size:.875rem;font-weight:650;}
.reference-pattern .range-days {margin-top:.5rem;}
.reference-pattern .schedule-card button {
  min-height:44px;background:var(--reader-panel);color:inherit;font:inherit;
  border:1px solid var(--reader-line);border-radius:8px;
}
.reference-pattern .range-days .flatpickr-day {
  width:100%;max-width:none;height:auto;line-height:1.25;margin:0;
}
.reference-pattern .range-days .flatpickr-day[aria-pressed=true] {
  background:var(--reader-accent);color:var(--vt-on-primary,#f0f9ff);
}
.reference-pattern .week-options {
  padding:0;border:0;margin:0 0 1rem;display:grid;gap:.5rem;
}
.reference-pattern .week-options legend {font-weight:650;margin-bottom:.5rem;}
.reference-pattern .week-options label {
  display:grid;grid-template-columns:max-content minmax(0,1fr) max-content;gap:.5rem;
  align-items:center;min-height:44px;border:1px solid var(--reader-line);border-radius:8px;padding:.5rem;
}
.reference-pattern .week-options label:has(input:checked) {background:var(--reader-soft);}
.reference-pattern .week-options input {margin:0;accent-color:var(--reader-accent);}
.reference-pattern .schedule-status {
  display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:.5rem;margin-top:1rem;
}
.reference-pattern .schedule-status output {margin:0;}
.reference-pattern .schedule-status button {padding:.25rem .75rem;}
.reference-pattern .schedule-status button:disabled {background:var(--reader-soft);opacity:.75;}
.reference-pattern .reading-card {font-family:var(--vt-body,Georgia,serif);}
.reference-pattern .reading-card p,.reference-pattern .reading-card ol {max-inline-size:63ch;}
.reference-pattern .reading-card a {
  color:var(--reader-accent);text-decoration:underline;text-shadow:none;background:none;
}
.reference-pattern .reading-notes {border-block-start:1px solid var(--reader-line);margin-top:1.25rem;padding-top:1rem;}
.reference-pattern .reading-notes ol {font:inherit;inline-size:auto;margin:0;padding-inline-start:1.5rem;}
.reference-pattern .reading-notes li {padding:.25rem;}
.reference-pattern .reading-notes li:target {background:var(--reader-soft);}
.reference-pattern .reading-card .epigraph {margin:1rem 0;}
.reference-pattern .reading-card blockquote {margin:0;padding:.75rem 1rem;border-inline-start:3px solid var(--reader-accent);}
.reference-pattern .reading-card blockquote :is(p,footer) {width:auto;margin:0;text-align:start;}
.reference-pattern .reading-card blockquote footer {margin-top:.5rem;}
.reference-pattern .reading-card details {border-block-start:1px solid var(--reader-line);padding:.5rem;}
.reference-pattern .reading-card summary {cursor:pointer;line-height:2.75rem;}
</style>
"""

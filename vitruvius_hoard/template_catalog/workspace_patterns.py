"""Template adaptations of pinned dashboard and interface examples."""

from .service_patterns import Pattern

TABLER = {
    "invoice": Pattern(
        "Factura de taller con desglose", "facturación",
        "Página de factura con emisor, destinatario, partidas, impuestos y totales de muestra.",
        "shared/includes/cards/invoice.html", "table-transparent",
        """<article class="card card-lg invoice-sheet" data-invoice><div class="card-body">
<header class="d-flex justify-content-between align-items-start flex-wrap gap-3">
<div><p class="invoice-number">Factura F-038</p><p><time datetime="2026-03-05">5 de marzo de 2026</time></p></div>
<p class="status-chip">Pendiente</p></header>
<dl class="invoice-parties row g-3">
<div class="col-6"><dt>Emite</dt><dd>Taller de Papel</dd></div>
<div class="col-6"><dt>Recibe</dt><dd>Estudio Bruma</dd></div></dl>
<div class="table-responsive"><table class="table table-transparent card-table">
<caption class="visually-hidden">Partidas de la factura</caption>
<thead><tr><th scope="col">Concepto</th><th scope="col">Ud.</th><th scope="col" class="text-end">Importe</th></tr></thead>
<tbody><tr><th scope="row">Planchas de grabado</th><td>2</td><td class="text-end">48,00 €</td></tr>
<tr><th scope="row">Juego de tintas</th><td>1</td><td class="text-end">32,00 €</td></tr>
<tr><th scope="row">Muestra de papel</th><td>4</td><td class="text-end">20,00 €</td></tr></tbody></table></div>
<dl class="invoice-total"><div><dt>Base imponible</dt><dd>100,00 €</dd></div>
<div><dt>IVA (21 %)</dt><dd>21,00 €</dd></div><div><dt>Total</dt><dd>121,00 €</dd></div></dl>
</div></article>""", kind="page"),
    "execution-log": Pattern(
        "Registro de ejecución con filtros", "operaciones",
        "Página de actividad técnica con registros por nivel, hora, fase y duración.",
        "preview/pages/logs.html", "Response code",
        """<section class="card" data-execution-log><header class="card-header">
<h2 class="card-title">Preparación de muestras</h2></header><div class="card-body">
<div class="row g-2 align-items-end"><div class="col-sm-8">
<label class="form-label" for="log-filter">Buscar en el registro</label><input class="form-control" id="log-filter" placeholder="Montaje o verificación"></div>
<div class="col-sm-4"><label class="form-label" for="log-level">Nivel</label>
<select id="log-level" class="form-select"><option value="">Todos</option><option value="warn">Aviso</option><option value="ok">Completado</option></select></div></div>
<output class="log-count" id="log-count" aria-live="polite">4 registros</output>
<ol class="log-rows" aria-label="Registros de ejecución">
<li data-log-level="ok"><time datetime="09:15">09:15</time><strong>Preparar bandeja</strong><span>Completado · 5 s</span></li>
<li data-log-level="warn"><time datetime="09:16">09:16</time><strong>Montaje de molde</strong><span>Aviso · falta un pasador</span></li>
<li data-log-level="ok"><time datetime="09:22">09:22</time><strong>Verificación de medidas</strong><span>Completado · 16 s</span></li>
<li data-log-level="ok"><time datetime="09:34">09:34</time><strong>Guardar comprobaciones</strong><span>Completado · 3 s</span></li></ol></div></section>""",
        """
const query = document.querySelector("#log-filter");
const level = document.querySelector("#log-level");
const rows = [...document.querySelectorAll("[data-log-level]")];
function filter() {
  let total = 0;
  for (const row of rows) {
    row.hidden = !(row.textContent.toLowerCase().includes(query.value.trim().toLowerCase())
      && (!level.value || row.dataset.logLevel === level.value));
    total += Number(!row.hidden);
  }
  document.querySelector("#log-count").value = total + (total === 1 ? " registro" : " registros");
}
query.addEventListener("input", filter);
level.addEventListener("change", filter);
""", kind="page"),
    "task-priority": Pattern(
        "Panel de tareas con prioridades", "gestión de tareas",
        "Página de trabajo con prioridades, encargos agrupados y progreso de tareas completadas.",
        "shared/includes/parts/tasks.html", "card-status-top",
        """<section data-task-priority aria-labelledby="job-status-label">
<div class="activity-summary"><h2 id="job-status-label">Preparar la exposición</h2>
<progress id="job-progress" value="1" max="4" aria-label="Tareas hechas"></progress>
<output for="job-progress" id="job-status" aria-live="polite">1 de 4 completadas</output></div>
<div class="row row-cards g-3">
<section class="col-sm-6"><div class="card card-sm"><div class="card-body"><h2>Montaje</h2>
<ul class="task-queue"><li><label><input type="checkbox" checked> Revisar el plano</label><span>Normal</span></li>
<li><label><input type="checkbox"> Fijar módulos</label><span>Urgente</span></li></ul></div></div></section>
<section class="col-sm-6"><div class="card card-sm"><div class="card-body"><h2>Acabado</h2>
<ul class="task-queue"><li><label><input type="checkbox"> Cortar cartelas</label><span>Normal</span></li>
<li><label><input type="checkbox"> Revisar iluminación</label><span>Alta</span></li></ul></div></div></section>
</div></section>""",
        """
const tasks = document.querySelector("[data-task-priority]");
const progress = document.querySelector("#job-progress");
tasks.addEventListener("change", () => {
  progress.value = tasks.querySelectorAll("input:checked").length;
  document.querySelector("#job-status").value = progress.value + " de " + progress.max + " completadas";
});
""", kind="page"),
    "plan-comparison": Pattern(
        "Comparador de planes mensual y anual", "precios",
        "Página de tarifas con dos planes y un selector de periodo que actualiza los importes.",
        "preview/pages/pricing-table.html", "Choose plan",
        """<section data-billing-period>
<fieldset id="billing-cadence"><legend>Periodo de facturación</legend>
<label class="period-option"><input name="period" type="radio" value="month" checked> Mensual</label>
<label class="period-option"><input name="period" type="radio" value="year"> Anual</label></fieldset>
<div class="row row-cards g-3">
<div class="col-sm-6"><article class="card"><div class="card-body"><h2>Cuaderno</h2>
<p class="plan-amount" data-month="8" data-year="80">8 € al mes</p><ul><li>Dos espacios de trabajo</li><li>Exportación PDF</li></ul>
<button class="btn btn-outline-primary" type="button" data-plan="Cuaderno">Elegir Cuaderno</button></div></article></div>
<div class="col-sm-6"><article class="card"><div class="card-body"><h2>Archivo</h2>
<p class="plan-amount" data-month="16" data-year="160">16 € al mes</p><ul><li>Ocho espacios de trabajo</li><li>Historial de versiones</li></ul>
<button class="btn btn-primary" type="button" data-plan="Archivo">Elegir Archivo</button></div></article></div></div>
<output aria-live="polite" id="chosen-plan"></output></section>""",
        """
const chooser = document.querySelector("[data-billing-period]");
let plan = "";
function update() {
  const period = chooser.querySelector('input[name="period"]:checked').value;
  const label = period === "year" ? "al año" : "al mes";
  for (const price of chooser.querySelectorAll("[data-month]")) price.textContent = price.dataset[period] + " € " + label;
  chooser.querySelector("output").value = plan ? plan + " · " + (period === "year" ? "pago anual" : "pago mensual") : "";
}
chooser.addEventListener("change", update);
for (const button of chooser.querySelectorAll("[data-plan]")) button.addEventListener("click", () => {
  plan = button.dataset.plan; update();
});
""", kind="page"),
    "incident-timeline": Pattern(
        "Cronología de incidencias", "operaciones",
        "Línea de tiempo de una incidencia, con hora, estado y notas que se pueden desplegar.",
        "shared/includes/ui/timeline.html", "timeline-event-card",
        """<ol class="timeline" data-incident-timeline>
<li class="timeline-event"><div class="timeline-event-icon" aria-hidden="true">1</div>
<article class="card timeline-event-card"><div class="card-body"><time datetime="08:40">08:40</time>
<h2>Detectada una desviación</h2><p>El corte de prueba queda dos milímetros por debajo de lo previsto.</p></div></article></li>
<li class="timeline-event"><div class="timeline-event-icon" aria-hidden="true">2</div>
<article class="card timeline-event-card"><div class="card-body"><time datetime="09:05">09:05</time>
<h2>Ajuste en curso</h2><details><summary>Ver nota de taller</summary><p>Se ha inmovilizado la guía para comprobar el tope.</p></details></div></article></li>
<li class="timeline-event"><div class="timeline-event-icon" aria-hidden="true">3</div>
<article class="card timeline-event-card"><div class="card-body"><time datetime="09:31">09:31</time>
<h2>Verificada</h2><p>La segunda muestra queda dentro del margen admitido.</p></div></article></li></ol>"""),
}

BEER = {
    "removable-chips": Pattern(
        "Etiquetas de filtro que se pueden quitar", "filtros",
        "Filtros visibles en forma de etiquetas, con eliminación individual y actualización del recuento.",
        "docs/CHIP.md", 'class="chip"',
        """<section data-removable-chips aria-labelledby="chip-label"><h2 id="chip-label">Filtrar muestras por material</h2>
<div class="chip-grid">
<button type="button" class="chip border" data-chip="paper" aria-label="Quitar el filtro Papel">Papel <span aria-hidden="true">×</span></button>
<button type="button" class="chip border" data-chip="wood" aria-label="Quitar el filtro Madera">Madera <span aria-hidden="true">×</span></button></div>
<ul class="sample-list">
<li data-chip-result="paper">Papel de algodón</li><li data-chip-result="wood">Chapa de abedul</li>
<li data-chip-result="metal" hidden>Plancha de cobre</li></ul>
<output aria-live="polite" id="chip-count">2 muestras</output></section>""",
        """
const filters = [...document.querySelectorAll("[data-chip]")];
const results = [...document.querySelectorAll("[data-chip-result]")];
for (const filter of filters) filter.addEventListener("click", () => {
  filter.hidden = true;
  const next = filters.find(chip => !chip.hidden);
  let count = 0;
  for (const item of results) {
    item.hidden = Boolean(next) && !filters.some(chip => !chip.hidden && chip.dataset.chip === item.dataset.chipResult);
    count += Number(!item.hidden);
  }
  const status = document.querySelector("#chip-count");
  status.value = count + (count === 1 ? " muestra" : " muestras");
  if (next) next.focus();
  else { status.tabIndex = -1; status.focus(); }
});
"""),
    "bottom-navigation": Pattern(
        "Barra inferior de navegación por vistas", "navegación",
        "Barra inferior para alternar entre agenda, sala y ajustes sin salir de la vista.",
        "docs/NAVIGATION.md", 'nav class="bottom"',
        """<section class="dock-example" data-bottom-nav>
<div class="dock-content">
<section id="dock-agenda"><h2>Agenda</h2><p>14:30 · Preparación de una prueba de corte.</p></section>
<section id="dock-room" hidden><h2>Sala</h2><p>Quedan dos mesas disponibles.</p></section>
<section id="dock-settings" hidden><h2>Ajustes</h2><p>Horario de avisos de 9:00 a 17:00.</p></section></div>
<nav class="bottom dock-nav" aria-label="Vistas del taller">
<button type="button" class="transparent" aria-controls="dock-agenda" aria-current="page">Agenda</button>
<button type="button" class="transparent" aria-controls="dock-room">Sala</button>
<button type="button" class="transparent" aria-controls="dock-settings">Ajustes</button></nav>
</section>""",
        """
const nav = document.querySelector("[data-bottom-nav] nav");
const buttons = [...nav.querySelectorAll("button")];
for (const button of buttons) button.addEventListener("click", () => {
  for (const item of buttons) {
    const active = item === button;
    document.getElementById(item.getAttribute("aria-controls")).hidden = !active;
    if (active) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  }
});
"""),
    "bottom-sheet": Pattern(
        "Panel inferior modal para elegir turno", "reservas",
        "Panel que emerge desde abajo con selector de turno, confirmación y retorno al botón de apertura.",
        "docs/DIALOG.md", "showModal()",
        """<section data-bottom-sheet><p>Reserva una mesa para preparar las muestras.</p>
<button type="button" id="sheet-open" aria-haspopup="dialog" aria-controls="room-sheet">Elegir turno</button>
<output aria-live="polite" id="sheet-result"></output>
<dialog class="bottom modal" id="room-sheet" aria-labelledby="sheet-title"><form method="dialog">
<h2 id="sheet-title">Turno de mesa</h2><div class="field border label"><label for="sheet-slot">Turno</label>
<select id="sheet-slot"><option>Mañana</option><option>Tarde</option></select></div>
<div class="ref-actions"><button type="submit" class="border" value="cancel">Cancelar</button>
<button type="submit" value="confirm">Confirmar turno</button></div></form></dialog></section>""",
        """
const opener = document.querySelector("#sheet-open");
const sheet = document.querySelector("#room-sheet");
opener.addEventListener("click", () => { sheet.returnValue = ""; sheet.showModal(); });
sheet.addEventListener("close", () => {
  if (sheet.returnValue === "confirm") {
    document.querySelector("#sheet-result").value = "Turno elegido: " + document.querySelector("#sheet-slot").value + ".";
  }
  opener.focus();
});
"""),
    "undo-notice": Pattern(
        "Aviso inferior con acción Deshacer", "avisos",
        "Aviso temporal que permite recuperar una ficha después de archivarla.",
        "docs/SNACKBAR.md", 'class="snackbar"',
        """<section data-undo-notice><article class="border round sample-record" id="paper-record">
<h2>Ficha de pruebas de papel</h2><p>Medidas y gramajes para la siguiente tirada.</p>
<button type="button" id="archive-record">Archivar ficha</button></article>
<p id="archived-message" hidden>La ficha se ha archivado.</p>
<div class="snackbar undo-surface" id="archive-notice" hidden>
<span role="status">Ficha archivada.</span><button type="button" id="undo-archive">Deshacer</button></div></section>""",
        """
const archive = document.querySelector("#archive-record");
const record = document.querySelector("#paper-record");
const notice = document.querySelector("#archive-notice");
const message = document.querySelector("#archived-message");
const undo = document.querySelector("#undo-archive");
archive.addEventListener("click", () => {
  record.hidden = true; message.hidden = false; notice.hidden = false; undo.focus();
});
undo.addEventListener("click", () => {
  record.hidden = false; message.hidden = true; notice.hidden = true; archive.focus();
});
"""),
    "context-actions": Pattern(
        "Menú de acciones con clic derecho", "herramientas",
        "Menú contextual de una pieza, disponible también desde un botón y por teclado.",
        "docs/MENU.md", 'menu class="group"',
        """<section data-context-actions>
<article class="border round context-card" id="context-target" tabindex="0" aria-describedby="context-help">
<h2>Pieza de prueba</h2><p id="context-help">Abre las acciones con clic derecho o desde el botón.</p>
<button type="button" id="context-open" aria-haspopup="menu" aria-expanded="false" aria-controls="sample-menu">Acciones</button>
<menu class="group" id="sample-menu" role="menu" aria-label="Acciones de la pieza" hidden>
<li role="none"><button type="button" role="menuitem" data-context-result="Marcada para revisar.">Marcar para revisar</button></li>
<li role="none"><button type="button" role="menuitem" data-context-result="Movida al archivo.">Mover al archivo</button></li>
</menu></article><output aria-live="polite" id="context-status"></output></section>""",
        """
const card = document.querySelector("#context-target");
const trigger = document.querySelector("#context-open");
const menu = document.querySelector("#sample-menu");
const items = [...menu.querySelectorAll("[role=menuitem]")];
let returnFocus;
function show(source) {
  returnFocus = source;
  trigger.setAttribute("aria-expanded", "true");
  menu.hidden = false;
  items[0].focus();
}
function close() {
  trigger.setAttribute("aria-expanded", "false");
  menu.hidden = true;
  returnFocus.focus();
}
trigger.addEventListener("click", () => menu.hidden ? show(trigger) : close());
card.addEventListener("contextmenu", event => { event.preventDefault(); show(card); });
menu.addEventListener("keydown", event => {
  if (event.key === "Escape") { event.preventDefault(); close(); }
  else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    const offset = event.key === "ArrowDown" ? 1 : -1;
    items[(items.indexOf(document.activeElement) + offset + items.length) % items.length].focus();
  }
});
for (const item of items) item.addEventListener("click", () => {
  document.querySelector("#context-status").value = item.dataset.contextResult;
  close();
});
"""),
}

WORKSPACE_SCOPE = {
    "tabler": """
<style>
body.reference-tabler{--tblr-body-bg:var(--vt-bg,#eaf1f5);--tblr-body-color:var(--vt-fg,#223741);
--tblr-border-color:var(--vt-line,#c2d0d5);--tblr-primary:var(--vt-primary,#215971);background:var(--tblr-body-bg);
color:var(--tblr-body-color);font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-tabler :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);font-weight:680;}
.reference-tabler .card{background:var(--vt-panel,#f7fbfc);color:inherit;border-color:var(--tblr-border-color);
border-radius:var(--vt-radius,8px);--tblr-card-title-color:currentColor;}
.reference-tabler .card-title{color:inherit;}
.reference-tabler :is(.form-control,.form-select){background-color:var(--vt-panel,#f7fbfc);color:inherit;
border-color:var(--vt-muted,#516870);border-radius:var(--vt-radius,5px);min-height:44px;}
.reference-tabler .btn{border-color:var(--tblr-primary);border-radius:var(--vt-radius,6px);}
.reference-tabler .btn-primary{background:var(--tblr-primary);color:var(--vt-on-primary,#f0f8fb);}
.reference-tabler .btn-outline-primary{color:inherit;}
.reference-tabler button:focus-visible,.reference-tabler input:focus-visible{outline:2px solid currentColor;outline-offset:3px;}
.reference-tabler .invoice-sheet{max-width:48rem;}
.reference-tabler .invoice-number,.reference-tabler .plan-amount{font-size:clamp(1.7rem,4vw,2.4rem);font-weight:650;}
.reference-tabler .invoice-total{margin:1rem 0 0 auto;max-width:18rem;}
.reference-tabler .invoice-total>div{display:flex;justify-content:space-between;gap:.5rem;}
.reference-tabler .invoice-total>div:last-child{padding-top:.6rem;border-top:1px solid var(--tblr-border-color);font-weight:750;}
.reference-tabler :is(.status-chip,.task-queue li>span,.timeline-event-icon){background:var(--vt-soft,#dceaf0);
color:var(--vt-fg,#224a5c);border-radius:var(--vt-radius,6px);padding:.25rem .55rem;}
.reference-tabler :is(.log-rows,.task-queue){list-style:none;padding-inline-start:0;margin-block:0;}
.reference-tabler .log-rows li{display:grid;grid-template-columns:4rem minmax(0,1.3fr) minmax(0,1fr);
gap:.6rem;border-top:1px solid var(--tblr-border-color);padding-block:.8rem;}
.reference-tabler :is(.log-count,.activity-summary){margin-block:1.15rem;}
.reference-tabler .task-queue li{display:flex;align-items:center;justify-content:space-between;gap:.7rem;}
.reference-tabler .task-queue label,.reference-tabler .period-option{display:inline-flex;align-items:center;gap:.55rem;min-height:44px;}
.reference-tabler input[type=checkbox]{min-block-size:0;}
.reference-tabler :is(input[type=checkbox],input[type=radio],progress){accent-color:var(--tblr-primary);}
.reference-tabler .period-option{margin-inline-end:1rem;}
.reference-tabler .period-option input{min-block-size:0;}
.reference-tabler .timeline{padding-inline-start:0;}
.reference-tabler .timeline-event-icon{font-variant-numeric:tabular-nums;}
.reference-tabler .timeline-event-card .card-body{padding:1.15rem 1.25rem;}
.reference-tabler .timeline-event-card h2{margin-block:.35rem;}
@media(max-width:480px){.reference-tabler .log-rows li{grid-template-columns:3rem minmax(0,1fr);}
.reference-tabler .log-rows li span{grid-column:2;}.reference-tabler .invoice-sheet .card-body{padding:1rem;}}
</style>
""",
    "beercss": """
<style>
body.reference-beercss{--background:var(--vt-bg,#e8f3ee);--on-background:var(--vt-fg,#1f352d);
--surface:var(--vt-panel,#f2faf6);--on-surface:var(--on-background);--surface-container:var(--vt-soft,#d8ede3);
--surface-variant:var(--surface-container);--surface-container-high:var(--surface-container);--on-surface-variant:var(--on-background);
--primary:var(--vt-primary,#2c6b53);--on-primary:var(--vt-on-primary,#edf8f2);--outline:var(--vt-muted,#516c62);
--primary-container:var(--surface-container);--on-primary-container:var(--on-background);
background:var(--background);color:var(--on-background);font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-beercss :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);}
.reference-beercss :is(button,input,select){font-family:inherit;}
.reference-beercss :is(button,select):focus-visible{outline:2px solid currentColor;outline-offset:3px;}
.reference-beercss :is(.sample-record,.context-card,.dock-example){background:var(--surface);color:inherit;
border:1px solid var(--outline);border-radius:var(--vt-radius,12px);max-width:42rem;padding:1.2rem;}
.reference-beercss .chip-grid{display:flex;flex-wrap:wrap;gap:.4rem;margin-bottom:.75rem;}
.reference-beercss .chip-grid button{margin:0;color:inherit;background:var(--surface);}
.reference-beercss .sample-list{list-style:disc;margin-inline-start:1.4rem;}
.reference-beercss .sample-list li{padding-block:.5rem;}
.reference-beercss .dock-example{min-height:21rem;display:grid;grid-template-rows:1fr auto;gap:1.25rem;}
.reference-beercss .dock-nav{position:static;inset:auto;display:flex;justify-content:flex-start;flex-wrap:wrap;
background-color:var(--surface-container);width:auto;border-radius:var(--vt-radius,8px);}
.reference-beercss .dock-nav button{background:transparent;color:inherit;margin:0;}
.reference-beercss .dock-nav button[aria-current]{background:var(--primary);color:var(--on-primary);}
.reference-beercss dialog[open]{background:var(--surface);color:var(--on-surface);
margin:0 auto;width:min(100%,36rem);max-width:100%;padding:1.4rem;bottom:0;top:auto;border-radius:1rem 1rem 0 0;}
.reference-beercss dialog[open] h2{margin-block:0 1rem;}
.reference-beercss dialog[open] select{background:var(--surface);color:inherit;}
.reference-beercss dialog::backdrop{background:#1d302d80;}
.reference-beercss .undo-surface{position:static;visibility:visible;opacity:1;transform:none;
display:flex;flex-wrap:wrap;justify-content:space-between;max-width:27rem;margin:1rem 0;padding:.6rem 1rem;
background:var(--surface-container);color:inherit;border-radius:var(--vt-radius,8px);}
.reference-beercss menu.group:not([hidden]){position:static;visibility:visible;display:grid;opacity:1;
background:var(--surface-container);color:inherit;max-width:18rem;margin-block:.6rem;padding:.4rem;border-radius:var(--vt-radius,8px);}
.reference-beercss #sample-menu button{color:inherit;background:transparent;justify-content:flex-start;}
</style>
""",
}

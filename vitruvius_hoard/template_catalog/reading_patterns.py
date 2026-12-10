"""Editable layouts and interaction patterns from pinned open source references."""

from .service_patterns import Pattern

PURE_LAYOUT = "views/pages/layouts/examples/{name}.handlebars"

PURE = {
    "message-inbox": Pattern(
        "Bandeja de mensajes con panel de lectura", "mensajes",
        "Página con selección de mensajes, panel de lectura y filtro de pendientes.",
        PURE_LAYOUT.format(name="email"), "email-content",
        """<section class="pure-g message-workspace" data-message-reading>
<nav class="pure-u-1 pure-u-md-1-3 message-list" aria-label="Mensajes del taller">
<label class="inbox-filter"><input id="pending-only" type="checkbox" data-pending-messages> Solo pendientes</label>
<ul aria-label="Mensajes"><li><button class="pure-button email-item" type="button" aria-controls="mail-sample" aria-current="true" data-unread="true">Muestra de papel <span>09:10</span></button></li>
<li><button class="pure-button email-item" type="button" aria-controls="mail-visit" data-unread="true">Visita al taller <span>10:15</span></button></li>
<li><button class="pure-button email-item" type="button" aria-controls="mail-catalog" data-unread="false">Ficha del catálogo <span>Ayer</span></button></li></ul>
<output id="message-count" aria-live="polite">2 pendientes</output></nav>
<section class="pure-u-1 pure-u-md-2-3 email-content" aria-label="Panel de lectura">
<article id="mail-sample"><h2>Muestra de papel</h2><p>La prueba de celulosa está lista para valorar su acabado.</p></article>
<article id="mail-visit" hidden><h2>Visita al taller</h2><p>La sala de prensa estará disponible a las 12:45.</p></article>
<article id="mail-catalog" hidden><h2>Ficha del catálogo</h2><p>El índice incluye gramaje y medidas de cada muestra.</p></article>
<button class="pure-button" type="button" id="mark-read">Marcar como leído</button></section>
</section>""",
        """
const buttons = [...document.querySelectorAll(".email-item")];
const pendingOnly = document.querySelector("#pending-only");
const markRead = document.querySelector("#mark-read");
let selected = buttons[0];
function refresh() {
  const available = buttons.filter(button => !pendingOnly.checked || button.dataset.unread === "true");
  if (!available.includes(selected)) selected = available[0];
  for (const button of buttons) {
    button.hidden = !available.includes(button);
    const active = selected === button;
    document.getElementById(button.getAttribute("aria-controls")).hidden = !active;
    if (active) button.setAttribute("aria-current", "true");
    else button.removeAttribute("aria-current");
  }
  markRead.disabled = !selected || selected.dataset.unread !== "true";
  const count = buttons.filter(button => button.dataset.unread === "true").length;
  document.querySelector("#message-count").value = count + (count === 1 ? " pendiente" : " pendientes");
}
for (const button of buttons) button.addEventListener("click", () => { selected = button; refresh(); });
pendingOnly.addEventListener("change", refresh);
markRead.addEventListener("click", () => {
  if (!selected) return;
  selected.dataset.unread = "false";
  refresh();
  if (selected) selected.focus();
  else pendingOnly.focus();
});
""", kind="page"),
    "handbook": Pattern(
        "Guía de consulta con índice lateral", "documentación",
        "Página de documentación con índice lateral, secciones enlazadas y palabras de ayuda localizadas.",
        PURE_LAYOUT.format(name="side-menu"), "pure-menu",
        """<div class="pure-g manual-paper" data-manual-sidebar>
<nav class="pure-u-1 pure-u-md-1-4 pure-menu manual-index" aria-label="Índice de la guía">
<ul class="pure-menu-list"><li class="pure-menu-item"><a class="pure-menu-link" href="#manual-start">Inicio</a></li>
<li class="pure-menu-item"><a class="pure-menu-link" href="#manual-check">Comprobación</a></li>
<li class="pure-menu-item"><a class="pure-menu-link" href="#manual-store">Almacenamiento</a></li></ul></nav>
<article class="pure-u-1 pure-u-md-3-4 manual-copy">
<section id="manual-start"><h2 class="content-subhead">Inicio</h2><p>Prepara una mesa despejada y agrupa las piezas por tamaño.</p></section>
<section id="manual-check"><h2 class="content-subhead">Comprobación</h2><p>Comprueba el grosor en los dos bordes y anota el valor mayor.</p>
<details><summary>Ver unidades y tolerancia</summary><p>La ficha registra milímetros y una tolerancia de un milímetro.</p></details></section>
<section id="manual-store"><h2 class="content-subhead">Almacenamiento</h2><p>Cierra la carpeta y deja la etiqueta de referencia hacia el pasillo.</p></section>
</article></div>""", kind="page"),
    "editorial-index": Pattern(
        "Revista de taller con filtros por tema", "blog",
        "Página editorial con varios artículos, fechas y filtro de publicaciones por tema.",
        PURE_LAYOUT.format(name="blog"), "post-description",
        """<div class="pure-g editorial-index" data-editorial-filter>
<aside class="pure-u-1 pure-u-md-1-4 editorial-sidebar"><h2>Notas de imprenta</h2>
<p>Guías breves y apuntes sobre materiales.</p><label for="issue-topic">Tema</label>
<select id="issue-topic"><option value="">Todos</option><option value="guides">Guías</option><option value="materials">Materiales</option></select>
<output id="article-count" aria-live="polite">3 artículos</output></aside>
<div class="pure-u-1 pure-u-md-3-4 articles">
<article class="post" data-article-topic="guides"><header><time datetime="2026-03-05">5 de marzo</time><h2>Preparar un cuaderno cosido</h2></header>
<p class="post-description">Marca los puntos de costura y conserva una hoja de papel guía.</p></article>
<article class="post" data-article-topic="materials"><header><time datetime="2026-03-12">12 de marzo</time><h2>Elegir papel para una cubierta</h2></header>
<p class="post-description">Comparación de rigidez entre tres gramajes de cartulina.</p></article>
<article class="post" data-article-topic="guides"><header><time datetime="2026-03-19">19 de marzo</time><h2>Registrar el tono de una tinta</h2></header>
<p class="post-description">Guarda una muestra seca y apunta el peso de cada pigmento.</p></article></div></div>""",
        """
const topics = document.querySelector("#issue-topic");
topics.addEventListener("change", () => {
  let total = 0;
  for (const post of document.querySelectorAll("[data-article-topic]")) {
    post.hidden = Boolean(topics.value) && post.dataset.articleTopic !== topics.value;
    total += Number(!post.hidden);
  }
  document.querySelector("#article-count").value = total + (total === 1 ? " artículo" : " artículos");
});
""", kind="page"),
}

MATERIAL = {
    "shortcut-tray": Pattern(
        "Botón flotante con atajos de edición", "herramientas",
        "Bloque con menú de acciones que se abre desde un botón flotante, admite teclado y devuelve el foco al cerrar.",
        "spec/tests/fab/fabSpec.js", "fixed-action-btn",
        """<section class="shortcut-demo" aria-labelledby="sample-note" data-floating-actions>
<article class="card"><div class="card-content"><h2 id="sample-note">Ficha de montaje</h2>
<p>Medidas y orden de las piezas de prueba.</p><output id="shortcut-result" aria-live="polite"></output></div></article>
<div class="fixed-action-btn shortcut-tray"><button class="btn-floating" id="actions-open" type="button"
aria-label="Abrir atajos" aria-expanded="false" aria-controls="sample-shortcuts">+</button>
<ul id="sample-shortcuts" aria-label="Atajos" hidden><li><button type="button" class="btn" data-shortcut="Ficha duplicada.">Duplicar ficha</button></li>
<li><button type="button" class="btn" data-shortcut="Ficha archivada.">Archivar ficha</button></li></ul></div></section>""",
        """
const opener = document.querySelector("#actions-open");
const shortcuts = document.querySelector("#sample-shortcuts");
const actions = [...shortcuts.querySelectorAll("button")];
function toggle(open) {
  shortcuts.hidden = !open; opener.setAttribute("aria-expanded", String(open));
  if (open) actions[0].focus();
  else opener.focus();
}
opener.addEventListener("click", () => toggle(shortcuts.hidden));
shortcuts.addEventListener("keydown", event => { if (event.key === "Escape") toggle(false); });
for (const action of actions) action.addEventListener("click", () => {
  document.querySelector("#shortcut-result").value = action.dataset.shortcut;
  toggle(false);
});
"""),
    "time-window": Pattern(
        "Planificador de hora y duración", "reservas",
        "Selector de hora con duración en minutos y cálculo inmediato de la hora de cierre.",
        "src/timepicker.ts", "class Timepicker",
        """<form class="time-window" data-time-window>
<div><label for="planned-start">Hora de inicio</label><input id="planned-start" type="time" value="10:15" required></div>
<div><label for="planned-duration">Duración</label><select class="browser-default" id="planned-duration">
<option value="30">30 min</option><option value="45" selected>45 min</option><option value="90">90 min</option></select></div>
<div class="end-time"><p>Hora de cierre</p><output id="planned-end" for="planned-start planned-duration" aria-live="polite">11:00</output></div></form>""",
        """
const start = document.querySelector("#planned-start");
const length = document.querySelector("#planned-duration");
const end = document.querySelector("#planned-end");
function previewEnd() {
  if (!start.validity.valid) { end.value = "Introduce la hora de inicio."; return; }
  const [hours, minutes] = start.value.split(":").map(Number);
  const total = hours * 60 + minutes + Number(length.value);
  const pad = number => String(number).padStart(2, "0");
  end.value = pad(Math.floor(total / 60) % 24) + ":" + pad(total % 60) + (total >= 1440 ? " del día siguiente" : "");
}
start.addEventListener("input", previewEnd);
length.addEventListener("change", previewEnd);
"""),
    "enlarge-sample": Pattern(
        "Muestra gráfica que se puede ampliar", "estudio creativo",
        "Bloque con ampliación de una muestra local, fondo modal y cierre con Escape.",
        "src/materialbox.ts", "class Materialbox",
        """<section class="sample-inspection" data-enlarge-sample>
<figure><div class="sample-coating" role="img" aria-label="Detalle de una capa de tinta lacada"></div>
<figcaption>Muestra de tinta sobre papel prensado</figcaption></figure>
<button type="button" class="btn" id="enlarge-open" aria-haspopup="dialog" aria-controls="enlarged-sample">Ampliar muestra</button>
<dialog id="enlarged-sample" aria-labelledby="sample-title"><h2 id="sample-title">Detalle de la muestra</h2>
<div class="sample-coating" role="img" aria-label="Capa de tinta lacada ampliada"></div>
<form method="dialog"><button class="btn" type="submit">Cerrar ampliación</button></form></dialog></section>""",
        """
const opener = document.querySelector("#enlarge-open");
const frame = document.querySelector("#enlarged-sample");
opener.addEventListener("click", () => frame.showModal());
frame.addEventListener("close", () => opener.focus());
"""),
    "section-tracker": Pattern(
        "Índice que sigue el desplazamiento del panel", "documentación",
        "Bloque de lectura con navegación por secciones y resaltado de la sección visible.",
        "src/scrollspy.ts", "class ScrollSpy",
        """<section class="section-tracker" data-section-tracker>
<nav aria-label="Secciones de lectura" class="tracker-links"><a href="#tracker-plan" aria-current="location">Preparación</a>
<a href="#tracker-print">Impresión</a><a href="#tracker-dry">Secado</a></nav>
<div class="tracker-content" tabindex="0" aria-label="Documento desplazable">
<section id="tracker-plan"><h2>Preparación</h2><p>Limpia la base y sitúa los topes en las marcas de referencia.</p></section>
<section id="tracker-print"><h2>Impresión</h2><p>Aplica una película fina. Mantén la presión constante.</p></section>
<section id="tracker-dry"><h2>Secado</h2><p>Deja las muestras separadas sobre una mesa ventilada.</p></section></div></section>""",
        """
const pane = document.querySelector(".tracker-content");
const links = [...document.querySelectorAll(".tracker-links a")];
const sections = links.map(link => document.getElementById(link.hash.slice(1)));
function update() {
  const top = pane.getBoundingClientRect().top + 20;
  const active = sections.findLastIndex(section => section.getBoundingClientRect().top <= top);
  for (const [index, link] of links.entries()) {
    if (index === Math.max(0, active)) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  }
}
pane.addEventListener("scroll", update, {passive:true});
for (const [index, link] of links.entries()) link.addEventListener("click", event => {
  event.preventDefault();
  pane.scrollTop += sections[index].getBoundingClientRect().top - pane.getBoundingClientRect().top;
  update();
});
"""),
    "visible-key": Pattern(
        "Campo con control para mostrar la contraseña", "formularios",
        "Campo de formulario de muestra con botón para alternar contraseña oculta y visible.",
        "sass/components/forms/_input-fields.scss", "password",
        """<section class="key-demo" data-visible-password>
<label for="sample-access">Contraseña de muestra</label>
<div class="key-actions"><input id="sample-access" type="password" value="taller-ficticio" autocomplete="off">
<button class="btn" type="button" id="access-toggle" aria-pressed="false" aria-controls="sample-access">Mostrar</button></div>
<output id="access-state" aria-live="polite">Contraseña oculta.</output></section>""",
        """
const field = document.querySelector("#sample-access");
const toggle = document.querySelector("#access-toggle");
toggle.addEventListener("click", () => {
  const visible = field.type === "password";
  field.type = visible ? "text" : "password";
  toggle.textContent = visible ? "Ocultar" : "Mostrar";
  toggle.setAttribute("aria-pressed", String(visible));
  document.querySelector("#access-state").value = visible ? "Contraseña visible." : "Contraseña oculta.";
});
"""),
}

READING_SCOPE = {
    "pure-layouts": """
<style>
body.reference-pure-layouts{background:var(--vt-bg,#eaf1f3);color:var(--vt-fg,#263944);font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-pure-layouts :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);font-weight:680;}
.reference-pure-layouts :is(.message-workspace,.manual-paper,.editorial-index){display:grid;grid-template-columns:minmax(0,1fr);
gap:1rem;letter-spacing:normal;align-items:start;font-family:inherit;}
.reference-pure-layouts .pure-g > *{width:auto;min-width:0;letter-spacing:normal;font-family:inherit;}
.reference-pure-layouts :is(.message-list,.email-content,.manual-index,.manual-copy,.editorial-sidebar,.post){
background:var(--vt-panel,#f6fafb);color:inherit;border:1px solid var(--vt-line,#c4d2d7);border-radius:var(--vt-radius,8px);
padding:1rem;}
.reference-pure-layouts :is(.message-list ul,.pure-menu-list){list-style:none;padding-inline-start:0;margin-block:.6rem;}
.reference-pure-layouts :is(.pure-button,.pure-menu-link,select){border-radius:var(--vt-radius,6px);color:inherit;}
.reference-pure-layouts .email-item{display:flex;justify-content:space-between;gap:.45rem;min-height:44px;
width:100%;margin-bottom:.4rem;background:var(--vt-soft,#dceaf0);white-space:normal;text-align:start;}
.reference-pure-layouts .email-item span{font-size:.84rem;}
.reference-pure-layouts .email-item[aria-current],.reference-pure-layouts #mark-read{
background:var(--vt-primary,#32647b);color:var(--vt-on-primary,#f0fafc);}
.reference-pure-layouts .email-item[data-unread=true]{font-weight:660;}
.reference-pure-layouts .inbox-filter{display:flex;align-items:center;gap:.5rem;min-height:44px;}
.reference-pure-layouts #mark-read:disabled{opacity:.55;}
.reference-pure-layouts .pure-menu-link{display:flex;align-items:center;min-height:44px;padding:.45rem .6rem;}
.reference-pure-layouts .pure-menu-link:hover{background:var(--vt-soft,#dceaf0);}
.reference-pure-layouts .manual-copy section:target{outline:2px solid var(--vt-primary,#32647b);outline-offset:.25rem;}
.reference-pure-layouts .manual-copy section+section{margin-top:1.75rem;}
.reference-pure-layouts .manual-copy summary{min-height:44px;cursor:pointer;}
.reference-pure-layouts .editorial-sidebar select{display:block;min-height:44px;width:100%;margin-block:.35rem;
background:var(--vt-panel,#f6fafb);border:1px solid var(--vt-muted,#56717c);padding:.35rem;}
.reference-pure-layouts .post + .post{margin-top:.75rem;}
.reference-pure-layouts .post time{color:var(--vt-muted,#56717c);}
.reference-pure-layouts .post h2{margin-block:.35rem;}
.reference-pure-layouts :is(button,input,select,a,summary):focus-visible{outline:2px solid currentColor;outline-offset:3px;}
@media(min-width:42rem){
.reference-pure-layouts .message-workspace{grid-template-columns:minmax(12rem,1fr) minmax(0,1.8fr);}
.reference-pure-layouts :is(.manual-paper,.editorial-index){grid-template-columns:minmax(11rem,1fr) minmax(0,2.1fr);}
}
</style>
""",
    "materialize-css": """
<style>
body.reference-materialize-css{background:var(--vt-bg,#edf2f0);color:var(--vt-fg,#243a36);font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-materialize-css :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);}
.reference-materialize-css :is(.card,.time-window,.tracker-content,dialog[open]){
background:var(--vt-panel,#f6faf7);color:inherit;border:1px solid var(--vt-line,#c8d3ce);border-radius:var(--vt-radius,8px);}
.reference-materialize-css :is(.btn,.btn-floating){background:var(--vt-primary,#286859);color:var(--vt-on-primary,#f2faf6);
font-family:inherit;min-height:44px;border-radius:var(--vt-radius,8px);}
.reference-materialize-css :is(button,input,select,a):focus-visible{outline:2px solid currentColor;outline-offset:3px;}
.reference-materialize-css :is(.time-window,.key-demo,.sample-inspection,.shortcut-demo,.section-tracker){max-width:40rem;}
.reference-materialize-css :is(label,.tracker-links a){color:inherit;font:inherit;}
.reference-materialize-css :is(input[type=time],input[type=password],input[type=text],select.browser-default){
background:var(--vt-panel,#f6faf7);color:inherit;border:1px solid var(--vt-muted,#52716a);
border-radius:var(--vt-radius,6px);min-height:44px;padding:.4rem .55rem;font:inherit;box-sizing:border-box;}
.reference-materialize-css .time-window{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,8rem),1fr));
align-items:start;gap:1rem;padding:1rem;}
.reference-materialize-css .time-window label{display:block;margin-bottom:.3rem;}
.reference-materialize-css .end-time p,.reference-materialize-css .end-time output{margin:0;}
.reference-materialize-css .end-time output{font-size:1.4rem;font-weight:650;}
.reference-materialize-css .shortcut-demo{position:relative;padding-bottom:3.5rem;}
.reference-materialize-css .shortcut-tray{position:absolute;inset:auto 0 0 auto;z-index:2;display:grid;justify-items:end;}
.reference-materialize-css .shortcut-tray .btn-floating{width:3rem;height:3rem;font-size:1.5rem;}
.reference-materialize-css .shortcut-tray ul:not([hidden]){position:absolute;inset:auto 0 3.2rem auto;display:grid;gap:.3rem;
width:max-content;margin:0;padding:.3rem;visibility:visible;text-align:end;}
.reference-materialize-css .shortcut-tray li{display:block;margin:0;}
.reference-materialize-css .shortcut-tray li button{opacity:1;transform:none;}
.reference-materialize-css .sample-inspection figure{margin:0 0 .75rem;}
.reference-materialize-css .sample-coating{height:clamp(7rem,21vw,13rem);border-radius:var(--vt-radius,8px);
background:linear-gradient(145deg,#2c5661,#64898b 49%,#b5b883 50%,#6b8158 72%,#426665 73%);}
.reference-materialize-css dialog[open]{inset:0;max-width:min(90vw,38rem);padding:1rem;margin:auto;}
.reference-materialize-css dialog[open] .sample-coating{height:clamp(10rem,55vh,23rem);}
.reference-materialize-css dialog[open]::backdrop{background:#203230a0;}
.reference-materialize-css .tracker-links{display:flex;flex-wrap:wrap;gap:.4rem;background:none;box-shadow:none;
height:auto;line-height:normal;padding:.3rem 0;}
.reference-materialize-css .tracker-links a{display:flex;align-items:center;min-height:44px;padding:.4rem .6rem;
border-radius:var(--vt-radius,5px);color:inherit;}
.reference-materialize-css .tracker-links a[aria-current]{background:var(--vt-primary,#286859);color:var(--vt-on-primary,#f2faf6);}
.reference-materialize-css .tracker-content{max-height:11rem;overflow:auto;}
.reference-materialize-css .tracker-content section{min-height:11rem;padding:.7rem 1rem;}
.reference-materialize-css .key-actions{display:flex;align-items:center;gap:.55rem;margin-top:.4rem;}
.reference-materialize-css .key-actions input{min-width:0;margin-bottom:0;}
</style>
""",
}

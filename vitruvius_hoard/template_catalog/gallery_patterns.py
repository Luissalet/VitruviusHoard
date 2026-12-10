"""Editable gallery, profile and control patterns with local style assets."""

from .service_patterns import Pattern

SPECTRE = {
    "inventory-autocomplete": Pattern(
        "Autocompletar piezas con el teclado", "inventario",
        "Campo de inventario con sugerencias, selección por flechas, Intro y aviso de resultados.",
        "docs/experimentals/autocomplete.html", "form-autocomplete",
        """<section class="form-autocomplete inventory-search" data-inventory-combobox><div class="form-group">
<label class="form-label" for="stock-find">Pieza de inventario</label>
<input class="form-input" id="stock-find" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="stock-options" autocomplete="off"></div>
<ul class="menu" id="stock-options" role="listbox" aria-label="Piezas sugeridas" hidden>
<li class="menu-item" id="stock-board" role="option">Tablero de abedul</li>
<li class="menu-item" id="stock-sheet" role="option">Chapa de latón</li>
<li class="menu-item" id="stock-paper" role="option">Papel de algodón</li></ul>
<output aria-live="polite" id="stock-choice"></output></section>""",
        """
const input = document.querySelector("#stock-find");
const list = document.querySelector("#stock-options");
const status = document.querySelector("#stock-choice");
const options = [...list.querySelectorAll("[role=option]")];
let matches = [], selected = -1;
const fold = value => value.normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();
function close() {
  list.hidden = true;
  input.setAttribute("aria-expanded", "false");
  input.removeAttribute("aria-activedescendant");
  selected = -1;
}
function choose(option) {
  input.value = option.textContent.trim();
  status.value = "Pieza elegida: " + input.value + ".";
  close(); input.focus();
}
input.addEventListener("input", () => {
  const query = fold(input.value.trim());
  matches = options.filter(option => query && fold(option.textContent).includes(query));
  for (const option of options) {
    option.hidden = !matches.includes(option);
    option.removeAttribute("aria-selected");
  }
  selected = -1;
  input.removeAttribute("aria-activedescendant");
  list.hidden = !matches.length;
  input.setAttribute("aria-expanded", String(!list.hidden));
  status.value = query && !matches.length ? "No hay piezas que coincidan." : "";
});
input.addEventListener("keydown", event => {
  if (event.key === "Escape") { close(); return; }
  if (list.hidden) return;
  if (event.key === "Enter" && selected >= 0) { event.preventDefault(); choose(matches[selected]); }
  if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
  event.preventDefault();
  const down = event.key === "ArrowDown";
  selected = selected < 0 ? (down ? 0 : matches.length - 1)
    : (selected + (down ? 1 : -1) + matches.length) % matches.length;
  for (const option of matches) option.setAttribute("aria-selected", String(option === matches[selected]));
  input.setAttribute("aria-activedescendant", matches[selected].id);
});
for (const option of options) option.addEventListener("click", () => choose(option));
"""),
    "finish-comparison": Pattern(
        "Comparador visual antes y después", "estudio creativo",
        "Deslizador de comparación visual para revelar una segunda muestra de acabado.",
        "docs/experimentals/comparison.html", "comparison-slider",
        """<figure class="finish-demo" data-finish-comparison>
<div class="comparison-slider finish-surface" id="finish-surface" role="img" aria-label="Comparación de una muestra mate y pulida">
<div class="finish-layer finish-matte"></div><div class="finish-layer finish-polished"></div></div>
<figcaption><div class="finish-labels"><span>Mate</span><span>Pulido</span></div>
<label for="finish-reveal">Muestra pulida visible</label>
<input id="finish-reveal" type="range" min="0" max="100" step="5" value="50">
<output id="finish-percent" for="finish-reveal">50 % de pulido visible</output></figcaption></figure>""",
        """
const range = document.querySelector("#finish-reveal");
range.addEventListener("input", () => {
  document.querySelector("#finish-surface").style.setProperty("--reveal", range.value + "%");
  document.querySelector("#finish-percent").value = range.value + " % de pulido visible";
});
"""),
    "reset-empty": Pattern(
        "Resultados vacíos que se pueden recuperar", "filtros",
        "Estado vacío con explicación y botón para quitar filtros y recuperar las fichas de muestra.",
        "docs/components/empty.html", "empty-action",
        """<section data-reset-empty><div class="ref-actions"><label class="form-checkbox">
<input id="top-stock" type="checkbox" checked><i class="form-icon"></i> Solo piezas disponibles hoy</label></div>
<div class="empty" id="empty-stock"><p class="empty-title">No quedan piezas para hoy</p>
<p class="empty-subtitle">Quita el filtro para consultar las próximas entradas.</p>
<div class="empty-action"><button class="btn btn-primary" type="button" id="reset-stock">Quitar filtro</button></div></div>
<ul id="future-stock" hidden><li>Cartón de encuadernación · jueves</li><li>Muestra de nogal · viernes</li></ul>
<output aria-live="polite" id="stock-results"></output></section>""",
        """
const checkbox = document.querySelector("#top-stock");
function showStock() {
  document.querySelector("#future-stock").hidden = checkbox.checked;
  document.querySelector("#empty-stock").hidden = !checkbox.checked;
  document.querySelector("#stock-results").value = checkbox.checked ? "Sin resultados" : "2 próximas entradas";
}
checkbox.addEventListener("change", showStock);
document.querySelector("#reset-stock").addEventListener("click", () => {
  checkbox.checked = false; showStock(); checkbox.focus();
});
"""),
    "day-availability": Pattern(
        "Agenda de turnos por día", "reservas",
        "Bloque de reserva con selector de día y horas disponibles, incluida una jornada sin huecos.",
        "docs/experimentals/calendars.html", "calendar-date",
        """<section class="availability-example" data-day-availability>
<div class="calendar"><h2 class="calendar-nav">Turnos de la sala</h2>
<div class="availability-days" role="group" aria-label="Días disponibles">
<button type="button" class="btn date-item" data-day="monday" aria-pressed="true">Lun 11</button>
<button type="button" class="btn date-item" data-day="tuesday" aria-pressed="false">Mar 12</button>
<button type="button" class="btn date-item" data-day="wednesday" aria-pressed="false">Mié 13</button></div></div>
<section class="availability-panel" id="days-monday"><h2>Lunes 11</h2>
<button class="btn" type="button" data-slot="Lun 11, 10:00">10:00</button><button class="btn" type="button" data-slot="Lun 11, 12:00">12:00</button></section>
<section class="availability-panel" id="days-tuesday" hidden><h2>Martes 12</h2><p>No quedan huecos.</p></section>
<section class="availability-panel" id="days-wednesday" hidden><h2>Miércoles 13</h2>
<button class="btn" type="button" data-slot="Mié 13, 16:00">16:00</button></section>
<output id="slot-choice" aria-live="polite"></output></section>""",
        """
const days = [...document.querySelectorAll("[data-day]")];
for (const day of days) day.addEventListener("click", () => {
  for (const tab of days) {
    tab.setAttribute("aria-pressed", String(tab === day));
    document.getElementById("days-" + tab.dataset.day).hidden = tab !== day;
  }
});
for (const slot of document.querySelectorAll("[data-slot]")) slot.addEventListener("click", () => {
  document.querySelector("#slot-choice").value = "Turno elegido: " + slot.dataset.slot + ".";
});
"""),
    "inspection-drawer": Pattern(
        "Panel lateral de inspección con scroll", "herramientas",
        "Panel lateral con detalles desplazables, barra de controles y cierre por teclado.",
        "docs/experimentals/off-canvas.html", "off-canvas-sidebar",
        """<section class="inspection-example" data-inspection-drawer>
<p>Selecciona la ficha para consultar sus medidas sin abandonar el panel.</p>
<button class="btn btn-primary" id="inspect-open" type="button" aria-controls="sample-inspector" aria-haspopup="dialog">Abrir detalles de la pieza</button>
<dialog class="off-canvas-sidebar inspection-dialog" id="sample-inspector" aria-labelledby="sample-inspector-title">
<header class="inspection-bar"><h2 id="sample-inspector-title">Medidas de la pieza</h2>
<button class="btn" id="inspect-close" type="button" aria-label="Cerrar detalles">Cerrar</button></header>
<div class="inspection-scroll" tabindex="0" aria-label="Detalle desplazable"><dl>
<dt>Soporte</dt><dd>Cartón de 2 mm. Comprueba los cantos antes de montar.</dd>
<dt>Plancha</dt><dd>120 × 210 mm. Coloca la guía en la marca interior.</dd>
<dt>Presión</dt><dd>Dos pasadas suaves y una prueba sobre papel de descarte.</dd>
<dt>Acabado</dt><dd>Deja reposar hasta que las dos caras estén secas.</dd>
<dt>Registro</dt><dd>Anota el grosor final y la tolerancia de la muestra.</dd></dl></div></dialog></section>""",
        """
const drawer = document.querySelector("#sample-inspector");
const button = document.querySelector("#inspect-open");
button.addEventListener("click", () => drawer.showModal());
document.querySelector("#inspect-close").addEventListener("click", () => drawer.close());
drawer.addEventListener("close", () => button.focus());
"""),
}

NORDIC = {
    "collection-shop": Pattern(
        "Escaparate de colecciones con carrusel", "tienda",
        "Página con carrusel de colecciones, filtro de productos por colección y contador de cesta.",
        "index.html#store", 'id="store"',
        """<nav class="toolbox-nav" aria-label="Secciones de tienda"><strong>Papel de estación</strong><a href="#store">Colecciones</a>
<output id="basket-count" aria-live="polite">Cesta · 0</output></nav>
<section class="shop-hero" data-cover-carousel aria-label="Colecciones destacadas">
<div class="hero-print hero-grid" data-slide="paper"><div><h2>Papel de invierno</h2><p>Fichas y pliegos para tiradas cortas.</p></div></div>
<div class="hero-print hero-wood" data-slide="wood" hidden><div><h2>Cuadernos de corte</h2><p>Tapas, lomos y muestras de taller.</p></div></div>
<div class="carousel-controls"><button type="button" data-slide-index="0" aria-pressed="true">Papel</button>
<button type="button" data-slide-index="1" aria-pressed="false">Cuadernos</button></div></section>
<section id="store" data-collection-filter><div class="shop-heading"><h2>Colecciones</h2>
<label>Mostrar <select id="shop-collection"><option value="">Todo</option><option value="paper">Papel</option><option value="wood">Cuadernos</option></select></label></div>
<div class="shop-grid">
<article data-catalog-item="paper"><div class="sample-art paper-art"></div><h3>Pliego moteado</h3><p>8 €</p><button type="button" data-add-product>Añadir pliego</button></article>
<article data-catalog-item="wood"><div class="sample-art wood-art"></div><h3>Cuaderno cosido</h3><p>18 €</p><button type="button" data-add-product>Añadir cuaderno</button></article>
<article data-catalog-item="paper"><div class="sample-art mint-art"></div><h3>Tarjetas de algodón</h3><p>12 €</p><button type="button" data-add-product>Añadir tarjetas</button></article>
</div></section>""",
        """
const slides = [...document.querySelectorAll("[data-slide]")];
const buttons = [...document.querySelectorAll("[data-slide-index]")];
for (const button of buttons) button.addEventListener("click", () => {
  for (const control of buttons) control.setAttribute("aria-pressed", String(control === button));
  slides.forEach((slide, index) => { slide.hidden = Number(button.dataset.slideIndex) !== index; });
});
const category = document.querySelector("#shop-collection");
category.addEventListener("change", () => {
  for (const card of document.querySelectorAll("[data-catalog-item]")) {
    card.hidden = Boolean(category.value) && card.dataset.catalogItem !== category.value;
  }
});
let count = 0;
for (const button of document.querySelectorAll("[data-add-product]")) button.addEventListener("click", () => {
  document.querySelector("#basket-count").value = "Cesta · " + ++count;
});
""", kind="page"),
    "sortable-cards": Pattern(
        "Fichas de producto ordenables por precio", "tienda",
        "Cuadrícula de fichas de producto con muestra, precio y orden ascendente o descendente.",
        "index.html#store", "flex flex-wrap",
        """<section data-price-sort><div class="shop-heading"><h2>Productos de encuadernación</h2>
<label for="product-order">Orden de precios</label><select id="product-order">
<option value="asc">De menor a mayor</option><option value="desc">De mayor a menor</option></select></div>
<div class="shop-grid" id="product-cards">
<article data-price="8"><div class="sample-art paper-art"></div><h3>Pliego moteado</h3><p>8 €</p></article>
<article data-price="12"><div class="sample-art mint-art"></div><h3>Tarjetas de algodón</h3><p>12 €</p></article>
<article data-price="18"><div class="sample-art wood-art"></div><h3>Cuaderno cosido</h3><p>18 €</p></article>
</div><output id="product-order-status" aria-live="polite">En orden ascendente</output></section>""",
        """
const order = document.querySelector("#product-order");
const grid = document.querySelector("#product-cards");
order.addEventListener("change", () => {
  const descending = order.value === "desc";
  const cards = [...grid.children].sort((a, b) => (descending ? -1 : 1) * (a.dataset.price - b.dataset.price));
  for (const card of cards) grid.appendChild(card);
  document.querySelector("#product-order-status").value = descending ? "En orden descendente" : "En orden ascendente";
});
"""),
}

PROFILE = {
    "public-contact": Pattern(
        "Perfil público con trabajo y contacto", "perfil",
        "Página de perfil con una presentación, enlaces a trabajos y un contacto que se puede desplegar.",
        "index.html", 'id="profile"',
        """<article class="profile-sheet" data-contact-profile>
<div class="profile-portrait" role="img" aria-label="Marca geométrica del estudio"></div>
<div class="profile-copy"><header><p class="profile-role">Encuadernación y artes gráficas</p><h2>Estudio Ladera</h2>
<p>Cuadernos de tirada corta, pruebas de color y exposiciones de papel.</p></header>
<nav class="profile-links" aria-label="Trabajo del estudio"><a href="#profile-work">Trabajos recientes</a><a href="#profile-contact">Contacto</a></nav>
</div></article>
<section class="profile-work" id="profile-work"><h2>Trabajos recientes</h2>
<ul><li>Cuaderno cosido con cubierta tintada.</li><li>Muestras de papel por gramaje y textura.</li></ul></section>
<details id="profile-contact" data-contact-disclosure><summary>Ver datos de contacto</summary>
<address>Correo de muestra: contacto@example.test<br>Atención de lunes a jueves.</address></details>""", kind="page"),
}

GALLERY_SCOPE = {
    "spectre": """
<style>
body.reference-spectre{background:var(--vt-bg,#eaf2f3);color:var(--vt-fg,#223637);
font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-spectre :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);font-weight:680;}
.reference-spectre :is(.empty,.calendar,.availability-panel,dialog[open],.menu){background:var(--vt-panel,#f5faf9);
color:inherit;border:1px solid var(--vt-line,#bccdcd);border-radius:var(--vt-radius,8px);}
.reference-spectre :is(.btn,.form-input){border-color:var(--vt-muted,#526c6c);border-radius:var(--vt-radius,5px);color:inherit;}
.reference-spectre .form-input{background:var(--vt-panel,#f5faf9);max-width:28rem;}
.reference-spectre .btn{background:var(--vt-panel,#f5faf9);font-family:inherit;padding-inline:.7rem;min-height:44px;}
.reference-spectre :is(.btn-primary,.btn[aria-pressed=true],[role=option][aria-selected=true]){
background:var(--vt-primary,#316062);color:var(--vt-on-primary,#f0f8f8);}
.reference-spectre :is(.btn,input):focus-visible{outline:2px solid currentColor;outline-offset:3px;}
.reference-spectre .inventory-search{max-width:28rem;}
.reference-spectre [role=listbox]{max-width:28rem;padding:.3rem;}
.reference-spectre [role=option]{min-height:44px;padding:.45rem .65rem;cursor:pointer;border-radius:var(--vt-radius,4px);}
.reference-spectre .finish-demo,.reference-spectre .availability-example{max-width:38rem;margin-inline:0;}
.reference-spectre .finish-surface{height:clamp(9rem,33vw,16rem);overflow:hidden;border-radius:var(--vt-radius,8px);}
.reference-spectre .finish-layer{position:absolute;inset:0;}
.reference-spectre .finish-matte{background:radial-gradient(ellipse at 38% 30%,#bb977b,#97664b 69%,#754d37);}
.reference-spectre .finish-polished{background:linear-gradient(132deg,#81513c,#b98363 42%,#e0ad84 51%,#a56d4f 64%,#6e472f);
clip-path:inset(0 0 0 calc(100% - var(--reveal,50%)));}
.reference-spectre .finish-labels{display:flex;justify-content:space-between;margin-block:.6rem 1rem;}
.reference-spectre input[type=range]{display:block;width:100%;accent-color:var(--vt-primary,#316062);}
.reference-spectre .empty{max-width:35rem;padding:1.55rem;}
.reference-spectre .empty-title{font-size:1.3rem;font-weight:650;}
.reference-spectre .empty-subtitle{color:inherit;}
.reference-spectre .calendar{width:100%;padding:.85rem;}
.reference-spectre .calendar-nav{background:none;color:inherit;padding:0;}
.reference-spectre .availability-days{display:flex;flex-wrap:wrap;gap:.45rem;}
.reference-spectre .availability-panel{padding:.85rem;margin-top:.85rem;}
.reference-spectre dialog.inspection-dialog[open]{position:fixed;inset:0 0 0 auto;margin:0;
width:min(100%,25rem);max-height:100dvh;transform:none;visibility:visible;padding:1rem;}
.reference-spectre dialog::backdrop{background:#1b2b35a0;}
.reference-spectre .inspection-bar{display:flex;justify-content:space-between;align-items:center;gap:.5rem;}
.reference-spectre .inspection-scroll{max-height:11rem;overflow:auto;padding-right:.6rem;}
.reference-spectre .inspection-scroll dt{font-weight:650;}
.reference-spectre .inspection-scroll dd{margin:0 0 1rem;}
</style>
""",
}

AUTHORED_STYLES = {
    "nordic-store": """
body.reference-nordic-store{background:var(--vt-bg,#e9f0ed);color:var(--vt-fg,#233832);
font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-nordic-store :is(h1,h2,h3){font-family:var(--vt-heading,Cambria,serif);}
.reference-nordic-store .toolbox-nav,.reference-nordic-store .shop-heading{display:flex;align-items:center;
gap:.5rem 1rem;flex-wrap:wrap;padding:.5rem 0;}
.reference-nordic-store .toolbox-nav a{color:inherit;display:inline-flex;align-items:center;min-height:44px;}
.reference-nordic-store .toolbox-nav output{margin:0 0 0 auto;}
.reference-nordic-store .toolbox-nav strong{font-weight:720;}
.reference-nordic-store .hero-print{min-height:15rem;display:grid;align-content:end;overflow:hidden;
padding:1.25rem;border-radius:var(--vt-radius,8px);background:#497066;color:#f0faf2;}
.reference-nordic-store .hero-grid{background:linear-gradient(140deg,#244a40 20%,#45736b 60%,#689888);}
.reference-nordic-store .hero-wood{background:linear-gradient(148deg,#50392c 18%,#86634b 62%,#bd9b79);}
.reference-nordic-store .hero-print>div{max-width:23rem;}
.reference-nordic-store .hero-print h2{color:inherit;font-size:clamp(1.5rem,5vw,2.4rem);margin-block:0 .4rem;}
.reference-nordic-store .hero-print p{margin:0;}
.reference-nordic-store :is(.carousel-controls,.shop-grid){display:grid;gap:.75rem;}
.reference-nordic-store .carousel-controls{grid-template-columns:repeat(2,minmax(0,1fr));margin-top:.5rem;}
.reference-nordic-store .shop-heading h2{margin-block:1.1rem;}
.reference-nordic-store .shop-heading select{color:inherit;margin-inline-start:.35rem;min-height:44px;}
.reference-nordic-store :is(button,select){background:var(--vt-panel,#f4fbf7);color:inherit;font:inherit;
border:1px solid var(--vt-muted,#506c61);padding:.5rem .75rem;border-radius:var(--vt-radius,6px);}
.reference-nordic-store button[aria-pressed=true],.reference-nordic-store #store article:first-child button{
background:var(--vt-primary,#256756);color:var(--vt-on-primary,#f3fbf7);}
.reference-nordic-store .shop-grid{grid-template-columns:repeat(auto-fit,minmax(min(100%,13rem),1fr));}
.reference-nordic-store .shop-grid article{min-width:0;background:var(--vt-panel,#f4fbf7);
padding:.75rem;border:1px solid var(--vt-line,#b9cbc2);border-radius:var(--vt-radius,8px);}
.reference-nordic-store .shop-grid h3{margin-block:.75rem .25rem;font-size:1.2rem;}
.reference-nordic-store .shop-grid p{margin-block:.25rem .75rem;}
.reference-nordic-store .sample-art{height:9rem;border-radius:var(--vt-radius,5px);}
.reference-nordic-store .paper-art{background:linear-gradient(145deg,#c7a779 54%,#e4cda6 55%,#f0e2c9 80%,#c2af8c 81%);}
.reference-nordic-store .wood-art{background:linear-gradient(115deg,#523c30 17%,#876d53 18%,#a5825d 50%,#c7a883 51%,#93765c 80%);}
.reference-nordic-store .mint-art{background:linear-gradient(25deg,#577e71 32%,#8caa91 33%,#c1d0aa 72%,#95baaa 73%);}
@media(min-width:46rem){
.reference-nordic-store #store .shop-grid{grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);}
.reference-nordic-store #store article:first-child{grid-row:span 2;}
.reference-nordic-store #store article:first-child .sample-art{height:13rem;}
.reference-nordic-store #store article:not(:first-child){display:grid;grid-template-columns:minmax(5rem,.75fr) minmax(0,1fr);column-gap:.75rem;}
.reference-nordic-store #store article:not(:first-child) .sample-art{grid-row:span 3;height:100%;min-height:6rem;}
.reference-nordic-store #store article:not(:first-child) button{justify-self:start;}
}
""",
    "toolbox-profile": """
body.reference-toolbox-profile{background:var(--vt-bg,#e9eef0);color:var(--vt-fg,#243448);
font-family:var(--vt-body,"Trebuchet MS",sans-serif);}
.reference-toolbox-profile :is(h1,h2){font-family:var(--vt-heading,Cambria,serif);font-weight:680;}
.reference-toolbox-profile .profile-sheet{display:grid;grid-template-columns:minmax(9rem,1fr) minmax(0,2fr);
border:1px solid var(--vt-line,#c4d2d8);border-radius:var(--vt-radius,9px);overflow:hidden;
background:var(--vt-panel,#f6fafb);}
.reference-toolbox-profile .profile-portrait{min-height:13rem;
background:linear-gradient(155deg,#334253 10%,#5f7384 49%,#b1b8ab 50%,#c9d2b9 74%,#527170 75%);}
.reference-toolbox-profile .profile-copy{padding:1.2rem;}
.reference-toolbox-profile .profile-role{margin:0;color:var(--vt-muted,#546678);}
.reference-toolbox-profile .profile-links{display:flex;gap:.55rem;flex-wrap:wrap;}
.reference-toolbox-profile .profile-links a,.reference-toolbox-profile summary{
display:inline-flex;align-items:center;min-height:44px;color:inherit;}
.reference-toolbox-profile :is(.profile-work,details){margin-top:1.25rem;}
.reference-toolbox-profile address{margin-block:.4rem;font-style:normal;}
@media(max-width:550px){.reference-toolbox-profile .profile-sheet{grid-template-columns:1fr;}
.reference-toolbox-profile .profile-portrait{min-height:9rem;}}
""",
}

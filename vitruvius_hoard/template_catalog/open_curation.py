
"""Make selected open site examples usable with fictional content and local actions."""

from html import escape
from pathlib import PurePosixPath
import re

from .normalize import HEAD


THEMES = {
    "academy": ("#f0f3e8", "#213631", "#456252", "#365c39", "#f7f9f2"),
    "canopy": ("#eef2ed", "#162a27", "#3d544c", "#255653", "#f6f8f2"),
    "docs": ("#f0f4f8", "#1a2c39", "#40576b", "#285780", "#f7f9fb"),
    "market": ("#f4f0e9", "#282b28", "#4b5a51", "#36594a", "#f7f7ef"),
    "01-atelier-nord": ("#eff2ee", "#222d2d", "#475955", "#315348", "#f9faf3"),
    "02-meridian": ("#17242d", "#e7f0f2", "#b2c7ca", "#aad7d4", "#1d3139"),
    "07-sunday-review": ("#f6f1e7", "#2d3030", "#4c5352", "#3f5965", "#f8f5ee"),
    "13-tidewatch": ("#edf3f7", "#23333d", "#4d616e", "#285776", "#f7fafb"),
    "26-press-room": ("#eef1e6", "#2d3723", "#4d5845", "#3d562d", "#f6f9ed"),
    "45-the-register": ("#eaf0ee", "#1e3434", "#425a59", "#315b56", "#f5f8ee"),
    "49-warden-light": ("#eef2ef", "#233730", "#465d51", "#255848", "#f7f9f3"),
}


STYLE = """
<style>
body.oc{margin:0;background:var(--paper);color:var(--ink);font:1rem/1.6 "Segoe UI",sans-serif;
font-family:var(--vt-body,"Segoe UI",sans-serif)}
.oc nav,.oc main{width:min(calc(100% - 2rem),67rem);margin-inline:auto}
.oc nav{position:static;display:flex;flex-wrap:wrap;gap:.45rem 1rem;padding-block:1rem;border-bottom:1px solid var(--line)}
.oc nav a,.oc .oc-action{display:inline-flex;align-items:center;min-height:44px}
.oc main{padding-block:clamp(2rem,6vw,5rem)}
.oc h1,.oc h2,.oc h3{color:inherit;line-height:1.13;text-transform:none;letter-spacing:normal;
font-family:var(--vt-heading,inherit)}
.oc h1{font-size:clamp(2.2rem,6vw,4.35rem);max-width:22ch;margin:0 0 .75rem}
.oc h2{font-size:clamp(1.35rem,4vw,2rem);margin:0 0 .65rem}
.oc p{max-width:62ch;margin:.4rem 0 1rem}
.oc a{color:var(--accent);text-decoration:underline;text-underline-offset:.2em}
.oc section{padding-block:1.35rem;border-bottom:1px solid var(--line)}
.oc .oc-intro{padding-bottom:1.5rem;margin-bottom:1rem;border-bottom:1px solid var(--line)}
.oc .oc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:1.5rem}
.oc .oc-grid>*{min-width:0}
.oc .oc-card{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:1.25rem}
.oc :is(input,textarea,select,button){font:inherit;color:var(--ink);max-width:100%}
.oc :is(input,textarea,select):not([type=checkbox]){background:var(--card);border:1px solid var(--line);padding:.5rem .7rem;
min-height:44px;display:block;width:100%;margin:.35rem 0 .8rem;border-radius:var(--radius)}
.oc button{min-height:44px;background:var(--accent);color:var(--starter-on-accent,var(--card));border:0;
border-radius:var(--radius);padding:.55rem .95rem;cursor:pointer}
.oc button:focus-visible,.oc a:focus-visible{outline:2px solid currentColor;outline-offset:3px}
.oc form{max-width:36rem}
.oc label,.oc output{display:block}
.oc input[type=checkbox]{width:1.25rem;height:1.25rem;vertical-align:middle}
.oc .oc-check{display:flex;gap:.75rem;align-items:center;min-height:44px}
.oc pre{margin:1rem 0;padding:1rem;background:var(--card);border:1px solid var(--line);max-width:100%;white-space:pre-wrap;
overflow-wrap:anywhere;border-radius:var(--radius);color:var(--ink)}
.oc img{display:block;width:100%;height:auto;border-radius:var(--radius)}
.oc table{width:100%;border-collapse:collapse;line-height:1.45}
.oc :is(th,td){padding:.55rem .45rem;border-bottom:1px solid var(--line);text-align:left;color:var(--ink)}
.oc .oc-table{overflow:auto}
.oc dl div{display:grid;grid-template-columns:1fr 1fr;padding-block:.65rem;border-bottom:1px solid var(--line)}
.oc .oc-editorial h1{font-family:var(--vt-heading,Georgia),serif}
.oc .oc-lines{display:grid;gap:1.25rem}
.oc .oc-lines article{padding:.75rem 0;border-bottom:1px solid var(--line)}
.oc summary{min-height:44px;cursor:pointer}
</style>
"""


def page(raw, group, title, links, content, *, script=""):
    head = HEAD.search(raw)
    if not head:
        raise ValueError("No se encontró la cabecera de la página de origen.")
    styles = "".join(re.findall(r'<link\b[^>]*\brel="stylesheet"[^>]*>', head[1], re.I))
    paper, ink, muted, accent, card = THEMES[group]
    on_accent = paper if group == "02-meridian" else card
    palette = (f"<style>:root{{--paper:{paper};--ink:{ink};--muted:{muted};--accent:{accent};"
               f"--card:{card};--line:{muted};--radius:8px;--starter-on-accent:{on_accent}}}</style>")
    nav = "".join(f'<a href="{escape(href, quote=True)}">{escape(label)}</a>' for label, href in links)
    return (f'<html lang="es"><head><title>{escape(title)}</title>{styles}{palette}{STYLE}</head>'
            f'<body class="oc"><nav aria-label="Navegación principal">{nav}</nav>{content}{script}</body></html>')


def intro(title, text):
    return f'<header class="oc-intro"><h1>{escape(title)}</h1><p>{escape(text)}</p></header>'


def article(title, text, *, css=""):
    return f'<article class="{css}"><h2>{escape(title)}</h2><p>{escape(text)}</p></article>'


def form(label, fields):
    return (f'<form data-starter-demo>{fields}<button type="submit">{escape(label)}</button>'
            '<output aria-live="polite"></output></form>')


CURRICULUM = """<section>
<h2>Lecciones</h2>
<label class="oc-check"><input type="checkbox" data-lesson="sistema"> Organizar un sistema de medidas</label>
<label class="oc-check"><input type="checkbox" data-lesson="ritmo"> Ajustar el ritmo de lectura</label>
<progress max="2" value="0" aria-label="Progreso de lecciones"></progress><output data-progress>0 de 2 lecciones</output>
</section>"""
PROGRESS = """<script>
const lessons = [...document.querySelectorAll("[data-lesson]")];
if (lessons.length) {
  let completion = new Set(JSON.parse(localStorage.getItem("layout-lessons") || "[]"));
  const update = () => {
    lessons.forEach((lesson) => { lesson.checked = completion.has(lesson.dataset.lesson); });
    document.querySelector("progress").value = completion.size;
    document.querySelector("[data-progress]").textContent = completion.size + " de " + lessons.length + " lecciones";
  };
  lessons.forEach((lesson) => lesson.addEventListener("change", () => {
    if (lesson.checked) completion.add(lesson.dataset.lesson);
    else completion.delete(lesson.dataset.lesson);
    localStorage.setItem("layout-lessons", JSON.stringify([...completion]));
    update();
  }));
  update();
}
</script>"""
CART = """<script>
let quantity = Number(localStorage.getItem("ceramics-quantity")) || 0;
const updateCart = () => {
  document.querySelectorAll("[data-quantity]").forEach((item) => { item.textContent = quantity; });
  document.querySelectorAll("[data-total]").forEach((item) => { item.textContent = (quantity * 18) + " €"; });
};
document.querySelectorAll("[data-add]").forEach((button) => button.addEventListener("click", () => {
  quantity += 1;
  localStorage.setItem("ceramics-quantity", quantity);
  updateCart();
}));
updateCart();
</script>"""
DATES = """<script>
const arrival = document.querySelector("[name=arrival]");
const departure = document.querySelector("[name=departure]");
if (arrival && departure) {
  const setEarliestDeparture = () => { departure.min = arrival.value; };
  arrival.addEventListener("input", setEarliestDeparture);
  setEarliestDeparture();
}
</script>"""
GROUPS = {
    "academy": {
        "index": ("Aula de oficios digitales", "Cursos cortos de composición y lectura en pantalla.",
                  '<p><a class="oc-action" href="courses.html">Abrir el catálogo de cursos</a></p>' +
                  article("Composición en pantalla", "Una lección introductoria y un ejercicio breve.", css="oc-card")),
        "courses": ("Catálogo de cursos", "Cada ficha indica el contenido y el trabajo que vas a practicar.",
                    '<div class="oc-grid"><article class="oc-card"><h2>Composición en pantalla</h2>'
                    '<p>Dos lecciones sobre medidas y tipografía.</p><a href="course.html">Ver el curso</a></article>' +
                    article("Preparación de originales", "Prácticas de revisión para publicar contenido.", css="oc-card") + "</div>"),
        "course": ("Composición en pantalla", "Practica con un plano de lectura y marcas de orden.",
                   '<p><a class="oc-action" href="lesson.html">Abrir la primera lección</a></p>' + CURRICULUM),
        "lesson": ("Organizar un sistema de medidas", "Escoge un tamaño de base y ajusta las proporciones para cada caso.",
                   '<p>Comprueba el texto a distintos anchos antes de fijar la escala.</p>' + CURRICULUM),
        "learn": ("Cuaderno de aprendizaje", "Tus lecciones de ejemplo se guardan en este navegador.", CURRICULUM),
    },
    "canopy": {
        "index": ("Campamento del pinar", "Parcelas para tienda y cabañas de madera junto al sendero.",
                  '<div class="oc-grid"><div><h2>Estancias</h2><p>Consulta los espacios y elige las fechas de tu visita.</p>'
                  '<a class="oc-action" href="sites.html">Ver parcelas</a></div>'
                  '<img src="assets/img/hero.svg" alt="Ilustración del bosque y el lago"></div>'),
        "sites": ("Parcelas y cabañas", "Elige un espacio para el tamaño de tu equipo.",
                  '<div class="oc-grid"><article><img src="assets/img/cabin-agate.svg" alt="Cabaña junto al bosque">'
                  '<h2>Cabaña del bosque</h2><p>Cuatro plazas cerca del sendero.</p></article>' +
                  article("Parcela del prado", "Zona llana de acceso a pie.") +
                  '</div><p><a class="oc-action" href="book.html">Consultar fechas</a></p>'),
        "rates": ("Tarifas de estancia", "Precios de ejemplo por noche.",
                  '<dl><div><dt>Parcela del prado</dt><dd>18 €</dd></div><div><dt>Cabaña del bosque</dt><dd>54 €</dd></div></dl>'),
        "book": ("Reserva de estancia", "Indica tus fechas y el espacio que quieres consultar.",
                 form("Revisar reserva", '<label>Entrada <input type="date" name="arrival" required></label>'
                      '<label>Salida <input type="date" name="departure" required></label>'
                      '<label>Espacio <select name="site"><option>Parcela del prado</option><option>Cabaña del bosque</option></select></label>')),
    },
    "docs": {
        "index": ("Manual de una biblioteca HTTP", "Conecta un cliente de ejemplo y consulta las operaciones disponibles.",
                  '<div class="oc-grid"><article><h2>Primera petición</h2><p>La biblioteca envía una consulta y devuelve los datos como JSON.</p>'
                  '<a class="oc-action" href="installation.html">Ir a la instalación</a></article>'
                  '<pre><code>client.get("/weather")\n{ "station": "Norte", "status": "ready" }</code></pre></div>'),
        "installation": ("Instalación", "Genera un cliente en tu carpeta de pruebas.", '<pre><code>from sample_http import Client\n'
                         'client = Client("https://example.test")\nclient.get("/weather")</code></pre>'
                         '<a class="oc-action" href="api.html">Consultar la referencia de la API</a>'),
        "api": ("Referencia de la API", "Métodos de ejemplo para consultar una estación.",
                '<section><h2>GET /weather</h2><p>Devuelve el estado más reciente.</p></section>'
                '<section><h2>GET /stations</h2><p>Devuelve la lista de estaciones del cuaderno.</p></section>'),
        "examples": ("Ejemplos de uso", "Consultas inventadas para probar el cliente.",
                     '<details><summary>Leer la estación Norte</summary><pre><code>client.get("/stations/north")</code></pre></details>'
                     '<details><summary>Leer la última observación</summary><pre><code>client.get("/weather")</code></pre></details>'),
    },
    "market": {
        "index": ("Tienda de cerámica", "Piezas de mesa de una colección ficticia.",
                  '<p><a class="oc-action" href="shop.html">Ver el escaparate</a></p>' +
                  article("Taza de gres", "Pared de gres y asa amplia. 18 €.", css="oc-card")),
        "shop": ("Escaparate", "Consulta las piezas de la primera serie.",
                 '<article class="oc-card"><h2>Taza de gres</h2><p>Para 250 mililitros. 18 €.</p>'
                 '<a class="oc-action" href="product.html">Ver la ficha</a></article>'),
        "product": ("Taza de gres", "Pieza de mesa de 250 mililitros. 18 €.",
                    '<button type="button" data-add>Añadir a la cesta</button>'
                    '<p>Piezas en la cesta: <output data-quantity>0</output></p><a class="oc-action" href="cart.html">Ver la cesta</a>'),
        "cart": ("Cesta de compra", "Resumen del pedido de ejemplo.",
                 '<dl><div><dt>Tazas</dt><dd><output data-quantity>0</output></dd></div>'
                 '<div><dt>Total</dt><dd><output data-total>0 €</output></dd></div></dl>'
                 '<p><a class="oc-action" href="checkout.html">Finalizar el pedido</a></p>'),
        "checkout": ("Finalizar el pedido", "Revisa los datos del pedido de prueba.",
                     form("Revisar pedido", '<label>Correo <input name="email" type="email" required></label>'
                          '<label>Tipo de entrega <select name="delivery"><option>Recogida</option><option>Envío</option></select></label>')),
    },
}


def freeframe(path, source):
    group = PurePosixPath(path).parent.name
    if group not in GROUPS:
        return None
    if not re.search(r"<main\b", source):
        raise ValueError("La página de origen carece de contenido principal.")
    entries = GROUPS[group]
    title, summary, markup = entries[PurePosixPath(path).stem]
    links = [(row[0], f"{key}.html") for key, row in entries.items()]
    script = {"academy": PROGRESS, "canopy": DATES, "market": CART}.get(group, "")
    return page(source, group, title, links, f'<main id="main">{intro(title, summary)}{markup}</main>', script=script)


STATIONS = (
    '<div class="oc-table"><table><thead><tr><th>Estación</th><th>Viento</th><th>Altura</th></tr></thead>'
    '<tbody><tr><th>Canal</th><td>12 km/h</td><td>0,8 m</td></tr><tr><th>Faro</th><td>19 km/h</td><td>1,3 m</td></tr>'
    '<tr><th>Rada</th><td>8 km/h</td><td>0,5 m</td></tr></tbody></table></div>'
)
ATLAS_PIECES = {
    "01-atelier-nord": (("work", "Proyectos", '<div class="oc-grid">' +
                          article("Patio de lectura", "Mobiliario para un patio de trabajo compartido.", css="oc-card") +
                          article("Sala de planos", "Exposición con paneles y luz lateral.", css="oc-card") + "</div>"),
                        ("studio", "Estudio", "<p>El equipo diseña espacios para trabajar, leer y conversar.</p>"),
                        ("contact", "Contacto", form("Revisar consulta", '<label>Correo <input name="email" type="email" required></label>'))),
    "02-meridian": (("fields", "Sectores", "<p>El cuaderno divide la zona de observación en dos sectores.</p>"),
                    ("log", "Registro", STATIONS),
                    ("time", "Turnos", form("Revisar turno", '<label>Fecha <input type="date" name="date" required></label>'))),
    "07-sunday-review": (("lead", "Al abrir el número", "<p>Notas sobre un taller de reparación que abre los fines de semana.</p>"),
                         ("teasers", "Sumario", '<div class="oc-lines">' +
                          article("Un banco para aprender", "Dos personas comparten banco y herramientas para reparar piezas.") +
                          article("El camino al taller", "Un recorrido corto por el barrio y sus pasos cubiertos.") + "</div>"),
                         ("subscribe", "Correo del próximo número", form("Revisar correo",
                          '<label>Correo <input name="email" type="email" required></label>'))),
    "13-tidewatch": (("network", "Lecturas de boyas", STATIONS),
                     ("tides", "Próximas mareas", "<p>Pleamar a las 08:40. Bajamar a las 14:55.</p>"),
                     ("api", "Formato de datos", '<details><summary>Ver un registro</summary>'
                      '<pre><code>{ "station": "Canal", "height_m": 0.8 }</code></pre></details>')),
    "26-press-room": (("exhibitors", "Talleres", "<p>Estampación manual, encuadernación y edición en risografía.</p>"),
                      ("talks", "Programa", '<dl><div><dt>10:00</dt><dd>Tipos móviles</dd></div>'
                       '<div><dt>12:30</dt><dd>Preparar tintas</dd></div><div><dt>16:00</dt><dd>Encuadernación</dd></div></dl>'),
                      ("visit", "Visita", "<p>El primer turno abre a las diez y el taller cierra a las seis.</p>")),
    "45-the-register": (("collections", "Colecciones", '<dl><div><dt>Planos de taller</dt><dd>Carpeta P-12</dd></div>'
                         '<div><dt>Manuales de montaje</dt><dd>Carpeta M-07</dd></div></dl>'),
                        ("visit", "Sala de consulta", "<p>Las fichas se pueden revisar por colección y signatura.</p>"),
                        ("request", "Solicitar una ficha", form("Revisar solicitud",
                          '<label>Signatura <input name="reference" placeholder="P-12" required></label>'))),
    "49-warden-light": (("visit", "Visita", "<p>El camino asciende hasta la plataforma de observación junto al faro.</p>"),
                         ("light", "Señal", "<p>Dos destellos cortos y una pausa de ocho segundos.</p>"),
                         ("history", "Cronología", '<dl><div><dt>1865</dt><dd>Primer encendido</dd></div>'
                          '<div><dt>1932</dt><dd>Cambio de óptica</dd></div><div><dt>1981</dt><dd>Automatización</dd></div></dl>')),
}


def atlas(path, source, title, description):
    group = PurePosixPath(path).parent.name
    if group not in ATLAS_PIECES:
        return None
    pieces = ATLAS_PIECES[group]
    sections = []
    for id, label, content in pieces:
        if not re.search(rf'<section\b[^>]*\bid="{id}"', source):
            raise ValueError("No se encontró una sección registrada en la página de origen.")
        sections.append(f'<section id="{id}"><h2>{escape(label)}</h2>{content}</section>')
    editorial = ' class="oc-editorial"' if group in {"07-sunday-review", "49-warden-light"} else ""
    return page(source, group, title, [(label, f"#{id}") for id, label, _ in pieces],
                f"<main{editorial}>{intro(title, description)}{''.join(sections)}</main>")

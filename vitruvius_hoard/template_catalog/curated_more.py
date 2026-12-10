"""Curated examples that retain the upstream layout and localize the demonstration."""

from html import escape
import re


def shell(body, title, framework, css="", scripts=""):
    stylesheet = ("https://unpkg.com/bulma@1.0.4/css/bulma.min.css" if framework == "bulma"
                  else "css/styles.css")
    return (f'<!doctype html><html lang="es"><head><title>{escape(title)}</title>'
            f'<link rel="stylesheet" href="{stylesheet}"><style>{css}</style></head>'
            f'<body>{body}{scripts}</body></html>')


BUTTONS = "button,.button,.btn{min-height:44px}input{min-height:44px}"
PAGE = (
    "main{max-width:70rem;margin:auto;padding:clamp(16px,5vw,56px)}"
    "body{background:#f6f7f3;color:#202924}p{max-width:58ch;line-height:1.55}"
    "h1{font-size:clamp(2rem,4vw,3rem);line-height:1.15}"
    "h2{font-size:1.45rem;margin-top:1.25rem}"
) + BUTTONS
FORM = (
    "main{max-width:35rem;margin:0 auto;padding:clamp(16px,6vw,48px)}"
    "body{background:#f0f3f6;color:#182a37}fieldset{min-width:0}form{padding-block:1rem}"
    ".form-control,.input{width:100%;margin-bottom:.75rem}"
    "label,legend{color:#273947}output{display:block;color:#273947;margin-top:.75rem}"
) + BUTTONS
ACK = """<script>
document.querySelector("form").addEventListener("submit", (event) => {
  event.preventDefault();
  event.target.querySelector("output").value = "Datos validados en esta vista de ejemplo.";
});
</script>"""


def start_account(source, page):
    match = re.search(r"<form\b[^>]*>(.*?)</form>", source, re.I | re.S)
    if not match:
        raise ValueError("No se encontró el formulario de la fuente.")
    form = match[1]
    form = re.sub(r"<div\s+class=\"[^\"]*d-flex[^>]*>.*?</div>", "", form, flags=re.S)
    form = re.sub(r'<a\b[^>]*class="[^"]*\bbtn\b[^"]*"[^>]*>.*?</a>', "", form, flags=re.S)
    form = re.sub(r'\b(value|placeholder)="(?:name@|example|Enter)[^"]*"', r'\1=""', form)
    for en, es in {
        "First name": "Nombre", "Last name": "Apellidos", "Email address": "Correo electrónico",
        "Confirm Password": "Repite la contraseña", "Remember Password": "Recordar el acceso",
        "Password": "Contraseña", "Confirm password": "Repite la contraseña",
    }.items():
        form = form.replace(">" + en + "<", ">" + es + "<")
    title, action = {
        "login": ("Accede a tu espacio", "Validar acceso"),
        "password": ("Recupera el acceso", "Preparar solicitud"),
        "register": ("Crea una cuenta", "Validar registro"),
    }[page]
    body = (f'<main><h1>{title}</h1><p>Formulario de demostración.</p>'
            f'<form class="card card-body">{form}<button class="btn btn-primary" type="submit">{action}</button>'
            '<output aria-live="polite"></output></form></main>')
    return shell(body, title, "bootstrap", FORM, ACK)


def start_sidebar(source):
    wrapper = re.search(r'<div\b[^>]*\bid="wrapper"[^>]*>', source)
    panel = re.search(r'<div\b[^>]*\bid="page-content-wrapper"[^>]*>', source)
    sidebar = re.search(r'<div\b[^>]*\bid="sidebar-wrapper"[^>]*>', source)
    if not all((wrapper, panel, sidebar)):
        raise ValueError("No se encontró la barra lateral registrada.")
    body = wrapper[0] + sidebar[0] + """
<div class="sidebar-heading">Archivo del taller</div>
<nav aria-label="Secciones" class="list-group list-group-flush">
  <a class="list-group-item" href="#fichas">Fichas</a>
  <a class="list-group-item" href="#materiales">Materiales</a>
</nav></div>
""" + panel[0] + """
<main><button type="button" class="btn btn-primary" id="sidebarToggle" aria-controls="sidebar-wrapper">Menú lateral</button>
<h1 class="mt-4">Archivo del taller</h1>
<section id="fichas"><h2>Fichas</h2><p>Corte, ensamblaje y repaso de piezas.</p></section>
<section id="materiales"><h2>Materiales</h2><p>Papel de algodón, madera y cartón de encuadernación.</p></section>
</main></div></div>"""
    return shell(body, "Archivo del taller", "bootstrap", PAGE + ".list-group-item{padding:1rem}",
                 '<script src="js/scripts.js"></script>')


def start_shop(source):
    section = re.search(r"<section\b[^>]*>", source)
    grid = re.search(r'<div class="row [^"]*row-cols-[^"]*">', source)
    card = re.search(r'<div class="card h-100">', source)
    if not all((section, grid, card)):
        raise ValueError("No se encontró la rejilla de la tienda.")
    product = [("Caja de archivo", "18 €", "#65776b"), ("Bandeja de papel", "22 €", "#af744d"),
               ("Carpeta de planos", "30 €", "#536e83")]
    cards = "".join('<div class="col mb-3">' + card[0] +
                    f'<div class="sample" style="--item:{color}" aria-hidden="true"></div>'
                    f'<div class="card-body"><h2>{name}</h2><p>{price}</p>'
                    '<button type="button" class="btn btn-outline-dark">Añadir a la cesta</button>'
                    '</div></div></div>' for name, price, color in product)
    body = ('<main><h1>Almacén de papel</h1><p>Material de archivo y encuadernación.</p>'
            '<output id="basket" aria-live="polite">Cesta (0)</output>'
            + section[0].replace(' class="py-5"', ' class="py-3"') + grid[0] + cards + '</div></section></main>')
    css = (PAGE + ".sample{height:9rem;background:#ebeee9;display:grid;place-items:center}"
           ".sample::before{content:'';width:48%;height:48%;background:var(--item);border-radius:8px;"
           "box-shadow:8px 10px 0 #20292426}.card h2{margin-top:0;font-size:1.1rem}")
    scripts = """<script>let total = 0;
document.querySelectorAll(".card button").forEach(button => button.onclick = () => {
  document.getElementById("basket").value = "Cesta (" + (++total) + ")";
});</script>"""
    return shell(body, "Almacén de papel", "bootstrap", css, scripts)


def start_blog(source):
    article = re.search(r'<div class="card mb-4">', source)
    header = re.search(r"<header\b[^>]*>", source)
    if not article or not header:
        raise ValueError("No se encontró la portada editorial.")
    body = ('<main>' + header[0].replace("py-5", "py-3") +
            '<h1>Notas de imprenta</h1><p>Cuaderno de técnicas gráficas y trabajo con papel.</p></header>'
            + article[0] + """<article class="card-body"><h2>Cómo se prepara una tirada corta</h2>
<p>Una prueba de registro y dos ajustes de tinta ayudan a mantener la impresión uniforme.</p>
<details><summary>Leer la nota</summary><p>Prepara primero una muestra de contraste con el mismo papel de la tirada.</p></details>
</article></div><section><h2>Archivo</h2><ul><li>Conservar mapas plegados</li><li>Pruebas con papel reciclado</li></ul></section></main>""")
    return shell(body, "Notas de imprenta", "bootstrap", PAGE + "header{padding-inline:1rem}summary{min-height:44px}")


def bulma_contact(source):
    section = re.search(r'<section class="hero[^"]*">', source)
    if not section:
        raise ValueError("No se encontró la plantilla de contacto.")
    body = ('<main>' + section[0].replace(" is-fullheight", "") + """<div class="hero-body">
<div class="container"><h1 class="title">Consulta de taller</h1>
<p>Describe la pieza que quieres reparar y un medio de contacto.</p>
<form class="box"><label class="label" for="email">Correo</label><input id="email" name="email" type="email" class="input" required>
<label class="label" for="message">Consulta</label><textarea id="message" name="message" class="textarea" required></textarea>
<button class="button is-primary mt-4" type="submit">Revisar consulta</button><output aria-live="polite"></output>
</form></div></div></section></main>""")
    return shell(body, "Consulta de taller", "bulma", FORM + ".hero-body{padding:0}", ACK)


def bulma_board(source):
    grid = re.search(r'<div class="columns is-multiline[^"]*"[^>]*>', source)
    if not grid:
        raise ValueError("No se encontró la rejilla del tablero.")
    body = '<main><h1>Tablero de montaje</h1><p>Preparación de una exposición.</p>' + grid[0] + """
<section class="column" id="pending"><h2>Pendiente</h2>
  <article class="message is-primary"><div class="message-header">Planos de sala</div>
  <div class="message-body"><p>Comprueba las medidas junto al acceso.</p><button class="button" data-next="working">Empezar</button></div></article>
</section>
<section class="column" id="working"><h2>En curso</h2>
  <article class="message is-info"><div class="message-header">Rótulos</div>
  <div class="message-body"><p>Revisión de los rótulos de las vitrinas.</p><button class="button" data-next="done">Completar</button></div></article>
</section>
<section class="column" id="done"><h2>Hecho</h2><p>Lista de piezas aprobada.</p></section>
</div></main>"""
    scripts = """<script>document.querySelector("main").addEventListener("click", event => {
  const button = event.target.closest("[data-next]");
  if (!button) return;
  const destination = document.getElementById(button.dataset.next);
  destination.append(button.closest("article"));
  if (destination.id === "done") button.remove();
  else {
    button.dataset.next = "done";
    button.textContent = "Completar";
    button.focus();
  }
});</script>"""
    return shell(body, "Tablero de montaje", "bulma", PAGE + ".column{min-width:0}", scripts)


def bulma_manual(source):
    featured = re.search(r'<section class="featured"[^>]*>', source)
    if not featured:
        raise ValueError("No se encontró la sección editorial del manual.")
    body = '<main><h1>Manual del inventario</h1><p>Consulta, prepara y exporta entradas del almacén.</p>' + featured[0] + """
<h2>Operaciones habituales</h2><div class="columns">
<article class="column"><h3>Consultar una ficha</h3><p>Busca la referencia escrita en la etiqueta de la caja.</p>
<pre><code>GET /inventario/RS-119</code></pre></article>
<article class="column"><h3>Preparar un recuento</h3><p>Anota las unidades disponibles y la fecha de la revisión.</p>
<pre><code>Estado: pendiente de revisión</code></pre></article>
</div></section><details><summary>Exportar entradas</summary><p>Elige la vista de almacén y descarga su tabla en CSV.</p></details></main>"""
    return shell(body, "Manual del inventario", "bulma", PAGE + "h3{font-size:1.15rem;font-weight:650}summary{min-height:44px}")



def adapt_more(collection, path, source):
    if (collection, path) == ("start-shop", "dist/index.html"):
        return start_shop(source)
    if (collection, path) == ("start-blog", "dist/index.html"):
        return start_blog(source)
    if (collection, path) == ("start-sidebar", "dist/index.html"):
        return start_sidebar(source)
    if collection == "start-admin" and path in {"dist/login.html", "dist/password.html", "dist/register.html"}:
        return start_account(source, path.rsplit("/", 1)[1][:-5])
    if (collection, path) == ("bulma-templates", "templates/contact.html"):
        return bulma_contact(source)
    if (collection, path) == ("bulma-templates", "templates/kanban.html"):
        return bulma_board(source)
    if (collection, path) == ("bulma-templates", "templates/documentation.html"):
        return bulma_manual(source)
    return source

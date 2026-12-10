"""Targeted adaptations of linked examples for the offline catalogue."""

from html import escape
import posixpath
import re


PAGEHAUS = """<style>
:root{--paper:#eef3f1;--ink:#172728;--muted:#435451;--accent:#205653;--card:#fff;--line:#c8d6cf}
body{font-family:"Segoe UI",sans-serif}main p{max-inline-size:58ch;line-height:1.55}
.site-header nav a,.site-footer nav a,main .button,main button{display:inline-flex;align-items:center;min-height:44px}
.site-header nav a{padding:.35rem .7rem}main h1{max-inline-size:24ch;line-height:1.12}
main form label{display:block;margin-block:.6rem}main form :is(input,textarea){min-height:44px}output{display:block}
</style>"""

BASE = """<style>
:root{--bg:#edf3f1;--surface:#fff;--text:#172728;--muted:#435451;--brand:#205653;--line:#c8d6cf}
body.starter-site{margin:0;background:var(--bg);color:var(--text);font:1rem/1.6 "Segoe UI",sans-serif}
.starter-site :is(.site-header,main){max-width:70rem;margin:auto;padding-inline:clamp(16px,5vw,56px)}
.starter-site .site-header{position:static;background:none;color:var(--text);box-shadow:none;border-bottom:1px solid var(--line)}
.starter-site .navigation{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:.45rem;padding-block:1rem}
.starter-site .navigation a{display:inline-flex;align-items:center;min-height:44px;padding:.4rem .8rem;color:var(--text)}
.starter-site main{padding-block:clamp(32px,6vw,72px);min-height:24rem}
.starter-site h1{font-size:clamp(2rem,4vw,3.8rem);line-height:1.08;max-width:20ch;margin:0 0 .65rem;color:var(--text)}
.starter-site h2{color:var(--text);font-size:clamp(1.35rem,3vw,2rem);margin-block:1.5rem .4rem}
.starter-site p{max-width:61ch;margin-block:.6rem 1rem;color:var(--text)}
.starter-site a{color:var(--brand);text-underline-offset:.18em}
.starter-site :is(button,input,textarea,select){min-height:44px;font:inherit}
.starter-site form{max-width:34rem;padding:1.2rem;background:var(--surface);border:1px solid var(--line)}
.starter-site form :is(label,input,textarea){display:block;width:100%;margin-bottom:.55rem;color:var(--text)}
.starter-site form :is(input,textarea){background:var(--bg);border:1px solid var(--line)}
.starter-site button{background:var(--brand);color:var(--starter-on-accent,#fff);padding-inline:1rem;border:1px solid transparent}
.starter-site :is(.grid,.menu-cat){display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:1.2rem}
.starter-site .item{border-top:1px solid var(--line);padding-block:.8rem}
.starter-site .schedule{background:var(--surface);color:var(--text);padding:1.2rem}
.starter-site th,.starter-site td{padding:.6rem;text-align:left;border-bottom:1px solid var(--line)}
.starter-site .menu-cat{margin-top:1.2rem}
.starter-site output{display:block;margin-top:.7rem}
</style>"""


def wrap(title, links, body, marker, source, css="", stylesheet="assets/css/style.css"):
    if not re.search(marker, source, re.I):
        raise ValueError("No se encontró la sección registrada de la plantilla.")
    nav = "".join(f'<a href="{escape(href, quote=True)}">{escape(label)}</a>' for label, href in links)
    return ('<!doctype html><html lang="es"><head><title>' + escape(title)
            + f'</title><link rel="stylesheet" href="{stylesheet}">' + BASE + css
            + '</head><body class="starter-site"><header class="site-header">'
            + '<nav class="navigation" aria-label="Navegación principal">' + nav + '</nav></header>'
            + '<main>' + body + '</main></body></html>')


BUSINESS = {
    "index": ("Planificación para talleres", '<h1>Planificación para talleres</h1>'
              '<p>Un equipo pequeño para organizar compras, turnos y entregas de fabricación.</p>'
              '<div class="grid"><section><h2>Organización del trabajo</h2><p>Definimos el recorrido de cada pedido.</p></section>'
              '<section><h2>Control de almacén</h2><p>Preparamos una rutina para revisar material y consumibles.</p></section></div>'
              '<p><a href="services.html">Ver servicios</a></p>'),
    "services": ("Servicios del taller", '<h1>Servicios</h1><p>Elige una intervención según la fase del trabajo.</p>'
                 '<div class="grid"><section><h2>Plan de compras</h2><p>Inventario inicial, plazos y mínimos por referencia.</p></section>'
                 '<section><h2>Organización de turnos</h2><p>Reparto de máquinas y formación de los equipos.</p></section></div>'
                 '<p><a href="contact.html">Solicitar una consulta</a></p>'),
    "about": ("El equipo", '<h1>El equipo</h1><p>Dos áreas colaboran para implantar cada cambio sin parar el taller.</p>'
              '<h2>Planificación</h2><p>Coordina pedidos y disponibilidad.</p><h2>Calidad</h2><p>Prepara controles y revisa incidencias.</p>'),
    "contact": ("Contacto", '<h1>Contacto</h1><p>Describe el tipo de taller y la consulta.</p>'
                '<form data-starter-demo><label>Correo <input name="email" type="email" required></label>'
                '<label>Consulta <textarea name="request" required></textarea></label>'
                '<button type="submit">Revisar consulta</button><output aria-live="polite"></output></form>'),
}

FOOD = {
    "index": ("Cocina del olivar", '<h1>Cocina del olivar</h1><p>Comedor de temporada con platos preparados en horno de leña.</p>'
               '<h2>Almuerzos y cenas</h2><p>De miércoles a domingo. La carta varía con la cosecha.</p>'
               '<p><a href="menu.html">Consultar la carta</a></p>'),
    "menu": ("Carta de temporada", '<h1>Carta de temporada</h1><p>Platos de la casa y sus precios.</p>'
             '<div class="menu-cat"><section><h2>Para compartir</h2><dl><div class="item"><dt>Pan con tomate</dt><dd>7 €</dd></div>'
             '<div class="item"><dt>Ensalada de raíces</dt><dd>12 €</dd></div></dl></section>'
             '<section><h2>Del horno</h2><dl><div class="item"><dt>Calabaza asada</dt><dd>16 €</dd></div>'
             '<div class="item"><dt>Arroz de verduras</dt><dd>19 €</dd></div></dl></section></div>'),
}

BLOG = {
    "index": ("Cuadernos de taller", '<h1>Cuadernos de taller</h1><p>Apuntes sobre papel, tinta y encuadernación.</p>'
              '<article><h2>Preparar una cubierta</h2><p>Una secuencia corta para cortar y plegar el cartón de una tapa.</p>'
              '<p><a href="post.html">Leer el artículo</a></p></article>'),
    "about": ("Sobre el cuaderno", '<h1>Sobre el cuaderno</h1><p>El equipo recoge aquí los procedimientos que usa en el taller.</p>'
              '<h2>Temas</h2><ul><li>Encaje de plegados</li><li>Conservación de papel</li><li>Mezcla de tintas</li></ul>'),
    "post": ("Preparar una cubierta", '<article><header><h1>Preparar una cubierta</h1>'
             '<p>Una cubierta de cartón sirve de soporte para cuadernos de pequeño formato.</p></header>'
             '<nav aria-label="Índice"><a href="#corte">Corte</a> · <a href="#plegado">Plegado</a></nav>'
             '<section id="corte"><h2>Corte</h2><p>Marca las medidas dejando un margen para el lomo.</p></section>'
             '<section id="plegado"><h2>Plegado</h2><p>Comprueba el sentido de la fibra antes de doblar.</p></section></article>'),
}


def html5_page(collection, path, source):
    css = "<style>.starter-site article{margin:0}.starter-site .item{border-radius:0;padding:1rem 0}</style>"
    if collection == "html5-miniport":
        body = """<article id="top"><h1>Diseño de exposiciones</h1>
<p>Selección de trabajos de montaje, señalética y producción editorial.</p></article>
<section id="portfolio"><h2>Proyectos</h2><div class="grid">
<article class="item"><h3>Plano de sala</h3><p>Recorrido y rótulos para una muestra de maquetas.</p></article>
<article class="item"><h3>Atlas de materiales</h3><p>Catálogo impreso con muestras de papel y cartón.</p></article></div></section>
<section id="contact"><h2>Contacto</h2><p>Consultas sobre montaje y disponibilidad.</p><form data-starter-demo>
<label>Correo <input type="email" name="email" required></label><button type="submit">Revisar correo</button></form></section>"""
        return wrap("Diseño de exposiciones", [("Inicio", "#top"), ("Proyectos", "#portfolio"), ("Contacto", "#contact")],
                    body, r'id="portfolio"', source, css=css, stylesheet="assets/css/main.css")
    if collection == "html5-read-only":
        body = """<div class="grid"><aside aria-label="Perfil"><h2>Áreas de trabajo</h2>
<p>Archivo documental, catalogación de planos y copia de conservación.</p><a href="#work">Ver trabajos</a></aside>
<div><section id="about"><h1>Archivo de proyectos</h1><p>Revisión de planos, cuadernos y documentación de obra.</p></section>
<section id="work"><h2>Trabajos recientes</h2><article class="item"><h3>Archivo de planos</h3>
<p>Inventario por tamaño, soporte y procedencia.</p></article><article class="item"><h3>Cuadernos de obra</h3>
<p>Descripción y ordenación cronológica de las anotaciones de un taller.</p></article></section></div></div>"""
        return wrap("Archivo de proyectos", [("Perfil", "#about"), ("Trabajos", "#work")],
                    body, r'id="wrapper"', source, css=css, stylesheet="assets/css/main.css")
    routes = [("Portada", "index.html"), ("Artículo", "generic.html")]
    if path == "generic.html":
        article = """<article><h1>Clasificar una colección de planos</h1>
<p>Empieza por reconocer el papel, las dimensiones y la forma en que llegó cada documento.</p>
<h2>Registro</h2><p>Anota el soporte y una referencia que puedas leer sin desplegar la pieza.</p>
<h2>Conservación</h2><p>Separa los planos que necesitan una carpeta de mayor tamaño.</p></article>"""
    else:
        article = """<div class="grid"><article><h1>Revista del archivo</h1><p>Procedimientos para documentar y conservar piezas en papel.</p>
<h2>Artículo principal</h2><p>Inventario de planos de distintos tamaños y materiales.</p>
<a href="generic.html">Leer el artículo</a></article><aside><h2>Temas</h2><ul><li>Conservación</li><li>Inventario</li><li>Encuadernación</li></ul></aside></div>"""
    return wrap("Revista del archivo", routes, article, r'id="main"', source, css=css, stylesheet="assets/css/main.css")



def adapt_site(collection, path, source):
    group = posixpath.basename(posixpath.dirname(path))
    name = posixpath.basename(path).removesuffix(".html")
    if collection == "pagehaus":
        source = source.replace("—", ". ")
        source = re.sub(r'<(?:p|span) class="(?:eyebrow|kicker)"[^>]*>.*?</(?:p|span)>', "", source, flags=re.S)
        return re.sub(r"</head>", lambda match: PAGEHAUS + match[0], source, flags=re.I)
    if collection.startswith("html5-"):
        return html5_page(collection, path, source)
    if collection != "novpix":
        return source
    if group == "business" and name in BUSINESS:
        title, body = BUSINESS[name]
        return wrap(title, [("Inicio", "index.html"), ("Servicios", "services.html"), ("Equipo", "about.html"),
                            ("Contacto", "contact.html")], body, r"<main\b", source)
    if group == "restaurant" and name in FOOD:
        title, body = FOOD[name]
        return wrap(title, [("Restaurante", "index.html"), ("Carta", "menu.html")], body,
                    r'<section class="(?:hero|menu-cat)"', source)
    if group == "personal-blog" and name in BLOG:
        title, body = BLOG[name]
        return wrap(title, [("Cuaderno", "index.html"), ("Sobre el cuaderno", "about.html"),
                            ("Artículo destacado", "post.html")], body, r"<main\b", source)
    if group == "event-conference":
        body = """<h1>Encuentro de oficios gráficos</h1><p>Una jornada de demostraciones y mesas de trabajo.</p>
<section class="schedule" id="schedule"><h2>Programa de ponencias</h2>
<table><thead><tr><th>Hora</th><th>Ponencia</th></tr></thead><tbody>
<tr><td>09:30</td><td>Composición manual en tipos móviles</td></tr>
<tr><td>11:00</td><td>Pruebas de color para tiradas cortas</td></tr>
<tr><td>15:00</td><td>Conservación de matrices</td></tr>
</tbody></table></section>
<section id="tickets"><h2>Inscripción</h2><form data-starter-demo>
<label>Correo <input name="email" type="email" required></label>
<button type="submit">Revisar inscripción</button><output aria-live="polite"></output>
</form></section>"""
        return wrap("Encuentro de oficios gráficos", [("Programa", "#schedule"), ("Inscripción", "#tickets")],
                    body, r'id="schedule"', source)
    if group == "link-in-bio":
        return re.sub(r"</head>", r"<style>main a{min-height:44px;padding:.8rem 1rem}</style></head>", source, flags=re.I)
    return source

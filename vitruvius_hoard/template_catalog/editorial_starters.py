
"""Replace sample copy while preserving the navigation of the registered layouts."""

import re
from html import escape
from pathlib import PurePosixPath

from .normalize import HEAD


PROFILE = {
    "about": "<h1>Cuaderno profesional</h1><p>Diseño de catálogos y señalética para exposiciones.</p>"
             '<p><a href="#experience">Consultar proyectos</a></p>',
    "experience": "<h2>Experiencia</h2><h3>Inventario de obra</h3>"
                  "<p>Plantillas de registro para un archivo de planos y maquetas.</p>"
                  "<h3>Señalética de sala</h3><p>Rótulos reutilizables para muestras temporales.</p>",
    "education": "<h2>Formación</h2><p>Edición de publicaciones y conservación de documentos.</p>",
    "skills": "<h2>Herramientas</h2><ul><li>Diseño editorial</li><li>Inventario de archivos</li><li>Rotulación</li></ul>",
    "interests": "<h2>Líneas de trabajo</h2><p>Formatos bilingües y materiales de montaje reutilizables.</p>",
    "awards": "<h2>Publicaciones</h2><p>Guía de rotulación de cajas y carpetas.</p>",
}


JOURNAL = {
    "index": ("Cuaderno de tintas", "Notas sobre pruebas de color, papeles y registro de tiradas.",
              '<article><h2><a href="post.html">Preparar una escala de pruebas</a></h2>'
              "<p>Una secuencia breve para documentar los cambios entre muestras.</p></article>"
              '<article><h2><a href="about.html">El cuaderno</a></h2><p>Cómo se ordenan las notas y las fichas.</p></article>'),
    "post": ("Preparar una escala de pruebas", "Registro de variaciones para una tirada corta.",
             "<article><h2>Preparación</h2><p>Reserva papel de la misma resma y numera los recortes.</p>"
             "<h2>Registro</h2><p>Anota la dilución y el ajuste de presión antes de cambiar de muestra.</p></article>"),
    "about": ("El cuaderno", "Diario de técnicas de impresión y conservación.",
              '<p>La revista reúne notas breves para el personal de taller. <a href="post.html">Leer una nota</a>.</p>'),
    "contact": ("Contacto", "Envía una corrección sobre una nota o ficha.",
                '<form data-starter-demo><label>Correo <input name="email" type="email" class="form-control" required></label>'
                '<label>Consulta <textarea name="message" class="form-control" required></textarea></label>'
                '<button type="submit" class="btn btn-primary">Revisar consulta</button><output></output></form>'),
}


def profile(source):
    menu = (("about", "Perfil"), ("experience", "Experiencia"), ("education", "Formación"),
            ("skills", "Herramientas"), ("interests", "Líneas de trabajo"), ("awards", "Publicaciones"))
    menu = "".join(f'<li class="nav-item"><a class="nav-link" href="#{anchor}">{label}</a></li>' for anchor, label in menu)
    navbar = ('<nav class="navbar navbar-expand-lg navbar-dark bg-primary fixed-top" id="sideNav" aria-label="Perfil">'
              '<span class="navbar-brand d-block d-lg-none">Perfil</span>'
              '<button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#profileLinks" '
              'aria-controls="profileLinks" aria-expanded="false" aria-label="Abrir navegación">Menú</button>'
              '<div id="profileLinks" class="collapse navbar-collapse"><ul class="navbar-nav">' + menu + "</ul></div></nav>")
    sections = []
    for anchor, body in PROFILE.items():
        opening = re.search(rf'<section\b[^>]*\bid="{anchor}"[^>]*>', source)
        if not opening:
            raise ValueError("No se encontró la sección registrada del perfil.")
        sections.append(opening[0] + '<div class="resume-section-content">' + body + "</div></section>")
    return page(source, "Cuaderno profesional", navbar + '<main class="container-fluid p-0">' + "".join(sections) + "</main>",
                """<style>
body main{font-family:"Segoe UI",sans-serif;background:#f3f6f1;color:#182a2a}
section.resume-section{min-height:0;padding-block:2.5rem}
h1,h2,h3{text-transform:none}h1{font-size:clamp(2.4rem,6vw,4.4rem)}h2{font-size:clamp(1.7rem,4vw,2.7rem)}
#sideNav{background:#234e45!important;color:#eff4ed}#sideNav .nav-link{color:#eff4ed;padding:.7rem;min-height:44px}
#sideNav .navbar-toggler{color:#eff4ed;border-color:#a9c5b7;min-height:44px}
.resume-section p{max-width:54ch}.resume-section a{display:inline-flex;align-items:center;min-height:44px;color:#234e45}
</style>""")


def journal(source, path):
    key = PurePosixPath(path).stem
    title, intro, body = JOURNAL[key]
    classes = re.search(r'<header class="masthead[^"]*"', source)
    if not classes:
        raise ValueError("No se encontró la cabecera editorial registrada.")
    menu = (("index", "Portada"), ("post", "Artículo"), ("about", "Acerca del cuaderno"), ("contact", "Contacto"))
    menu_markup = "".join(f'<li><a href="{name}.html">{label}</a></li>' for name, label in menu)
    masthead = ('<header class="masthead"><div class="container"><div class="site-heading">'
                f'<h1>{escape(title)}</h1><p>{escape(intro)}</p></div></div></header>')
    markup = (f'<nav class="journal-nav" aria-label="Cuaderno"><ul>{menu_markup}</ul></nav>'
              f'{masthead}<main class="journal-copy">{body}</main>')
    return page(source, title, markup, """<style>
body .journal-copy{font-family:Georgia,serif;color:#182a2a}
.journal-nav{border-bottom:1px solid #cbd6d3;background:#f2f6f1}.journal-nav ul{margin:0 auto;padding:.5rem 1rem;max-width:62rem;
list-style:none;display:flex;flex-wrap:wrap;gap:.45rem 1rem}.journal-nav a{min-height:44px;display:inline-flex;align-items:center;color:#204e45}
header.masthead{margin:0;padding:clamp(40px,7vw,100px) 0;background:#204e45}
header.masthead:before{display:none}header.masthead h1{font-size:clamp(2.1rem,6vw,4.2rem);color:#eff4ed}
header.masthead p{max-width:48ch;margin-inline:auto;color:#eff4ed}
.journal-copy{max-width:60ch;margin:auto;padding:2rem 1.25rem 3rem}.journal-copy article+article{border-top:1px solid #cbd6d3}
.journal-copy h2{font-size:1.5rem;margin-top:1.25rem}.journal-copy label,.journal-copy output{display:block;margin-block:.75rem}
.journal-copy a{display:inline-flex;align-items:center;min-height:44px;color:#204e45}
.journal-copy :is(input,textarea,button){min-height:44px}
</style>""")


def page(source, title, body, css):
    head = HEAD.search(source)
    if not head:
        raise ValueError("No se encontró la cabecera de la plantilla.")
    styles = "".join(re.findall(r'<link\b[^>]*\brel="stylesheet"[^>]*>', head[1], re.I))
    bootstrap = '<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.2.3/dist/js/bootstrap.bundle.min.js"></script>'
    return f'<html lang="es"><head><title>{escape(title)}</title>{styles}{css}</head><body>{body}{bootstrap}</body></html>'

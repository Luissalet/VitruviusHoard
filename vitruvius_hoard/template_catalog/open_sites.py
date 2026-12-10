
"""Select licensed example pages and adapt their preview typography and controls."""

from html import escape
from pathlib import PurePosixPath
import re

from .normalize import BODY

FREEFRAME = {
    "academy": ("Aula de oficios digitales", "educación", "application", "Cursos con catálogo, ficha y lecciones.",
                ("courses", "course", "lesson", "learn"), "formación, cursos, lecciones, aprendizaje"),
    "canopy": ("Campamento del pinar", "reserva", "page", "Alojamiento con parcelas, tarifas y reserva.",
               ("sites", "rates", "book"), "campamento, parcelas, alojamiento, reserva"),
    "dashboard": ("Panel de operaciones", "administración", "application", "Panel con analítica, pedidos y ajustes.",
                  ("analytics", "orders", "settings"), "panel de datos, analítica, pedidos, administración"),
    "docs": ("Manual de una biblioteca HTTP", "documentación", "page", "Documentación con instalación, API y ejemplos.",
             ("installation", "api", "examples"), "manual técnico, referencia, ejemplos, api, instalación"),
    "market": ("Tienda de cerámica", "tienda", "application", "Escaparate con ficha de producto, cesta y pedido de muestra.",
               ("shop", "product", "cart", "checkout"), "tienda, catálogo, producto, cesta, compra"),
    "pocket": ("App de presupuesto", "banca", "page", "Presentación de una aplicación de presupuesto con funciones y precios.",
               ("features", "pricing", "support"), "finanzas, presupuesto, producto, tarifas"),
    "stay": ("Alojamiento de costa", "reserva", "page", "Página de alojamiento con habitaciones, experiencias y reserva.",
             ("rooms", "room", "booking"), "habitaciones, estancia, alojamiento, disponibilidad, reserva"),
    "wander": ("Itinerarios de montaña", "viajes", "page", "Agencia de rutas con catálogo de viajes, ficha y contacto.",
               ("tours", "tour", "contact"), "rutas, viaje, itinerario, destinos, contacto"),
}
ATLAS = {
    "01-atelier-nord": ("Estudio de arquitectura", "portfolio", "Muestra de proyectos de arquitectura y presentación del estudio.",
                       "portafolio, arquitectura, proyectos, estudio"),
    "02-meridian": ("Observatorio de campo", "datos", "Portada de un archivo de observaciones y solicitud de turno.",
                    "observación, archivo, registro, ciencia"),
    "07-sunday-review": ("Revista de barrio", "blog", "Portada editorial con sumario y notas breves.",
                         "revista, editorial, artículos, barrio"),
    "10-field-notes": ("Cuaderno de recorrido", "mapa", "Cuaderno editorial con itinerario y puntos de interés.",
                       "rutas, mapa, recorridos, cuaderno"),
    "12-aster": ("Estado de una red de observación", "datos", "Ficha con estado de equipos y estaciones.",
                 "estaciones, estado, ciencia, observación"),
    "13-tidewatch": ("Estado de las boyas", "datos", "Panel de datos costeros con lecturas de boyas.",
                     "mediciones, boyas, costa, estado"),
    "14-signal": ("Programa de radio", "audio", "Página de radio con programa y horarios.",
                  "radio, audio, programa, horario"),
    "16-relay": ("Red de barrio", "servicios", "Presentación de una red vecinal con cobertura y solicitud.",
                 "cobertura, red, servicios, contacto"),
    "23-dog-ear-books": ("Librería de barrio", "tienda", "Escaparate de libros con selección de títulos y encuentros.",
                         "libros, librería, catálogo, lectura"),
    "26-press-room": ("Feria de impresión", "evento", "Presentación de una feria de impresión con programa y participantes.",
                      "feria, programa, impresión, talleres"),
    "28-still": ("Pausa y respiración", "bienestar", "Presentación de ejercicios de respiración con acciones breves.",
                 "respiración, bienestar, ejercicios, pausas"),
    "29-northbound": ("Colección de mobiliario", "tienda", "Muestrario de muebles con detalles de materiales.",
                      "muebles, materiales, catálogo, tienda"),
    "32-forge": ("Ficha de herramienta", "producto", "Presentación de una herramienta con especificaciones.",
                 "herramienta, producto, especificaciones, lanzamiento"),
    "35-tape-deck": ("Ficha de reproductor", "producto", "Presentación de un reproductor de cintas con datos técnicos.",
                     "audio, cinta, producto, especificaciones"),
    "41-cadence": ("Club de ciclismo", "mapa", "Página de ciclismo con recorridos y calendario del club.",
                   "rutas, ciclismo, deporte, itinerarios"),
    "45-the-register": ("Archivo de referencias", "documentación", "Índice de un archivo de consulta con ficha y contacto.",
                       "archivo, índice, documentación, registro"),
    "49-warden-light": ("Cuaderno de un faro", "blog", "Artículo editorial con cronología y datos del emplazamiento.",
                        "faro, cronología, historia, editorial"),
    "57-corridor": ("Espacio de trabajo compartido", "servicios", "Visita a un espacio con agenda y preguntas frecuentes.",
                    "espacio, visitas, servicios, agenda"),
}
ATLAS_DARK = {"02-meridian", "12-aster", "14-signal", "32-forge", "35-tape-deck"}

REFINEMENT = """
<style>
.starter-release h1 {line-height:1.04;}
.starter-release :is(h1,h2) {overflow-wrap:anywhere;}
.starter-release main p {max-inline-size:66ch;}
.starter-release :is(nav a,button,input,select,textarea):not([type=checkbox],[type=radio]) {min-block-size:44px;}
.starter-release nav a {display:inline-flex;align-items:center;}
.starter-release :is(input,textarea,select) {max-inline-size:100%;}
.starter-release picture img {height:auto;}
.starter-release a:focus-visible {outline-offset:4px;}
@media (max-width:640px) {.starter-release pre {max-inline-size:100%;overflow:auto;}}
</style>
"""


def site_variants(path):
    directory = PurePosixPath(path).parent
    group = directory.name
    return [path, *(str(directory / (page + ".html")) for page in FREEFRAME[group][4])]


def refine(source, name):
    match = BODY.search(source)
    if not match:
        raise ValueError("No se encontró el cuerpo de la plantilla.")
    attrs = match["attrs"]
    if re.search(r'\bclass="[^"]*"', attrs):
        attrs = re.sub(r'\bclass="([^"]*)"', lambda m: f'class="{m[1]} starter-release"', attrs, count=1)
    else:
        attrs += ' class="starter-release"'
    body = match["body"]
    body = re.sub(r"(?<=>)[^<>]*(?:—|&#8212;)[^<>]*(?=<)", lambda m: re.sub(r"—|&#8212;", ". ", m[0]), body)
    body = re.sub(r'(<form\b[^>]*\baction="#")', r'\1 data-starter-demo', body, flags=re.I)
    title = source[:match.start()]
    if name:
        title = re.sub(r"<title\b[^>]*>.*?</title>", f"<title>{escape(name)}</title>", title, count=1,
                       flags=re.I | re.S)
    title = re.sub(r"</head>", lambda m: REFINEMENT + m[0], title, count=1, flags=re.I)
    return title + f"<body{attrs}>" + body + source[match.end("body"):]

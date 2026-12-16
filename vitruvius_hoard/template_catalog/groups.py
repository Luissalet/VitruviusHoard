"""Everyday families that the catalogue's many fine-grained categories fold into.

``group_of(record)`` answers for blocks, pages and applications alike, so the template gallery and the
canvas block library can share one set of filters.
"""

import re
import unicodedata

# (id, Spanish name, English name), in the order the filters are shown.
GROUPS = (
    ("dashboard", "Panel y datos", "Dashboards and data"),
    ("shop", "Tienda", "Shop"),
    ("account", "Cuenta y acceso", "Account and sign-in"),
    ("editorial", "Editorial", "Editorial"),
    ("landing", "Portadas y landing", "Landing pages"),
    ("forms", "Formularios y campos", "Forms and fields"),
    ("navigation", "Navegación", "Navigation"),
    ("cards", "Tarjetas y listas", "Cards and lists"),
    ("media", "Multimedia", "Media"),
    ("feedback", "Avisos y estados", "Alerts and states"),
    ("schedule", "Agenda y reservas", "Schedule and bookings"),
    ("tools", "Herramientas creativas", "Creative tools"),
    ("other", "Otros", "Other"),
)
GROUP_IDS = tuple(group[0] for group in GROUPS)

_MEMBERS = {
    "dashboard": (
        "panel de datos", "tabla de administracion", "administracion", "datos", "estadisticas", "tabla", "indicadores",
        "operaciones", "seguimiento", "banca y finanzas", "finanzas", "facturacion", "gestion", "gestion de tareas",
        "kanban", "inventario", "salud", "estructura de aplicacion", "herramienta de escritorio"),
    "shop": ("tienda", "colecciones de productos", "tarjetas de producto", "catalogo", "precios", "planes y precios"),
    "account": ("inicio de sesion", "registro", "acceso", "recuperacion de acceso", "perfil", "ajustes", "onboarding",
                "equipo", "avatares"),
    "editorial": ("blog", "tarjetas de articulos", "documentacion", "editorial", "portfolio", "bloques de codigo",
                  "preguntas frecuentes", "ayuda", "educacion"),
    "landing": ("secciones de portada", "llamadas a la accion", "funciones destacadas", "testimonios", "cabecera",
                "cabeceras de pagina", "pie", "landing de producto", "link in bio", "sitio empresarial", "contacto",
                "galeria de marcas", "anuncios", "starter template", "sticky footer", "restaurante",
                "v2 conditional styling", "festival de musica"),
    "forms": ("campos", "formulario", "formularios", "formulario largo", "casillas", "interruptores", "selectores",
              "seleccion exclusiva", "carga de archivos", "filtros", "botones", "grupos de botones"),
    "navigation": ("menu lateral", "menu vertical", "navegacion", "pestanas", "paginacion", "ruta de navegacion",
                   "menus desplegables", "secuencias de pasos"),
    "cards": ("tarjetas", "cuadriculas", "listas de detalles", "etiquetas", "cronologias", "acordeones", "separadores"),
    "media": ("multimedia", "galeria", "masonry", "reproductor", "mapa", "mapa con lista"),
    "feedback": ("avisos", "notificaciones", "estados vacios", "indicadores de carga", "barras de progreso", "dialogo",
                 "ventanas modales"),
    "schedule": ("calendario", "agenda", "reserva", "reservas", "selector de butacas", "evento"),
    "tools": ("estudio creativo", "editor de carteles", "caja de ritmos", "planificador de interiores", "herramientas",
              "juego", "chat", "mensajes"),
}
_BY_CATEGORY = {category: group for group, members in _MEMBERS.items() for category in members}


def fold(text):
    """Lower-case, accent-free form of a category."""
    text = unicodedata.normalize("NFKD", str(text or "").strip().lower())
    return re.sub(r"\s+", " ", "".join(ch for ch in text if not unicodedata.combining(ch)))


def clean_category(category):
    """Repair categories stored with broken characters (``men? vertical`` for ``menú vertical``)."""
    text = str(category or "")
    if "Ã" in text or "Â" in text:
        try:
            text = text.encode("cp1252").decode("utf-8")
        except (UnicodeError, ValueError):
            pass
    if "?" in text or "\ufffd" in text:
        pattern = re.compile("^" + re.sub(r"[?\ufffd]", ".", re.escape(text.replace("\ufffd", "?"))).replace("\\.", ".") + "$")
        # Only whole-category matches: a lone broken character stands for one lost letter.
        for plain, accented in _ACCENTED.items():
            if pattern.match(plain) or pattern.match(fold(accented)):
                return accented
    return text


_ACCENTED = {"menu lateral": "menú lateral", "menu vertical": "menú vertical"}


def clean_text(text):
    """Names and descriptions quote the category, so they lost the same letters."""
    return re.sub(r"\b([Mm])en[?\ufffd](?= (?:lateral|vertical)\b)", r"\1enú", str(text or ""))


def group_of(record):
    """The group id for a catalogue record (or a bare category string)."""
    category = record if isinstance(record, str) else record.get("category", "")
    return _BY_CATEGORY.get(fold(clean_category(category)), "other")


def group_names(group):
    return next(((es, en) for id, es, en in GROUPS if id == group), GROUPS[-1][1:])

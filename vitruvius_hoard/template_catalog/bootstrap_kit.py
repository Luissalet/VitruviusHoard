
"""Keep the reviewed kit's HTML and module entry points local."""

from pathlib import PurePosixPath
import re
from html import escape

from .normalize import HEAD

KIT_EXAMPLES = {
    "bs6-auth": {"signin": "Inicio de sesión", "register": "Alta con contraseña", "forgot": "Recuperación de acceso",
                 "twofactor": "Validación de código", "magic": "Acceso por correo"},
    "bs6-cards": {"basic": "Resumen semanal", "media": "Ficha de colección", "horizontal": "Ficha horizontal",
                  "metric": "Métricas de producción", "article": "Artículo destacado", "pricing": "Planes y tarifas"},
    "bs6-dialogs": {"basic": "Diálogo modal", "scrollable": "Diálogo con contenido desplazable", "form": "Formulario en diálogo",
                    "confirm": "Confirmar una acción", "drawer-sides": "Panel lateral", "sheet": "Bandeja inferior",
                    "toasts": "Avisos temporales"},
    "bs6-forms": {"stacked": "Consulta de taller", "stepper": "Formulario por pasos", "toolbar": "Filtros de búsqueda",
                  "booking": "Reserva de una cita", "otp": "Campo de código", "range": "Intervalo y presupuesto",
                  "floating": "Formulario con etiquetas flotantes"},
    "bs6-navigation": {"navbar": "Barra de navegación", "menu": "Menú de acciones", "tabs": "Navegación por pestañas",
                       "rail": "Navegación lateral", "crumbs": "Ruta de navegación"},
    "bs6-tables": {"basic": "Registro de operaciones", "stacked": "Tabla adaptable", "sortable": "Tabla ordenable",
                   "filter": "Tabla con filtros", "paginated": "Tabla paginada", "select": "Tabla con selección",
                   "compare": "Tabla comparativa"},
}
EXAMPLE_GROUPS = {
    "bs6-auth": ("acceso", "cuenta", "formulario"),
    "bs6-cards": ("tarjetas", "fichas", "resumen"),
    "bs6-dialogs": ("diálogo", "modal", "panel"),
    "bs6-forms": ("formulario", "campos", "validación"),
    "bs6-navigation": ("navegación", "menú", "enlaces"),
    "bs6-tables": ("tabla", "filas", "administración"),
}
PACK_STYLE = """
<style>
.variant-stage {padding-block:clamp(24px,5vw,56px);}
.variant-inner {margin-inline:auto;}
.variant-stage p {max-inline-size:66ch;}
.variant-stage p:not(.invalid-feedback) {line-height:1.55;}
.variant-stage :is(.btn-solid,.btn-text,.th-sort,.nav-link) {min-height:44px;}
.variant-stage .th-sort {min-width:44px;}
.variant-stage .note {display:none;}
.variant-stage .form-label {font-weight:600;}
.variant-stage .form-text {color:var(--bs-body-color);}
.variant-stage .table-responsive {container-type:inline-size;}
.variant-stage .dialog-scrollable .dialog-body {max-block-size:min(45vh,18rem);overflow-y:auto;}
</style>
"""
LABELS = {
    "Full name": "Nombre del equipo", "Email address": "Correo", "Email": "Correo",
    "Your message": "Consulta", "Message": "Consulta",
    "Send message": "Revisar consulta", "Sent &#10003;": "Consulta validada",
    "Open dialog": "Abrir diálogo", "Close": "Cerrar", "Save changes": "Guardar",
    "Open scrollable": "Abrir condiciones", "Open non-scrollable": "Abrir vista completa",
    "Terms of service": "Condiciones del préstamo", "Publish this release": "Publicar la revisión",
    "This will make version 4.2 available to everyone on the stable channel. You can roll it back for up to 24 hours.":
        "La revisión estará visible para el equipo. Podrás recuperar la anterior durante un día.",
    "Long content, fixed actions. Compare with the basic dialog, where the whole box grows.":
        "Lee las condiciones y confirma al pie de la ventana.",
    "Get in touch": "Consulta de taller", "Sortable columns": "Tabla ordenable",
    "We reply to everything within one working day.": "Describe el trabajo que necesitas revisar.",
    "Everything else in this pack is a variation on this markup.": "Revisa los cambios antes de guardarlos.",
    "Click any header. Sorting is done on the DOM rows &#8212; fine to a few hundred rows.":
        "Pulsa una cabecera para ordenar los registros de ejemplo.",
    "Please tell us your name.": "Indica cómo identificar tu equipo.",
    "We&#8217;ll only use this to reply.": "Usaremos el correo para responder a esta consulta.",
    "A sentence or two is plenty.": "Resume lo que quieres revisar.",
    "I&#8217;m happy to be contacted about this enquiry": "Acepto recibir una respuesta a esta consulta",
    "Reference": "Referencia", "Client": "Taller", "Status": "Estado", "Issued": "Emisión", "Amount": "Importe",
    "Paid": "Pagado", "Overdue": "Vencido", "Pending": "Pendiente", "Draft": "Borrador",
    "Northwind Trading": "Taller de envases", "Kestrel Logistics": "Taller de maquetas",
    "Lumen Studio": "Taller de tintas", "Fieldstone Group": "Taller de grabado", "Ardent Works": "Taller de papel",
    "Halden &amp; Co": "Taller de vidrio", "Pemberton Civils": "Taller de planos", "Sable Interiors": "Taller de mobiliario",
}
LOAN_TERMS = (
    "<h3>Inventario</h3><p>Comprueba el listado de material antes de retirar una caja del almacén. "
    "Cada ficha indica el número de piezas, los accesorios que se entregan y el estado del embalaje.</p>"
    "<h3>Uso</h3><p>Las piezas se pueden usar en el espacio de trabajo durante el periodo indicado. "
    "Guarda cada objeto en su bandeja después de utilizarlo y registra cualquier incidencia al final de la jornada.</p>"
    "<h3>Transporte</h3><p>Mantén las cajas cerradas durante el traslado. Coloca los objetos más pesados en la base "
    "y usa separadores para que las piezas con acabados delicados no se toquen entre sí.</p>"
    "<h3>Devolución</h3><p>Presenta el listado de material al volver al almacén. La persona responsable comprobará "
    "las piezas contigo y anotará los cambios en el inventario antes de cerrar el préstamo.</p>"
    "<h3>Ampliación</h3><p>Si necesitas más tiempo, solicita una nueva fecha con un día de antelación. "
    "El plazo se amplía cuando el material queda libre para los siguientes turnos.</p>"
    "<h3>Incidencias</h3><p>Si una pieza se daña, retírala de la bandeja de uso y apunta qué ocurrió. "
    "El equipo revisará el material antes de asignarlo de nuevo.</p>"
)
MAIN = re.compile(r"<main\b[^>]*>.*?</main>", re.I | re.S)


def example(path):
    pack, folder, _ = PurePosixPath(path).parts
    slug = folder.partition("-")[2]
    return KIT_EXAMPLES.get(pack, {}).get(slug)


def module_assets(path, read, dependencies):
    directory = PurePosixPath(path).parts[0] + "/assets/js/"
    base = read(directory + "base.js")
    entry = read(directory + "main.js")
    library = dependencies.get("bootstrap-kit-module")
    if not base or not entry or not library or "from 'bootstrap'" not in base:
        raise ValueError("El ejemplo requiere los módulos locales registrados.")
    base = base.replace("from 'bootstrap'", "from './kit-components.js'")
    assets = {"assets/kit-components.js": library, "assets/base.js": base, "assets/kit-main.js": entry}
    return {name: re.sub(r"(?m)^\s*//# sourceMappingURL=.*$", "", content) for name, content in assets.items()}


def adapt_example(path, source):
    title = example(path)
    main, head = MAIN.search(source), HEAD.search(source)
    if not title or not main or not head:
        raise ValueError("El bloque no contiene la región registrada.")
    body = main[0]
    for upstream, local in LABELS.items():
        body = re.sub(">" + re.escape(upstream) + r"(\s*)<", lambda m: ">" + local + m[1] + "<", body)
        body = body.replace('"' + upstream + '"', '"' + local + '"')
    if path == "bs6-dialogs/02-scrollable/index.html":
        body = re.sub(r'(<div class="dialog-body">).*?(</div>\s*<div class="dialog-footer">)',
                      lambda m: m[1] + LOAN_TERMS + m[2], body, flags=re.S)
    body = re.sub(r"[—–]|&#821[12];", ".", body)
    body = re.sub(r"<p class=\"fs-sm fg-3 mt-4 mb-0\">.*?</p>", "", body, flags=re.S)
    if not re.search(r"<h1\b", body):
        body = body.replace('<div class="variant-inner">', f'<div class="variant-inner"><h1>{escape(title)}</h1>', 1)
    else:
        body = re.sub(r"(<h1\b[^>]*>).*?(</h1>)", lambda m: m[1]+escape(title)+m[2], body, count=1, flags=re.S)
    # Keep compiled, registered CSS and the functional markup inside the example.
    section = "".join(re.findall(r'<link\b[^>]*\brel="stylesheet"[^>]*>', head[1], re.I))
    return (f'<html lang="es" data-bs-theme="light"><head><title>{escape(title)}</title>'
            f"{section}{PACK_STYLE}</head><body>{body}</body></html>")

"""Interpret a starter brief and diversify close results."""

from collections import defaultdict
from dataclasses import dataclass
import re

from ..tokens import parse_hex, to_hex
from .localization import DOMAINS_EN, FEATURES_EN, FEATURE_ALIASES_EN, PAGE_ALIASES_EN
from .markup import slug

DOMAINS = {
    "banca": ("finanzas", "saldo", "extracto bancario", "movimientos de cuenta", "movimientos bancarios", "cuentas de un banco",
              "cuentas bancarias", "mis gastos", "ahorrar dinero", "gestionar mi dinero"),
    "kanban": ("tablero de tareas", "mover tareas", "pendiente a en curso", "pendiente en curso",
               "columnas pendiente", "por hacer a hecho", "flujo de tareas"),
    "reserva": ("elegir fechas", "fechas de llegada", "habitaciones libres", "disponibilidad de alojamiento",
                "reservar estancia", "reservar una parcela", "book a room"),
    "restaurant": ("carta de restaurante", "menu de platos", "comedor", "carta y precios"),
    "landing": ("pagina de aterrizaje", "presentar un producto", "landing page", "pagina de lanzamiento"),
    "documentacion": ("manual tecnico", "guia de referencia", "como usar la api", "documentar una api", "guia de instalacion"),
    "calendario": ("agenda mensual", "planificar citas", "calendario de equipo"),
    "reproductor": ("escuchar musica", "cambiar de pista", "reproducir audio", "escuchar una lista"),
    "mapa": ("lista de rutas", "buscar rutas", "ubicaciones cercanas", "marcar sitios"),
    "onboarding": ("asistente de bienvenida", "visita guiada", "primer arranque", "primer acceso guiado"),
    "ajustes": ("configuracion personal", "preferencias de usuario", "ajustes de pantalla"),
    "tienda": ("vender productos", "cesta de la compra", "escaparate online"),
    "administracion": ("gestionar registros", "tabla de inventario", "gestionar usuarios"),
    "evento": ("agenda de ponencias", "programa de ponencias", "horario de un congreso", "organizar un congreso",
               "programar sesiones", "agenda del evento"),
    "servicios": ("pagina de servicios", "empresa de servicios", "presentar los servicios", "consultoria de negocio"),
    "blog": ("indice de articulos", "publicar articulos", "portada editorial", "cuaderno de notas"),
    "portfolio": ("portafolio", "muestra de proyectos", "galeria de trabajos"),
    "perfil": ("curriculum", "experiencia profesional", "trayectoria profesional"),
    "educacion": ("catalogo de cursos", "seguir lecciones", "aula de cursos", "avance de las lecciones"),
}
THEME_MODE = re.compile(
    r"\b(?:(?P<excluded>sin|without|evita|avoid|no(?:\s+(?:quiero|uses|utilices))?"
    r"|(?:don t|do not)\s+(?:want|use))\s+(?:(?:un|una|an?)\s+)?)?"
    r"(?:(?:modo|tema|estilo|en|interfaz|pantalla|lienzo|paleta)\s+(?P<es>oscur[oa]s?|clar[oa]s?)"
    r"|(?P<en>dark|light)\s+(?:mode|theme|interface|palette|dashboard|page|block))\b"
)
DARK_TONE = re.compile(r"\b(?:oscur[oa]s?|dark)\b")
EXCLUSION_END = (
    r"\s+(?:"
    r"(?:y\s+)?(?:con|en\s+(?:oscuro|claro|modo|estilo|tema)|s[íi](?=\s+))|"
    r"(?:and\s+)?(?:with|in\s+(?:an?\s+)?(?:dark|light))|pero|but|"
    r"(?:for|para)\s+(?:my|an?|the|mi|una?|el|la))\b|[,.;!?]|$"
)
EXCLUDES = re.compile(
    rf"(?:(?:^|[,;])\s*no(?!\s+(?:only|just|solo|sólo|solamente)\b)"
    rf"|\b(?:sin|without|evitar?|avoid|exclude|omit(?:e|ir)?|skip|leave\s+out|prescind(?:e|ir)\s+de(?:l\b)?|"
    rf"pero\s+no|no\s+(?:quiero|uses|utilices|necesito)|"
    rf"que\s+no\s+(?:tenga|incluya|lleve)|(?:with|and|but)\s+no|"
    rf"(?:do\s+not|don['’]t)\s+(?:include|use|want|need)))\s+([^,.;!?]+?)(?={EXCLUSION_END})",
    re.I,
)
EXCLUSION_TAIL = re.compile(rf",\s*([^,.;!?]+?)(?={EXCLUSION_END})", re.I)
EXCLUSION_QUALIFIER = re.compile(rf"\s+(?:con|with)\s+[^,.;!?]+?(?={EXCLUSION_END})", re.I)
EXCLUSION_LIST_SEPARATORS = re.compile(r"\b(?:y|ni|and|or|nor)\s+")
ARTICLES = re.compile(r"^(?:un|una|el|la|los|las|a|an|the) ")
BLOCK = re.compile(r"\b(?:(?:bloque|componente|seccion|fragmento)\s+(?:de|para|con|reutilizable)"
                   r"|(?:block|component|section)\s+(?:for|with|without|that|to)|reusable block)\b")
PAGE = re.compile(r"\b(?:pagina completa|landing page|pagina de aterrizaje|sitio web|full page|a page (?:for|with|without|to)|una pagina (?:con|para|sin))\b")
APP = re.compile(r"\b(?:aplicacion completa|aplicacion de escritorio|panel completo|panel de cuentas|entorno de trabajo|"
                 r"desktop application|complete app|bank account dashboard)\b")
MULTIPAGE = re.compile(r"\b(?:multipagina|varias paginas|paginas enlazadas|un sitio con|otra pagina|multiple pages|linked pages|multi page)\b")
PAGE_INTENT = {
    "contact": ("pagina de contacto", "pagina para contactar", "otra de contacto", "servicios y contacto", "carta y contacto"),
    "services": ("pagina de servicios", "paginas de servicios", "servicios y contacto"),
    "menu": ("pagina de la carta", "pagina para la carta", "carta de cocina", "carta y contacto"),
    "post": ("pagina de articulo", "articulo separado", "articulo en su propia pagina", "pagina enlazada para leer el articulo"),
    "installation": ("pagina de instalacion", "pasos de instalacion", "guia de instalacion"),
    "api": ("referencia de api", "referencia de la api", "documentacion de endpoints"),
    "examples": ("pagina de ejemplos", "recetas de codigo", "ejemplos de uso"),
    "courses": ("catalogo de cursos", "listado de cursos", "buscar cursos"),
    "lesson": ("pagina de leccion", "seguir lecciones", "ver las lecciones"),
    "booking": ("pagina de reserva", "reservar estancia", "reservar una parcela", "disponibilidad y reserva"),
    "cart": ("pagina de cesta", "carrito de compra", "cesta y pago"),
    "checkout": ("pagina de pago", "finalizar el pedido", "cesta y pago"),
}
LINK_NAMES = {"contact": {"contact", "contacto"}, "services": {"services", "servicios"},
              "menu": {"menu", "carta"}, "post": {"post", "article", "articulo", "generic"},
              "installation": {"installation", "install", "instalacion"}, "api": {"api", "referencia"},
              "examples": {"examples", "ejemplos"}, "courses": {"courses", "cursos"},
              "lesson": {"lesson", "lessons", "leccion", "lecciones"}, "booking": {"booking", "book", "reserva"},
              "cart": {"cart", "basket", "cesta", "carrito"}, "checkout": {"checkout", "pago"}}
PAGE_LABELS = {"contact": "contacto", "services": "servicios", "menu": "carta", "post": "artículo",
               "installation": "instalación", "api": "referencia de la API", "examples": "ejemplos",
               "courses": "catálogo de cursos", "lesson": "lección", "booking": "reserva", "cart": "cesta", "checkout": "pago"}
FEATURE_INTENT = {
    "formulario": ("formulario", "dejar sus datos", "registro de asistentes", "seccion de contacto"),
    "tabla": ("tabla", "tablas", "ordenar filas", "listado tabular"),
    "grafica": ("grafica", "graficas", "grafico", "graficos", "curva", "serie de datos", "serie temporal"),
    "contenido desplegable": ("desplegable", "preguntas frecuentes"),
    "ejemplo de codigo": ("ejemplo de codigo", "fragmentos de codigo"),
    "reproductor de audio": ("reproductor", "escuchar pistas", "cambiar de pista"),
    "tabla ordenable": ("tabla ordenable", "ordenar por columna", "ordenar pulsando una cabecera", "ordenar por importe"),
    "tabla con filtros": ("tabla con filtros", "filtrar filas", "filtrar registros", "tabla de movimientos y filtros", "filtrar movimientos"),
    "dialogo": ("dialogo", "dialogos", "ventana modal", "ventanas modales", "interaccion modal"),
    "dialogo desplazable": ("dialogo con scroll", "modal con scroll", "dialogo con contenido desplazable"),
    "panel lateral": ("panel lateral", "abrir un cajon", "menu lateral"),
    "selector de fecha": ("selector de fecha", "campo de fecha"),
    "selector con busqueda": ("selector con busqueda", "buscar dentro del selector"),
    "codigo de un solo uso": ("codigo de un solo uso", "codigo de seis digitos", "codigo otp"),
    "pestanas": ("pestanas", "navegacion por pestanas"),
    "aviso temporal": ("aviso temporal", "notificacion fugaz"),
    "progreso": ("medir el progreso", "seguir el avance", "marcar lecciones"),
    "validacion del campo": ("campo con validacion", "validar mientras escribe", "validar mientras escribo",
                            "aviso de formato", "validar el correo", "mensaje de formato incorrecto"),
    "lista de validacion": ("lista de validacion", "comprobar cada requisito", "lista de comprobaciones",
                           "cada regla del campo", "dos letras y cuatro cifras"),
    "indicador de pasos": ("indicador de pasos", "ver que paso falta", "retroceder a un paso", "asistente por pasos"),
    "procedimiento ordenado": ("guia de un tramite", "procedimiento ordenado", "instrucciones ordenadas"),
    "recuadro de requisitos": ("recuadro de requisitos", "resumen de requisitos", "requisitos antes de solicitar"),
    "lista filtrable": ("filtrar documentos", "filtrar una lista", "lista filtrable", "buscar en la coleccion"),
    "importe con unidad": ("campo de importe", "prefijo de moneda", "importe con moneda", "simbolo de euro"),
    "interruptor de ajustes": ("interruptor de avisos", "interruptores de avisos", "activar recordatorios", "switch de avisos"),
    "copia de codigo": ("copiar el comando", "copiar codigo", "boton de copiar", "copiar el ejemplo"),
    "medidor": ("medidor", "mostrar el nivel de consumo", "indicador con zona optima"),
    "nota lateral": ("nota lateral", "nota al margen", "recuadro lateral de lectura"),
    "contador de caracteres": ("contador de caracteres", "con cuantos caracteres", "limite de caracteres",
                               "caracteres quedan", "letras lleva escritas"),
    "varios archivos": ("varios archivos", "varios documentos adjuntos", "ver los adjuntos", "nombres de los archivos"),
    "fecha por partes": ("dia mes y ano", "dia mes ano", "fecha en tres campos", "fecha separada"),
    "resumen de errores": ("resumen de errores", "errores arriba", "enlace al campo con error", "enlazar cada error"),
    "estado por tarea": ("estado por tarea", "estado en cada fila", "tareas con estado", "marcar cada tarea"),
    "respuestas editables": ("cambiar cada respuesta", "respuestas editables", "corregir respuestas",
                             "revisar las respuestas y cambiar", "cambiar desde el resumen"),
    "paginacion": ("resultados paginados", "paginas numeradas", "lista paginada", "paginacion de resultados"),
    "control deslizante": ("deslizador", "control deslizante", "regular la intensidad", "valor en porcentaje"),
    "filtro segmentado": ("botones segmentados", "filtrar por estado", "filtro de estado", "filtro segmentado"),
    "aviso descartable": ("aviso que pueda cerrar", "aviso que se puede cerrar", "cerrar el aviso", "aviso descartable"),
    "migas de pan": ("migas de pan", "ruta de migas", "niveles enlazados", "ruta con la seccion actual"),
    "factura desglosada": ("desglose de factura", "factura con partidas", "factura con iva", "base imponible y total"),
    "registro de ejecucion": ("registro de ejecucion", "historial de ejecuciones", "filtrar por nivel", "duracion de cada fase"),
    "prioridad de tareas": ("tareas con prioridades", "prioridad de tareas", "encargos agrupados"),
    "periodo de facturacion": ("planes mensuales y anuales", "precio mensual y anual", "mensual y anual", "periodo de facturacion"),
    "cronologia de incidencias": ("cronologia de incidencias", "linea de tiempo de una incidencia", "linea de tiempo de incidencias"),
    "etiquetas de filtro extraibles": ("quitar cada filtro", "etiquetas de filtro", "chips extraibles", "quitar etiquetas"),
    "barra de navegacion inferior": ("navegacion inferior", "barra inferior de navegacion", "barra abajo para cambiar de vista"),
    "panel inferior modal": ("panel inferior modal", "dialogo que emerge desde abajo", "panel desde abajo"),
    "aviso con deshacer": ("aviso con deshacer", "deshacer despues de archivar", "deshacer el archivo"),
    "menu contextual": ("menu contextual", "menu con clic derecho", "acciones con clic derecho"),
    "autocompletado por teclado": ("autocompletado por teclado", "sugerencias con flechas", "autocompletar con el teclado"),
    "comparador visual": ("comparador visual", "comparador antes y despues", "deslizador antes y despues"),
    "recuperacion de estado vacio": ("quitar filtros sin resultados", "estado vacio con reinicio", "recuperar fichas sin resultados"),
    "turnos por dia": ("turnos por dia", "horas disponibles por dia", "elegir dia y hora"),
    "panel lateral desplazable": ("panel lateral con scroll", "panel lateral desplazable", "inspector lateral con scroll"),
    "carrusel de colecciones": ("carrusel de colecciones", "carrusel de escaparate"),
    "filtro de colecciones": ("filtro de colecciones", "filtrar productos por coleccion"),
    "cesta de productos": ("contador de cesta", "contador de carrito", "cesta de productos"),
    "productos ordenables por precio": ("ordenar fichas por precio", "productos ordenables por precio"),
    "perfil publico": ("perfil publico", "perfil publico con trabajo"),
    "contacto desplegable": ("contacto desplegable", "desplegar los datos de contacto"),
    "bandeja con lectura": ("panel de lectura", "bandeja con lectura"),
    "filtro de mensajes pendientes": ("filtro de mensajes pendientes", "solo los mensajes sin leer", "filtrar por mensajes pendientes"),
    "indice lateral": ("indice lateral", "indice al lado"),
    "filtro editorial": ("filtrar articulos por tema", "filtro de publicaciones por tema"),
    "boton flotante de acciones": ("boton flotante", "menu de atajos flotante"),
    "hora y duracion": ("hora y duracion", "calcular la hora de cierre", "hora de inicio y duracion"),
    "ampliacion de muestra": ("ampliar una muestra", "ampliacion de muestra", "ampliar una imagen con un clic"),
    "navegacion segun desplazamiento": ("indice que sigue el desplazamiento", "resaltar la seccion al hacer scroll", "navegacion segun desplazamiento"),
    "visibilidad de contrasena": ("mostrar la contrasena", "mostrar y ocultar la contrasena", "visibilidad de contrasena"),
    "panel dividido ajustable": ("panel dividido ajustable", "ajustar el reparto entre dos paneles", "paneles ajustables"),
    "valoracion con medios puntos": ("valoracion con medios puntos", "puntuar de medio en medio"),
    "conversion de tamano de archivos": ("conversion de tamano de archivos", "convertir bytes a megabytes", "convertir bytes a gigabytes"),
    "selector de doble lista": ("selector de doble lista", "mover opciones entre dos listas", "pasar elementos entre listas"),
    "edicion en linea": ("edicion en linea", "editar un valor en su sitio", "editar y cancelar en el sitio"),
    "avisos agrupados": ("avisos agrupados", "notificaciones agrupadas", "marcar todos los avisos como leidos"),
    "cantidad con botones de incremento": ("cantidad con botones de incremento", "botones de mas y menos", "subir y bajar una cantidad"),
    "tabla con detalles por fila": ("tabla con detalles por fila", "abrir el detalle bajo cada fila", "filas expandibles"),
    "arbol plegable de recursos": ("arbol plegable de recursos", "carpetas anidadas y detalle de archivos", "desplegar carpetas en un arbol"),
    "tarjetas de seleccion exclusiva": ("tarjetas de seleccion exclusiva", "elegir una sola tarjeta"),
    "cambio de estado de revision": ("cambio de estado de revision", "aprobar y volver a borrador", "revisar y aprobar una orden"),
    "filtros con recuento": ("filtros con recuento", "contador en cada filtro", "recuento de elementos por filtro"),
    "tamano de pagina ajustable": ("tamano de pagina ajustable", "elegir cuantos resultados aparecen por pagina", "cambiar el numero de resultados por pagina"),
    "columnas configurables": ("columnas configurables", "elegir que columnas mostrar", "mostrar u ocultar columnas"),
    "apartados de valores plegables": ("apartados de valores plegables", "desplegar y plegar todos los apartados"),
    "ayuda contextual de campo": ("ayuda contextual de campo", "ayuda junto al campo", "ayuda al lado de un campo"),
    "entrada de etiquetas editables": ("entrada de etiquetas editables", "anadir y quitar etiquetas", "anadir y borrar etiquetas"),
    "atajos de teclado locales": ("atajos de teclado locales", "atajos para guardar notas", "guardar notas con el teclado"),
    "ruta de navegacion plegable": ("ruta de navegacion plegable", "migas con niveles ocultos", "desplegar los niveles intermedios"),
    "cola reordenable": ("cola reordenable", "subir y bajar tareas", "reordenar las tareas de una cola"),
    "temporizador de cuenta atras": ("temporizador de cuenta atras", "temporizador con pausa y reinicio", "contar segundos hacia atras"),
    "barra de navegacion fija": ("barra de navegacion fija", "dejar la barra de navegacion arriba", "mantener la barra visible al hacer scroll"),
    "vista previa de imagen local": ("vista previa de imagen local", "previsualizar una imagen de un archivo", "soltar una imagen para verla"),
    "pestanas con teclado": ("pestanas con teclado", "cambiar de pestana con las flechas", "recorrer las pestanas con el teclado"),
    "pista en foco o al pasar": ("pista en foco o al pasar", "ayuda al enfocar un boton", "tooltip al enfocar"),
    "total automatico de unidades": ("total automatico de unidades", "calcular el total de muestras", "calcular las unidades totales"),
    "archivar al deslizar": ("archivar al deslizar", "deslizar una fila para archivarla", "archivar una fila al deslizar"),
    "cronologia con filtros": ("cronologia con filtros", "filtrar hitos por fase", "filtrar eventos de una cronologia"),
    "capas de mapa seleccionables": ("capas de mapa seleccionables", "mostrar y ocultar capas de un mapa"),
    "mapa con lista enlazada": ("mapa con lista enlazada", "mapa y lista de paradas enlazados", "sincronizar marcadores con una lista"),
    "series de grafica seleccionables": ("series de grafica seleccionables", "mostrar y ocultar series de una grafica"),
    "grafica de unidades y porcentajes": ("grafica de unidades y porcentajes", "alternar entre unidades y porcentajes"),
    "tabla editable con totales": ("tabla editable con totales", "editar celdas y recalcular totales"),
    "grupos de filas plegables": ("grupos de filas plegables", "plegar grupos de filas de una tabla"),
    "calendario con intervalo de fechas": ("calendario con intervalo de fechas", "elegir fecha de inicio y fin",
                                          "seleccionar las fechas de inicio y fin"),
    "selector de semana numerada": ("selector de semana numerada", "elegir una semana por su numero"),
    "notas enlazadas con vuelta al texto": ("notas enlazadas con vuelta al texto", "saltar a una nota y volver",
                                           "notas a pie con enlaces de vuelta"),
    "epigrafe con fuente desplegable": ("epigrafe con fuente desplegable", "desplegar la procedencia de una cita"),
    "intervalo con dos tiradores": ("intervalo con dos tiradores", "deslizador con dos tiradores", "deslizador con limite inferior y superior"),
    "deslizador con marcas": ("deslizador con marcas", "deslizador con pasos marcados"),
    "carrusel con miniaturas sincronizadas": ("carrusel con miniaturas sincronizadas", "sincronizar miniaturas de un carrusel"),
    "carrusel automatico con pausa": ("carrusel automatico con pausa", "reproducir y pausar un carrusel"),
    "selector de color con opacidad": ("selector de color con opacidad", "ajustar la opacidad de un color"),
    "degradado editable con angulo": ("degradado editable con angulo", "degradado con dos paradas y angulo",
                                     "editar los colores y el angulo de un degradado"),
    "teclado de caracteres especiales": ("teclado de caracteres especiales", "insertar simbolos en el cursor"),
    "teclado numerico con borrado": ("teclado numerico con borrado", "teclado numerico con retroceso",
                                   "teclado numerico con tecla de retroceso", "insertar y borrar digitos con un teclado numerico"),
    "visita guiada por controles": ("visita guiada por controles", "recorrido guiado por controles", "visita que resalte los controles"),
    "campo resaltado con ayuda": ("campo resaltado con ayuda", "resaltar un campo con ayuda", "destacar un campo con instrucciones"),
    "selector de grupos con busqueda": ("selector de grupos con busqueda", "buscar entre opciones agrupadas", "selector con opciones agrupadas y buscador"),
    "seleccion multiple con limite": ("seleccion multiple con limite", "seleccionar hasta tres opciones", "seleccionar un maximo de tres actividades", "seleccion multiple con cupo"),
    "cola local de archivos": ("cola local de archivos", "arrastrar archivos a una cola local", "elegir varios archivos y retirarlos"),
    "validacion de archivos por tipo y tamano": ("validacion de archivos por tipo y tamano", "comprobar tipo y tamano de un archivo", "validar la extension y el tamano de un archivo"),
    "codigo de inventario con mascara": ("codigo de inventario con mascara", "mascara de codigo de inventario", "formatear un codigo de inventario con guion"),
    "medidas con mascara decimal": ("medidas con mascara decimal", "medidas en coma o punto", "calcular el area con medidas decimales"),
    "plano con zoom y desplazamiento": ("plano con zoom y desplazamiento", "ampliar y desplazar un plano", "arrastrar un plano ampliado"),
    "aumento sincronizado de dos vistas": ("aumento sincronizado de dos vistas", "ampliar dos vistas a la vez", "ampliar dos muestras a la vez"),
    "separadores ajustables en tres paneles": ("separadores ajustables en tres paneles", "tres paneles con separadores ajustables", "repartir el ancho de tres paneles"),
    "paneles apilados con altura ajustable": ("paneles apilados con altura ajustable", "cambiar la altura de dos paneles apilados", "ajustar la altura de paneles apilados"),
    "selector de butacas": ("selector de butacas", "mapa de butacas", "plano de butacas", "butacas juntas",
                            "elegir butacas", "elegir asientos", "asientos juntos", "seleccion de asientos",
                            "seleccionar butacas", "seleccionar asientos", "selector de asientos", "mapa de asientos"),
    "secuenciador de percusion": ("secuenciador de percusion", "caja de ritmos", "secuenciador de pasos", "crear ritmos"),
    "reproductor de onda con puntos de escucha": ("reproductor de onda con puntos de escucha", "saltar entre puntos de escucha del audio", "reproductor con marcas de escucha"),
    "seleccion de un fragmento de audio": ("seleccion de un fragmento de audio", "elegir un intervalo en la forma de onda", "marcar el inicio y fin de un fragmento de audio"),
    "comparador de revisiones por palabras": ("comparador de revisiones por palabras", "comparar dos versiones por palabras", "revisar palabras anadidas y retiradas"),
    "comparacion de lineas sin espacios de borde": ("comparacion de lineas sin espacios de borde", "ignorar espacios al principio y al final de las lineas", "comparar lineas ignorando espacios de borde"),
}
GENERAL_FEATURES = {"formulario", "tabla", "grafica", "contenido desplegable", "ejemplo de codigo", "reproductor de audio"}
STYLE_PHRASES = {
    "field-notes": ("estilo cuaderno", "cuaderno editorial", "aire editorial", "editorial notebook style"),
    "ledger-ink": ("estilo tinta", "aspecto de libro contable", "ledger style"),
    "clinic-calm": ("estilo calmo", "estilo calma", "tono sereno", "calm clinical style"),
    "workshop": ("estilo taller", "aspecto industrial", "workshop style", "industrial look"),
    "nocturne": ("estilo nocturno", "estetica nocturna", "nocturnal style"),
    "orchard": ("estilo huerto", "paleta otonal", "autumn palette"),
    "harbor": ("estilo puerto", "paleta portuaria", "harbor style", "harbour style"),
    "civic": ("estilo civico", "estilo institucional", "civic style"),
}


HYPHENS = str.maketrans(dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015", "-"))


def words(text):
    return slug(text.translate(HYPHENS)).replace("-", " ")


def contains(text, phrase):
    return f" {phrase} " in f" {text} "


@dataclass(frozen=True)
class Brief:
    text: str
    lexical_query: str
    domains: tuple[str, ...]
    kind: str | None
    mode: str | None
    style: str | None
    multipage: bool
    features: tuple[str, ...]
    pages: tuple[str, ...]
    excluded: tuple[str, ...]
    semantic_query: str
    brand_colors: tuple[str, ...]


ENGLISH_CONTROL_PHRASES = {
    key: tuple(words(phrase) for phrase in (label, *FEATURE_ALIASES_EN.get(key, ())))
    for key, label in FEATURES_EN.items()
}


def feature_signals(text):
    english = tuple(feature for feature, phrases in ENGLISH_CONTROL_PHRASES.items()
                    if any(contains(text, phrase) for phrase in phrases))
    spanish = tuple(feature for feature, phrases in FEATURE_INTENT.items()
                    if any(contains(text, phrase) for phrase in phrases))
    return tuple(dict.fromkeys((*english, *spanish))), english


def known_control_names():
    names = defaultdict(set)
    for key in ENGLISH_CONTROL_PHRASES.keys() | FEATURE_INTENT.keys():
        aliases = (key, *ENGLISH_CONTROL_PHRASES.get(key, ()), *FEATURE_INTENT.get(key, ()))
        for alias in aliases:
            names[alias].add(key)
    return names


CONTROL_NAMES = known_control_names()


def trailing_controls(value):
    value = ARTICLES.sub("", words(value))
    if value in CONTROL_NAMES:
        return CONTROL_NAMES[value]
    parts = EXCLUSION_LIST_SEPARATORS.split(value)
    matches = [CONTROL_NAMES.get(ARTICLES.sub("", part.strip())) for part in parts if part.strip()]
    return set().union(*matches) if matches and all(matches) else set()


def separate_exclusions(description):
    excluded = set()
    positive = []
    cursor = 0
    for clause in EXCLUDES.finditer(description):
        if clause.start() < cursor:
            continue
        controls, _ = feature_signals(words(clause[1]))
        end = clause.end()
        if qualifier := EXCLUSION_QUALIFIER.match(description, end):
            qualified_name = ARTICLES.sub("", words(description[clause.start(1):qualifier.end()]))
            if qualified_name in CONTROL_NAMES:
                controls = CONTROL_NAMES[qualified_name]
                end = qualifier.end()
        if not controls:
            continue
        positive.append(description[cursor:clause.start()])
        excluded.update(controls)
        cursor = end
        while tail := EXCLUSION_TAIL.match(description, cursor):
            more = trailing_controls(tail[1])
            if not more:
                break
            excluded.update(more)
            cursor = tail.end()
    positive.append(description[cursor:])
    return " ".join(positive).strip(), excluded


# Require a colour cue. Ticket numbers, hashtags and fragments in URLs are not brand instructions.
_HEX = r"#[a-f0-9]{3}(?:[a-f0-9]{3})?(?![\w#-])"
_BRAND = re.compile(
    r"(?<![\w./?&-])(?P<label>(?:brand|accent|primary)(?:\s+colou?rs?)?|"
    r"colou?r(?:es|s)?(?:\s+(?:de\s+(?:marca|acento)|principal(?:es)?|primari[oa]s?))?|"
    r"acentos?|marca|paleta(?:\s+(?:de\s+(?:marca|colores)|clara|oscura))?|palette|hex(?:adecimal)?)"
    r"(?:\s+(?:hex|html))?(?:\s*[:=]\s*|\s+)"
    rf"(?P<values>{_HEX}(?:(?:\s*[,/]\s*(?:(?:y|and|or|o)\s+)?|\s+(?:(?:y|and|or|o)\s+)?){_HEX})*)",
    re.I,
)
_NO_BRAND = re.compile(
    r"\b(?:sin|ni|evita|evitar|excepto|no|no\s+quiero|no\s+uses|no\s+utilices|en\s+vez\s+de|"
    r"without|avoid|except|not|nor|instead\s+of|(?:don['’]t|do\s+not)\s+(?:use|want))\s+"
    r"(?:(?:usar|utilizar|using|el|la|los|un|una|the|a|an|como|as|light|dark)\s+)*$", re.I,
)
_BRAND_CONTINUATION = re.compile(r"(?:\s*,)?\s*(?:y|o|ni|and|or|nor)\s+(?:(?:el|la|the|an?)\s+)?", re.I)
_BRAND_TARGET = re.compile(r"\s+(?:para|for)\b", re.I)


def negative_lists(description):
    """Include explicit colours in the same negative lists as the controls they follow."""
    for clause in EXCLUDES.finditer(description):
        end = clause.end()
        while tail := EXCLUSION_TAIL.match(description, end):
            if not trailing_controls(tail[1]):
                break
            end = tail.end()
        yield clause.start(1), end


def brand_instructions(description):
    """Keep palette values out of the domain search. Offer distinct choices in written order."""
    if "#" not in description:
        return description, ()
    colors = {}
    exclusions = list(negative_lists(description))
    negative_end = None

    def extract(match):
        nonlocal negative_end
        start = match.start()

        def continues(end):
            return end <= start and _BRAND_CONTINUATION.fullmatch(description, end, start)

        if (_NO_BRAND.search(description, 0, start)
                or any(begin <= start < end or continues(end) for begin, end in exclusions)
                or negative_end is not None and continues(negative_end)):
            negative_end = match.end()
        else:
            negative_end = None
            for value in re.findall(_HEX, match["values"], re.I):
                colors[to_hex(*parse_hex(value))] = None
        # A palette can also be the noun that identifies a theme ("light palette").
        label = match["label"].lower()
        theme = label if label == "palette" or label.startswith("paleta ") else " "
        # In "without colour #abc for my drum machine", the target is still required.
        if negative_end and _BRAND_TARGET.match(description, negative_end):
            return theme + ", "
        return theme

    query = _BRAND.sub(extract, description)
    return query, tuple(colors)


def interpret(description, requested_kind):
    description, colors = brand_instructions(description)
    positive, excluded = separate_exclusions(description)
    text = words(positive)
    shape = words(description)
    domains = tuple(name for name, phrases in DOMAINS.items()
                    if any(contains(text, phrase) for phrase in phrases + DOMAINS_EN[name]))
    themes = list(THEME_MODE.finditer(text))
    theme = next((candidate for candidate in themes if not candidate["excluded"]), themes[0] if themes else None)
    if theme:
        dark = bool(DARK_TONE.fullmatch(theme["es"] or theme["en"]))
        mode = "dark" if dark != bool(theme["excluded"]) else "light"
    elif DARK_TONE.search(text):
        mode = "dark"
    else:
        mode = "light" if text in {"light", "claro", "clara"} else None
    kind = requested_kind
    if not kind:
        if APP.search(text):
            kind = "application"
        elif BLOCK.search(shape) and not (PAGE.search(text) or "portfolio" in domains):
            kind = "block"
        elif PAGE.search(shape):
            kind = "page"
    style = next((name for name, phrases in STYLE_PHRASES.items() if any(contains(text, phrase) for phrase in phrases)), None)
    if mode == "dark" and style is None:
        style = "nocturne"
    features, english_features = feature_signals(text)
    features = tuple(feature for feature in features if feature not in excluded)
    pages = tuple(page for page, phrases in PAGE_INTENT.items()
                  if any(contains(text, phrase) for phrase in phrases + PAGE_ALIASES_EN[page]))
    translated = (feature for feature in english_features if feature not in GENERAL_FEATURES and feature not in excluded)
    query = " ".join((positive, *domains, *translated))
    return Brief(text, query, domains, kind, mode, style,
                 bool(pages or MULTIPAGE.search(text)), features, pages, tuple(sorted(excluded)), positive, colors)


def matching_pages(row, brief):
    routes = {route for page in row.get("pages", []) for route in page["path"].split("/") if route}
    return [page for page in brief.pages if routes & LINK_NAMES[page]]


def prioritize(rows, brief, text_order, exact, semantic_order, style_options):
    by_id = {row["id"]: row for row in rows}
    text_positions = {id: index for index, id in enumerate(text_order)}
    semantic_positions = {id: index for index, id in enumerate(semantic_order)}
    requested_controls = set(brief.features) - GENERAL_FEATURES
    scored = []
    for row in rows:
        id = row["id"]
        topics = words(" ".join([row["name"], row["category"], *row["tags"]]))
        domains = [domain for domain in brief.domains if contains(topics, domain)]
        text_index = text_positions.get(id)
        meaning_index = semantic_positions.get(id)
        signals = {words(feature) for feature in row.get("features", [])}
        found = signals.intersection(brief.features)
        structural = found - GENERAL_FEATURES
        lexical = text_index is not None or bool(domains or structural)
        evidence = lexical or meaning_index is not None
        styles = style_options(row)
        requested = next((style for style in styles if style["id"] == brief.style and
                          (brief.mode is None or style["mode"] == brief.mode)), None)
        if requested is None and brief.mode and row["mode"] != brief.mode:
            requested = next((style for style in styles if style["mode"] == brief.mode), None)
        score = (1.8 / (15 + text_index) if text_index is not None else 0)
        score += (1.0 / (15 + meaning_index) if meaning_index is not None else 0)
        score += .05 * len(domains) + (.10 if id in exact else 0)
        if evidence:
            if brief.multipage:
                pages = row.get("pages", [])
                score += .075 if len(pages) > 1 else -.03
                score += .065 * len(matching_pages(row, brief))
            score += .018 * len(found & GENERAL_FEATURES) + .065 * len(structural)
            if len(requested_controls) > 1 and requested_controls <= structural:
                score += .05
            if brief.kind:
                score += .055 if brief.kind == row["kind"] else -.055
            elif row["kind"] == "block":
                score -= .015
            if brief.mode:
                score += .025 if row["mode"] == brief.mode else .012 if requested else -.025
            score += .001 * (row.get("quality") or {}).get("score", 0)
        match = ("both" if meaning_index is not None else "text") if lexical else (
            "semantic" if meaning_index is not None else "fallback")
        scored.append((evidence, score, id, domains, match, requested, bool(structural)))
    scored.sort(key=lambda hit: (not hit[0], not hit[-1], -hit[1], by_id[hit[2]]["origin"] != "original", hit[2]))

    choices = []
    groups = set()
    while scored and len(choices) < 3:
        best = scored[0]
        comparable = next((hit for hit in scored if hit[0] == best[0] and hit[-1] == best[-1] and hit[1] >= best[1] - .035
                           and group(by_id[hit[2]]) not in groups), best)
        scored.remove(comparable)
        groups.add(group(by_id[comparable[2]]))
        choices.append(comparable[2:-1])
    return choices


def group(row):
    return row["kind"], slug(row["category"]), row["provenance"]["origin"]

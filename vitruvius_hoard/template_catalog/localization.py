"""English labels for the same structural evidence used in Spanish recommendations."""

from .content_signals import FEATURE_LABELS
from .markup import slug

FEATURES_ES = {slug(label).replace("-", " "): label for label in FEATURE_LABELS}

FEATURES_EN = {
    "formulario": "form", "tabla": "table", "grafica": "chart", "navegacion": "navigation",
    "contenido desplegable": "expandable content", "reproductor de audio": "audio player", "video": "video",
    "ejemplo de codigo": "code example", "datos de contacto": "contact information", "progreso": "progress indicator",
    "dialogo": "dialog", "medidor": "meter", "tabla ordenable": "sortable table", "tabla con filtros": "filterable table",
    "codigo de un solo uso": "one-time code", "medidor de contrasena": "password strength meter",
    "selector de intervalo": "range picker", "progreso de lecciones": "lesson progress",
    "aviso temporal": "temporary notice", "lista de validacion": "validation checklist",
    "indicador de pasos": "step indicator", "lista filtrable": "filterable list", "copia de codigo": "copy code",
    "pestanas": "tabs", "panel lateral": "side panel", "selector de fecha": "date picker",
    "menu desplegable": "dropdown menu", "selector con busqueda": "searchable selector",
    "dialogo desplazable": "scrollable dialog", "procedimiento ordenado": "ordered procedure",
    "recuadro de requisitos": "requirements summary", "importe con unidad": "amount with unit",
    "validacion del campo": "field validation", "interruptor de ajustes": "settings switch",
    "nota lateral": "margin note", "migas de pan": "breadcrumbs", "aviso descartable": "dismissible notice",
    "filtro segmentado": "segmented filter", "paginacion": "pagination", "respuestas editables": "editable answers",
    "contador de caracteres": "character counter", "fecha por partes": "separate date fields",
    "resumen de errores": "error summary", "estado por tarea": "status per task", "control deslizante": "slider",
    "varios archivos": "multiple file attachments", "carga de archivo": "file upload",
    "factura desglosada": "itemised invoice", "registro de ejecucion": "execution log",
    "prioridad de tareas": "task priorities", "periodo de facturacion": "billing period",
    "cronologia de incidencias": "incident timeline", "etiquetas de filtro extraibles": "removable filter chips",
    "barra de navegacion inferior": "bottom navigation bar", "panel inferior modal": "modal bottom sheet",
    "aviso con deshacer": "notice with undo", "menu contextual": "context menu",
    "autocompletado por teclado": "keyboard autocomplete", "comparador visual": "visual comparison slider",
    "recuperacion de estado vacio": "empty state with reset", "turnos por dia": "appointment slots by day",
    "panel lateral desplazable": "scrollable side panel", "carrusel de colecciones": "collection carousel",
    "filtro de colecciones": "collection filter", "cesta de productos": "product basket",
    "productos ordenables por precio": "products sortable by price", "perfil publico": "public profile",
    "contacto desplegable": "expandable contact details",
    "bandeja con lectura": "inbox with reading pane", "filtro de mensajes pendientes": "unread messages filter",
    "indice lateral": "side table of contents", "filtro editorial": "article topic filter",
    "boton flotante de acciones": "floating action button", "hora y duracion": "time and duration picker",
    "ampliacion de muestra": "image zoom", "navegacion segun desplazamiento": "scroll-linked navigation",
    "visibilidad de contrasena": "password visibility toggle",
    "panel dividido ajustable": "resizable split panel", "valoracion con medios puntos": "half-point rating",
    "conversion de tamano de archivos": "file size conversion", "selector de doble lista": "dual list selector",
    "edicion en linea": "inline editing", "avisos agrupados": "grouped notifications",
    "cantidad con botones de incremento": "quantity stepper",
    "tabla con detalles por fila": "expandable table rows", "arbol plegable de recursos": "collapsible resource tree",
    "tarjetas de seleccion exclusiva": "single-choice tiles", "cambio de estado de revision": "review status change",
    "filtros con recuento": "filters with counts", "tamano de pagina ajustable": "adjustable page size",
    "columnas configurables": "configurable columns", "apartados de valores plegables": "collapsible property groups",
    "ayuda contextual de campo": "contextual field help", "entrada de etiquetas editables": "editable tag input",
    "atajos de teclado locales": "local keyboard shortcuts", "ruta de navegacion plegable": "collapsible breadcrumb trail",
    "cola reordenable": "reorderable queue", "temporizador de cuenta atras": "countdown timer",
    "barra de navegacion fija": "sticky navigation bar", "vista previa de imagen local": "local image preview",
    "pestanas con teclado": "keyboard navigable tabs", "pista en foco o al pasar": "focus and hover tooltip",
    "total automatico de unidades": "automatic unit total", "archivar al deslizar": "swipe to archive",
    "cronologia con filtros": "filterable timeline", "capas de mapa seleccionables": "toggleable map layers",
    "mapa con lista enlazada": "map and linked list",
    "series de grafica seleccionables": "toggleable chart series",
    "grafica de unidades y porcentajes": "chart with counts and percentages",
    "tabla editable con totales": "editable table with live totals",
    "grupos de filas plegables": "collapsible table row groups",
    "calendario con intervalo de fechas": "calendar with a date range",
    "selector de semana numerada": "numbered week picker",
    "notas enlazadas con vuelta al texto": "footnotes linked back to the text",
    "epigrafe con fuente desplegable": "epigraph with expandable attribution",
    "intervalo con dos tiradores": "range slider with two handles",
    "deslizador con marcas": "slider with tick marks",
    "carrusel con miniaturas sincronizadas": "carousel with synchronized thumbnails",
    "carrusel automatico con pausa": "carousel with autoplay and pause",
    "selector de color con opacidad": "color picker with opacity",
    "degradado editable con angulo": "editable gradient with angle",
    "teclado de caracteres especiales": "special character keyboard",
    "teclado numerico con borrado": "numeric keypad with backspace",
    "visita guiada por controles": "guided control tour",
    "campo resaltado con ayuda": "field spotlight with help",
    "selector de grupos con busqueda": "searchable grouped selector",
    "seleccion multiple con limite": "multi-select with a selection limit",
    "cola local de archivos": "local file queue",
    "validacion de archivos por tipo y tamano": "file type and size validation",
    "codigo de inventario con mascara": "masked inventory code",
    "medidas con mascara decimal": "decimal measurement mask",
    "plano con zoom y desplazamiento": "pan and zoom floor plan",
    "aumento sincronizado de dos vistas": "synchronized zoom across two views",
    "separadores ajustables en tres paneles": "adjustable dividers in a three-pane layout",
    "paneles apilados con altura ajustable": "stacked panels with adjustable height",
}

FEATURE_ALIASES_EN = {
    "grafica": ("graphs", "graph", "charts"),
    "tabla": ("tables",),
    "dialogo": ("dialogs", "modals", "modal window"),
    "paginacion": ("paginated results", "page numbers", "next and previous page"),
    "contador de caracteres": ("character count", "characters remaining"),
    "fecha por partes": ("day month and year", "three date fields"),
    "resumen de errores": ("list of form errors", "errors that link back to each field"),
    "varios archivos": ("multiple files", "attach several documents"),
    "tabla ordenable": ("sort by column", "click a table header"),
    "tabla con filtros": ("filter table rows", "table of transactions and filters", "filter account transactions"),
    "periodo de facturacion": ("monthly and annual pricing", "monthly or yearly pricing", "billing cycle"),
    "factura desglosada": ("invoice with line items", "invoice with tax", "itemized invoice"),
    "cronologia de incidencias": ("timeline of incidents", "time line of an incident"),
    "registro de ejecucion": ("log of runs", "filter logs by severity"),
    "etiquetas de filtro extraibles": ("remove filter chips", "dismissible filter chips"),
    "barra de navegacion inferior": ("bottom bar to switch views", "bottom nav"),
    "panel inferior modal": ("sheet that opens from the bottom", "bottom sheet"),
    "aviso con deshacer": ("undo button after archiving", "undo an archive", "undo snackbar"),
    "menu contextual": ("right click menu", "contextual actions"),
    "autocompletado por teclado": ("autocomplete with arrow keys", "keyboard suggestions"),
    "comparador visual": ("before and after slider", "before and after comparison"),
    "recuperacion de estado vacio": ("reset a filter when nothing matches", "clear filters on empty results"),
    "turnos por dia": ("available times by day", "available appointment slots"),
    "panel lateral desplazable": ("side drawer with scrolling", "scrollable inspector"),
    "carrusel de colecciones": ("carousel of collections",),
    "filtro de colecciones": ("filter products by collection",),
    "cesta de productos": ("cart item counter", "basket count"),
    "productos ordenables por precio": ("sort product cards by price", "products by price"),
    "perfil publico": ("public contact profile",),
    "contacto desplegable": ("reveal the contact details", "expand contact details"),
    "bandeja con lectura": ("reading pane", "message reader"),
    "filtro de mensajes pendientes": ("unread message filter", "show only unread messages", "filter unread messages", "unread filter"),
    "indice lateral": ("sidebar index", "table of contents on the side"),
    "filtro editorial": ("filter articles by topic", "filter posts by topic"),
    "boton flotante de acciones": ("floating shortcut menu",),
    "hora y duracion": ("start time and duration", "calculate the end time"),
    "ampliacion de muestra": ("enlarge a sample", "click to enlarge a graphic"),
    "navegacion segun desplazamiento": ("highlight the current section on scroll", "navigation that follows scrolling"),
    "visibilidad de contrasena": ("show and hide a password", "show password button"),
    "panel dividido ajustable": ("adjust the split between two panels", "resizable panes"),
    "valoracion con medios puntos": ("rating in half points", "half star rating"),
    "conversion de tamano de archivos": ("convert bytes to megabytes", "convert bytes to gigabytes"),
    "selector de doble lista": ("move options between two lists", "transfer items between lists"),
    "edicion en linea": ("edit a value in place", "save and cancel inline"),
    "avisos agrupados": ("notifications grouped by category", "mark all notifications as read"),
    "cantidad con botones de incremento": ("plus and minus buttons", "increment and decrement a quantity"),
    "tabla con detalles por fila": ("open details below each row", "expand each row", "expandable data table"),
    "arbol plegable de recursos": ("nested folders and file details", "collapsible folder tree", "expand folders in a tree"),
    "tarjetas de seleccion exclusiva": ("choose one tile", "single choice cards", "radio cards"),
    "cambio de estado de revision": ("approve or return to draft", "review and approve an order"),
    "filtros con recuento": ("count for every filter", "item counts for each filter"),
    "tamano de pagina ajustable": ("choose how many results per page", "change the number of results per page"),
    "columnas configurables": ("choose which columns to show", "show or hide columns", "column visibility picker"),
    "apartados de valores plegables": ("expand and collapse all property groups", "foldable key value groups"),
    "ayuda contextual de campo": ("help next to a field", "show help next to the input"),
    "entrada de etiquetas editables": ("add and remove tags", "add and remove text tags"),
    "atajos de teclado locales": ("keyboard shortcuts for saving notes", "local shortcuts for an editor"),
    "ruta de navegacion plegable": ("breadcrumbs with hidden levels", "breadcrumb overflow", "expand hidden ancestors"),
    "cola reordenable": ("move jobs up and down", "reorder a list of tasks", "reorder the queue"),
    "temporizador de cuenta atras": ("pause and reset a timer", "count down seconds"),
    "barra de navegacion fija": ("navigation that stays at the top", "keep the navigation visible when scrolling"),
    "vista previa de imagen local": ("preview an image from a local file", "drop an image to preview"),
    "pestanas con teclado": ("switch tabs with arrow keys", "choose tabs with the keyboard"),
    "pista en foco o al pasar": ("tooltip on focus", "hint on hover or focus"),
    "total automatico de unidades": ("calculate total samples", "calculate total units"),
    "archivar al deslizar": ("swipe a row to archive it", "archive a row by swiping"),
    "cronologia con filtros": ("filter events on a timeline", "timeline with filters"),
    "capas de mapa seleccionables": ("show and hide map layers", "toggle map layers"),
    "mapa con lista enlazada": ("map with a linked list of stops", "sync map markers with a list"),
    "series de grafica seleccionables": ("show and hide chart series", "toggle chart series from a legend"),
    "grafica de unidades y porcentajes": ("switch a chart between counts and percentages", "compare counts and percentages in a chart"),
    "tabla editable con totales": ("edit table cells and recalculate totals", "sum a column of editable cells"),
    "grupos de filas plegables": ("collapse groups of table rows", "expand and collapse table row groups"),
    "calendario con intervalo de fechas": ("pick start and end dates", "select a date range on a calendar"),
    "selector de semana numerada": ("pick a week by its number", "choose a numbered week"),
    "notas enlazadas con vuelta al texto": ("jump to a footnote and back", "footnotes with return links"),
    "epigrafe con fuente desplegable": ("expand the source of a quotation", "epigraph with a source disclosure"),
    "intervalo con dos tiradores": ("slider with two thumbs", "adjust lower and upper slider bounds"),
    "deslizador con marcas": ("slider with labelled steps", "slider with labeled steps"),
    "carrusel con miniaturas sincronizadas": ("sync carousel thumbnails", "sync a carousel with thumbnails"),
    "carrusel automatico con pausa": ("pause an autoplay carousel", "start and pause a carousel"),
    "selector de color con opacidad": ("adjust color opacity", "adjust colour opacity", "color picker with alpha"),
    "degradado editable con angulo": ("edit gradient stops and angle", "adjust the colors and angle of a gradient"),
    "teclado de caracteres especiales": ("keyboard for accents and symbols", "insert symbols at the caret"),
    "teclado numerico con borrado": ("onscreen keypad with delete", "enter and delete digits on a keypad"),
    "visita guiada por controles": ("tour that highlights each control", "guided tour over workspace controls"),
    "campo resaltado con ayuda": ("highlight one field and show help", "highlight and focus a field with instructions"),
    "selector de grupos con busqueda": ("search through grouped options", "searchable options organized in groups"),
    "seleccion multiple con limite": ("pick up to three options", "select up to three activities", "multiple selection with a limit"),
    "cola local de archivos": ("drag and drop files into a local queue", "choose multiple files and remove them"),
    "validacion de archivos por tipo y tamano": ("validate file type and size", "check a file's type and size"),
    "codigo de inventario con mascara": ("inventory code input mask", "format an inventory code with a hyphen"),
    "medidas con mascara decimal": ("accept a dot or comma in measurements", "calculate an area using decimal measurements"),
    "plano con zoom y desplazamiento": ("pan and zoom a floor plan", "zoom and drag on a floor plan"),
    "aumento sincronizado de dos vistas": ("synchronised zoom across two views", "zoom two views together"),
    "separadores ajustables en tres paneles": ("resize three panes with dividers", "redistribute the width of three panes"),
    "paneles apilados con altura ajustable": ("resize stacked panels", "change the height of stacked panels"),
}

PAGE_LABELS_EN = {
    "contact": "contact", "services": "services", "menu": "menu", "post": "article",
    "installation": "installation", "api": "API reference", "examples": "examples",
    "courses": "course catalogue", "lesson": "lesson", "booking": "booking", "cart": "basket", "checkout": "checkout",
}

PAGE_ALIASES_EN = {
    "contact": ("contact page", "services and contact"),
    "services": ("services page", "services and contact"),
    "menu": ("menu page", "menu and contact"),
    "post": ("separate article page", "linked article page"),
    "installation": ("installation guide", "installation page"),
    "api": ("api reference", "endpoint documentation"),
    "examples": ("code examples", "examples page"),
    "courses": ("course catalogue", "course catalog", "course list"),
    "lesson": ("lesson page", "show the lessons"),
    "booking": ("booking page", "book a room", "campsite booking"),
    "cart": ("basket page", "cart page", "basket and checkout"),
    "checkout": ("checkout page", "basket and checkout", "place an order"),
}

DOMAINS_EN = {
    "banca": ("bank balance", "personal finance", "bank transactions", "banking dashboard", "bank account dashboard"),
    "kanban": ("kanban board", "board for moving tasks", "to do in progress and done"),
    "reserva": ("book a room", "arrival and departure dates", "campsite booking"),
    "restaurant": ("restaurant menu", "food menu"), "landing": ("landing page", "product launch page"),
    "documentacion": ("document an api", "api documentation", "technical manual"),
    "calendario": ("monthly calendar", "appointment calendar"), "reproductor": ("music player", "listen to tracks"),
    "mapa": ("list of trails", "map of trails"), "onboarding": ("welcome wizard", "first run setup"),
    "ajustes": ("display settings", "user preferences"), "tienda": ("online store", "product catalogue"),
    "administracion": ("inventory records", "inventory table"), "evento": ("conference schedule", "event sessions"),
    "servicios": ("business services", "consulting services"), "blog": ("blog index", "articles page"),
    "portfolio": ("project portfolio", "portfolio of work"), "perfil": ("resume", "professional experience"),
    "educacion": ("course catalogue", "course catalog", "lesson progress"),
}

DOMAIN_LABELS_EN = {
    "banca": "banking and finance", "kanban": "task tracking", "reserva": "booking", "restaurant": "restaurant service",
    "landing": "product launch", "documentacion": "documentation", "calendario": "scheduling", "reproductor": "media playback",
    "mapa": "maps and routes", "onboarding": "onboarding", "ajustes": "settings", "tienda": "online shopping",
    "administracion": "administration", "evento": "event planning", "servicios": "business services", "blog": "publishing",
    "portfolio": "portfolios", "perfil": "professional profiles", "educacion": "education",
}


def localized_features(features):
    return [FEATURES_EN[key] for feature in features if (key := slug(feature).replace("-", " ")) in FEATURES_EN]


def english_reason(match, kind, page_count, pages, features, suggested, covered, domains):
    label = {"block": "block", "page": "page", "application": "application"}[kind]
    if match == "fallback":
        result = [f"An editable {label} offered as a general starting point."]
    else:
        result = [f"An editable {label} from the template library."]
        if domains:
            result.append("Matches the requested area: " + ", ".join(DOMAIN_LABELS_EN[name] for name in domains) + ".")
        if page_count > 1:
            result.append(f"Includes {page_count} linked pages.")
        if pages:
            result.append("Requested pages: " + ", ".join(PAGE_LABELS_EN[page] for page in pages) + ".")
        if features:
            result.append("Includes " + ", ".join(features) + ".")
    if covered["requested"] == 1 and not covered["matched"]:
        result.append("The requested control is missing.")
    elif covered["requested"] > 1:
        result.append(f"Matches {covered['matched']} of the {covered['requested']} requested controls.")
    if suggested:
        result.append(f"Suggested style: {suggested['name']}.")
    return " ".join(result)

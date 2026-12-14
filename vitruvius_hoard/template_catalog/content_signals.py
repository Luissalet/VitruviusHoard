"""Observable features from editable HTML, used as search evidence."""

from html.parser import HTMLParser


FEATURES = {
    "form": "formulario", "table": "tabla", "canvas": "gráfica", "nav": "navegación",
    "details": "contenido desplegable", "audio": "reproductor de audio", "video": "vídeo",
    "pre": "ejemplo de código", "address": "datos de contacto", "progress": "progreso", "dialog": "diálogo",
    "meter": "medidor",
}
ATTR_FEATURES = {
    "data-sortable": "tabla ordenable", "data-filterable": "tabla con filtros",
    "data-sort-col": "tabla ordenable", "data-bs-otp": "código de un solo uso",
    "data-bs-strength": "medidor de contraseña", "data-range-out": "selector de intervalo",
    "data-lesson": "progreso de lecciones", "data-toast-show": "aviso temporal",
    "data-rule": "lista de validación", "data-step-panel": "indicador de pasos",
    "data-filter-list": "lista filtrable", "data-copy": "copia de código",
    "data-summary-edit": "respuestas editables", "data-show-page": "paginación",
    "data-segment": "filtro segmentado", "data-dismissable": "aviso descartable",
    "data-breadcrumb-trail": "migas de pan",
    "data-invoice": "factura desglosada", "data-execution-log": "registro de ejecución",
    "data-task-priority": "prioridad de tareas", "data-billing-period": "periodo de facturación",
    "data-incident-timeline": "cronología de incidencias", "data-removable-chips": "etiquetas de filtro extraíbles",
    "data-bottom-nav": "barra de navegación inferior", "data-bottom-sheet": "panel inferior modal",
    "data-undo-notice": "aviso con deshacer", "data-context-actions": "menú contextual",
    "data-inventory-combobox": "autocompletado por teclado", "data-finish-comparison": "comparador visual",
    "data-reset-empty": "recuperación de estado vacío", "data-day-availability": "turnos por día",
    "data-inspection-drawer": "panel lateral desplazable", "data-cover-carousel": "carrusel de colecciones",
    "data-collection-filter": "filtro de colecciones", "data-add-product": "cesta de productos",
    "data-price-sort": "productos ordenables por precio", "data-contact-profile": "perfil público",
    "data-contact-disclosure": "contacto desplegable",
    "data-message-reading": "bandeja con lectura", "data-pending-messages": "filtro de mensajes pendientes",
    "data-manual-sidebar": "índice lateral", "data-editorial-filter": "filtro editorial",
    "data-floating-actions": "botón flotante de acciones", "data-time-window": "hora y duración",
    "data-enlarge-sample": "ampliación de muestra", "data-section-tracker": "navegación según desplazamiento",
    "data-visible-password": "visibilidad de contraseña",
    "data-split-workspace": "panel dividido ajustable", "data-precision-rating": "valoración con medios puntos",
    "data-format-bytes": "conversión de tamaño de archivos", "data-transfer-list": "selector de doble lista",
    "data-inline-setting": "edición en línea", "data-grouped-notices": "avisos agrupados",
    "data-quantity-stepper": "cantidad con botones de incremento",
    "data-expandable-rows": "tabla con detalles por fila", "data-resource-tree": "árbol plegable de recursos",
    "data-choice-tiles": "tarjetas de selección exclusiva", "data-review-status": "cambio de estado de revisión",
    "data-counted-filters": "filtros con recuento", "data-page-size-control": "tamaño de página ajustable",
    "data-column-picker": "columnas configurables", "data-collapsible-spec": "apartados de valores plegables",
    "data-inline-signpost": "ayuda contextual de campo", "data-editable-tags": "entrada de etiquetas editables",
    "data-local-hotkeys": "atajos de teclado locales", "data-breadcrumb-overflow": "ruta de navegación plegable",
    "data-sortable-queue": "cola reordenable", "data-review-countdown": "temporizador de cuenta atrás",
    "data-sticky-toolbar": "barra de navegación fija", "data-local-image-preview": "vista previa de imagen local",
    "data-keyboard-tabs": "pestañas con teclado", "data-focus-tooltip": "pista en foco o al pasar",
    "data-automatic-unit-total": "total automático de unidades", "data-swipe-archive": "archivar al deslizar",
    "data-filtered-timeline": "cronología con filtros", "data-switchable-map-layers": "capas de mapa seleccionables",
    "data-map-linked-list": "mapa con lista enlazada",
    "data-switchable-series": "series de gráfica seleccionables",
    "data-chart-value-share": "gráfica de unidades y porcentajes",
    "data-table-live-total": "tabla editable con totales",
    "data-table-collapsible-groups": "grupos de filas plegables",
    "data-calendar-date-range": "calendario con intervalo de fechas",
    "data-numbered-week-picker": "selector de semana numerada",
    "data-linked-footnotes": "notas enlazadas con vuelta al texto",
    "data-epigraph-source": "epígrafe con fuente desplegable",
    "data-two-thumb-range": "intervalo con dos tiradores",
    "data-slider-tick-marks": "deslizador con marcas",
    "data-synced-carousel-thumbs": "carrusel con miniaturas sincronizadas",
    "data-pausable-carousel": "carrusel automático con pausa",
    "data-color-opacity": "selector de color con opacidad",
    "data-editable-gradient": "degradado editable con ángulo",
    "data-symbol-keyboard": "teclado de caracteres especiales",
    "data-numeric-keypad": "teclado numérico con borrado",
    "data-guided-workspace-tour": "visita guiada por controles",
    "data-field-spotlight": "campo resaltado con ayuda",
    "data-grouped-option-search": "selector de grupos con búsqueda",
    "data-limited-option-selection": "selección múltiple con límite",
    "data-local-file-queue": "cola local de archivos",
    "data-file-type-size-validation": "validación de archivos por tipo y tamaño",
    "data-masked-inventory-code": "código de inventario con máscara",
    "data-decimal-measurement-mask": "medidas con máscara decimal",
    "data-pannable-floor-plan": "plano con zoom y desplazamiento",
    "data-synchronized-detail-zoom": "aumento sincronizado de dos vistas",
    "data-three-pane-dividers": "separadores ajustables en tres paneles",
    "data-stacked-height-divider": "paneles apilados con altura ajustable",
    "data-seat-map": "selector de butacas",
    "data-drum-sequencer": "secuenciador de percusión",
    "data-waveform-cue-player": "reproductor de onda con puntos de escucha",
    "data-waveform-audio-range": "selección de un fragmento de audio",
    "data-word-revision-review": "comparador de revisiones por palabras",
    "data-whitespace-line-review": "comparación de líneas sin espacios de borde",
}
CLASS_FEATURES = {
    "usa-process-list": "procedimiento ordenado", "usa-summary-box": "recuadro de requisitos",
    "usa-input-prefix": "importe con unidad", "govuk-character-count": "contador de caracteres",
    "govuk-date-input": "fecha por partes", "govuk-error-summary__list": "resumen de errores",
    "govuk-task-list__status": "estado por tarea", "breadcrumbs": "migas de pan",
}
TOGGLE_FEATURES = {"tab": "pestañas", "drawer": "panel lateral", "datepicker": "selector de fecha",
                   "menu": "menú desplegable", "combobox": "selector con búsqueda"}
INPUT_FEATURES = {"date": "selector de fecha", "range": "control deslizante", "file": "carga de archivo"}
SCROLL_DIALOG = "diálogo desplazable"
MULTIPLE_FILES = "varios archivos"
FIELD_VALIDATION = "validación del campo"
SETTINGS_SWITCH = "interruptor de ajustes"
MARGIN_NOTE = "nota lateral"
FEATURE_LABELS = (*FEATURES.values(), *ATTR_FEATURES.values(), *CLASS_FEATURES.values(),
                  *TOGGLE_FEATURES.values(), *INPUT_FEATURES.values(), SCROLL_DIALOG, MULTIPLE_FILES,
                  FIELD_VALIDATION, SETTINGS_SWITCH, MARGIN_NOTE)
HEADINGS = {"h1", "h2", "h3"}


class ContentSignals(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self.features = set()
        self.table_ids = set()
        self.table_filters = set()
        self.head = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "table" and "charts-css" in classes:
            self.features.add("gráfica")
        elif tag in FEATURES:
            self.features.add(FEATURES[tag])
        if tag == "table" and attrs.get("id"):
            self.table_ids.add(attrs["id"])
        if tag == "input" and attrs.get("data-filter"):
            self.table_filters.add(attrs["data-filter"])
        self.features.update(ATTR_FEATURES[name] for name in attrs if name in ATTR_FEATURES)
        toggle = attrs.get("data-bs-toggle")
        if toggle in TOGGLE_FEATURES:
            self.features.add(TOGGLE_FEATURES[toggle])
        if "dialog-scrollable" in classes:
            self.features.add(SCROLL_DIALOG)
        self.features.update(CLASS_FEATURES[css] for css in classes if css in CLASS_FEATURES)
        if attrs.get("role") == "tablist":
            self.features.add("pestañas")
        if tag == "input" and attrs.get("type") in INPUT_FEATURES:
            label = MULTIPLE_FILES if attrs["type"] == "file" and "multiple" in attrs else INPUT_FEATURES[attrs["type"]]
            self.features.add(label)
        if tag in {"input", "select", "textarea"} and "aria-invalid" in attrs:
            self.features.add(FIELD_VALIDATION)
        if tag == "input" and attrs.get("role") == "switch":
            self.features.add(SETTINGS_SWITCH)
        if tag == "aside" and (attrs.get("aria-label") or "").startswith("Nota"):
            self.features.add(MARGIN_NOTE)
        if attrs.get("role") == "progressbar":
            self.features.add("progreso")
        if tag in HEADINGS:
            self.head = []

    def handle_data(self, data):
        if self.head is not None:
            self.head.append(data)

    def handle_endtag(self, tag):
        if tag in HEADINGS and self.head is not None:
            text = " ".join(" ".join(self.head).split())
            if text:
                self.headings.append(text[:100])
            self.head = None


def describe_markup(files):
    features, headings = set(), []
    for path, source in files.items():
        if path.startswith("pages/") and path.endswith(".html"):
            parsed = ContentSignals()
            parsed.feed(source)
            parsed.close()
            features.update(parsed.features)
            if parsed.table_ids & parsed.table_filters:
                features.add(ATTR_FEATURES["data-filterable"])
            headings.extend(parsed.headings)
    return sorted(features), list(dict.fromkeys(headings))[:28]

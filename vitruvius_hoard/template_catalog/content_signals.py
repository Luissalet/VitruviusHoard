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
}
TOGGLE_FEATURES = {"tab": "pestañas", "drawer": "panel lateral", "datepicker": "selector de fecha",
                   "menu": "menú desplegable", "combobox": "selector con búsqueda"}
HEADINGS = {"h1", "h2", "h3"}


class ContentSignals(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self.features = set()
        self.head = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag in FEATURES:
            self.features.add(FEATURES[tag])
        self.features.update(ATTR_FEATURES[name] for name in attrs if name in ATTR_FEATURES)
        toggle = attrs.get("data-bs-toggle")
        if toggle in TOGGLE_FEATURES:
            self.features.add(TOGGLE_FEATURES[toggle])
        if "dialog-scrollable" in classes:
            self.features.add("diálogo desplazable")
        for css, feature in {"usa-process-list": "procedimiento ordenado", "usa-summary-box": "recuadro de requisitos",
                             "usa-input-prefix": "importe con unidad"}.items():
            if css in classes:
                self.features.add(feature)
        if attrs.get("role") == "tablist":
            self.features.add("pestañas")
        if tag == "input" and attrs.get("type") == "date":
            self.features.add("selector de fecha")
        if tag in {"input", "select", "textarea"} and "aria-invalid" in attrs:
            self.features.add("validación del campo")
        if tag == "input" and attrs.get("role") == "switch":
            self.features.add("interruptor de ajustes")
        if tag == "aside" and (attrs.get("aria-label") or "").startswith("Nota"):
            self.features.add("nota lateral")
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
    parsed = ContentSignals()
    for path, source in files.items():
        if path.startswith("pages/") and path.endswith(".html"):
            parsed.feed(source)
    parsed.close()
    return sorted(parsed.features), list(dict.fromkeys(parsed.headings))[:28]

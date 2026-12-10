"""Observable features from editable HTML, used as search evidence."""

from html.parser import HTMLParser


FEATURES = {
    "form": "formulario", "table": "tabla", "canvas": "gráfica", "nav": "navegación",
    "details": "contenido desplegable", "audio": "reproductor de audio", "video": "vídeo",
    "pre": "ejemplo de código", "address": "datos de contacto", "progress": "progreso",
}
HEADINGS = {"h1", "h2", "h3"}


class ContentSignals(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self.features = set()
        self.head = None

    def handle_starttag(self, tag, attrs):
        if tag in FEATURES:
            self.features.add(FEATURES[tag])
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

"""Import linked pages into native application routes with a shared layout."""

from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
import posixpath
from pathlib import PurePosixPath
import re

from .markup import slug
from .normalize import normalize


class BodyAttributes(HTMLParser):
    def __init__(self, opening):
        super().__init__()
        self.values = {}
        self.feed(opening)

    def handle_starttag(self, tag, attrs):
        self.values = {name: value or "" for name, value in attrs if
                       name in {"class", "id", "dir"} or name.startswith("data-")}


def application_route(name):
    parts = list(PurePosixPath(name).with_suffix("").parts)
    if parts[-1] == "index":
        parts.pop()
    route = "/" + "/".join(parts)
    output = "pages/" + ("/".join(parts) or "index") + ".html"
    return route, output


def source_title(source, fallback):
    match = re.search(r"<title\b[^>]*>(.*?)</title>", source, re.I | re.S)
    return " ".join(unescape(match[1]).split())[:100] if match else fallback


def normalize_site(paths, record, read, dependencies, *, adapt=None, allow_vectors=False):
    entry = paths[0]
    base = posixpath.dirname(entry)
    outputs = {path: application_route(posixpath.relpath(path, base)) for path in paths}
    routes = {path: route for path, (route, _) in outputs.items()}
    if len(set(routes.values())) != len(routes):
        raise ValueError("El sitio contiene páginas con la misma ruta de aplicación.")
    files, assets, descriptors = {}, {}, []
    shared = None
    for path in paths:
        raw = read(path)
        if adapt:
            raw = adapt(path, raw)
        route, page_file = outputs[path]
        route_key = sha256(route.encode()).hexdigest()[:10]
        namespace = f"page-{slug(route)[:40] or 'home'}-{route_key}--"
        page, local_assets = normalize(raw, record, path, read, dependencies, routes=routes, base=base,
                                       namespace=namespace, allow_vectors=allow_vectors)
        layout = page["layout.html"]
        opening = re.search(r"<body\b[^>]*>", layout, re.I)
        attributes = BodyAttributes(opening[0]).values
        layout = layout[:opening.start()] + "<body>" + layout[opening.end():]
        comparable = re.sub(r">\s+<", "><", layout).strip()
        if shared is None:
            shared = comparable
            files = {key: value for key, value in page.items() if not key.startswith("pages/")}
            files["layout.html"] = layout
        elif comparable != shared:
            raise ValueError(f"La página {route} tiene una estructura de documento incompatible con la portada.")
        for path, text in local_assets.items():
            if path in assets and assets[path] != text:
                raise ValueError(f"El sitio comparte un nombre de recurso con contenido distinto: {path}")
            assets[path] = text
        attrs = json.dumps(attributes, ensure_ascii=False).replace("<", r"\u003c")
        prefix = ("<script>Object.entries(" + attrs + ").forEach(([name,value])=>"
                  "document.body.setAttribute(name,value));</script>\n") if attributes else ""
        files[page_file] = prefix + page["pages/index.html"]
        descriptors.append({"path": route, "file": page_file, "title": source_title(raw, record["name"])})
    demo = """<script>
document.addEventListener("submit", (event) => {
  const form = event.target;
  if (!form.matches("form[data-starter-demo]")) return;
  event.preventDefault();
  let output = form.querySelector("output");
  if (!output) {
    output = document.createElement("output");
    output.setAttribute("aria-live", "polite");
    form.append(output);
  }
  output.value = "Datos validados en esta vista de ejemplo.";
});
</script>"""
    files["layout.html"] = files["layout.html"].replace("</body>", demo + "</body>")
    return files, assets, descriptors

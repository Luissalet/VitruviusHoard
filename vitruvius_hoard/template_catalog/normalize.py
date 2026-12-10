"""Convert reviewed HTML releases into the application's local source format."""

from collections import Counter
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import PurePosixPath
import posixpath
import re
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree

from ..rules.pagesrc import colors_in, to_hex
from .catalog import CUSTOM_STYLE
from .markup import annotate, slug

MEDIA = "data:image/svg+xml," + quote(
    '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="420" viewBox="0 0 640 420">'
    '<rect width="640" height="420" fill="#ddd8cc"/>'
    '<path d="M0 370 245 140 378 253 464 177 640 374V420H0Z" fill="#8d9f91"/>'
    '<circle cx="465" cy="104" r="44" fill="#c08463"/></svg>', safe=""
)
URL = re.compile(r"""url\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)""", re.I)
BODY = re.compile(r"<body\b(?P<attrs>[^>]*)>(?P<body>.*)</body\s*>", re.I | re.S)
HEAD = re.compile(r"<head\b[^>]*>(.*?)</head\s*>", re.I | re.S)
HTML = re.compile(r"<html\b([^>]*)>", re.I | re.S)
STYLESHEET = re.compile(r"""<link\b[^>]*\brel=["']stylesheet["'][^>]*>""", re.I)
HREF = re.compile(r"""href=["']([^"']+)["']""", re.I)
TONE = {"application": "sobrio", "marketing": "editorial", "neobrutalism": "expresivo", "templates": "sobrio"}
STATIC_SVG = {"svg", "g", "path", "rect", "circle", "ellipse", "line", "polygon", "polyline", "defs",
              "linearGradient", "radialGradient", "stop", "clipPath", "mask", "pattern", "title", "desc", "text", "tspan", "use"}


def vector_data(source):
    if not source or len(source.encode("utf-8")) > 100_000 or re.search(r"<!DOCTYPE|<!ENTITY|<\?(?!xml\s)", source, re.I):
        return None
    try:
        root = ElementTree.fromstring(source)
    except ElementTree.ParseError:
        return None
    namespace = "{http://www.w3.org/2000/svg}"
    if root.tag != namespace + "svg":
        return None
    for element in root.iter():
        if not element.tag.startswith(namespace) or element.tag.removeprefix(namespace) not in STATIC_SVG:
            return None
        for key, value in element.attrib.items():
            if element.tag == namespace + "use" and key == "href" and re.fullmatch(r"#[\w.-]+", value):
                continue
            if key.lower().startswith("on") or "}" in key or key in {"href", "src", "style"}:
                return None
            if any(not match[0].lower().startswith("url(#") for match in URL.finditer(value)):
                return None
    return "data:image/svg+xml," + quote(source, safe="")


def clean_css(source):
    source = re.sub(r"@import\s+[^;]+;", "", source, flags=re.I)
    source = re.sub(r"/\*#\s*sourceMappingURL=.*?\*/", "", source, flags=re.S)

    def replace(match):
        path = next(value for value in match.groups() if value is not None).strip()
        if path.startswith(("data:", "#")):
            return match[0]
        if PurePosixPath(urlsplit(path).path).suffix.lower() in {".jpg", ".jpeg", ".gif", ".png", ".webp", ".svg", ".avif"}:
            return 'url("' + MEDIA + '")'
        return 'url("")'

    return URL.sub(replace, source)


class LabelTargets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        if tag == "label" and (target := dict(attrs).get("for")):
            self.ids.add(target)


class LocalHTML(HTMLParser):
    """Keep useful markup and scripts from the pinned tree, with a closed local asset set."""

    def __init__(self, path, read, dependencies, *, routes=None, base=None, allow_vectors=False):
        super().__init__(convert_charrefs=False)
        self.path = path
        self.read = read
        self.dependencies = dependencies
        self.routes = routes or {}
        self.base = base
        self.allow_vectors = allow_vectors
        self.asset_scope = '/' if self.routes else ''
        self.assets = {}
        self.parts = []
        self.script = False
        self.discard = False
        self.style = False
        self.scripts = []
        self.label_targets = set()
        self.wrapped_label = False

    def local_path(self, relative):
        if relative.startswith("/"):
            return posixpath.normpath(posixpath.join(self.base or "", relative.lstrip("/")))
        return posixpath.normpath(posixpath.join(posixpath.dirname(self.path), relative))

    def local_link(self, ref):
        if ref.startswith("#"):
            return ref
        try:
            url = urlsplit(ref)
        except ValueError:
            return "#"
        if url.scheme or url.netloc:
            return "#"
        path = self.local_path(unquote(url.path)) if url.path else self.path
        for candidate in (path, path + ".html", posixpath.join(path, "index.html")):
            if candidate in self.routes:
                link = self.routes[candidate]
                if url.query:
                    link += "?" + url.query
                if url.fragment:
                    link += "#" + url.fragment
                return link
        return "#"

    def asset(self, ref, suffix):
        try:
            url = urlsplit(ref)
        except ValueError:
            return None
        text = self.dependencies.get(ref)
        if text is None and not url.netloc and not url.scheme:
            text = self.read(self.local_path(url.path))
        if not text:
            return None
        name = "assets/" + slug(PurePosixPath(url.path).stem) + suffix
        if suffix == ".css":
            text = clean_css(text)
        if suffix == ".js":
            text = re.sub(r"(?m)^\s*//# sourceMappingURL=.*$", "", text)
        if suffix == ".js" and ref.endswith("/bulma.js") and "burger.dataset.target" in text:
            text = text.replace("    var menu =", "    if (!burger) return;\n    var menu =")
            text = text.replace("    burger.addEventListener", "    if (!menu) return;\n    burger.addEventListener")
        if suffix == ".js" and self.path == "dashboard/index.html" and ref == "dashboard.js":
            for en, es in zip(("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"),
                              ("Domingo", "Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado")):
                text = text.replace(en, es)
        self.assets[name] = text
        return self.asset_scope + name

    def add_stylesheet(self, ref):
        local = self.asset(ref, ".css")
        if local:
            self.parts.append(f'<link rel="stylesheet" href="{local}">')

    def picture(self, ref):
        if self.allow_vectors:
            try:
                url = urlsplit(ref)
            except ValueError:
                return MEDIA
            path = self.local_path(unquote(url.path))
            if not (url.scheme or url.netloc) and path.endswith(".svg") and PurePosixPath(path).is_relative_to(self.base):
                return vector_data(self.read(path)) or MEDIA
        return MEDIA

    def handle_starttag(self, tag, attrs, close=""):
        if self.discard:
            return
        attrs = dict(attrs)
        if tag == "link":
            if attrs.get("rel") == "stylesheet":
                self.add_stylesheet(attrs.get("href", ""))
            return
        if tag == "script":
            ref = attrs.get("src")
            self.script = True
            if (attrs.get("type") or "").lower() in {"application/ld+json", "application/json", "importmap"}:
                self.discard = True
                return
            if ref:
                local = self.asset(ref, ".js")
                if local:
                    self.scripts.append(f'<script defer src="{local}"></script>')
                self.discard = True
            else:
                self.parts.append("<script>")
            return
        if tag == "style":
            self.style = True
        if tag in {"iframe", "object", "embed", "base", "meta", "title"}:
            return
        if tag in {"img", "source", "video", "audio", "input"}:
            for field in ("src", "poster"):
                if field in attrs and attrs[field] and not attrs[field].startswith("data:"):
                    attrs[field] = self.picture(attrs[field]) if tag == "img" and field == "src" else MEDIA
            if tag == "img":
                attrs.setdefault("alt", "")
                if attrs.get("src") == MEDIA:
                    attrs.setdefault("width", "640")
                    attrs.setdefault("height", "420")
        if self.routes and tag == "form" and (attrs.get("action") or "").startswith("/_form/"):
            attrs["data-starter-demo"] = None
        for field in ("srcset", "ping", "action", "formaction", "integrity", "crossorigin", "autofocus"):
            attrs.pop(field, None)
        if tag == "label":
            self.wrapped_label = not attrs.get("for")
        if (tag in {"input", "textarea"} and attrs.get("placeholder") and not self.wrapped_label
                and attrs.get("id") not in self.label_targets and not attrs.get("aria-labelledby")):
            attrs.setdefault("aria-label", attrs["placeholder"])
        if tag == "svg" and not any(key in attrs for key in ("role", "aria-label", "aria-labelledby")):
            attrs.setdefault("aria-hidden", "true")
        if "style" in attrs:
            attrs["style"] = clean_css(attrs["style"] or "")
        if tag == "a" and attrs.get("href"):
            attrs["href"] = self.local_link(attrs["href"])
        if tag == "use":
            for field in ("href", "xlink:href"):
                if field in attrs and not (attrs[field] or "").startswith("#"):
                    attrs.pop(field)
        attr_text = "".join(" " + key if value is None else f' {key}="{escape(value, quote=True)}"'
                            for key, value in attrs.items())
        self.parts.append(f"<{tag}{attr_text}{close}>")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs, close="/")

    def handle_endtag(self, tag):
        if tag == "label":
            self.wrapped_label = False
        if tag == "script":
            if not self.discard:
                # Inline scripts are deferred to the end of the layout, like local scripts.
                start = len(self.parts) - 1
                while start >= 0 and self.parts[start] != "<script>":
                    start -= 1
                if start >= 0:
                    inline = "".join(self.parts[start:]) + "</script>"
                    if not re.search(r"https?://|document\.write|sendBeacon", inline):
                        self.scripts.append(inline)
                    del self.parts[start:]
            self.script = self.discard = False
            return
        if self.discard or tag in {"iframe", "object", "embed", "base", "meta", "title"}:
            return
        if tag == "style":
            self.style = False
        self.parts.append(f"</{tag}>")

    def handle_data(self, data):
        if not self.discard:
            if self.style:
                data = clean_css(data)
            elif not self.script:
                data = re.sub(r"\b[\w.%+-]+@[\w.-]+\.[a-zA-Z]{2,}\b", "contact@example.test", data)
                data = re.sub(r"\bLorem ipsum\b[^.]*", "Use this space for the details readers need", data, flags=re.I)
            self.parts.append(data)

    def handle_entityref(self, name):
        self.parts.append(f"&{name};")

    def handle_charref(self, name):
        self.parts.append(f"&#{name};")


def normalize(source, record, path, read, dependencies, *, default_css=None, routes=None, base=None, namespace="",
              allow_vectors=False):
    stage = LocalHTML(path, read, dependencies, routes=routes, base=base, allow_vectors=allow_vectors)
    head = HEAD.search(source)
    styles = [HREF.search(link) for link in STYLESHEET.findall(head[1] if head else "")]
    if default_css and not any(styles):
        stage.add_stylesheet(default_css)
    if head:
        # Keep inline CSS and scripts, and let the local resolver handle links.
        stage.feed(re.sub(r"<title\b[^>]*>.*?</title>", "", head[1], flags=re.I | re.S))
    if not styles and not default_css:
        raise ValueError("No hay hoja de estilo local.")
    head_html = "".join(stage.parts)
    stage.parts.clear()
    body = BODY.search(source)
    body_source = body["body"] if body else source
    labels = LabelTargets()
    labels.feed(body_source)
    labels.close()
    stage.label_targets = labels.ids
    stage.feed(body_source)
    stage.close()
    body_html = "".join(stage.parts).strip()
    if not body_html or not stage.assets or not any(name.endswith(".css") for name in stage.assets):
        raise ValueError("No hay contenido o estilo local.")
    html_attributes = HTML.search(source)
    theme = html_attributes[1] if html_attributes else ""
    props = " ".join(re.findall(r'(?:class|lang|dir|data-theme|data-bs-theme)="[^"]*"', theme))
    if 'lang="' not in props:
        props += ' lang="en"'
    if record["framework"] == "tailwind" and record["mode"] == "light":
        props = props.replace('class="dark ', 'class="')
    title = escape(record["name"])
    description = escape(record["description"])
    body_attrs = body["attrs"] if body else ""
    layout = (f'<!doctype html>\n<html {props.strip()}><head><meta charset="utf-8">'
              '<meta name="viewport" content="width=device-width, initial-scale=1">'
              f'<meta name="description" content="{description}"><title>{title}</title>{head_html}<link rel="stylesheet" href="{stage.asset_scope}{CUSTOM_STYLE}">'
              f'<style>:root{{color-scheme:{record["mode"]}}}img{{max-width:100%;height:auto}}'
              '.starter-block{padding:clamp(10px,4vw,36px)}'
              'body{font-family:"Segoe UI","Helvetica Neue",sans-serif}a:focus-visible,button:focus-visible,'
              'input:focus-visible,select:focus-visible,textarea:focus-visible{outline:2px solid currentColor;outline-offset:3px}'
              '@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation-duration:.01ms!important;'
              'transition-duration:.01ms!important;scroll-behavior:auto!important}}'
              '</style></head>'
              f'<body{body_attrs}>{{{{content}}}}\n{"".join(stage.scripts)}</body></html>\n')
    if not body:
        body_html = f'<main class="starter-block" aria-label="{title}">{body_html}</main>'
    html = annotate(body_html, namespace=namespace)
    source_files = {"layout.html": layout, "pages/index.html": html + "\n", CUSTOM_STYLE: ""}
    return source_files, stage.assets


def infer_tokens(html, assets, layout=""):
    sheets = [value for path, value in assets.items() if path.endswith(".css")]
    sheets.extend(re.findall(r"<style\b[^>]*>(.*?)</style>", layout, flags=re.I | re.S))
    stylesheet = "\n".join(sheets)
    component_colors = re.findall(r"(?:bg|text|border|ring)-([a-z]+)-[1-9]\d\d", html)
    neutrals = {"gray", "slate", "zinc", "neutral", "stone"}
    families = [name for name, _ in Counter(component_colors).most_common() if name not in neutrals][:3]
    variables = {}
    for key, value in re.findall(r"(--[\w-]+)\s*:\s*([^;}]+)", stylesheet):
        if key in variables:
            continue
        if ("font" in key or any(key.startswith("--color-" + family + "-") for family in families)
                or key in {"--ink", "--muted", "--paper", "--card", "--accent", "--line", "--brand", "--brand-ink",
                           "--bg", "--surface", "--surface-2", "--text", "--radius", "--radius-lg", "--accent-bg",
                           "--accent-text", "--text-light", "--standard-border-radius"}
                or key in {"--s-primary", "--s-on-primary", "--s-bg", "--s-surface", "--s-card", "--s-text",
                           "--s-muted", "--s-border", "--s-border-strong", "--s-radius"}
                or re.match(r"--(?:bs|pico|bulma)-(?:primary(?:-[hsl]|-base|-contrast)?|secondary|body-bg|body-color|background|color)$", key)):
            variables[key] = value.strip()
    colors = Counter(to_hex(color) for color in colors_in(html + stylesheet) if color[3] >= 0.95)
    return {"variables": variables, "colors": [value for value, _ in colors.most_common(10)],
            "fonts": sorted({unescape(value).strip() for value in re.findall(r"font-family\s*:\s*([^;}]+)", stylesheet)})[:8],
            "accent_families": families}

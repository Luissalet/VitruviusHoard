"""Convert reviewed HTML releases into the application's local source format."""

from collections import Counter
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import PurePosixPath
import posixpath
import re
from urllib.parse import quote, urlsplit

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


class LocalHTML(HTMLParser):
    """Keep useful markup and scripts from the pinned tree, with a closed local asset set."""

    def __init__(self, path, read, dependencies):
        super().__init__(convert_charrefs=False)
        self.path = path
        self.read = read
        self.dependencies = dependencies
        self.assets = {}
        self.parts = []
        self.script = False
        self.discard = False
        self.style = False
        self.scripts = []

    def asset(self, ref, suffix):
        try:
            url = urlsplit(ref)
        except ValueError:
            return None
        text = self.dependencies.get(ref)
        if text is None and not url.netloc and not url.scheme:
            relative = posixpath.normpath(posixpath.join(posixpath.dirname(self.path), url.path))
            if url.path.startswith("/"):
                relative = url.path.lstrip("/")
            text = self.read(relative)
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
        return name

    def add_stylesheet(self, ref):
        local = self.asset(ref, ".css")
        if local:
            self.parts.append(f'<link rel="stylesheet" href="{local}">')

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
                    attrs[field] = MEDIA
            if tag == "img":
                attrs.setdefault("alt", "")
                attrs.setdefault("width", "640")
                attrs.setdefault("height", "420")
        for field in ("srcset", "ping", "action", "formaction", "integrity", "crossorigin", "autofocus"):
            attrs.pop(field, None)
        if tag in {"input", "textarea"} and attrs.get("placeholder"):
            attrs.setdefault("aria-label", attrs["placeholder"])
        if tag == "svg" and not any(key in attrs for key in ("role", "aria-label", "aria-labelledby")):
            attrs.setdefault("aria-hidden", "true")
        if "style" in attrs:
            attrs["style"] = clean_css(attrs["style"] or "")
        if tag == "a" and attrs.get("href") and not attrs["href"].startswith("#"):
            attrs["href"] = "#"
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


def normalize(source, record, path, read, dependencies, *, default_css=None):
    stage = LocalHTML(path, read, dependencies)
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
    stage.feed(body["body"] if body else source)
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
    body_attrs = body["attrs"] if body else ""
    layout = (f'<!doctype html>\n<html {props.strip()}><head><meta charset="utf-8">'
              '<meta name="viewport" content="width=device-width, initial-scale=1">'
              f'<meta name="description" content="{escape(record['description'])}"><title>{title}</title>{head_html}<link rel="stylesheet" href="{CUSTOM_STYLE}">'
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
    html = annotate(body_html)
    source_files = {"layout.html": layout, "pages/index.html": html + "\n", CUSTOM_STYLE: ""}
    return source_files, stage.assets


def infer_tokens(html, assets):
    stylesheet = "\n".join(value for path, value in assets.items() if path.endswith(".css"))
    component_colors = re.findall(r"(?:bg|text|border|ring)-([a-z]+)-[1-9]\d\d", html)
    neutrals = {"gray", "slate", "zinc", "neutral", "stone"}
    families = [name for name, _ in Counter(component_colors).most_common() if name not in neutrals][:3]
    variables = {}
    for key, value in re.findall(r"(--[\w-]+)\s*:\s*([^;}]+)", stylesheet):
        if key in variables:
            continue
        if ("font" in key or any(key.startswith("--color-" + family + "-") for family in families)
                or re.match(r"--(?:bs|pico|bulma)-(?:primary(?:-[hsl])?|secondary|body-bg|body-color|background|color)$", key)):
            variables[key] = value.strip()
    colors = Counter(re.findall(r"(?<!\w)#[a-fA-F0-9]{6}\b", html + stylesheet))
    return {"variables": variables, "colors": [value for value, _ in colors.most_common(10)],
            "fonts": sorted({unescape(value).strip() for value in re.findall(r"font-family\s*:\s*([^;}]+)", stylesheet)})[:8],
            "accent_families": families}

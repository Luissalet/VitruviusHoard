"""The pages of a site: which there are, in what order, what links where, and how to add, copy, rename and remove one."""

from __future__ import annotations

import json
import re
from html import unescape

import tinycss2

from . import content
from .markup import (attributes, chain, children, end_of, inner_span, parsed, path_of, plain, retag, route_of, slug, splice, unique,
                     whole, words)

SITE = "site.json"
SHEET = "assets/site.css"
_HEADERS = {"header", "nav"}
_LOOSE = {"script", "style", "link", "meta", "template"}

STYLE = """/* Pages, cards and records of the site. The design of each piece is in pieces/. */
.site-section { padding: clamp(2rem, 6vw, 5rem) clamp(1rem, 5vw, 4rem); }
.site-section > * { max-width: 70ch; }
.site-section > .site-grid { max-width: none; }
.site-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 15rem), 1fr)); gap: clamp(1rem, 2.5vw, 2rem); margin-block: 1.5rem 0; }
.site-card { display: flex; flex-direction: column; gap: .35rem; }
.site-card img { width: 100%; aspect-ratio: 4 / 3; object-fit: cover; }
.site-card h3 { margin: .4rem 0 0; font-size: 1.1rem; }
.site-card p { margin: 0; }
.site-card a { color: inherit; text-underline-offset: .2em; }
.site-record { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 20rem), 1fr)); gap: clamp(1.5rem, 4vw, 4rem); align-items: start; padding: clamp(2rem, 5vw, 4rem) clamp(1rem, 5vw, 4rem); }
.site-record img { width: 100%; height: auto; max-height: 80vh; object-fit: contain; }
.site-record h1 { margin-block: 0 .5rem; }
.site-record dl { display: grid; grid-template-columns: max-content 1fr; gap: .35rem 1.25rem; }
.site-record dd { margin: 0; }
.site-price { font-weight: 600; }
"""


def read_site(files):
    try:
        site = json.loads(files.get(SITE) or "{}")
    except ValueError:
        site = {}
    site = site if isinstance(site, dict) else {}
    for name, empty in (("pages", []), ("pieces", {}), ("forms", {})):
        if not isinstance(site.get(name), type(empty)):
            site[name] = empty
    return site


def dump_site(site):
    return json.dumps({"format": "vitruvius-site/v1", **{k: v for k, v in site.items() if k != "format"}},
                      ensure_ascii=False, indent=2) + "\n"


def language(files):
    found = re.search(r'<html\b[^>]*\blang="?([a-z]{2})', files.get("layout.html", ""), re.I)
    return "en" if found and found[1].lower() == "en" else "es"


def page_files(files):
    return [name for name in files if name.startswith("pages/") and name.endswith(".html") and "[" not in name]


def _heading(source):
    for level in ("h1", "h2"):
        tag = next((tag for tag in parsed(source).tags if tag.name == level and tag.end), None)
        if tag:
            span = inner_span(source, tag)
            text = plain(source[span[0]:span[1]]).replace("\n", " ")
            if text and "{{" not in text:
                return text[:80]
    return ""


def _links(source, tags=None):
    """(tag, href, text) of every link of a page."""
    for tag in tags or parsed(source).tags:
        if tag.name == "a":
            attrs = attributes(tag)
            span = inner_span(source, tag)
            yield tag, attrs.get("href", "").strip(), plain(source[span[0]:span[1]]).replace("\n", " ") if span else ""


def listing(files):
    """Every page with its address, its title, where its own content links and the links that lead nowhere."""
    site = read_site(files)
    told = {row.get("file"): row for row in site["pages"] if isinstance(row, dict)}
    order = {name: index for index, name in enumerate(told)}
    made = {}
    for key in content.keys(files):
        for record, name in content.pages_of(files, key).items():
            made[name] = (key, record)
    names = sorted(page_files(files), key=lambda name: (name in made, order.get(name, len(order)), name != "pages/index.html", name))
    routes = {route_of(name): name for name in names}
    es = language(files) == "es"
    rows, menus, reached = [], set(), {"/"}
    for name in names:
        source = files[name]
        row = told.get(name, {})
        links, broken, shared = {}, [], _shared(source)
        for tag, href, text in _links(source):
            path = path_of(href)
            if path is None:
                if href in {"", "#"} and text:
                    broken.append({"text": text[:60], "href": href or "#"})
                continue
            if path in routes:
                if routes[path] != name:
                    reached.add(path)
                if any(start <= tag.start < end for start, end in shared):
                    menus.add(path)
                elif routes[path] != name:
                    links[path] = links.get(path, 0) + 1
            elif not path.startswith("/assets/"):
                broken.append({"text": text[:60], "href": href})
        title = str(row.get("title") or "") or ({True: "Inicio", False: "Home"}[es] if name == "pages/index.html"
                                                else _heading(source) or name.rsplit("/", 1)[-1].removesuffix(".html").replace("-", " ").capitalize())
        item = {"file": name, "path": route_of(name), "title": title, "description": str(row.get("description") or ""),
                "links": sorted(links), "broken": broken[:40]}
        if name in made:
            item["collection"], item["record"] = made[name]
        rows.append(item)
    for row in rows:
        row["reached"] = row["path"] in reached
        row["in_menu"] = row["path"] in menus
    return rows


def _shared(source):
    """Where the header, the menu and the footer of a page are: their links are the same on every page."""
    return [(tag.start, tag.end) for tag in parsed(source).tags if tag.end and tag.name in {"header", "nav", "footer"}]


def titled(files, site):
    """`site` with a row for every page a person made, in order."""
    rows = [{"file": row["file"], "title": row["title"], **({"description": row["description"]} if row["description"] else {})}
            for row in listing({**files, SITE: dump_site(site)}) if "collection" not in row]
    return {**site, "pages": rows}


# ------------------------------------------------------------------------------------------------ the frame that pages share

def frame(source):
    """What a page has around its content: (wrapper tag or None, leading elements, trailing elements, loose elements)."""
    tags = parsed(source).tags
    top = [tag for tag in tags if tag.top_level and tag.name not in _LOOSE]
    loose = [tag for tag in tags if tag.top_level and tag.name in _LOOSE and whole(tag)]

    def sides(row):
        lead, trail = [], []
        for tag in row:
            if _is_header(tag):
                lead.append(tag)
            elif tag.name not in _LOOSE and not (lead == [] and _skip_link(source, tag)):
                break
        for tag in reversed(row):
            if tag in lead:
                break
            if _is_footer(tag):
                trail.insert(0, tag)
            elif tag.name not in _LOOSE and tag.name != "dialog":
                break
        return lead, trail
    wrapper, level = None, top
    for _ in range(4):
        lead, trail = sides(level)
        if lead or trail:
            return wrapper, lead, trail, loose
        inside = [tag for tag in level if tag.end and tag.name in {"div", "main", "section", "body"}]
        if len(inside) != 1 or len([tag for tag in level if tag.name not in _LOOSE]) != 1:
            break
        wrapper = inside[0]
        level = [tag for tag in children(tags, wrapper) if tag.name not in _LOOSE]
    return (top[0] if len(top) == 1 and top[0].name in {"main", "div"} else None), [], [], loose


def _is_header(tag):
    attrs = attributes(tag)
    return whole(tag) and (tag.name in _HEADERS or attrs.get("role") in {"banner", "navigation"} or "data-canvas-bar" in attrs
                           or tag.name == "div" and bool(re.search(r"\b(?:cabecera|header|topbar|navbar|site-nav|menu)\b", " ".join(
                               (attrs.get("class", ""), attrs.get("id", ""), attrs.get("data-canvas-name", ""))), re.I)))


def _is_footer(tag):
    attrs = attributes(tag)
    return whole(tag) and (tag.name == "footer" or attrs.get("role") == "contentinfo"
                           or tag.name == "div" and bool(re.search(r"\b(?:pie|footer)\b", " ".join(
                               (attrs.get("class", ""), attrs.get("id", ""), attrs.get("data-canvas-name", ""))), re.I)))


def _skip_link(source, tag):
    return tag.name == "a" and attributes(tag).get("href", "").startswith("#")


def shell(source, body, *, heading=None):
    """A page with the frame of another and other content. Styles and scripts of the page come along."""
    wrapper, lead, trail, loose = frame(source)

    def text(tag):
        return source[tag.start:end_of(tag)]
    parts = [text(tag) for tag in lead]
    inner = body
    if not (wrapper is not None and wrapper.name == "main"):
        main = next((tag for tag in parsed(source).tags if tag.name == "main" and tag.end), None)
        opening = retag(main.raw, {"data-vid": None} if attributes(main).get("data-vid") else {}) if main else "<main>"
        inner = f"{opening}\n{body}\n</main>"
    parts += [inner, *(text(tag) for tag in trail)]
    page = "\n".join(parts)
    if wrapper is not None:
        page = f"{wrapper.raw}\n{page}\n</{wrapper.name}>"
    head = "\n".join(text(tag) for tag in loose if tag.start < (wrapper or (lead or trail or [parsed(source).tags[0]])[0]).start)
    foot = "\n".join(text(tag) for tag in loose if text(tag) not in head)
    return "\n".join(part for part in (head, page, foot) if part) + "\n"


def with_sheet(files):
    """The layout and the sheet for the pages, cards and records that the site makes on its own."""
    changes = {}
    if SHEET not in files:
        changes[SHEET] = STYLE
    layout = files["layout.html"]
    if SHEET not in layout:
        first = re.search(r'<link\b[^>]*rel="?stylesheet[^>]*>', layout, re.I) or re.search(r"</head\s*>", layout, re.I)
        at = first.start() if first else 0
        changes["layout.html"] = layout[:at] + f'<link rel="stylesheet" href="/{SHEET}">' + layout[at:]
    return changes


# ------------------------------------------------------------------------------------------------ the menu

def _fold(text):
    import unicodedata

    value = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def menu(source):
    """The links of the main menu of a page or a piece."""
    tags = parsed(source).tags
    navs = [tag for tag in tags if tag.name == "nav" and tag.end] or [tag for tag in tags if tag.name == "header" and tag.end]
    best = []
    for nav in navs:
        links = [item for item in _links(source) if nav.start < item[0].start < nav.end]
        if len(links) > len(best):
            best = links
    return best


def in_menu(source, title, href):
    """The markup with a link to a page in its menu: the one that already says it, or a new one like the last of its kind."""
    links = menu(source)
    same = next((tag for tag, _, text in links if _fold(text) == _fold(title)), None)
    if same is not None:
        return splice(source, [(same.start, same.start + len(same.raw), retag(same.raw, {"href": href}))])
    tags = parsed(source).tags
    if not links:
        nav = next((tag for tag in tags if tag.name == "nav" and tag.end), None) or next(
            (tag for tag in tags if tag.name == "header" and tag.end), None)
        if nav is None:
            return source
        at = inner_span(source, nav)[1]
        return source[:at] + f'<a href="{href}">{words(title)}</a>' + source[at:]

    def kind(tag):
        parent = tag.parent and next((item for item in tags if item.start == tag.parent[1]), None)
        return attributes(tag).get("class", ""), parent.name if parent else "", attributes(parent).get("class", "") if parent else ""
    kinds = [kind(tag) for tag, _, _ in links]
    usual = max(kinds, key=kinds.count)
    model = next(tag for tag, _, _ in reversed(links) if kind(tag) == usual)
    item = model
    parent = next((tag for tag in tags if model.parent and tag.start == model.parent[1]), None)
    if parent is not None and parent.name == "li":
        item = parent
    piece = source[item.start:end_of(item)]
    inside = parsed(piece).tags
    link = next(tag for tag in inside if tag.name == "a")
    core = content._core(piece, link)
    opening = retag(link.raw, {name: value for name, value in (("href", href), ("aria-current", None), ("data-vid", None), ("id", None))
                               if value is not None or name in attributes(link)})
    copy = splice(piece, [(link.start, link.start + len(link.raw), opening), (*core, words(title))])
    if item is not model:
        first = parsed(copy).tags[0]
        clean = {name: None for name in ("data-vid", "id") if name in attributes(first)}
        copy = splice(copy, [(0, len(first.raw), retag(first.raw, clean))]) if clean else copy
    after = end_of(item)
    gap = re.search(r"\s*\Z", source[:item.start])[0]
    return source[:after] + gap + copy + source[after:]


def out_of_menu(source, path):
    """The markup without the menu links to a page."""
    tags = parsed(source).tags
    edits = []
    for tag, href, _ in menu(source):
        if path_of(href) != path:
            continue
        parent = next((item for item in tags if tag.parent and item.start == tag.parent[1]), None)
        item = parent if parent is not None and parent.name == "li" else tag
        start = item.start - len(re.search(r"\s*\Z", source[:item.start])[0])
        edits.append((start, end_of(item), ""))
    return splice(source, edits)


def pointing(files, old, new):
    """Every link to a page, to its new address."""
    changes = {}
    for name, source in files.items():
        if not name.endswith(".html") or f'"{old}' not in source and f"'{old}" not in source and f"={old}" not in source:
            continue
        edits = []
        for tag in parsed(source).tags:
            href = attributes(tag).get("href") if tag.name in {"a", "area"} else None
            if href and path_of(href) == old:
                rest = re.search(r"[?#].*\Z", href)
                edits.append((tag.start, tag.start + len(tag.raw), retag(tag.raw, {"href": new + (rest[0] if rest else "")})))
        if edits:
            changes[name] = splice(source, edits)
    return changes


# ------------------------------------------------------------------------------------------------ a link on anything

_AS_BUTTON = "as-button"


def button_rules(files):
    """What the project says about `button`, for the links that take its place: they keep its look."""
    found = []
    for name in sorted(files):
        if not name.endswith(".css") or name == SHEET or name == "assets/blocks.css":
            continue
        _button_rules(tinycss2.parse_stylesheet(files[name], skip_comments=True, skip_whitespace=True), found, "")
    return "".join(found)


def _button_rules(rules, found, around):
    for rule in rules:
        if rule.type == "at-rule" and rule.content is not None and rule.lower_at_keyword in {"media", "supports", "layer"}:
            _button_rules(tinycss2.parse_rule_list(rule.content, skip_comments=True, skip_whitespace=True), found,
                          f"@{rule.at_keyword}{tinycss2.serialize(rule.prelude)}")
        if rule.type != "qualified-rule":
            continue
        chosen = []
        for selector in re.split(r",(?![^(]*\))", tinycss2.serialize(rule.prelude)):
            selector = selector.strip()
            if re.search(r"(?<![\w.#\[-])button(?![\w-])", selector) and not re.search(r"button\[|:disabled", selector):
                chosen.append(re.sub(r"(?<![\w.#\[-])button(?![\w-])", f"a.{_AS_BUTTON}", selector))
        if chosen:
            line = f"{', '.join(chosen)} {{{tinycss2.serialize(rule.content).rstrip()}}}"
            found.append((f"{around}{{{line}}}" if around else line) + "\n")


def linked_to(files, name, tag, href):
    """The changes that make an element lead to `href`. Buttons become links that look the same."""
    source = files[name]
    attrs = attributes(tag)
    if tag.name == "a":
        return {name: splice(source, [(tag.start, tag.start + len(tag.raw), retag(tag.raw, {"href": href}))])}
    around = next((item for item in chain(parsed(source).tags, tag)[1:] if item.name == "a"), None)
    if around is not None:
        return linked_to(files, name, around, href)
    if tag.name == "button":
        form = next((item for item in chain(parsed(source).tags, tag)[1:] if item.name == "form"), None)
        if form is not None and attrs.get("type", "submit") == "submit":
            raise ValueError("Este botón envía el formulario. Enlaza otro botón / This button sends the form. Link another button")
        raw = retag(tag.raw, {key: value for key, value in {
            "type": None, "disabled": None, "onclick": None, "href": href,
            "class": " ".join(dict.fromkeys([*attrs.get("class", "").split(), _AS_BUTTON]))}.items() if value is not None or key in attrs})
        raw = "<a" + raw[len("<button"):]
        closing = source.rfind("</", tag.start, tag.end)
        changes = {name: splice(source, [(tag.start, tag.start + len(tag.raw), raw), (closing, tag.end, "</a>")])}
        extra = with_sheet(files)
        sheet = extra.get(SHEET) or files[SHEET]
        if f"a.{_AS_BUTTON}" not in sheet:
            sheet += (f"\n/* Links that look like the buttons of the site. */\n{button_rules(files)}"
                      f"a.{_AS_BUTTON} {{ display: inline-block; text-align: center; text-decoration: none; }}\n")
            extra[SHEET] = sheet
        return {**extra, **changes}
    span = inner_span(source, tag)
    if tag.name in {"img", "picture", "video", "svg"}:
        return {name: splice(source, [(tag.start, tag.start, f'<a href="{href}">'), (end_of(tag), end_of(tag), "</a>")])}
    if span is None:
        raise ValueError("Este elemento no puede llevar un enlace / This element cannot hold a link")
    inside = [item for item in parsed(source).tags if span[0] <= item.start < span[1]]
    already = next((item for item in inside if item.name == "a"), None)
    if already is not None:
        return linked_to(files, name, already, href)
    if any(item.name in {"button", "input", "select", "textarea"} for item in inside):
        raise ValueError("Dentro hay controles. Elige el que tiene que llevar el enlace / There are controls inside. Choose the one to link")
    heading = next((item for item in inside if re.fullmatch(r"h[1-6]", item.name) and item.end), None)
    target = inner_span(source, heading) if heading is not None else span
    return {name: splice(source, [(target[0], target[0], f'<a href="{href}">'), (target[1], target[1], "</a>")])}


def unlinked(files, name, tag):
    """The element without its link; a link that was a button becomes one again."""
    source = files[name]
    link = next((item for item in chain(parsed(source).tags, tag) if item.name == "a"), None)
    if link is None:
        return {}
    attrs = attributes(link)
    if _AS_BUTTON in attrs.get("class", "").split():
        left = " ".join(item for item in attrs["class"].split() if item != _AS_BUTTON)
        raw = retag(link.raw, {key: value for key, value in {
            "href": None, "target": None, "aria-current": None, "type": "button", "class": left or None}.items() if value is not None or key in attrs})
        closing = source.rfind("</", link.start, link.end)
        return {name: splice(source, [(link.start, link.start + len(link.raw), "<button" + raw[2:]), (closing, link.end, "</button>")])}
    if not {key for key in attrs if key not in {"href", "data-vid", "aria-current"}}:
        span = inner_span(source, link)
        return {name: splice(source, [(link.start, link.end, source[span[0]:span[1]])])}
    return {name: splice(source, [(link.start, link.start + len(link.raw), retag(link.raw, {"href": None}))])}


# ------------------------------------------------------------------------------------------------ designs for a collection

def grid(collection, key, piece, lang):
    name = words(collection["name"])
    return (f'<section class="site-section"><h2>{name}</h2>\n<div class="site-grid" {content.LIST}="{key}" '
            f'{content.LIST_PIECE}="{piece}" data-canvas-name="{name}"></div></section>')


def card(collection, lang):
    """A plain card for a collection: picture, title, price and a line of text."""
    fields = collection["fields"]
    title = content.title_field(collection)
    image = content.image_field(collection)
    price = next((field["name"] for field in fields if field.get("type") == "price"), None)
    line = next((field["name"] for field in fields if field.get("type", "text") == "text" and field["name"] != title), None)
    parts = [f'<img data-slot="{image}" src="{content.EMPTY_IMAGE}" alt="">'] if image else []
    parts.append(f'<h3><a data-go="ficha" href="#"><span data-slot="{title}">{words(collection["name"])}</span></a></h3>')
    if line:
        parts.append(f'<p data-slot="{line}">…</p>')
    if price:
        parts.append(f'<p class="site-price" data-slot="{price}">0</p>')
    return f'<article class="site-card" data-canvas-name="{words(collection["name"])}">' + "".join(parts) + "</article>"


def record_page(collection, lang):
    """The content of the page of a record: its picture, its title and everything it has."""
    fields = collection["fields"]
    title = content.title_field(collection)
    image = content.image_field(collection)
    price = next((field["name"] for field in fields if field.get("type") == "price"), None)
    longs = [field for field in fields if field.get("type") == "long"]
    rest = [field for field in fields if field["name"] not in {title, image, price} and field not in longs]
    parts = [f'<h1 data-slot="{title}">{words(collection["name"])}</h1>']
    if price:
        parts.append(f'<p class="site-price" data-slot="{price}">0</p>')
    parts += [f'<div data-slot="{field["name"]}"><p>…</p></div>' for field in longs]
    facts = [field for field in rest if field.get("type") not in {"image", "link"}]
    if facts:
        parts.append("<dl>" + "".join(f'<dt>{words(field["label"])}</dt><dd data-slot="{field["name"]}">…</dd>' for field in facts) + "</dl>")
    parts += [f'<p><a data-slot="{field["name"]}" href="#">{words(field["label"])}</a></p>' for field in rest if field.get("type") == "link"]
    parts += [f'<img data-slot="{field["name"]}" src="{content.EMPTY_IMAGE}" alt="">' for field in rest if field.get("type") == "image"]
    picture = f'<img data-slot="{image}" src="{content.EMPTY_IMAGE}" alt="">\n' if image else ""
    return f'<article class="site-record">\n{picture}<div>\n' + "\n".join(parts) + "\n</div>\n</article>"


def new_page_body(title, lang):
    """What a new page starts with: its title and a line to write over."""
    line = "Escribe aquí de qué va esta página." if lang == "es" else "Write here what this page is about."
    return f'<section class="site-section">\n<h1>{words(title)}</h1>\n<p>{line}</p>\n</section>'


def readable(title):
    return re.sub(r"\s+", " ", unescape(str(title or ""))).strip()[:80]


__all__ = ["slug", "unique"]

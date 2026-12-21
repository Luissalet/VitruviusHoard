"""What a person or an agent does with a site. Each function makes one undoable change of the project's source."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..canvas_operations import Reference, SourcePage, selected_refs
from ..hoard_link.agentkit import AppError
from . import content, linked, pages, tables
from .markup import attributes, chain, end_of, inner_span, parsed, path_of, retag, root, route_of, slug, splice, unique

Lang = Literal["es", "en"]


class Change(BaseModel):
    expected_revision: str | None = Field(None, description="Reject the change when the saved source has moved on.")
    lang: Lang = "es"


class PageBody(Change):
    action: Literal["add", "copy", "rename", "remove", "move", "menu", "from_menu"]
    page: str | None = Field(None, max_length=300, description="Address of an existing page, such as /tienda.")
    title: str | None = Field(None, max_length=120)
    description: str | None = Field(None, max_length=400, description="One sentence for search engines and shared links.")
    path: str | None = Field(None, max_length=200, description="Address for the page. By default it comes from its title.")
    in_menu: bool = Field(True, description="add/copy: put the page in the main menu. menu: whether it is in it.")
    before: str | None = Field(None, max_length=300, description="move: the page it goes before. Without it, last.")


class LinkBody(Change):
    targets: list[Reference] = Field(default_factory=list, max_length=24)
    to: str | None = Field(None, max_length=2000, description="A page (/tienda), a section (/tienda#mesas or #mesas), a web address, "
                                                             "mailto: or tel:. Null takes the link away.")


class PieceBody(Change):
    action: Literal["link", "unlink", "relink", "own", "share", "insert", "rename", "each", "delete"]
    piece: str | None = Field(None, max_length=80, description="Key of a linked piece.")
    targets: list[Reference] = Field(default_factory=list, max_length=24)
    name: str | None = Field(None, max_length=80)
    everywhere: bool = Field(True, description="link: also link the same element of the other pages.")
    pages: list[str] = Field(default_factory=list, max_length=200, description="insert: addresses of the pages that get a copy.")
    placement: Literal["start", "end", "before", "after", "inside"] = "end"
    keeps: list[Literal["content", "style"]] = Field(default_factory=lambda: ["content"], description="own/share: words and picture, or look.")
    on: bool = Field(True, description="each: every new copy keeps its own words and pictures.")


class ContentBody(Change):
    action: Literal["import", "refresh", "create", "rows", "fields", "rename", "place", "detail", "list", "delete"]
    collection: str | None = Field(None, max_length=80, description="Key of a collection.")
    name: str | None = Field(None, max_length=80)
    text: str | None = Field(None, max_length=2_000_000, description="import: CSV, TSV or JSON; cells copied from a sheet work as they are.")
    path: str | None = Field(None, max_length=1000, description="import: a CSV, TSV, JSON or XLSX file on this computer.")
    sheet: str | None = Field(None, max_length=120)
    uri: str | None = Field(None, max_length=500, description="import: a table of another app, as hoard://nightingale/dataset/…")
    title: str | None = Field(None, max_length=200, description="import: the name of the table.")
    rows: list[dict[str, Any]] = Field(default_factory=list, max_length=2000, description=(
        "rows: records to write. With the id of a record only the fields given change; without id a new record is added."))
    remove: list[str] = Field(default_factory=list, max_length=2000, description="rows: ids to remove.")
    order: list[str] = Field(default_factory=list, max_length=2000, description="rows: ids in their new order.")
    fields: list[dict[str, Any]] = Field(default_factory=list, max_length=60, description=(
        "fields: the whole list, each with name (keep it to keep its values), label and type: text, long, price, number, date, image, link or yesno."))
    targets: list[Reference] = Field(default_factory=list, max_length=24, description="place: the card to repeat, or where the list goes.")
    page: str | None = Field(None, max_length=300, description="place: the page that gets the list.")
    slots: dict[str, str | None] = Field(default_factory=dict, description="place: slot of the card to field; go is the link to the page of the record.")
    on: bool = Field(True, description="detail: whether every record has its own page.")
    folder: str | None = Field(None, max_length=60, description="detail: address of the pages, such as productos.")
    show: int | None = Field(None, ge=0, le=2000, description="list: how many records, 0 for all.")
    sort: str | None = Field(None, max_length=80, description="list: field, with - in front for the largest first. Empty for the order of the table.")
    only: str | None = Field(None, max_length=200, description="list: field:value.")
    skip: list[str] | None = Field(None, max_length=2000, description="list: ids left out.")


def say(message, lang):
    """The half of a bilingual message that the person reads."""
    spanish, _, english = str(message).partition(" / ")
    return spanish if lang == "es" or not english else english


class _Desk:
    """The source of a project while a site operation works on it."""

    def __init__(self, services, id, body, author):
        self.services, self.id, self.body, self.author = services, id, body, author
        self.projects = services.app_projects
        self.current = self.projects.get(id)
        if body.expected_revision and body.expected_revision != self.current["revision"]:
            raise AppError("conflict", "La versión cambió. Revisa la página actual." if body.lang == "es"
                           else "The revision changed. Check the current page.", status=409)
        self.files = dict(self.current["files"])
        self.site = pages.read_site(self.files)
        self.lang = pages.language(self.files)
        self.said = {}
        self.targets = []

    # ---- finding things
    def page(self, address):
        path = path_of(address or "") or address
        found = next((name for name in pages.page_files(self.files) if route_of(name) == path), None)
        if found is None:
            raise LookupError(f"No hay ninguna página en {address} / There is no page at {address}")
        return found

    def bound(self, targets=None, required=True):
        """(file, tag) of the targets, or of what is selected in the open canvas."""
        targets = targets if targets is not None else self.body.targets
        if not targets and required:
            targets = selected_refs(self.services, self.id, self.author)
        if not targets:
            if required:
                raise ValueError("Selecciona un elemento / Select an element")
            return []
        revisions = {self.current["revision"]: self.current["files"]}

        def baseline(revision):
            if revision not in revisions:
                revisions[revision] = self.projects.get(self.id, revision)["files"]
            return revisions[revision]
        page = SourcePage(self.files, baseline)
        nodes = [page.bind(target) for target in targets]
        self.files.update(page.files)
        self.targets = [node.selector for node in nodes]
        return [(node, node.file, page.locate(node)) for node in nodes]

    def again(self, node):
        """The same element after the source moved."""
        tag = next((tag for tag in parsed(self.files[node.file]).tags if dict(tag.attrs).get(node.attr) == node.value), None)
        if tag is None:
            raise ValueError("El elemento ya no está / The element is no longer there")
        return tag

    def copy_at(self, name, tag):
        """The linked piece that holds an element of a page: the innermost."""
        source = self.files[name]
        holder = next((item for item in chain(parsed(source).tags, tag) if dict(item.attrs).get(linked.PIECE)), None)
        if holder is None:
            raise ValueError("Este elemento no es de una pieza enlazada / This element is not part of a linked piece")
        return holder

    def design(self, key):
        if linked.path(key or "") not in self.files:
            raise LookupError("Esta pieza enlazada ya no existe / This linked piece no longer exists")
        return self.files[linked.path(key)]

    def retag(self, name, tag, changes):
        self.files[name] = splice(self.files[name], [(tag.start, tag.start + len(tag.raw), retag(tag.raw, changes))])

    def name_piece(self, key, **row):
        self.site["pieces"][key] = {**(self.site["pieces"].get(key) or {}), **row}

    def lead_page(self):
        """The page whose frame the new ones take: the home page."""
        return "pages/index.html"

    # ---- saving
    def save(self):
        site = pages.titled(self.files, self.site)
        if site != pages.read_site(self.current["files"]) and (self.site != {"pages": [], "pieces": {}, "forms": {}} or len(site["pages"]) > 1):
            self.files[pages.SITE] = pages.dump_site(site)
        changes = {name: self.files.get(name) for name in self.files.keys() | self.current["files"].keys()
                   if self.files.get(name) != self.current["files"].get(name)}
        if not changes:
            return {"changed": False, "revision": self.current["revision"], **self.said}
        caller = {"kind": "agent", **{k: v for k, v in (self.author or {}).items() if k != "kind"}} if (self.author or {}).get("kind") == "agent" else None
        saved = self.projects.update(self.id, changes, self.current["revision"], author=self.author, lang=self.body.lang,
                                     actor=caller and {"id": caller.get("id", "agent"), "name": caller.get("name")},
                                     target={"selector": self.targets[0]} if self.targets else None, canvas_structure=caller is not None)
        return {"changed": True, "revision": saved["revision"], "undo": saved["undo"],
                **({"targets": self.targets} if self.targets else {}),
                **({"preview_warning": saved["preview_warning"]} if saved.get("preview_warning") else {}), **self.said}


def _run(services, id, body, author, work):
    projects = services.app_projects
    with projects.lock:
        try:
            desk = _Desk(services, id, body, author or {"kind": "person"})
            work(desk)
            return desk.save()
        except AppError:
            raise
        except (KeyError, IndexError):
            raise
        except LookupError as error:
            raise AppError("not_found", say(error.args[0] if error.args else error, body.lang), status=404) from error
        except ValueError as error:
            raise AppError("site_change", say(error, body.lang)) from error


# ------------------------------------------------------------------------------------------------ reading

def overview(services, id):
    """The whole site: pages with their links, linked pieces with where they are, collections and forms."""
    project = services.app_projects.get(id)
    files = project["files"]
    site = pages.read_site(files)
    rows = pages.listing(files)
    title = {row["file"]: row for row in rows}
    pieces = {}
    for key in linked.keys(files):
        row = site["pieces"].get(key) or {}
        pieces[key] = {"key": key, "name": row.get("name") or key.replace("-", " ").capitalize(), "each": bool(row.get("each")),
                       "tag": root(files[linked.path(key)]).name, "copies": [], "records": 0}
    for copy in linked.copies(files):
        if copy.piece not in pieces or copy.file.startswith(linked.FOLDER):
            continue
        if copy.record:
            pieces[copy.piece]["records"] += 1
            pieces[copy.piece].setdefault("collection", copy.entry[0])
            if title.get(copy.file, {}).get("record"):
                continue
        page = title.get(copy.file)
        keeps = sorted({slot for (scope, slot) in linked.owned(copy.html) if not scope})
        pieces[copy.piece]["copies"].append({"page": page["path"] if page else None, "title": page["title"] if page else None,
                                             "copy": copy.copy, **({"record": copy.record} if copy.record else {}), **({"keeps": keeps} if keeps else {})})
    place = {row["path"]: index for index, row in enumerate(rows)}
    for piece in pieces.values():
        piece["copies"].sort(key=lambda copy: place.get(copy["page"], len(place)))
    collections = []
    for key in content.keys(files):
        try:
            found = content.load(files, key)
        except ValueError:
            continue
        shown = [row["path"] for row in rows if any(attrs[content.LIST] == key for _, attrs, _ in content.lists(files[row["file"]]))]
        collections.append({"key": key, "name": found.get("name") or key, "records": len(found["records"]), "fields": found["fields"],
                            "title": content.title_field(found), "image": content.image_field(found), "detail": found.get("detail"),
                            "source": found.get("source"), "pages": shown})
    return {"id": id, "revision": project["revision"], "name": project["name"], "lang": pages.language(files), "pages": rows,
            "pieces": list(pieces.values()), "collections": collections, "waiting": waiting_in_menu(files)}


def records(services, id, key, limit=200, offset=0, query=""):
    """A collection with its rows."""
    files = services.app_projects.get(id)["files"]
    found = content.load(files, key)
    rows = [row for row in found["records"] if not query or query.casefold() in " ".join(str(value) for value in row.values()).casefold()]
    return {"key": key, **{k: v for k, v in found.items() if k != "records"}, "title": content.title_field(found),
            "total": len(rows), "records": rows[offset:offset + limit]}


# ------------------------------------------------------------------------------------------------ pages

def _link_frame(desk, name):
    """The header and the footer of a page become linked pieces, so the pages to come share them."""
    es = desk.lang == "es"
    _, lead, trail, _ = pages.frame(desk.files[name])
    source = desk.files[name]
    edits = []
    for tag, base, label in [*((tag, "cabecera" if es else "header", "Cabecera" if es else "Header") for tag in lead),
                             *((tag, "pie" if es else "footer", "Pie" if es else "Footer") for tag in trail)]:
        if dict(tag.attrs).get(linked.PIECE):
            continue
        key = unique(base, set(linked.keys(desk.files)))
        html = source[tag.start:end_of(tag)]
        design = linked.canonical(html, None)
        desk.files[linked.path(key)] = design
        desk.name_piece(key, name=label if key == base else f"{label} {key.rsplit('-', 1)[1]}")
        copy = linked.new_copy()
        edits.append((tag.start, end_of(tag), linked.write(design, piece=key, copy=copy, names=_as_written(design), page=route_of(name))))
    desk.files[name] = splice(source, edits)


def _as_written(design):
    """Names that stay the same: the copy the design was taken from is the one on screen."""
    names = {"data-vid": {}, "id": {}}
    for tag in parsed(design).tags:
        for space, value in tag.attrs:
            if space in names and value:
                names[space][value] = value
    return names


def _add_page(desk, title, path=None, like=None, copied=None, in_menu=True, description=None):
    title = pages.readable(title)
    if not title:
        raise ValueError("Escribe el nombre de la página / Enter the name of the page")
    taken = {route_of(name) for name in pages.page_files(desk.files)}
    wanted = "/" + "/".join(slug(part) for part in (path or slug(title)).strip("/").split("/") if part.strip())
    if path and wanted in taken:
        raise ValueError(f"Ya hay una página en {wanted} / There is already a page at {wanted}")
    address = unique(wanted, taken)
    name = f"pages{address}.html"
    model = copied or like or desk.lead_page()
    if not desk.files.get(model, "").strip():
        raise ValueError("Pon algo en la portada antes de añadir páginas / Add something to the home page first")
    _link_frame(desk, desk.lead_page())
    if model != desk.lead_page():
        _link_frame(desk, model)
    if copied:
        source = desk.files[copied]
        desk.files[name] = _with_title(source, title)
    else:
        desk.files[name] = pages.shell(desk.files[model], pages.new_page_body(title, desk.lang))
        desk.files.update(pages.with_sheet(desk.files))
    # Two pages never share the names the canvas gives to their elements.
    desk.files[name] = _renamed_vids(desk.files[name])
    desk.site["pages"] = [*pages.titled(desk.files, desk.site)["pages"]]
    for row in desk.site["pages"]:
        if row["file"] == name:
            row.update(title=title, **({"description": description} if description else {}))
    if in_menu:
        _menu(desk, title, address, True)
    desk.said["open"] = address
    return address


def _with_title(source, title):
    tag = next((tag for tag in parsed(source).tags if tag.name == "h1" and tag.end), None)
    return splice(source, [(*content._core(source, tag), pages.words(title))]) if tag else source


def _renamed_vids(source):
    vids = {value: f"{re.sub(r'-p[a-z0-9]{6}$', '', value)}-p{linked.new_copy()}" for tag in parsed(source).tags
            for name, value in tag.attrs if name == "data-vid" and value and value != "canvas"}
    return linked.renamed(source, vids, {})


def _menu(desk, title, address, present):
    """The main menu lives in a linked piece when there is one; otherwise in each page that has it."""
    keyed = [key for key in linked.keys(desk.files) if pages.menu(desk.files[linked.path(key)])]
    keyed.sort(key=lambda key: (root(desk.files[linked.path(key)]).name not in {"header", "nav"}, -len(pages.menu(desk.files[linked.path(key)]))))
    if not keyed:
        empty = next((key for key in linked.keys(desk.files) if root(desk.files[linked.path(key)]).name in {"header", "nav"}), None)
        keyed = [empty] if empty and present else []
    names = [linked.path(keyed[0])] if keyed else [name for name in pages.page_files(desk.files) if pages.menu(desk.files[name])]
    for name in names:
        source = desk.files[name]
        linked_ = any(path_of(href) == address for _, href, _ in pages.menu(source))
        if present and not linked_:
            desk.files[name] = pages.in_menu(source, title, address)
        elif not present:
            desk.files[name] = pages.out_of_menu(source, address)


def change_page(services, id, body: PageBody, *, author=None):
    def work(desk):
        action = body.action
        if action == "add":
            _add_page(desk, body.title, body.path, like=desk.page(body.page) if body.page else None, in_menu=body.in_menu, description=body.description)
        elif action == "copy":
            name = desk.page(body.page)
            row = next(row for row in pages.listing(desk.files) if row["file"] == name)
            _add_page(desk, body.title or (f"{row['title']} (copia)" if body.lang == "es" else f"{row['title']} (copy)"), body.path,
                      copied=name, in_menu=body.in_menu and bool(body.title))
        elif action == "from_menu":
            _from_menu(desk)
        else:
            name = desk.page(body.page)
            row = next(row for row in pages.listing(desk.files) if row["file"] == name)
            if row.get("collection") and action != "menu":
                raise ValueError("Esta página sale de una ficha. Cámbiala en Contenido / This page comes from a record. Change it in Content")
            desk.site = pages.titled(desk.files, desk.site)
            if action == "rename":
                _rename_page(desk, name, row, body)
            elif action == "remove":
                if name == "pages/index.html":
                    raise ValueError("La portada no se puede quitar / The home page cannot be removed")
                for file in [*pages.page_files(desk.files), *(linked.path(key) for key in linked.keys(desk.files))]:
                    desk.files[file] = pages.out_of_menu(desk.files[file], row["path"])
                del desk.files[name]
                desk.said["open"] = "/"
                left = [item["title"] for item in pages.listing(desk.files) if any(path_of(link["href"]) == row["path"] for link in item["broken"])]
                if left:
                    desk.said["still_linked_from"] = left
            elif action == "move":
                rows = desk.site["pages"]
                moved = next(item for item in rows if item["file"] == name)
                rows.remove(moved)
                at = next((index for index, item in enumerate(rows) if body.before and item["file"] == desk.page(body.before)), len(rows))
                rows.insert(at, moved)
            elif action == "menu":
                _menu(desk, body.title or row["title"], row["path"], body.in_menu)
    return _run(services, id, body, author, work)


def _rename_page(desk, name, row, body):
    if body.title:
        title = pages.readable(body.title)
        for item in desk.site["pages"]:
            if item["file"] == name:
                item["title"] = title
        # The menu says the page's name: it changes with it, but not a link somebody worded apart.
        for file in [linked.path(key) for key in linked.keys(desk.files)] or pages.page_files(desk.files):
            source = desk.files[file]
            edits = [(*content._core(source, tag), pages.words(title)) for tag, href, text in pages.menu(source)
                     if path_of(href) == row["path"] and pages._fold(text) == pages._fold(row["title"])]
            desk.files[file] = splice(source, edits)
    if body.description is not None:
        for item in desk.site["pages"]:
            if item["file"] == name:
                item["description"] = body.description.strip()
    if body.path:
        if name == "pages/index.html":
            raise ValueError("La portada no cambia de dirección / The home page keeps its address")
        address = "/" + "/".join(slug(part) for part in body.path.strip("/").split("/") if part.strip())
        if address == row["path"]:
            return
        if address in {route_of(item) for item in pages.page_files(desk.files)}:
            raise ValueError(f"Ya hay una página en {address} / There is already a page at {address}")
        new = f"pages{address}.html"
        desk.files[new] = desk.files.pop(name)
        desk.files.update(pages.pointing(desk.files, row["path"], address))
        for item in desk.site["pages"]:
            if item["file"] == name:
                item["file"] = new
        desk.said["open"] = address


def waiting_in_menu(files):
    """Names of the menu that lead nowhere yet: the pages this site is asking for."""
    found = []
    sources = [files[linked.path(key)] for key in linked.keys(files)] + [files.get("pages/index.html", "")]
    routes = {route_of(name) for name in pages.page_files(files)}
    for source in sources:
        for _, href, text in pages.menu(source):
            path = path_of(href)
            loose = href in {"", "#"} or path is not None and path not in routes
            if loose and text and len(text) <= 40 and pages._fold(text) not in {pages._fold(item) for item in found}:
                found.append(text)
        if found:
            break
    return found[:12]


def _from_menu(desk):
    waiting = waiting_in_menu(desk.files)
    if not waiting:
        raise ValueError("El menú no tiene enlaces sin página / Every link of the menu already has a page")
    made = [_add_page(desk, text) for text in waiting]
    desk.said["made"] = made
    desk.said["open"] = made[0]


# ------------------------------------------------------------------------------------------------ links

def change_link(services, id, body: LinkBody, *, author=None):
    def work(desk):
        nodes = desk.bound()
        href = (body.to or "").strip()
        if href and re.match(r"(?i)\s*(javascript|data|vbscript):", href):
            raise ValueError("Escribe una página, una dirección web o un correo / Enter a page, a web address or an email")
        if href and re.fullmatch(r"[^\s@/]+@[^\s@/]+\.[^\s@/]+", href):
            href = "mailto:" + href
        elif href and not re.match(r"[/#]|[a-z][a-z0-9+.-]*:", href, re.I):
            href = "https://" + href if "." in href.split("/")[0] else "/" + slug(href)
        if path_of(href):
            desk.page(href)
        for node, name, _ in nodes:
            tag = desk.again(node)
            changes = pages.linked_to(desk.files, name, tag, href) if href else pages.unlinked(desk.files, name, tag)
            desk.files.update(changes)
        desk.said["to"] = href or None
    return _run(services, id, body, author, work)


# ------------------------------------------------------------------------------------------------ linked pieces

def change_piece(services, id, body: PieceBody, *, author=None):
    actions = {"link": _link, "unlink": _unlink, "relink": _relink, "own": _own, "share": _share, "insert": _insert, "rename": _rename_piece,
               "each": _each, "delete": _delete_piece}
    return _run(services, id, body, author, lambda desk: actions[body.action](desk, body))


def _link(desk, body):
    nodes = desk.bound()
    if len(nodes) != 1:
        raise ValueError("Elige una sola pieza / Choose a single piece")
    node, name, tag = nodes[0]
    source = desk.files[name]
    if tag.name in {"html", "body", "head", "main"} or "data-canvas-page" in dict(tag.attrs):
        raise ValueError("Elige una pieza de la página, no la página entera / Choose a piece of the page, not the whole page")
    if dict(tag.attrs).get(linked.PIECE):
        raise ValueError("Esta pieza ya está enlazada / This piece is already linked")
    if tag.end is None and not dict(tag.attrs):
        raise ValueError("Este elemento no se puede enlazar / This element cannot be linked")
    html = source[tag.start:end_of(tag)]
    if "{{content}}" in html:
        raise ValueError("Elige una pieza de la página, no la página entera / Choose a piece of the page, not the whole page")
    label = (body.name or "").strip() or _name_of(html, desk.lang)
    key = unique(slug(label, "pieza"), set(linked.keys(desk.files)))
    if name == "layout.html":
        _out_of_layout(desk, tag, html, key, label)
        return
    design = linked.canonical(html, None)
    copies = {}
    if body.everywhere:
        for other in pages.page_files(desk.files):
            for twin in _twins(desk.files[other], html, skip=(tag.start if other == name else None)):
                piece = desk.files[other][twin.start:end_of(twin)]
                adopted = linked.adopt(linked.canonical(piece, None), design, lang=desk.lang)
                if adopted:
                    own, design = adopted
                    copies.setdefault(other, []).append((twin, own, piece))
    desk.files[linked.path(key)] = design
    desk.name_piece(key, name=label)
    copies.setdefault(name, []).append((tag, {}, html))
    total = 0
    for other, group in copies.items():
        edits = []
        for twin, own, piece in group:
            mine = other == name and twin.start == tag.start
            names = linked.identities(piece, design)
            edits.append((twin.start, end_of(twin), linked.write(
                design, piece=key, copy=linked.new_copy(), own=own, names=names if not mine else _wide(names, _as_written(design)),
                taken=linked.ids_around(desk.files[other], twin.start, end_of(twin)), page=route_of(other))))
            total += 1
        desk.files[other] = splice(desk.files[other], edits)
    desk.said.update(piece=key, name=label, copies=total)


def _wide(first, second):
    return {space: {**second[space], **first[space]} for space in first}


def _name_of(html, lang):
    tag = root(html)
    attrs = attributes(tag)
    if attrs.get("data-canvas-name") or attrs.get("aria-label"):
        return (attrs.get("data-canvas-name") or attrs["aria-label"])[:60]
    es = lang == "es"
    names = {"header": ("Cabecera", "Header"), "footer": ("Pie", "Footer"), "nav": ("Menú", "Menu"), "article": ("Tarjeta", "Card"),
             "form": ("Formulario", "Form"), "button": ("Botón", "Button"), "a": ("Enlace", "Link"), "img": ("Imagen", "Image"),
             "aside": ("Aparte", "Aside"), "li": ("Elemento", "Item")}
    if tag.name in names:
        return names[tag.name][0 if es else 1]
    heading = pages._heading(html)
    return heading[:40] if heading else ("Pieza" if es else "Piece")


def _twins(source, html, skip=None):
    """The elements of a page made like this one: the same tags, one inside the other."""
    shape = [tag.name for tag in parsed(html).tags]
    first = attributes(root(html))
    tags = parsed(source).tags
    found, until = [], 0
    for index, tag in enumerate(tags):
        if tag.start < until or tag.start == skip or tag.name != shape[0] or dict(tag.attrs).get(linked.PIECE):
            continue
        end = end_of(tag)
        inside = [item.name for item in tags[index:index + len(shape) + 1] if item.start < end]
        if inside != shape:
            continue
        if len(shape) < 3 and attributes(tag).get("class") != first.get("class"):
            continue            # a lone button is not the same piece as every other button
        found.append(tag)
        until = end
    return found


def _out_of_layout(desk, tag, html, key, label):
    """A header kept in the common layout goes to the pages as a linked piece, so that each one can keep something."""
    layout = desk.files["layout.html"]
    at = layout.find("{{content}}")
    parent = tag.parent
    holder = next((item for item in reversed(parsed(layout).tags) if item.start < at and item.end and item.end > at), None)
    if parent is None or holder is None or parent[1] != holder.start or at < 0:
        raise ValueError("Esta pieza ya sale en todas las páginas desde la plantilla común / This piece is already on every page from the common layout")
    design = linked.canonical(html, None)
    desk.files[linked.path(key)] = design
    desk.name_piece(key, name=label)
    before = end_of(tag) <= at
    desk.files["layout.html"] = splice(layout, [(tag.start, end_of(tag), "")])
    names = pages.page_files(desk.files)
    for name in names:
        source = desk.files[name]
        copy = linked.write(design, piece=key, copy=linked.new_copy(), page=route_of(name),
                            taken=linked.ids_around(source, 0, 0), names=_as_written(design) if name == "pages/index.html" else None)
        desk.files[name] = f"{copy}\n{source}" if before else f"{source.rstrip()}\n{copy}\n"
    desk.said.update(piece=key, name=label, copies=len(names))


def _unlink(desk, body):
    for node, name, _ in desk.bound():
        holder = desk.copy_at(name, desk.again(node))
        source = desk.files[name]
        if dict(holder.attrs).get(linked.RECORD):
            raise ValueError("Esta copia enseña una ficha. Quítala de la lista en Contenido / This copy shows a record. Take it out of the list in Content")
        desk.files[name] = splice(source, [(holder.start, end_of(holder), linked.released(source[holder.start:end_of(holder)]))])


def _relink(desk, body):
    """A loose copy goes back to its design. Its words and pictures stay as its own when they fit."""
    for node, name, _ in desk.bound():
        tag = desk.again(node)
        source = desk.files[name]
        loose = next((item for item in chain(parsed(source).tags, tag) if dict(item.attrs).get(linked.WAS)), None)
        key = body.piece or (dict(loose.attrs)[linked.WAS] if loose is not None else None)
        if key is None:
            raise ValueError("Elige a qué pieza se enlaza / Choose the piece to link it to")
        tag = loose or tag
        design = desk.design(key)
        html = source[tag.start:end_of(tag)]
        adopted = linked.adopt(linked.canonical(html, None), design, lang=desk.lang)
        own, design = adopted if adopted else ({}, design)
        desk.files[linked.path(key)] = design
        copy = linked.write(design, piece=key, copy=linked.new_copy(), own=own, page=route_of(name),
                            taken=linked.ids_around(source, tag.start, end_of(tag)))
        desk.files[name] = splice(source, [(tag.start, end_of(tag), copy)])
        desk.said.update(piece=key, kept=bool(own), fits=adopted is not None)


def _own(desk, body):
    """This copy keeps the words, the picture or the look of an element."""
    for node, name, _ in desk.bound():
        tag = desk.again(node)
        holder = desk.copy_at(name, tag)
        html = desk.files[name][holder.start:end_of(holder)]
        attrs = attributes(tag)
        changes = {}
        if not attrs.get(linked.SLOT):
            taken = {attributes(item).get(linked.SLOT) for item in parsed(desk.design(dict(holder.attrs)[linked.PIECE])).tags}
            taken |= {attributes(item).get(linked.SLOT) for item in parsed(html).tags}
            changes[linked.SLOT] = linked.slot_name(desk.files[name], tag, taken, desk.lang)
        kinds = {*attrs.get(linked.OWN, "").split(), *body.keeps}
        changes[linked.OWN] = " ".join(kind for kind in linked.KINDS if kind in kinds)
        desk.retag(name, tag, changes)


def _share(desk, body):
    """The element goes back to what the design has."""
    for node, name, _ in desk.bound():
        tag = desk.again(node)
        source = desk.files[name]
        owner = next((item for item in chain(parsed(source).tags, tag) if dict(item.attrs).get(linked.OWN)), None)
        holder = desk.copy_at(name, tag)
        if owner is None or owner.start < holder.start:
            continue
        attrs = attributes(owner)
        left = [kind for kind in attrs[linked.OWN].split() if kind not in body.keeps]
        design = desk.design(dict(holder.attrs)[linked.PIECE])
        common = next((item for item in parsed(design).tags if attributes(item).get(linked.SLOT) == attrs.get(linked.SLOT)), None)
        changes = {linked.OWN: " ".join(left) or None}
        edits = []
        if common is not None:
            there = attributes(common)
            changes.update(linked._taken(owner.name, attrs, there, set(body.keeps)))
            span, theirs = inner_span(source, owner), inner_span(design, common)
            if "content" in body.keeps and span and theirs:
                names = linked.identities(source[holder.start:end_of(holder)], design)
                edits.append((*span, linked.renamed(design[theirs[0]:theirs[1]], names["data-vid"], names["id"])))
        changes = {key: value for key, value in changes.items() if not (value is None and key not in attrs)}
        edits.append((owner.start, owner.start + len(owner.raw), retag(owner.raw, changes)))
        desk.files[name] = splice(source, edits)


def _insert(desk, body):
    """New copies of a piece: next to an element, or at the start or the end of the pages."""
    key = body.piece or ""
    design = desk.design(key)
    if body.targets or not body.pages:
        node, name, _ = desk.bound()[0]
        tag = desk.again(node)
        source = desk.files[name]
        span = inner_span(source, tag)
        place = body.placement if body.placement in {"before", "after", "inside"} else "after"
        at = tag.start if place == "before" else span[1] if place == "inside" and span else end_of(tag)
        places = [(name, at)]
    else:
        places = []
        for address in body.pages:
            name = desk.page(address)
            wrapper, lead, trail, _ = pages.frame(desk.files[name])
            source = desk.files[name]
            if body.placement == "start":
                at = lead[0].start if lead else wrapper.start + len(wrapper.raw) if wrapper else 0
            else:
                at = end_of(trail[-1]) if trail else inner_span(source, wrapper)[1] if wrapper else len(source.rstrip())
            places.append((name, at))
    targets = []
    for name, at in places:
        source = desk.files[name]
        copy = linked.new_copy()
        html = linked.write(design, piece=key, copy=copy, page=route_of(name) if name.startswith("pages/") else None,
                            taken=linked.ids_around(source, 0, 0))
        if not attributes(root(html)).get("data-vid"):
            html = retag(root(html).raw, {"data-vid": f"v-{copy}"}) + html[len(root(html).raw):]
        targets.append(f'[data-vid="{attributes(root(html))["data-vid"]}"]')
        desk.files[name] = source[:at] + "\n" + html + source[at:]
    desk.targets = targets
    desk.said["copies"] = len(places)


def _rename_piece(desk, body):
    desk.design(body.piece)
    if not (body.name or "").strip():
        raise ValueError("Escribe un nombre / Enter a name")
    desk.name_piece(body.piece, name=body.name.strip())


def _each(desk, body):
    """Every new copy keeps its own words and pictures: a card, not a header."""
    key = body.piece
    if key is None:
        node, name, _ = desk.bound()[0]
        key = dict(desk.copy_at(name, desk.again(node)).attrs)[linked.PIECE]
    design = desk.design(key)
    desk.name_piece(key, each=body.on)
    if not body.on:
        return
    named = linked.with_slots(design, lang=desk.lang)
    desk.files[linked.path(key)] = named
    for name in list(desk.files):
        source = desk.files[name]
        if not name.endswith(".html") or name.startswith(linked.FOLDER) or linked.PIECE not in source:
            continue
        edits = []
        for copy in linked.copies(desk.files, key, names=[name]):
            if copy.record:
                continue
            slotted = _slotted(copy.html, design, named)
            edits.append((copy.start, copy.end, linked.write(
                named, piece=key, copy=copy.copy, own={**linked.everything(slotted), **linked.owned(slotted)},
                names=linked.identities(copy.html, design), page=route_of(name) if name.startswith("pages/") else None)))
        desk.files[name] = splice(source, edits)


def _slotted(html, design, named):
    """A copy with the slots that its design has just been given."""
    slots = {old.start: attributes(new).get(linked.SLOT) for (old, _), (new, _) in zip(linked._walk(design, held=()), linked._walk(named, held=()))}
    edits = []
    for (mine, _), (common, _) in zip(linked._walk(html, held=()), linked._walk(design, held=())):
        if mine.name != common.name:
            break
        if slots.get(common.start) and not attributes(mine).get(linked.SLOT):
            edits.append((mine.start, mine.start + len(mine.raw), retag(mine.raw, {linked.SLOT: slots[common.start]})))
    return splice(html, edits)


def _delete_piece(desk, body):
    """The piece stops being linked: its copies stay in the pages as ordinary elements."""
    key = body.piece
    desk.design(key)
    used = [name for name in content.keys(desk.files) if (content.load(desk.files, name).get("detail") or {}).get("piece") == key]
    if used or any(attrs.get(content.LIST_PIECE) == key for name in desk.files if name.endswith(".html")
                   for _, attrs, _ in content.lists(desk.files[name])):
        raise ValueError("Una lista de contenido usa esta pieza / A content list uses this piece")
    for name in list(desk.files):
        if not name.endswith(".html") or linked.PIECE not in desk.files[name]:
            continue
        edits = [(copy.start, copy.end, linked.released(copy.html)) for copy in linked.copies(desk.files, key, names=[name])]
        desk.files[name] = splice(desk.files[name], edits)
    del desk.files[linked.path(key)]
    desk.site["pieces"].pop(key, None)


# ------------------------------------------------------------------------------------------------ content

def change_content(services, id, body: ContentBody, *, author=None):
    actions = {"import": _import, "refresh": _bring, "create": _create, "rows": _rows, "fields": _fields, "rename": _rename_collection,
               "place": _place, "detail": _detail, "list": _list, "delete": _delete_collection}
    return _run(services, id, body, author, lambda desk: actions[body.action](desk, body))


def _table(body):
    """(columns, rows, where it came from, a name for it)."""
    if body.uri:
        columns, rows, told = tables.from_family(body.uri)
        return columns, rows, {"uri": body.uri, "title": body.title or told["title"], "revision": told["revision"]}, body.title or told["title"]
    if body.path:
        path = Path(body.path)
        if not path.is_file():
            raise ValueError(f"No existe {path} / {path} does not exist")
        columns, rows, _ = tables.from_bytes(path.name, path.read_bytes(), body.sheet)
        return columns, rows, {"path": str(path), "title": path.name, **({"sheet": body.sheet} if body.sheet else {})}, path.stem
    if body.text:
        columns, rows = tables.from_text(body.text)
        return columns, rows, None, body.title or ""
    raise ValueError("Trae una tabla: un fichero, unas celdas copiadas o una de otra app / Bring a table: a file, copied cells or one from another app")


def _import(desk, body):
    columns, rows, source, title = _table(body)
    name = (body.name or "").strip() or re.sub(r"[_-]+", " ", title).strip().capitalize() or ("Contenido" if body.lang == "es" else "Content")
    if body.collection:
        _merge(desk, body.collection, columns, rows, source)
        return
    collection = content.from_table(columns, rows, name=name, source=source)
    _pictures(desk, collection)
    key = unique(slug(name, "contenido"), set(content.keys(desk.files)))
    desk.files[content.path(key)] = content.dump(collection)
    desk.said.update(collection=key, records=len(collection["records"]), fields=collection["fields"])


def _merge(desk, key, columns, rows, source=None):
    collection = content.load(desk.files, key)
    merged, report = content.brought(collection, columns, rows)
    if source:
        merged["source"] = source
    _pictures(desk, merged)
    desk.files[content.path(key)] = content.dump(merged)
    desk.said.update(collection=key, records=len(merged["records"]), **{name: len(found) for name, found in report.items()})


def _bring(desk, body):
    """The rows the table has now."""
    collection = content.load(desk.files, body.collection or "")
    source = collection.get("source") or {}
    if not source.get("uri") and not source.get("path"):
        raise ValueError("Esta colección no viene de una tabla. Tráela otra vez / This collection does not come from a table. Bring it again")
    columns, rows, told, _ = _table(ContentBody(action="import", uri=source.get("uri"), path=source.get("path"),
                                                sheet=source.get("sheet"), title=source.get("title")))
    _merge(desk, body.collection, columns, rows, told)


def _pictures(desk, collection):
    """Pictures named by a file on this computer, or embedded in a cell, are kept with the project."""
    folder = Path((collection.get("source") or {}).get("path") or ".").parent
    for field in collection["fields"]:
        if field.get("type") != "image":
            continue
        for record in collection["records"]:
            value = str(record.get(field["name"]) or "")
            if not value or value.startswith(("/assets/", "http://", "https://")):
                continue
            if value.startswith("data:image/"):
                record[field["name"]] = desk.projects.keep_media(desk.id, value, record["id"])
                continue
            path = Path(value)
            path = path if path.is_absolute() else folder / path
            if path.is_file():
                record[field["name"]] = desk.projects.keep_media(desk.id, path, record["id"])


def _create(desk, body):
    es = body.lang == "es"
    name = (body.name or "").strip() or ("Contenido" if es else "Content")
    fields = _checked_fields(body.fields) if body.fields else [
        {"name": "titulo" if es else "title", "label": "Título" if es else "Title", "type": "text"},
        {"name": "foto" if es else "photo", "label": "Foto" if es else "Photo", "type": "image"},
        {"name": "texto" if es else "text", "label": "Texto" if es else "Text", "type": "long"}]
    key = unique(slug(name, "contenido"), set(content.keys(desk.files)))
    collection = {"name": name, "fields": fields, "title": content.title_field({"fields": fields}), "records": []}
    desk.files[content.path(key)] = content.dump(collection)
    desk.said.update(collection=key, records=0, fields=fields)


def _checked_fields(rows):
    from .values import TYPES

    fields, taken = [], set()
    for row in rows:
        label = str(row.get("label") or row.get("name") or "").strip()[:80]
        if not label:
            raise ValueError("Cada campo necesita un nombre / Every field needs a name")
        name = str(row.get("name") or "")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name == "id" or name in taken:
            name = content.field_name(label, taken)
        kind = row.get("type") or "text"
        if kind not in TYPES:
            raise ValueError(f"Tipo de campo desconocido: {kind} / Unknown field type: {kind}")
        taken.add(name)
        fields.append({"name": name, "label": label, "type": kind,
                       **{key: row[key] for key in ("column", "unit", "currency") if row.get(key)}})
    return fields


def _rows(desk, body):
    from .values import stored

    collection = content.load(desk.files, body.collection or "")
    by_id = {row["id"]: row for row in collection["records"]}
    names = {field["name"]: field for field in collection["fields"]}
    added = []
    for row in body.rows:
        given = {name: stored(value, names[name].get("type", "text")) if name in names else str(value or "") for name, value in row.items()
                 if name in names or name.endswith("_alt") and name[:-4] in names}
        unknown = set(row) - set(given) - {"id", "after"}
        if unknown:
            raise ValueError(f"No existe el campo {', '.join(sorted(unknown))} / There is no field {', '.join(sorted(unknown))}")
        record = by_id.get(row.get("id")) if row.get("id") else None
        if record is not None:
            record.update(given)
            continue
        record = {"id": content.new_id(collection, given) if not row.get("id") else unique(slug(row["id"]), set(by_id)), **given}
        at = next((index + 1 for index, item in enumerate(collection["records"]) if item["id"] == row.get("after")), len(collection["records"]))
        collection["records"].insert(at, record)
        by_id[record["id"]] = record
        added.append(record["id"])
    gone = set(body.remove)
    collection["records"] = [row for row in collection["records"] if row["id"] not in gone]
    if body.order:
        place = {identifier: index for index, identifier in enumerate(body.order)}
        collection["records"].sort(key=lambda row: place.get(row["id"], len(place)))
    _pictures(desk, collection)
    desk.files[content.path(body.collection)] = content.dump(collection)
    desk.said.update(records=len(collection["records"]), **({"added": added} if added else {}))


def _fields(desk, body):
    from .values import stored

    collection = content.load(desk.files, body.collection or "")
    fields = _checked_fields(body.fields)
    if not fields:
        raise ValueError("Deja al menos un campo / Keep at least one field")
    before = {field["name"]: field for field in collection["fields"]}
    kept = {field["name"] for field in fields}
    for record in collection["records"]:
        for name in [name for name in record if name != "id" and name.removesuffix("_alt") in before and name.removesuffix("_alt") not in kept]:
            record.pop(name)
        for field in fields:
            if field["name"] not in record:
                record[field["name"]] = ""
            elif field["name"] in before and before[field["name"]].get("type") != field["type"]:
                record[field["name"]] = stored(record[field["name"]], field["type"])
    collection["fields"] = fields
    if collection.get("title") not in kept:
        collection["title"] = content.title_field({"fields": fields})
    desk.files[content.path(body.collection)] = content.dump(collection)


def _rename_collection(desk, body):
    collection = content.load(desk.files, body.collection or "")
    if not (body.name or "").strip():
        raise ValueError("Escribe un nombre / Enter a name")
    collection["name"] = body.name.strip()
    desk.files[content.path(body.collection)] = content.dump(collection)


def _place(desk, body):
    """A list of the collection: the chosen card repeated for each record, or a card made for it."""
    key = body.collection or ""
    collection = content.load(desk.files, key)
    if not collection["records"]:
        raise ValueError("Añade alguna fila antes de ponerla en la página / Add a row before placing it")
    nodes = desk.bound(required=False) if body.targets else []
    node, name, tag = nodes[0] if nodes else (None, desk.page(body.page or "/"), None)
    source = desk.files[name]
    is_card = tag is not None and tag.end is not None and tag.name in {"article", "li", "div", "a", "section", "figure"} and len(
        linked.leaves(source[tag.start:tag.end])) >= 2 and tag.name != "main" and "data-canvas-page" not in dict(tag.attrs)
    if is_card and not any(attributes(item).get(content.LIST) for item in chain(parsed(source).tags, tag)):
        _repeat(desk, body, key, collection, name, tag)
        return
    piece = unique(f"{'tarjeta' if desk.lang == 'es' else 'card'}-{key}", set(linked.keys(desk.files)))
    desk.files[linked.path(piece)] = pages.card(collection, desk.lang)
    desk.name_piece(piece, name=(f"Tarjeta de {collection['name']}" if desk.lang == "es" else f"{collection['name']} card"))
    desk.files.update(pages.with_sheet(desk.files))
    block = pages.grid(collection, key, piece, desk.lang)
    identity = f"v-{linked.new_copy()}"
    block = retag(root(block).raw, {"data-vid": identity}) + block[len(root(block).raw):]
    if tag is not None:
        page = SourcePage(desk.files, lambda _: desk.current["files"])
        where, place = page.section(node)
        page.insert(where, place, "\n" + block)
        desk.files.update(page.files)
    else:
        wrapper, _, trail, _ = pages.frame(source)
        main = next((item for item in parsed(source).tags if item.name == "main" and item.end and item is not wrapper), None)
        at = trail[0].start if trail and not main else inner_span(source, main or wrapper)[1] if main or wrapper else len(source.rstrip())
        desk.files[name] = source[:at] + block + "\n" + source[at:]
    desk.targets = [f'[data-vid="{identity}"]']
    desk.said.update(piece=piece, page=route_of(name))


def _repeat(desk, body, key, collection, name, tag):
    """The chosen card becomes the design of the list, and its container shows one for each record."""
    source = desk.files[name]
    holder = dict(tag.attrs).get(linked.PIECE)
    tags = parsed(source).tags
    parent = next((item for item in tags if tag.parent and item.start == tag.parent[1]), None)
    html = source[tag.start:tag.end]
    design = desk.design(holder) if holder else linked.canonical(html, None)
    design = linked.with_slots(design, lang=desk.lang)
    choice = {**content.matched(design, collection), **{slot: field for slot, field in body.slots.items()}}
    if not any(field not in (None, "", "go") for field in choice.values()):
        raise ValueError("La tarjeta no tiene dónde poner los campos / The card has no place for the fields")
    design = content.bound(design, choice)
    piece = unique(f"{'tarjeta' if desk.lang == 'es' else 'card'}-{key}", set(linked.keys(desk.files)))
    desk.files[linked.path(piece)] = design
    desk.name_piece(piece, name=(f"Tarjeta de {collection['name']}" if desk.lang == "es" else f"{collection['name']} card"))
    # The cards next to it made like it were samples of the same list.
    siblings = [item for item in tags if item.parent == tag.parent and item.end]
    shape = [item.name for item in parsed(html).tags]
    row = [item for item in siblings if item.start == tag.start or
           linked.alike(source[item.start:item.end], html) > .8 and attributes(item).get("class") == attributes(tag).get("class")]
    if len(shape) < 2:
        row = [tag]
    index = row.index(next(item for item in row if item.start == tag.start))
    first = last = index
    while first > 0 and not source[row[first - 1].end:row[first].start].strip():
        first -= 1
    while last + 1 < len(row) and not source[row[last].end:row[last + 1].start].strip():
        last += 1
    record = collection["records"][0]
    card = linked.write(design, piece=piece, record=f"{key}/{record['id']}", crowded=True,
                        own=content.own_content(design, collection, record, desk.lang), page=route_of(name), go=content.address(key, collection, record))
    marks = {content.LIST: key, content.LIST_PIECE: piece}
    alone = parent is not None and len(siblings) == last - first + 1 and "data-canvas-page" not in dict(parent.attrs) and parent.name not in {"main", "body"}
    if alone:
        opening = (parent.start, parent.start + len(parent.raw), retag(parent.raw, marks))
        desk.files[name] = splice(source, [opening, (row[first].start, row[last].end, card)])
        identity = dict(parent.attrs).get("data-vid")
    else:
        identity = f"v-{linked.new_copy()}"
        extra = pages.with_sheet(desk.files)
        desk.files.update(extra)
        box = f'<div data-vid="{identity}" class="site-grid" {content.LIST}="{key}" {content.LIST_PIECE}="{piece}">{card}</div>'
        desk.files[name] = splice(source, [(row[first].start, row[last].end, box)])
    desk.targets = [f'[data-vid="{identity}"]'] if identity else []
    desk.said.update(piece=piece, page=route_of(name), slots=choice)


def _detail(desk, body):
    """A page for each record, all with one design, and the cards that lead to it."""
    key = body.collection or ""
    collection = content.load(desk.files, key)
    if not body.on:
        collection.pop("detail", None)
        desk.files[content.path(key)] = content.dump(collection)
        return
    detail = collection.get("detail") or {}
    folder = slug(body.folder or detail.get("folder") or key)
    if any(route_of(name).startswith(f"/{folder}/") for name in pages.page_files(desk.files)
           if name not in content.pages_of(desk.files, key).values()):
        raise ValueError(f"Ya hay páginas en /{folder}/ / There are already pages under /{folder}/")
    piece = detail.get("piece")
    if not piece or linked.path(piece) not in desk.files:
        es = desk.lang == "es"
        piece = unique(f"{'ficha' if es else 'record'}-{key}", set(linked.keys(desk.files)))
        _link_frame(desk, desk.lead_page())
        desk.files.update(pages.with_sheet(desk.files))
        page = pages.shell(desk.files[desk.lead_page()], pages.record_page(collection, desk.lang))
        tags = [tag for tag in parsed(page).tags if tag.top_level and tag.name not in {"script", "style", "link"}]
        if len(tags) != 1:
            page = f'<div data-canvas-page>\n{page.strip()}\n</div>'
        else:
            page = page[tags[0].start:end_of(tags[0])]
        desk.files[linked.path(piece)] = linked.canonical(_renamed_vids(page), None)
        desk.name_piece(piece, name=f"Ficha de {collection['name']}" if es else f"{collection['name']} page")
    collection["detail"] = {"piece": piece, "folder": folder}
    desk.files[content.path(key)] = content.dump(collection)
    # Cards without a link of their own get one on the title.
    for name in list(desk.files):
        for _, attrs, _ in content.lists(desk.files[name]) if name.endswith(".html") else []:
            card = linked.path(attrs.get(content.LIST_PIECE) or "")
            if attrs[content.LIST] == key and card in desk.files and f'{linked.GO}="' not in desk.files[card]:
                desk.files[card] = _with_way_in(desk.files[card], content.title_field(collection))
    if collection["records"]:
        desk.said["open"] = f"/{folder}/{collection['records'][0]['id']}"
    desk.said.update(piece=piece, made=len(collection["records"]))


def _with_way_in(design, title):
    tags = parsed(design).tags
    link = next((tag for tag in tags if tag.name == "a" and not attributes(tag).get(linked.SLOT)), None)
    if link is not None:
        return splice(design, [(link.start, link.start + len(link.raw), retag(link.raw, {linked.GO: "ficha", "href": "#"}))])
    tag = next((tag for tag in tags if attributes(tag).get(linked.SLOT) == title and tag.end), None)
    if tag is None or tag.name in {"a", "button"}:
        return design
    span = inner_span(design, tag)
    opening = retag(tag.raw, {linked.SLOT: None})
    return splice(design, [(tag.start, tag.start + len(tag.raw), opening),
                           (*span, f'<a data-go="ficha" href="#"><span data-slot="{title}">{design[span[0]:span[1]]}</span></a>')])


def _list(desk, body):
    """What a list shows, and in what order."""
    node, name, _ = desk.bound()[0]
    tag = next((item for item in chain(parsed(desk.files[name]).tags, desk.again(node)) if attributes(item).get(content.LIST)), None)
    if tag is None:
        raise ValueError("Elige una lista de contenido / Choose a content list")
    attrs = attributes(tag)
    given = {content.SHOW: str(body.show) if body.show else None if body.show == 0 else attrs.get(content.SHOW),
             content.SORT: attrs.get(content.SORT) if body.sort is None else body.sort or None,
             content.ONLY: attrs.get(content.ONLY) if body.only is None else body.only or None,
             content.SKIP: attrs.get(content.SKIP) if body.skip is None else " ".join(body.skip) or None}
    desk.retag(name, tag, {key: value for key, value in given.items() if value is not None or key in attrs})


def _delete_collection(desk, body):
    """The collection goes away with its pages. Its lists stay with the cards they had, as ordinary elements."""
    key = body.collection or ""
    collection = content.load(desk.files, key)
    for name in content.pages_of(desk.files, key).values():
        del desk.files[name]
    piece = (collection.get("detail") or {}).get("piece")
    for name in [name for name in desk.files if name.endswith(".html") and content.LIST in desk.files[name]]:
        source = desk.files.get(name, "")
        edits = []
        for tag, attrs, cards in content.lists(source):
            if attrs[content.LIST] != key:
                continue
            marks = {mark: None for mark in (content.LIST, content.LIST_PIECE, content.SHOW, content.SORT, content.ONLY, content.SKIP) if mark in attrs}
            edits.append((tag.start, tag.start + len(tag.raw), retag(tag.raw, marks)))
            edits += [(card.start, end_of(card), linked.released(source[card.start:end_of(card)])) for card in cards]
            if attrs.get(content.LIST_PIECE) and linked.path(attrs[content.LIST_PIECE]) in desk.files:
                desk.files.pop(linked.path(attrs[content.LIST_PIECE]))
                desk.site["pieces"].pop(attrs[content.LIST_PIECE], None)
        if name in desk.files:
            desk.files[name] = splice(source, edits)
    if piece:
        desk.files.pop(linked.path(piece), None)
        desk.site["pieces"].pop(piece, None)
    del desk.files[content.path(key)]


__all__ = ["overview", "records", "change_page", "change_link", "change_piece", "change_content", "PageBody", "LinkBody", "PieceBody", "ContentBody"]

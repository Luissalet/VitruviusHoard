"""Linked pieces: one design in ``pieces/<key>.html``, written out in full in every page that uses it.

A copy is an ordinary element with ``data-piece`` and ``data-copy``, so every canvas tool edits it like anything else and the
page needs nothing at run time. :func:`settle` runs on each save: it reads what changed inside a copy, takes it to the design
and writes the design again in the other copies.

What a copy keeps for itself is marked on the element: ``data-slot`` gives it a name in the design and ``data-own`` says what
this copy keeps (``content``: its words, picture and address; ``style``: its look). A copy that shows a record
(``data-record``) keeps the content of all its slots, because it comes from the record."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from uuid import uuid4

from ..canvas_blocks import _REFERENCES
from ..canvas_glass import lens_filter_id
from .markup import (attributes, end_of, inner_span, parsed, path_of, retag, root, route_of, splice, whole)

PIECE, COPY, SLOT, OWN, RECORD, GO, WAS = (
    "data-piece", "data-copy", "data-slot", "data-own", "data-record", "data-go", "data-was")
FOLDER = "pieces/"
CONTENT = {"img": ("src", "srcset", "sizes", "alt", "width", "height"), "source": ("srcset", "type"),
           "video": ("src", "poster"), "audio": ("src",), "iframe": ("src", "title"), "a": ("href", "target", "rel"),
           "input": ("value", "placeholder")}
STYLE = ("style", "class", "data-canvas-motion", "data-canvas-light", "data-canvas-adapt")
KINDS = ("content", "style")
_INLINE = frozenset("a abbr b br cite code em i kbd mark s small span strong sub sup svg path time u wbr use g circle rect line "
                    "polyline polygon title".split())
_KEY = re.compile(r"[a-z0-9][a-z0-9-]*\Z")


def path(key):
    return f"{FOLDER}{key}.html"


def key_of(filename):
    return filename.removeprefix(FOLDER).removesuffix(".html") if filename.startswith(FOLDER) else None


def keys(files):
    return sorted(key_of(name) for name in files if name.startswith(FOLDER) and name.endswith(".html"))


def new_copy():
    return uuid4().hex[:6]


@dataclass(frozen=True)
class Copy:
    file: str
    piece: str
    copy: str
    record: str
    nth: int
    start: int
    end: int
    html: str = field(repr=False)
    nested: bool = False                # inside another linked piece (or inside a design)

    @property
    def identity(self):
        return self.file, self.piece, self.copy, self.record, self.nth

    @property
    def entry(self):
        """(collection, id) of the record this copy shows."""
        return tuple(self.record.split("/", 1)) if "/" in self.record else ("", self.record)


def copies(files, key=None, *, names=None):
    """Every copy in the pages, the common layout and the other designs, in reading order."""
    found = []
    for name in names if names is not None else sorted(files):
        source = files.get(name)
        if not name.endswith(".html") or not source or PIECE not in source:
            continue
        found.extend(copy for copy in _copies_in(name, source) if key is None or copy.piece == key)
    return found


def _copies_in(name, source):
    counts, found, spans = {}, [], []
    for tag in parsed(source).tags:
        attrs = dict(tag.attrs)
        piece = attrs.get(PIECE)
        if not piece or not whole(tag):
            continue
        spans = [end for end in spans if end > tag.start]
        copy, record = attrs.get(COPY) or "", attrs.get(RECORD) or ""
        at = (piece, copy, record)
        counts[at] = counts.get(at, 0) + 1
        end = end_of(tag)
        found.append(Copy(name, piece, copy, record, counts[at], tag.start, end, source[tag.start:end],
                          bool(spans) or name.startswith(FOLDER)))
        spans.append(end)
    return found


# ------------------------------------------------------------------------------------------------ reading a copy

def _scopes(tags):
    """For each element, the linked piece inside this one that holds it: '' for the piece's own."""
    scope, count = {}, 0
    for index, tag in enumerate(tags):
        parent = scope.get(tag.parent[1], "") if tag.parent else ""
        if index and dict(tag.attrs).get(PIECE):
            count += 1
            parent = f"n{count}"
        scope[tag.start] = parent
    return scope


def _kept(attrs, scope, record):
    """What a copy keeps on this element."""
    if not attrs.get(SLOT):
        return set()
    kinds = {kind for kind in (attrs.get(OWN) or "").split() if kind in KINDS}
    if record and not scope:
        kinds.add("content")
    return kinds


@dataclass
class Own:
    kinds: set
    inner: str | None
    attrs: dict


def owned(html, record=False):
    """{(scope, slot): what the copy keeps there}."""
    tags = parsed(html).tags
    scopes = _scopes(tags)
    found, until = {}, 0
    for tag in tags:
        if tag.start < until:
            continue
        attrs = attributes(tag)
        kinds = _kept(attrs, scopes[tag.start], record)
        if not kinds:
            continue
        span = inner_span(html, tag)
        found[scopes[tag.start], attrs[SLOT]] = Own(kinds, html[span[0]:span[1]] if span else None, attrs)
        if "content" in kinds and span:
            until = span[1]
    return found


def _walk(html, record=False, held=None):
    """(tag, scope) for the elements that belong to the design, leaving out the inside of what a copy keeps."""
    tags = parsed(html).tags
    scopes = _scopes(tags)
    until = 0
    for tag in tags:
        if tag.start < until:
            continue
        yield tag, scopes[tag.start]
        attrs = attributes(tag)
        kept = "content" in _kept(attrs, scopes[tag.start], record) if held is None else (
            attrs.get(SLOT) and (scopes[tag.start], attrs[SLOT]) in held)
        span = inner_span(html, tag)
        if kept and span:
            until = span[1]


def identities(html, design, record=False):
    """How the names of the design (`data-vid`, `id`) are written in this copy, reading both side by side."""
    held = {where for where, own in owned(html, record).items() if "content" in own.kinds}
    names = {"data-vid": {}, "id": {}}
    for (mine, _), (common, _) in zip(_walk(html, record), _walk(design, held=held)):
        if mine.name != common.name:
            break
        a, b = attributes(mine), attributes(common)
        for name in names:
            if a.get(name) and b.get(name):
                names[name][b[name]] = a[name]
    return names


def renamed(html, vids, ids):
    """Other names for the elements, with the references between them carried along."""
    if not vids and not ids:
        return html
    edits, lenses = [], []
    for tag in parsed(html).tags:
        changes = {}
        for name, value in tag.attrs:
            if not value:
                continue
            new = value
            if name == "data-vid":
                new = vids.get(value, value)
            elif name == "id":
                new = ids.get(value, value)
            elif name in _REFERENCES and ids:
                new = " ".join(ids.get(part, part) for part in value.split())
            elif name == "href" and value.startswith("#"):
                new = "#" + ids.get(value[1:], value[1:])
            elif name == "data-canvas-lens":
                new = vids.get(value, ids.get(value, value))
                if new != value:
                    lenses.append((value, new, tag.start, end_of(tag)))
            elif name == "data-canvas-anchor":
                new = re.sub(r'\[(data-vid|id)="([^"]+)"\]',
                             lambda m: f'[{m[1]}="{(vids if m[1] == "data-vid" else ids).get(m[2], m[2])}"]', value)
            if new != value:
                changes[name] = new
        if changes:
            edits.append((tag.start, tag.start + len(tag.raw), retag(tag.raw, changes)))
    filters = [(old, new, re.search(r'<filter id="([^"]+)"', html[start:end])) for old, new, start, end in lenses]
    html = splice(html, edits)
    for old, new, found in filters:
        if not found:
            continue
        fid, own = found[1], lens_filter_id(new)
        html = html.replace(f"url(#{fid})", f"url(#{own})").replace(f'id="{fid}"', f'id="{own}"')
        for spelled, other in ((f'[data-vid="{old}"] {{', f'[data-vid="{new}"] {{'), (f"#{old} {{", f"#{new} {{")):
            html = html.replace(spelled, other)
    return html


def _content(tag, attrs):
    return {name: attrs.get(name) for name in (*CONTENT.get(tag, ()), "hidden")}


def _position(style):
    found = re.search(r"object-position\s*:\s*([^;]+)", style or "")
    return found[1].strip() if found else None


def _framed(style, position):
    style = re.sub(r"\s*object-position\s*:[^;]*;?", "", style or "").strip()
    if position:
        style = f"{style.rstrip(';')};object-position:{position};".lstrip(";")
    return style or None


def _taken(tag, here, there, kinds):
    """Attribute changes that give `here` (attributes of an element) what `there` keeps."""
    changes = {}
    if "content" in kinds:
        changes.update({name: value for name, value in _content(tag, there).items() if value != here.get(name)})
        if tag == "img" and "style" not in kinds and _position(here.get("style")) != _position(there.get("style")):
            changes["style"] = _framed(here.get("style"), _position(there.get("style")))
    if "style" in kinds:
        changes.update({name: there.get(name) for name in STYLE if there.get(name) != here.get(name)})
    return changes


def canonical(html, design, *, names=None, record=False):
    """The design as this copy shows it: what the copy keeps goes back to what `design` has there."""
    names = names or {"data-vid": {}, "id": {}}
    html = renamed(html, {v: k for k, v in names["data-vid"].items()}, {v: k for k, v in names["id"].items()})
    common = {}
    if design:
        tags = parsed(design).tags
        scopes = _scopes(tags)
        for tag in tags:
            attrs = attributes(tag)
            if attrs.get(SLOT):
                common.setdefault((scopes[tag.start], attrs[SLOT]), (tag, attrs))
    edits, until, nested = [], 0, 0
    tags = parsed(html).tags
    scopes = _scopes(tags)
    for index, tag in enumerate(tags):
        if index and dict(tag.attrs).get(PIECE):
            nested += 1
        if tag.start < until:
            continue
        attrs = attributes(tag)
        changes = {}
        if not index:
            changes.update({name: None for name in (PIECE, COPY, RECORD, WAS) if name in attrs})
        elif PIECE in attrs and attrs.get(COPY) and attrs[COPY] != f"n{nested}":
            changes[COPY] = f"n{nested}"
        if attrs.get("aria-current") == "page":
            changes["aria-current"] = None
        where = scopes[tag.start], attrs.get(SLOT)
        kinds = _kept(attrs, scopes[tag.start], record)
        if kinds and where in common:
            original, there = common[where]
            changes.update(_taken(tag.name, attrs, there, kinds))
            span, source = inner_span(html, tag), inner_span(design, original)
            if "content" in kinds and span and source:
                edits.append((*span, design[source[0]:source[1]]))
                until = span[1]
        if OWN in attrs and not (scopes[tag.start] and where in common and OWN in common[where][1]):
            changes[OWN] = None
        if record and GO in attrs and not scopes[tag.start]:
            there = next((attributes(item) for item in parsed(design).tags if attributes(item).get(GO) == attrs[GO]), None) if design else None
            changes["href"] = (there or {}).get("href", "#")
        changes = {name: value for name, value in changes.items() if not (value is None and name not in attrs)}
        if changes:
            edits.append((tag.start, tag.start + len(tag.raw), retag(tag.raw, changes)))
    return splice(html, edits)


# ------------------------------------------------------------------------------------------------ writing a copy

def write(design, *, piece, copy="", record="", own=None, names=None, taken=frozenset(), page=None, crowded=False, go=None):
    """The design as a copy: under its own names, with what it keeps in place and the link to the open page marked.

    `taken` are the ids already in the page, `page` the address of the page and `go` the address of the record."""
    own = own or {}
    names = names or {"data-vid": {}, "id": {}}
    suffix = record.rsplit("/", 1)[-1] or copy
    vids, ids = dict(names["data-vid"]), dict(names["id"])
    for tag in parsed(design).tags:
        attrs = attributes(tag)
        if attrs.get("data-vid"):
            vids.setdefault(attrs["data-vid"], f"{attrs['data-vid']}-{suffix}")
        if attrs.get("id") and attrs["id"] not in ids:
            ids[attrs["id"]] = f"{attrs['id']}-{suffix}" if crowded or attrs["id"] in taken else attrs["id"]
    html = renamed(design, vids, ids)
    edits, until, nested = [], 0, 0
    tags = parsed(html).tags
    scopes = _scopes(tags)
    for index, tag in enumerate(tags):
        if index and dict(tag.attrs).get(PIECE):
            nested += 1
        if tag.start < until:
            continue
        attrs = attributes(tag)
        changes = {}
        if index and PIECE in attrs and attrs.get(COPY):
            changes[COPY] = f"{suffix}.n{nested}"
        where = scopes[tag.start], attrs.get(SLOT)
        kept = own.get(where) if attrs.get(SLOT) else None
        if kept:
            changes.update(_taken(tag.name, attrs, kept.attrs, kept.kinds))
            marked = " ".join(kind for kind in KINDS if kind in kept.kinds and not (record and kind == "content" and not where[0]))
            if marked:
                changes[OWN] = marked
            span = inner_span(html, tag)
            if "content" in kept.kinds and span and kept.inner is not None:
                edits.append((*span, kept.inner))
                until = span[1]
        if record and go and attrs.get(GO) and not scopes[tag.start]:
            changes["href"] = go
        if tag.name == "a" and page is not None:
            href = changes.get("href", attrs.get("href"))
            here = path_of(href) == page and "#" not in (href or "")
            if here != (attrs.get("aria-current") == "page"):
                changes["aria-current"] = "page" if here else None
        if not index:
            changes[PIECE] = piece
            if record:
                changes[RECORD] = record
            if copy:
                changes[COPY] = copy
        changes = {name: value for name, value in changes.items() if not (value is None and name not in attrs)}
        if changes:
            edits.append((tag.start, tag.start + len(tag.raw), _marked(retag(tag.raw, {
                name: value for name, value in changes.items() if name not in (PIECE, COPY, RECORD) or index}),
                {name: changes[name] for name in (PIECE, COPY, RECORD) if name in changes} if not index else {})))
    return splice(html, edits)


def _marked(opening, marks):
    """The marks of a copy, first in its opening tag and in a fixed order."""
    if not marks:
        return opening
    at = re.match(r"<[^\t\n\f\r />]+", opening).end()
    return opening[:at] + "".join(f' {name}="{value}"' for name, value in marks.items()) + opening[at:]


def ids_around(source, start, end):
    return frozenset(value for tag in parsed(source).tags if not start <= tag.start < end
                     for name, value in tag.attrs if name == "id" and value)


# ------------------------------------------------------------------------------------------------ keeping copies together

def _merged(base, one, two):
    """Two changes of the same design made in one save. Where both touch the same words, the second stays."""
    parts = [re.findall(r"<[^>]*>|[^<\s]+|\s+", text) for text in (base, one, two)]
    changes = []
    for index, other in enumerate(parts[1:]):
        for code, a, b, c, d in SequenceMatcher(None, parts[0], other, autojunk=False).get_opcodes():
            if code != "equal":
                changes.append((a, b, index, "".join(other[c:d])))
    kept = []
    for change in sorted(changes, key=lambda item: -item[2]):
        a, b = change[:2]
        if all(b < x or a > y or (b == x and a < b and x < y) or (a == y and a < b and x < y) for x, y, *_ in kept):
            kept.append(change)
    out, cursor = [], 0
    for a, b, _, text in sorted(kept):
        out.extend(parts[0][cursor:a])
        out.append(text)
        cursor = b
    out.extend(parts[0][cursor:])
    return "".join(out)


def in_order(files):
    """The pieces, those that others contain first."""
    contains = {key: {copy.piece for copy in _copies_in(path(key), files[path(key)])} if PIECE in files[path(key)] else set()
                for key in keys(files)}
    order, state = [], {}

    def visit(key):
        if key in state or key not in contains:
            return
        state[key] = True
        for inner in sorted(contains[key]):
            visit(inner)
        order.append(key)
    for key in contains:
        visit(key)
    return order


def fresh_copies(files, known):
    """Two copies with one name (a duplicate, a pasted piece, a page made from another) get one each.

    The copy that was already there keeps its name. `known` holds (file, piece, copy) of those."""
    places = {}
    for name in sorted(files):
        source = files[name]
        if name.endswith(".html") and PIECE in source:
            for copy in _copies_in(name, source):
                if not copy.nested and not copy.record:
                    places.setdefault((copy.piece, copy.copy), []).append(copy)
    edits = {}
    for (piece, called), found in places.items():
        keeper = next((copy for copy in found if (copy.file, piece, called) in known), found[0]) if called else None
        for copy in found:
            if copy is not keeper:
                tag = root(copy.html)
                edits.setdefault(copy.file, []).append((copy.start, copy.start + len(tag.raw), retag(tag.raw, {COPY: new_copy()})))
    return {name: splice(files[name], spans) for name, spans in edits.items()}


def spread(previous, files, *, free=frozenset()):
    """`files` with every linked piece the same in all its copies, apart from what each one keeps.

    `previous` is the last saved source: a copy that differs from it is where the person or the agent worked."""
    if not any(name.startswith(FOLDER) for name in files):
        return files
    touched = [name for name in files if name.endswith(".html") and files[name] != previous.get(name)]
    if not any(PIECE in files[name] or name.startswith(FOLDER) or PIECE in (previous.get(name) or "") for name in touched):
        return files
    files = dict(files)
    before = {copy.identity: copy for copy in copies(previous, names=[name for name in touched if name in previous])}
    known = {(copy.file, copy.piece, copy.copy) for copy in before.values()}
    known |= {(copy.file, copy.piece, copy.copy) for copy in copies(files, names=set(files) - set(touched))}
    files.update(fresh_copies(files, known))
    started = {copy.identity: copy.html for copy in copies(files, names=touched)}
    worked = {identity for identity, html in started.items() if identity in before and before[identity].html != html}
    arrived = {identity for identity in started if identity not in before}
    edited = {key for key in keys(files) if path(key) in previous and files[path(key)] != previous[path(key)]}
    created = {key for key in keys(files) if path(key) not in previous}
    for key in in_order(files):
        where = path(key)
        design = files[where]
        reference = design              # what the untouched copies still look like
        own_reference = {}
        if key in edited:
            # Changed by hand in its own file: the copies follow it.
            reference = previous[where]
        elif key not in created:
            drivers = [copy for copy in copies(files, key, names=touched) if copy.identity in worked]
            changes = []
            for copy in drivers:
                old = before[copy.identity]
                names = identities(old.html, design, bool(copy.record))
                if copy.nested:
                    names = _wider(names, identities(copy.html, design, bool(copy.record)))
                candidate = canonical(copy.html, design, names=names, record=bool(copy.record))
                own_reference[copy.identity] = candidate
                if candidate != design and candidate not in changes:
                    changes.append(candidate)
            for candidate in changes:
                design = candidate if design == reference else _merged(reference, design, candidate)
        moved = design != files[where] or key in edited
        files[where] = design
        wanted = copies(files, key) if moved or key in created else [
            copy for copy in copies(files, key, names=touched) if copy.identity in worked or copy.identity in arrived]
        by_file = {}
        for copy in wanted:
            if copy.file == where:
                continue
            by_file.setdefault(copy.file, []).append(copy)
        for name, group in by_file.items():
            source, edits = files[name], []
            crowded = len(group) > 1
            page = route_of(name) if name.startswith("pages/") else None
            for copy in group:
                record = bool(copy.record)
                shown = own_reference.get(copy.identity, reference)
                names = identities(copy.html, shown, record)
                own = owned(copy.html, record)
                if copy.identity in arrived and key in free and not record:
                    own = {**everything(copy.html), **own}
                html = write(design, piece=key, copy=copy.copy, record=copy.record, own=own, names=names,
                             taken=ids_around(source, copy.start, copy.end), page=page, crowded=crowded and record,
                             go=_go_of(copy.html))
                if html != copy.html:
                    edits.append((copy.start, copy.end, html))
            if edits:
                files[name] = splice(source, edits)
    return files


def _wider(names, more):
    return {space: {**more[space], **names[space]} for space in names}


def _go_of(html):
    return next((attributes(tag).get("href") for tag in parsed(html).tags if attributes(tag).get(GO)), None)


# ------------------------------------------------------------------------------------------------ slots

_PRICE = re.compile(r"^\W*(?:desde\s+|from\s+)?(?:[€$£]\s*)?\d[\d.,\s]*(?:€|\$|£|eur(?:os)?|usd)?\W*$", re.I)


def leaves(html):
    """The elements a person fills in: a heading, a paragraph, a button, a picture."""
    tags = parsed(html).tags
    found, until = [], 0
    for index, tag in enumerate(tags):
        if tag.start < until or tag.name in {"script", "style", "template"}:
            continue
        if tag.name in {"svg"}:
            until = end_of(tag)
            continue
        if tag.name in {"img", "video", "iframe"}:
            found.append(tag)
            until = end_of(tag)
            continue
        span = inner_span(html, tag)
        if not span or tag.name in {"select", "textarea", "table", "ul", "ol", "dl"}:
            continue
        inside = [item for item in tags[index + 1:] if item.start < span[1]]
        if any(item.name not in _INLINE for item in inside):
            continue
        # Several controls side by side are filled in one by one.
        if tag.name not in {"p", "h1", "h2", "h3", "h4", "h5", "h6", "a", "button", "li"} and sum(
                item.parent == (tag.name, tag.start) for item in inside) > 1 and not html[span[0]:inside[0].start].strip():
            continue
        if not re.sub(r"<[^>]*>|\s|&nbsp;", "", html[span[0]:span[1]]):
            continue
        found.append(tag)
        until = tag.end
    return found


def slot_name(html, tag, taken, lang="es"):
    from .markup import plain, unique

    es = lang != "en"
    span = inner_span(html, tag)
    text = plain(html[span[0]:span[1]]) if span else ""
    if tag.name in {"img", "video", "iframe"}:
        base = "foto" if es else "photo"
    elif re.fullmatch(r"h[1-6]", tag.name):
        base = "titulo" if es else "title"
    elif text and any(c.isdigit() for c in text) and _PRICE.match(text) and re.search(r"[€$£]|eur|,\d\d\b|\.\d\d\b", text, re.I):
        base = "precio" if es else "price"
    elif tag.name in {"a", "button"}:
        base = "boton" if es else "button"
    else:
        base = "texto" if es else "text"
    return unique(base, taken)


def with_slots(html, *, only=None, lang="es"):
    """The markup with a named slot on each leaf (or on the elements that start at `only`)."""
    taken = {attributes(tag)[SLOT] for tag in parsed(html).tags if attributes(tag).get(SLOT)}
    chosen = [tag for tag in parsed(html).tags if tag.start in only] if only is not None else leaves(html)
    edits = []
    for tag in chosen:
        if attributes(tag).get(SLOT):
            continue
        name = slot_name(html, tag, taken, lang)
        taken.add(name)
        edits.append((tag.start, tag.start + len(tag.raw), retag(tag.raw, {SLOT: name})))
    return splice(html, edits)


def everything(html):
    """A copy that keeps the content of all its slots."""
    tags = parsed(html).tags
    scopes = _scopes(tags)
    found = {}
    for tag in tags:
        attrs = attributes(tag)
        if attrs.get(SLOT) and not scopes[tag.start]:
            span = inner_span(html, tag)
            found["", attrs[SLOT]] = Own({"content"}, html[span[0]:span[1]] if span else None, attrs)
    return found


# ------------------------------------------------------------------------------------------------ linking what already exists

def _shape(html):
    return [tag.name for tag, _ in _walk(html, held=())]


def alike(one, two):
    """How much two elements have in common in their structure, from 0 to 1."""
    a, b = _shape(one), _shape(two)
    if not a or not b or a[0] != b[0]:
        return 0.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def adopt(html, design, *, lang="es"):
    """Turn an element that was made apart into a copy of `design`: returns (own, design), or None when they do not match.

    What reads differently becomes this copy's own content; the look is the one of the design."""
    mine, common = list(_walk(html, held=())), list(_walk(design, held=()))
    if [tag.name for tag, _ in mine] != [tag.name for tag, _ in common]:
        return None
    pairs = {there.start: here for (here, _), (there, _) in zip(mine, common)}
    different = []
    for tag in leaves(design):
        other = pairs.get(tag.start)
        if other is None:
            return None
        a, b = inner_span(html, other), inner_span(design, tag)
        theirs, ours = attributes(tag), attributes(other)
        same = (not a or not b or _bare(html[a[0]:a[1]]) == _bare(design[b[0]:b[1]])) and all(
            theirs.get(name) == ours.get(name) for name in CONTENT.get(tag.name, ()))
        if not same:
            different.append((tag.start, other))
    if not different:
        return {}, design
    named = with_slots(design, only={start for start, _ in different}, lang=lang)
    starts = [tag for tag, _ in _walk(design, held=())]
    slots = {old.start: attributes(new).get(SLOT) for old, (new, _) in zip(starts, _walk(named, held=()))}
    own = {}
    for start, other in different:
        span = inner_span(html, other)
        own["", slots[start]] = Own({"content"}, html[span[0]:span[1]] if span else None, attributes(other))
    return own, named


def _bare(fragment):
    return re.sub(r'\s*(?:data-vid|data-vsrc|aria-current|id)="[^"]*"|\s+', " ", fragment).strip()


def released(html):
    """A copy as an ordinary element: no marks of its own, and what it was, to link it again."""
    tags = parsed(html).tags
    scopes = _scopes(tags)
    edits = []
    for index, tag in enumerate(tags):
        attrs = attributes(tag)
        if scopes[tag.start]:
            continue
        changes = {name: None for name in ((PIECE, COPY, RECORD, SLOT, OWN, GO) if not index else (SLOT, OWN, GO)) if name in attrs}
        if not index and attrs.get(PIECE):
            changes[WAS] = attrs[PIECE]
        if changes:
            edits.append((tag.start, tag.start + len(tag.raw), retag(tag.raw, changes)))
    return splice(html, edits)

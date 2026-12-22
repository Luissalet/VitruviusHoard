"""Collections: the products, posts or people of a site, kept in ``content/<key>.json`` and shown by linked pieces.

Two places show a record, and both are ordinary source: a card inside a list (``data-list`` on the container) and the page of
the record (``pages/<folder>/<id>.html``). :func:`absorb` takes what was typed on a card or a page to the record and
:func:`refresh` writes the lists and the pages again from the records."""

from __future__ import annotations

import json
import re
from functools import lru_cache

from . import linked, values
from .linked import GO, PIECE, RECORD, SLOT, Own
from .markup import attributes, children, end_of, inner_span, parsed, plain, retag, route_of, slug, splice, unique, words

FOLDER = "content/"
LIST, LIST_PIECE, SHOW, SORT, ONLY, SKIP = (
    "data-list", "data-list-piece", "data-list-show", "data-list-sort", "data-list-only", "data-list-skip")
MAX_PAGES = 500
EMPTY_IMAGE = ("data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 4 3%27%3E"
               "%3Crect width=%274%27 height=%273%27 fill=%27%23d9dde0%27/%3E%3C/svg%3E")


def path(key):
    return f"{FOLDER}{key}.json"


@lru_cache(maxsize=256)
def _is_collection(source):
    """Fields with a name and records with an id. Any other JSON in this folder belongs to the project and is left as it is."""
    try:
        found = json.loads(source)
    except ValueError:
        return False
    return (isinstance(found, dict) and ("fields" in found or "records" in found)
            and all(isinstance(rows, list) and all(isinstance(row, dict) and row.get(must) for row in rows)
                    for rows, must in ((found.get("fields", []), "name"), (found.get("records", []), "id"))))


def keys(files):
    return sorted(name.removeprefix(FOLDER).removesuffix(".json") for name, source in files.items()
                  if name.startswith(FOLDER) and name.endswith(".json") and _is_collection(source))


def _still_collections(previous, files):
    """A collection written by hand that stops being one is said now: its lists would stay as they were without a word."""
    for name, source in files.items():
        if name.startswith(FOLDER) and name.endswith(".json") and source != previous.get(name) \
                and _is_collection(previous.get(name) or "") and not _is_collection(source):
            load(files, name.removeprefix(FOLDER).removesuffix(".json"))
            raise ValueError(f"Revisa {name}: cada campo lleva name y cada ficha lleva id / "
                             f"Check {name}: every field has a name and every record an id")


def load(files, key):
    source = files.get(path(key))
    if source is None:
        raise LookupError("Esta colección ya no existe / This collection no longer exists")
    try:
        found = json.loads(source)
    except ValueError as error:
        raise ValueError(f"Revisa {path(key)}: no es JSON válido / Check {path(key)}: it is not valid JSON") from error
    if not isinstance(found, dict):
        raise LookupError(f"{path(key)} no es una colección / {path(key)} is not a collection")
    found.setdefault("fields", [])
    found.setdefault("records", [])
    return found


def dump(collection):
    return json.dumps(collection, ensure_ascii=False, indent=2) + "\n"


def field_of(collection, name):
    return next((field for field in collection["fields"] if field["name"] == name), None)


def title_field(collection):
    chosen = collection.get("title")
    if chosen and field_of(collection, chosen):
        return chosen
    return next((field["name"] for field in collection["fields"] if field.get("type", "text") == "text"),
                collection["fields"][0]["name"] if collection["fields"] else "id")


def image_field(collection):
    return next((field["name"] for field in collection["fields"] if field.get("type") == "image"), None)


def title(collection, record):
    return str(record.get(title_field(collection)) or record["id"])


def address(key, collection, record):
    detail = collection.get("detail")
    return f"/{detail['folder']}/{record['id']}" if detail else None


def new_id(collection, record):
    return unique(slug(title(collection, {"id": "", **record}), "ficha"), {row["id"] for row in collection["records"]})


# ------------------------------------------------------------------------------------------------ records on the page

def _core(html, tag):
    """The innermost element that holds the words: a price written as <p><strong>12 €</strong></p> keeps its strong."""
    tags = parsed(html).tags
    while True:
        span = inner_span(html, tag)
        inside = children(tags, tag)
        if len(inside) != 1 or not span:
            return span
        only = inside[0]
        around = html[span[0]:only.start] + html[end_of(only):span[1]]
        if around.strip() or only.name in {"br", "img", "svg", "input"} or only.end is None:
            return span
        tag = only


def own_content(design, collection, record, lang="es"):
    """What a copy of the design shows for a record."""
    found = {}
    scopes = linked._scopes(parsed(design).tags)
    for tag in parsed(design).tags:
        attrs = attributes(tag)
        name = attrs.get(SLOT)
        if not name or scopes[tag.start]:
            continue
        field = field_of(collection, name)
        if field is None:
            continue
        value = record.get(name)
        there = {key: value_ for key, value_ in attrs.items() if key != "hidden"}
        span = inner_span(design, tag)
        text = values.shown(value, field, lang)
        inner = design[span[0]:span[1]] if span else None
        if tag.name in {"img", "video", "iframe"}:
            there["src"] = str(value or "") or EMPTY_IMAGE
            for loose in ("srcset", "sizes"):
                there.pop(loose, None)
            if tag.name == "img":
                there["alt"] = str(record.get(f"{name}_alt") or (title(collection, record) if value else ""))
        else:
            if tag.name == "a" and field.get("type") == "link":
                there["href"] = str(value or "#")
                if not _LINKLIKE.match(plain(inner or "")):
                    text = None                     # «Ver la ficha técnica» stays; an address shown as text changes
            if text is not None and span:
                core = _core(design, tag) or span
                inner = design[span[0]:core[0]] + _markup(text, field, tag.name) + design[core[1]:span[1]]
            if not str(value if value is not None else "").strip():
                there["hidden"] = ""
        found["", name] = Own({"content"}, inner, there)
    return found


_LINKLIKE = re.compile(r"^(?:https?://|www\.|mailto:)\S*$", re.I)


def _markup(text, field, tag):
    if field.get("type") == "long" and tag in {"div", "section", "article"}:
        return "".join(f"<p>{words(part).replace(chr(10), '<br>')}</p>" for part in re.split(r"\n\s*\n", text) if part.strip())
    return "<br>".join(words(line) for line in text.split("\n"))


def _said(html):
    """{slot: what it shows} in a copy, to see what somebody changed."""
    found = {}
    scopes = linked._scopes(parsed(html).tags)
    for tag in parsed(html).tags:
        attrs = attributes(tag)
        if not attrs.get(SLOT) or scopes[tag.start]:
            continue
        span = inner_span(html, tag)
        found[attrs[SLOT]] = (tag.name, attrs.get("src") if span is None or tag.name in {"video", "iframe"} else attrs.get("href"),
                              attrs.get("alt"), plain(html[span[0]:span[1]]) if span else "")
    return found


def lists(source):
    """The containers of a page that show a collection: (tag, attributes, the cards inside)."""
    if LIST not in source:
        return []
    tags = parsed(source).tags
    found = []
    for tag in tags:
        attrs = attributes(tag)
        if not attrs.get(LIST) or tag.end is None:
            continue
        cards = [item for item in tags if tag.start < item.start < tag.end
                 and (dict(item.attrs).get(RECORD) or "").startswith(attrs[LIST] + "/") and dict(item.attrs).get(PIECE)]
        found.append((tag, attrs, cards))
    return found


def _record_of(tag):
    return dict(tag.attrs)[RECORD].split("/", 1)[1]


def chosen(collection, attrs):
    """The records a list shows, in its order."""
    rows = list(collection["records"])
    skipped = set((attrs.get(SKIP) or "").split())
    rows = [row for row in rows if row["id"] not in skipped]
    only = attrs.get(ONLY) or ""
    if ":" in only:
        name, wanted = (part.strip() for part in only.split(":", 1))
        rows = [row for row in rows if str(row.get(name, "")).strip().casefold() == wanted.casefold()]
    order = attrs.get(SORT) or ""
    if order:
        name = order.lstrip("-")
        field = field_of(collection, name) or {}

        def rank(row):
            value = row.get(name)
            measure = values.number(value) if field.get("type") in {"price", "number"} else None
            return (value in (None, ""), measure if measure is not None else 0, "" if measure is not None else str(value or "").casefold())
        rows.sort(key=rank, reverse=order.startswith("-"))
    shown = attrs.get(SHOW) or ""
    return rows[:int(shown)] if shown.isdigit() and int(shown) else rows


def absorb(previous, files, lang="es", keep=None):
    """Take to the records what was typed on their cards and pages, and read what was done to the lists.

    `keep` stores an embedded picture and returns its address."""
    _still_collections(previous, files)
    known = keys(files)
    if not known:
        return files
    touched = [name for name in files if name.startswith("pages/") and name.endswith(".html")
               and files[name] != previous.get(name) and name in previous
               and (RECORD in files[name] or LIST in files[name])]
    if not touched:
        return files
    files = dict(files)
    loaded = {}

    def collection_of(key):
        if key in known and key not in loaded:
            loaded[key] = load(files, key)
        return loaded.get(key)
    for name in touched:
        before = {copy.identity: copy.html for copy in linked.copies(previous, names=[name]) if copy.record}
        for copy in linked.copies(files, names=[name]):
            if not copy.record or before.get(copy.identity) in (None, copy.html):
                continue
            key, identifier = copy.entry
            collection = collection_of(key)
            record = next((row for row in collection["records"] if row["id"] == identifier), None) if collection else None
            if record is not None:
                _take(collection, record, _said(before[copy.identity]), _said(copy.html), lang, keep)
        _rearranged(name, previous, files, collection_of)
    for key, collection in loaded.items():
        text = dump(collection)
        if json.loads(files[path(key)]) != json.loads(text):
            files[path(key)] = text
    return files


def _take(collection, record, was, now, lang, keep):
    for slot, (tag, link, alt, text) in now.items():
        field = field_of(collection, slot)
        if field is None or slot not in was or was[slot] == now[slot]:
            continue
        if tag in {"img", "video", "iframe"}:
            if link != was[slot][1]:
                record[slot] = keep(link, record["id"]) if keep and (link or "").startswith("data:image/") else "" if link == EMPTY_IMAGE else link
            if alt != was[slot][2]:
                record[f"{slot}_alt"] = alt or ""
        elif field.get("type") == "link" and link != was[slot][1]:
            record[slot] = link or ""
        elif text != was[slot][3] and field.get("type") != "link":
            record[slot] = values.read(text, field, lang)


def _rearranged(name, previous, files, collection_of):
    """A card taken out of a list, duplicated in it or dragged to another place."""
    old = lists(previous[name])
    edits = []
    source = files[name]
    for index, (tag, attrs, cards) in enumerate(lists(source)):
        collection = collection_of(attrs[LIST])
        if collection is None or index >= len(old) or old[index][1].get(LIST) != attrs[LIST]:
            continue
        was, now = [_record_of(card) for card in old[index][2]], [_record_of(card) for card in cards]
        if was == now:
            continue
        by_id = {row["id"]: row for row in collection["records"]}
        seen = set()
        for card, identifier in zip(cards, now):
            if identifier in seen and identifier in by_id:
                copy = {**by_id[identifier]}
                copy["id"] = new_id(collection, copy)
                collection["records"].insert(collection["records"].index(by_id[identifier]) + 1, copy)
            seen.add(identifier)
        gone = [identifier for identifier in was if identifier not in seen and identifier in by_id]
        if gone:
            skipped = [*(attrs.get(SKIP) or "").split(), *gone]
            edits.append((tag.start, tag.start + len(tag.raw), retag(tag.raw, {SKIP: " ".join(dict.fromkeys(skipped))})))
        order = list(dict.fromkeys(identifier for identifier in now if identifier in by_id))
        if not gone and not attrs.get(SORT) and order != [identifier for identifier in was if identifier in order]:
            places = sorted(collection["records"].index(by_id[identifier]) for identifier in order)
            for place, identifier in zip(places, order):
                collection["records"][place] = by_id[identifier]
    if edits:
        files[name] = splice(source, edits)


# ------------------------------------------------------------------------------------------------ writing lists and pages

def refresh(previous, files, lang="es"):
    """The lists and the pages of every collection that changed, or of the pages that were touched."""
    known = keys(files)
    if not known:
        return files
    result = dict(files)
    for key in known:
        moved = files[path(key)] != previous.get(path(key))
        names = [name for name in files if name.endswith(".html") and LIST in files[name]
                 and (moved or files[name] != previous.get(name))]
        if not moved and not names:
            continue
        collection = load(files, key)
        for name in names:
            result[name] = _with_lists(name, result, key, collection, lang)
        if moved:
            _pages(result, key, collection, lang)
    if any(result.get(name) != source for name, source in files.items()) or len(result) != len(files):
        return result
    return files


def _with_lists(name, files, key, collection, lang):
    source = files[name]
    page = route_of(name) if name.startswith("pages/") else None
    edits = []
    for tag, attrs, cards in lists(source):
        if attrs[LIST] != key:
            continue
        design = files.get(linked.path(attrs.get(LIST_PIECE) or ""))
        if design is None:
            continue
        there = {_record_of(card): source[card.start:end_of(card)] for card in reversed(cards)}
        written = [_card(design, attrs[LIST_PIECE], key, collection, record, there.get(record["id"]), page, lang)
                   for record in chosen(collection, attrs)]
        if cards:
            start, end = cards[0].start, end_of(cards[-1])
            between = source[end_of(cards[0]):cards[1].start] if len(cards) > 1 else "\n"
            between = between if not between.strip() else "\n"
        else:
            start = end = inner_span(source, tag)[1]
            between = "\n"
        text = between.join(written)
        if text != source[start:end]:
            edits.append((start, end, text))
    return splice(source, edits) if edits else source


def _card(design, piece, key, collection, record, existing, page, lang):
    names = linked.identities(existing, design, True) if existing else None
    return linked.write(design, piece=piece, record=f"{key}/{record['id']}", own=own_content(design, collection, record, lang),
                        names=names, page=page, crowded=True, go=address(key, collection, record))


def pages_of(files, key):
    """{record id: page file} of the pages this collection has made."""
    found = {}
    for name in files:
        if not name.startswith("pages/") or name.count("/") < 2 or f'{RECORD}="{key}/' not in files[name]:
            continue
        first = next((copy for copy in linked.copies(files, names=[name]) if copy.record), None)
        if first and not first.nested and first.record == f"{key}/{name.rsplit('/', 1)[1].removesuffix('.html')}":
            found[first.entry[1]] = name
    return found


def _pages(files, key, collection, lang):
    detail = collection.get("detail")
    made = pages_of(files, key)
    if not detail:
        for name in made.values():
            files.pop(name, None)
        return
    design = files.get(linked.path(detail["piece"]))
    if design is None:
        return
    if len(collection["records"]) > MAX_PAGES:
        raise ValueError(f"Cada ficha es una página y el máximo es {MAX_PAGES}. Quita filas o apaga las páginas de detalle / "
                         f"Each record is a page and the limit is {MAX_PAGES}. Remove rows or turn detail pages off")
    wanted = {}
    for record in collection["records"]:
        name = f"pages/{detail['folder']}/{record['id']}.html"
        wanted[record["id"]] = name
        source = files.get(made.get(record["id"], name)) or ""
        copy = next((item for item in linked.copies({name: source}, detail["piece"], names=[name])
                     if item.record == f"{key}/{record['id']}"), None)
        html = linked.write(design, piece=detail["piece"], record=f"{key}/{record['id']}",
                            own=own_content(design, collection, record, lang),
                            names=linked.identities(copy.html, design, True) if copy else None,
                            taken=linked.ids_around(source, copy.start, copy.end) if copy else frozenset(), page=route_of(name))
        files[name] = splice(source, [(copy.start, copy.end, html)]) if copy else html + "\n"
    for record, name in made.items():
        if wanted.get(record) != name:
            files.pop(name, None)


# ------------------------------------------------------------------------------------------------ tables

def field_name(label, taken):
    name = slug(label, "campo").replace("-", "_")
    return unique(name if not name[0].isdigit() else "c_" + name, {*taken, "id"})


def from_table(columns, rows, *, name, source=None):
    """A collection from a table: a field for each column and a record for each row."""
    fields = []
    for index, label in enumerate(columns):
        label = str(label or "").strip()
        cells = [row[index] if index < len(row) else "" for row in rows]
        if not label and not any(str(cell or "").strip() for cell in cells):
            continue
        fields.append({"name": field_name(label or f"campo {index + 1}", {field["name"] for field in fields}),
                       "label": label or f"Columna {index + 1}", "type": values.guess(label, cells), "column": label, "_at": index})
    if not fields:
        raise ValueError("La tabla no tiene columnas con datos / The table has no columns with data")
    collection = {"name": name, "fields": [{k: v for k, v in field.items() if k != "_at"} for field in fields], "records": []}
    named = next((field for field in fields if field["type"] == "text" and re.search(
        r"nombre|t[ií]tulo|producto|name|title|product", field["label"], re.I)), None)
    collection["title"] = named["name"] if named else title_field(collection)
    if source:
        collection["source"] = source
    for row in rows:
        record = {field["name"]: values.stored(row[field["_at"]] if field["_at"] < len(row) else "", field["type"]) for field in fields}
        if any(value not in ("", None) for value in record.values()):
            collection["records"].append({"id": new_id(collection, record), **record})
    return collection


def brought(collection, columns, rows):
    """The same collection with the rows a table has now. What was written here in columns of its own stays.

    Rows are matched by the title. Returns (collection, {added, changed, removed})."""
    title_name = title_field(collection)
    by_label = {str(label or "").strip().casefold(): index for index, label in enumerate(columns)}
    fields = [(field, by_label.get(str(field.get("column") or field["label"]).strip().casefold())) for field in collection["fields"]]
    if next((at for field, at in fields if field["name"] == title_name), None) is None:
        label = (field_of(collection, title_name) or {}).get("label", title_name)
        raise ValueError(f"La tabla ya no tiene la columna «{label}» / The table no longer has the column “{label}”")
    old = {}
    for record in collection["records"]:
        old.setdefault(str(record.get(title_name) or "").strip().casefold(), []).append(record)
    result, report = [], {"added": [], "changed": [], "removed": []}
    fresh = {**collection, "records": result}
    for row in rows:
        values_ = {field["name"]: values.stored(row[at] if at < len(row) else "", field.get("type", "text")) for field, at in fields if at is not None}
        if not any(value not in ("", None) for value in values_.values()):
            continue
        same = old.get(str(values_.get(title_name) or "").strip().casefold())
        if same:
            record = same.pop(0)
            merged = {**record, **values_}
            if merged != record:
                report["changed"].append(record["id"])
            result.append(merged)
        else:
            taken = {"records": [*collection["records"], *result]}
            record = {"id": new_id({**collection, **taken}, values_), **values_}
            report["added"].append(record["id"])
            result.append(record)
    report["removed"] = [record["id"] for rest in old.values() for record in rest]
    known = {str(field.get("column") or field["label"]).strip().casefold() for field in collection["fields"]}
    fresh["fields"] = list(collection["fields"])
    for label, index in by_label.items():
        cells = [row[index] if index < len(row) else "" for row in rows]
        if label and label not in known and any(str(cell or "").strip() for cell in cells):
            text = str(columns[index]).strip()
            field = {"name": field_name(text, {item["name"] for item in fresh["fields"]}), "label": text,
                     "type": values.guess(text, cells), "column": text}
            fresh["fields"].append(field)
            for record, row in zip(result, [r for r in rows if any(str(c or "").strip() for c in r)]):
                record[field["name"]] = values.stored(row[index] if index < len(row) else "", field["type"])
    return fresh, report


# ------------------------------------------------------------------------------------------------ a design for a collection

def matched(design, collection):
    """Which field each slot of a card most likely shows: {slot: field name, or "go" for the link to the page}."""
    left = {field["name"]: field for field in collection["fields"]}
    chosen_, tags = {}, []
    for tag in parsed(design).tags:
        attrs = attributes(tag)
        if attrs.get(SLOT) in left:
            chosen_[attrs[SLOT]] = attrs[SLOT]
            left.pop(attrs[SLOT])
        elif attrs.get(SLOT):
            tags.append((tag, attrs[SLOT]))

    def take(slot, *kinds, name=None):
        found = name if name in left else next((field for kind in kinds for field, row in left.items()
                                                if row.get("type", "text") == kind), None)
        if found:
            chosen_[slot] = found
            left.pop(found)
        return bool(found)
    title_name = title_field(collection)
    rest = []
    for tag, slot in tags:
        if tag.name in {"img", "video", "iframe"}:
            take(slot, "image")
        elif re.fullmatch(r"h[1-6]", tag.name) and title_name in left:
            take(slot, name=title_name)
        elif re.match(r"precio|price", slot):
            take(slot, "price", "number")
        else:
            rest.append((tag, slot))
    if title_name in left and rest:
        first = next(((tag, slot) for tag, slot in rest if tag.name != "a"), rest[0])
        take(first[1], name=title_name)
        rest.remove(first)
    for tag, slot in rest:
        span = inner_span(design, tag)
        text = plain(design[span[0]:span[1]]) if span else ""
        if tag.name in {"a", "button"}:
            chosen_[slot] = "go"
        elif len(text) > 60:
            take(slot, "long", "text")
        else:
            take(slot, "text", "price", "date", "number", "yesno", "long")
    return chosen_


def bound(design, choice):
    """The design with each slot named after its field. A slot without one shows the same in every card."""
    edits = []
    scopes = linked._scopes(parsed(design).tags)
    for tag in parsed(design).tags:
        attrs = attributes(tag)
        slot = attrs.get(SLOT)
        if not slot or scopes[tag.start]:
            continue
        field = choice.get(slot)
        changes = {SLOT: None if field in (None, "", "go") else field, linked.OWN: None}
        if tag.name == "a":
            changes[GO] = "ficha" if field == "go" else None
        changes = {name: value for name, value in changes.items() if value is not None or name in attrs}
        if changes:
            edits.append((tag.start, tag.start + len(tag.raw), retag(tag.raw, changes)))
    return splice(design, edits)

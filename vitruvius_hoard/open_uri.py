"""Open by URI: from a central-memory URI back to the local item it names (read only).

The memory's importer names the items of the design library and of the API docs (Babel) after a SHA-256 of their
identity, never after their local row id (``hoard://vitruvius/<kind>/<sha256 of the identity>``, see
`mopple_shadow.item_uri`). Those names cannot be reversed, so a URI is resolved by computing the same name for every
local candidate and looking it up in a map that is cached for a while and rebuilt on a miss. Nothing here writes to the
database or asks the memory.

Design (identities exactly as the importer builds them):

* ``source``: ``[source id]``
* ``document``: ``[source id, path, n-th document with that path in id order]`` (documents of a known source only); a
  passage locator ``section:<ordinal>:<n-th chunk with that ordinal and heading>:<heading>`` names one chunk
* ``style``: ``[source id, slug, n]``; ``palette``: ``[source id, product type, name, n]``; ``font-pairing``:
  ``[source id, heading, body, mono, category, n]``; ``rule``: ``[source id, area, check id, title, n]`` (``n``: the
  n-th row with that identity in id order, rows of a known source only)
* ``project``: the plain project id (no digest): ``hoard://vitruvius/project/<id>``

Babel: ``document`` is ``[entry id]`` (locator ``symbol:<qualname>[:line:<n>]``), ``library`` is ``[library id]`` and
``docset`` is ``[slug, version, library id]``.

Each answer carries ``path``, the hash route of the module's own interface that shows the item."""

from __future__ import annotations

import re
import threading
import time
from typing import Any, Callable, Iterable, Optional
from urllib.parse import quote, unquote

from .mopple_shadow import _digest

DESIGN_APP = "vitruvius"
BABEL_APP = "babel"
DESIGN_KINDS = ("source", "document", "style", "palette", "font-pairing", "rule")
BABEL_KINDS = ("document", "library", "docset")
#: catalog kind -> (table, identity columns after the source id), as the importer reads them
CATALOGS = {
    "style": ("styles", ("slug",)),
    "palette": ("palettes", ("product_type", "name")),
    "font-pairing": ("font_pairings", ("heading", "body", "mono", "category")),
    "rule": ("rules", ("area", "check_id", "title")),
}
MAP_TTL_S = 300.0                      # a built map is reused this long
REBUILD_AFTER_S = 2.0                  # a miss rebuilds the map when it is at least this old
KEY_CHARS = 20                         # the map keeps this much of each digest; a hit is confirmed on the full one
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_URI = re.compile(r"^hoard://([a-z0-9][a-z0-9_-]{0,63})/([a-z][a-z0-9-]{0,40})/([^/#\s]+)(?:#(.*))?$")


class OpenError(Exception):
    """``status`` 400 (``bad_uri``: not a URI of this module) or 404 (``not_found``: no local item has that name)."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code = status, code

    def to_dict(self) -> dict[str, Any]:
        return {"ok": False, "code": self.code, "error": str(self)}


def parse(uri: Any, app: str, kinds: Iterable[str], locator: Any = None, *, aliases: tuple[str, ...] = ()) -> tuple[str, str, str]:
    """``(kind, id, locator)``; the URI's ``#fragment`` is the locator when none is given."""
    text = str(uri or "").strip()
    m = _URI.match(text) if len(text) <= 2048 else None
    if not m:
        raise OpenError(400, "bad_uri", "uri must look like hoard://<app>/<type>/<id>")
    kind, ident = m.group(2), unquote(m.group(3))
    if m.group(1) != app and (m.group(1) not in aliases or kind not in kinds):
        raise OpenError(400, "bad_uri", f"this module opens hoard://{app}/... URIs only")
    if kind not in kinds:
        raise OpenError(404, "not_found", f"{app} has no items of type {kind!r} to open")
    loc = str(locator).strip() if isinstance(locator, str) and locator.strip() else unquote(m.group(4) or "")
    return kind, ident, loc[:512]


def _text(value: Any) -> str:
    """The importer's ``_text`` for one value: empty for a falsy one, NUL replaced."""
    return str(value).replace("\x00", "�") if value else ""


def _route(base: str, **params: Any) -> str:
    query = "&".join(f"{k}={quote(str(v), safe='')}" for k, v in params.items() if v is not None and v != "")
    return f"#/{base}" + (f"?{query}" if query else "")


class _DigestMap:
    """``digest prefix -> [(kind, local id, full digest)]``, built by ``build`` and rebuilt on a miss when old enough."""

    def __init__(self, build: Callable[[], Iterable[tuple[str, Any, str]]], *, ttl_s: float = MAP_TTL_S,
                 rebuild_after_s: float = REBUILD_AFTER_S, clock: Callable[[], float] = time.monotonic):
        self._build_rows, self._ttl_s, self._rebuild_after_s, self._clock = build, ttl_s, rebuild_after_s, clock
        self._map: Optional[dict[str, list[tuple[str, Any, str]]]] = None
        self._built = 0.0
        self._lock = threading.Lock()
        self.builds = 0

    def _rebuild(self) -> None:
        mapping: dict[str, list[tuple[str, Any, str]]] = {}
        for kind, local, digest in self._build_rows():
            mapping.setdefault(digest[:KEY_CHARS], []).append((kind, local, digest))
        self._map, self._built = mapping, self._clock()
        self.builds += 1

    def _find(self, kind: str, digest: str) -> Optional[Any]:
        for k, local, full in (self._map or {}).get(digest[:KEY_CHARS], ()):
            if k == kind and full == digest:
                return local
        return None

    def find(self, kind: str, digest: str) -> Optional[Any]:
        with self._lock:
            age = self._clock() - self._built
            if self._map is None or age >= self._ttl_s:
                self._rebuild()
            found = self._find(kind, digest)
            if found is None and self._clock() - self._built >= self._rebuild_after_s:
                self._rebuild()                                         # something new may have been ingested
                found = self._find(kind, digest)
            return found


# ---------------------------------------------------------------------------------------------------------------- design

class DesignResolver:
    """``hoard://vitruvius/...`` -> the item in the design module. ``db`` answers ``query(sql, params)``; ``projects``
    (optional) answers ``get(id)`` and raises ``LookupError`` for an unknown project."""

    def __init__(self, db: Any, projects: Any = None, diagrams: Any = None, **map_options: Any):
        self.db, self.projects, self.diagrams = db, projects, diagrams
        self.index = _DigestMap(self._rows, **map_options)

    def _rows(self) -> Iterable[tuple[str, Any, str]]:
        q = self.db.query
        for r in q("SELECT id FROM sources ORDER BY id"):
            yield "source", r["id"], _digest([r["id"]])
        for r in q("SELECT d.id, d.source_id, d.path, row_number() OVER (PARTITION BY d.source_id, d.path ORDER BY d.id) AS n "
                   "FROM documents d JOIN sources s ON s.id = d.source_id"):
            yield "document", int(r["id"]), _digest([r["source_id"], r["path"], int(r["n"])])
        for kind, (table, columns) in CATALOGS.items():
            seen: dict[tuple, int] = {}
            cols = ", ".join(f"c.{c}" for c in columns)
            for r in q(f"SELECT c.id, c.source_id, {cols} FROM {table} c JOIN sources s ON s.id = c.source_id ORDER BY c.id"):
                identity = (r["source_id"], *(r[c] for c in columns))
                seen[identity] = seen.get(identity, 0) + 1
                yield kind, int(r["id"]), _digest([*identity, seen[identity]])

    def document_metadata(self, document_id: int) -> tuple[str, str | None]:
        if not 0 < document_id < 2**63:
            raise LookupError("Unknown document")
        row = self.db.one(
            "SELECT d.title, d.source_id, d.path, "
            "(SELECT count(*) FROM documents AS peer "
            "WHERE peer.source_id = d.source_id AND peer.path = d.path AND peer.id <= d.id) AS n "
            "FROM documents AS d JOIN sources AS s ON d.source_id = s.id WHERE d.id = ?",
            (document_id,),
        )
        if row is None:
            raise LookupError("Unknown document")
        digest = _digest([row["source_id"], row["path"], row["n"]])
        return f"hoard://{DESIGN_APP}/document/{digest}", row["title"]

    def chunk_of(self, document_id: int, locator: str) -> Optional[int]:
        """The chunk a ``section:<ordinal>:<n>:<heading>`` locator names inside a document (the importer's numbering)."""
        if not locator.startswith("section:"):
            return None
        counts: dict[tuple, int] = {}
        for c in self.db.query("SELECT id, ordinal, heading FROM chunks WHERE document_id = ? ORDER BY ordinal, id", (document_id,)):
            key = (c["ordinal"], c["heading"])
            counts[key] = counts.get(key, 0) + 1
            if f"section:{c['ordinal']}:{counts[key]}:{_text(c['heading'])}" == locator:
                return int(c["id"])
        return None

    def resolve(self, uri: Any, locator: Any = None) -> dict[str, Any]:
        kind, ident, loc = parse(uri, DESIGN_APP, (*DESIGN_KINDS, "project", "diagram"), locator)
        out: dict[str, Any] = {"ok": True, "uri": str(uri).strip(), "app": DESIGN_APP, "kind": kind, "locator": loc}
        if kind == "diagram":
            if self.diagrams is None or not re.fullmatch(r"[0-9a-f]{12}", ident):
                raise OpenError(404, "not_found", "unknown diagram")
            try:
                row = self.diagrams.get(ident)
            except LookupError as error:
                raise OpenError(404, "not_found", "unknown diagram") from error
            path = f"#/diagrams?document={ident}&from=hoard"
            found = False
            if loc.startswith("node:"):
                node = loc[5:]
                found = any(n["id"] == node for n in row["content"]["diagram"]["nodes"])
                path += "&node=" + quote(node, safe="")
            return {**out, "id": ident, "path": path, "locator_found": found}
        if kind == "project":
            if self.projects is not None:
                try:
                    self.projects.family_metadata(ident)
                except (LookupError, ValueError) as error:
                    raise OpenError(404, "not_found", "no design project with this id") from error
            return {**out, "id": ident, "path": f"#/projects/{quote(ident, safe='')}?from=hoard", "locator_found": False}
        if not _DIGEST.match(ident):
            raise OpenError(404, "not_found", "design items are named by a 64-character digest")
        local = self.index.find(kind, ident)
        if local is None:
            raise OpenError(404, "not_found", f"no local {kind} has this name (deleted, renamed or never ingested here)")
        chunk = self.chunk_of(local, loc) if kind == "document" and loc else None
        return {**out, "id": local, "chunk": chunk, "locator_found": chunk is not None,
                "path": _route("library/item", kind=kind, id=local, chunk=chunk)}


# ----------------------------------------------------------------------------------------------------------------- babel

class BabelResolver:
    """``hoard://babel/...`` -> the item in the API docs module. ``connect()`` returns a connection whose rows read by
    column name."""

    def __init__(self, connect: Callable[[], Any], **map_options: Any):
        self.connect = connect
        self.index = _DigestMap(self._rows, **map_options)

    def _rows(self) -> Iterable[tuple[str, Any, str]]:
        conn = self.connect()
        for r in conn.execute("SELECT id FROM libraries").fetchall():
            yield "library", r["id"], _digest([r["id"]])
        for r in conn.execute("SELECT slug, version, library_id FROM docsets").fetchall():
            yield "docset", r["slug"], _digest([r["slug"], r["version"], r["library_id"]])
        cursor = conn.execute("SELECT e.id FROM entries e JOIN libraries l ON l.id = e.library_id")
        while True:
            rows = cursor.fetchmany(5000)
            if not rows:
                break
            for r in rows:
                yield "document", r["id"], _digest([r["id"]])

    def resolve(self, uri: Any, locator: Any = None) -> dict[str, Any]:
        kinds = BABEL_KINDS[1:] if str(uri or "").strip().startswith("hoard://vitruvius/") else BABEL_KINDS
        kind, ident, loc = parse(uri, BABEL_APP, kinds, locator, aliases=(DESIGN_APP,))
        if not _DIGEST.match(ident):
            raise OpenError(404, "not_found", "API docs items are named by a 64-character digest")
        local = self.index.find(kind, ident)
        if local is None:
            raise OpenError(404, "not_found", f"no local {kind} has this name (removed or re-indexed under another id)")
        conn = self.connect()
        out: dict[str, Any] = {"ok": True, "uri": str(uri).strip(), "app": BABEL_APP, "kind": kind, "id": local, "locator": loc}
        if kind == "document":
            e = conn.execute("SELECT e.id, e.qualname, e.kind, e.source_line, l.name, l.version, l.env_id FROM entries e "
                             "JOIN libraries l ON l.id = e.library_id WHERE e.id = ?", (local,)).fetchone()
            if e is None:
                raise OpenError(404, "not_found", "the entry was removed while opening it")
            expected = f"symbol:{_text(e['qualname'])}" + (f":line:{e['source_line']}" if e["source_line"] is not None else "")
            return {**out, "title": e["qualname"], "locator_found": bool(loc) and loc == expected,
                    "path": _route("search", entry=e["id"], qualname=e["qualname"], kind=e["kind"],
                                   library=f"{e['name']}@{e['version']}", env=e["env_id"], line=e["source_line"])}
        if kind == "docset":
            d = conn.execute("SELECT slug, name FROM docsets WHERE slug = ?", (local,)).fetchone()
            if d is None:
                raise OpenError(404, "not_found", "the docset was removed while opening it")
            return {**out, "title": d["name"], "locator_found": False, "path": _route("docsets", open=f"docset:{local}")}
        lib = conn.execute("SELECT id, ecosystem, name, version, env_id FROM libraries WHERE id = ?", (local,)).fetchone()
        if lib is None:
            raise OpenError(404, "not_found", "the library was removed while opening it")
        title = f"{lib['name']} {lib['version']}"
        if lib["ecosystem"] == "docset":
            d = conn.execute("SELECT slug FROM docsets WHERE library_id = ? ORDER BY slug LIMIT 1", (local,)).fetchone()
            target = _route("docsets", open=f"docset:{d['slug']}") if d else _route("docsets")
        elif lib["ecosystem"] == "markdown" or not lib["env_id"]:
            target = _route("docsets", open=f"library:{local}")
        else:
            target = _route("libraries", open=f"library:{local}")
        return {**out, "title": title, "locator_found": False, "path": target}


__all__ = ["BabelResolver", "DesignResolver", "OpenError", "parse"]

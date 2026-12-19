"""Shadow comparison of library searches against Mopple's Hoard (the family's central memory).

Each searching module has a lane: ``design`` (design_search over the design library, setting kept by the design module) and
``babel`` (docs_search over the indexed API docs, setting kept by the Babel module). ``knowledge_backend`` is ``local`` (default:
nothing here runs), ``shadow`` (the local answer is returned unchanged and the same question is asked to Mopple in a background
worker, only to compare) or ``mopple`` (look up current passages and symbols by central result ids). The comparison log holds ids, counts and timings only,
never passage text or snippets.

Babel lane: local ids are ``entry:<entries.id>``. The importer names an entry ``hoard://babel/document/<sha256 of [entry id]>`` and
files it under the scope project ``babel:<JSON [ecosystem, name, version]>`` of its library. Mopple matches a scope exactly, so the lane
asks once per library the search could have answered from (the libraries of the local hits first, at most `MAX_SCOPES`) and merges
the hits by Mopple's score.

Design lane: local ids are ``document:<documents.id>`` (a search hit is a passage; it counts for the document it belongs to) and
``rule:<rules.id>``. Mopple's importer names an item ``hoard://vitruvius/<kind>/<sha256 of the identity>``, so a Mopple hit is mapped
back by computing that name for every local document and rule (`LocalIndex.uri_map`)."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import queue
import threading
import time
from pathlib import Path
from typing import Any, Callable, Optional

log = logging.getLogger("vitruvius.mopple_shadow")

SETTING = "knowledge_backend"
BACKENDS = ("local", "shadow", "mopple")
LOG_NAME = "mopple-shadow.jsonl"
APP = "vitruvius"
APP_PREFIX = f"hoard://{APP}/"
BABEL_APP = "babel"
BABEL_PREFIX = f"hoard://{BABEL_APP}/"
QUEUE_SIZE = 16
TIMEOUT_S = 5.0
MAX_LINES = 2000
FETCH_MAX = 50                              # most hits asked of Mopple per comparison (per scope)
MAP_TTL_S = 60.0                            # how long the uri -> local id map is reused
MAX_SCOPES = 8                              # most library scopes one Babel comparison asks
_CURRENT = ("done", "partial")              # Babel libraries that answer a search


def effective(backend: str) -> str:
    return backend if backend in BACKENDS else "local"


def _digest(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def item_uri(kind: str, *identity: Any, app: str = APP) -> str:
    """The importer's name for an item: for the design app ``kind`` is ``document`` or ``rule`` (identity as listed in
    `LocalIndex.uri_map`); a Babel entry is ``item_uri("document", entry_id, app="babel")``."""
    return f"hoard://{app}/{kind}/{_digest(identity)}"


def babel_scope(ecosystem: str, name: str, version: str) -> dict:
    """The scope the importer files a Babel library's entries under (Mopple matches it exactly)."""
    return {"sphere": "personal", "project": "babel:" + json.dumps([ecosystem, name, version], ensure_ascii=False)}


class LocalIndex:
    """Local ids of search hits, and the importer's names for every local document and rule."""

    def __init__(self, db: Any, ttl_s: float = MAP_TTL_S, clock: Callable[[], float] = time.monotonic):
        self._db, self._ttl_s, self._clock = db, ttl_s, clock
        self._map: Optional[dict[str, str]] = None
        self._built = 0.0
        self._lock = threading.Lock()

    def ids_of(self, keys: list) -> list[str]:
        """Ordered, duplicate-free local ids for ``("chunk", chunk_id)`` / ``("rule", rule_id)`` keys."""
        chunk_ids = [int(k[1]) for k in keys if k[0] == "chunk"]
        owner: dict[int, int] = {}
        if chunk_ids:
            rows = self._db.query(f"SELECT id, document_id FROM chunks WHERE id IN ({','.join('?' * len(chunk_ids))})", chunk_ids)
            owner = {int(r["id"]): int(r["document_id"]) for r in rows}
        out: list[str] = []
        for kind, ident in keys:
            if kind == "chunk":
                local = f"document:{owner[int(ident)]}" if int(ident) in owner else None
            else:
                local = f"rule:{int(ident)}"
            if local and local not in out:
                out.append(local)
        return out

    def passage(self, local: str, locator: str) -> Optional[str]:
        from .open_uri import DesignResolver
        chunk = DesignResolver(self._db).chunk_of(int(local.split(":")[1]), locator)
        return f"chunk:{chunk}" if chunk is not None else None

    def uri_map(self) -> dict[str, str]:
        with self._lock:
            if self._map is not None and self._clock() - self._built < self._ttl_s:
                return self._map
            mapping: dict[str, str] = {}
            # document: identity (source id, path, n-th document with that path in id order); only documents of a known source
            for r in self._db.query(
                    "SELECT d.id, d.source_id, d.path, row_number() OVER (PARTITION BY d.source_id, d.path ORDER BY d.id) AS occurrence "
                    "FROM documents d JOIN sources s ON s.id = d.source_id"):
                mapping[item_uri("document", r["source_id"], r["path"], int(r["occurrence"]))] = f"document:{int(r['id'])}"
            # rule: identity (source id, area, check id, title, n-th rule with that identity in id order)
            seen: dict[tuple, int] = {}
            for r in self._db.query("SELECT c.id, c.source_id, c.area, c.check_id, c.title FROM rules c JOIN sources s ON s.id = c.source_id ORDER BY c.id"):
                identity = (r["source_id"], r["area"], r["check_id"], r["title"])
                seen[identity] = seen.get(identity, 0) + 1
                mapping[item_uri("rule", *identity, seen[identity])] = f"rule:{int(r['id'])}"
            self._map, self._built = mapping, self._clock()
            return mapping


def _default_recall(query: str, limit: int, timeout_s: float, kinds: list) -> dict:
    from .hoard_link import fam_know
    scope = {"sphere": "personal"}
    read = getattr(fam_know, "_read", None)
    if read is not None:            # same client and transport as recall(), plus the tool's origin-app filter (recall() does not expose it)
        return read("recall", {"query": query, "scope": scope, "kinds": kinds, "limit": limit, "source_app": APP}, timeout_s)
    return fam_know.recall(query, scope=scope, kinds=kinds, limit=min(FETCH_MAX, limit * 3), timeout_s=timeout_s)


def _hits(envelope: Any) -> list[dict]:
    data = envelope.get("result") if isinstance(envelope, dict) else None
    hits = data.get("hits") if isinstance(data, dict) else data
    return [h for h in hits if isinstance(h, dict)] if isinstance(hits, list) else []


def _babel_recall(query: str, limit: int, timeout_s: float, kinds: list, scope: dict) -> dict:
    from .hoard_link import fam_know
    read = getattr(fam_know, "_read", None)
    if read is not None:            # as _default_recall, with the library's scope and Babel's origin-app filter
        return read("recall", {"query": query, "scope": scope, "kinds": kinds, "limit": limit, "source_app": BABEL_APP}, timeout_s)
    return fam_know.recall(query, scope=scope, kinds=kinds, limit=min(FETCH_MAX, limit * 3), timeout_s=timeout_s)


def _score(hit: dict) -> float:
    try:
        return float(hit.get("score") or 0.0)
    except (TypeError, ValueError):
        return 0.0


class DesignLane:
    """design_search: one question to Mopple restricted to origin app ``vitruvius``."""

    name = "design"
    prefix = APP_PREFIX
    thread_name = "vitruvius-mopple-shadow"
    default_recall = staticmethod(_default_recall)

    def __init__(self, index: Any = None):
        self.index = index

    def local_ids(self, job: dict) -> list[str]:
        return self.index.ids_of(job["keys"]) if self.index is not None else [str(key) for key in job["keys"]]

    def resolver(self, job: dict) -> Callable[[str], Optional[str]]:
        mapping = self.index.uri_map() if self.index is not None else {}
        return mapping.get

    def ask(self, recall: Callable, job: dict, timeout_s: float) -> tuple[list, dict]:
        kinds = ["document", "rule"] if job["rules"] else ["document"]
        return [recall(job["query"], min(FETCH_MAX, job["k"]), timeout_s, kinds)], {}


class BabelLane:
    """docs_search: one question per library scope, restricted to origin app ``babel``.

    ``connect`` returns a database connection the calling thread may use (rows readable by column name)."""

    name = "babel"
    prefix = BABEL_PREFIX
    thread_name = "babel-mopple-shadow"
    default_recall = staticmethod(_babel_recall)

    def __init__(self, connect: Callable[[], Any], *, max_scopes: int = MAX_SCOPES, ttl_s: float = MAP_TTL_S,
                 clock: Callable[[], float] = time.monotonic):
        self._connect, self._max_scopes, self._ttl_s, self._clock = connect, max(1, int(max_scopes)), ttl_s, clock
        self._uris: dict[str, tuple[float, dict[str, str]]] = {}    # library id -> (built at, uri -> local id)

    def local_ids(self, job: dict) -> list[str]:
        out: list[str] = []
        for key in job["keys"]:
            local = f"entry:{key}"
            if local not in out:
                out.append(local)
        return out

    def _libraries(self, conn: Any, job: dict) -> tuple[list[dict], int]:
        """The current libraries the search filters allow: those of the local hits first, then the rest by name."""
        context = job.get("context") or {}
        sql = f"SELECT id, ecosystem, name, version FROM libraries WHERE status IN ({', '.join('?' * len(_CURRENT))})"
        params: list[Any] = list(_CURRENT)
        if context.get("library"):
            sql += " AND (name = ? OR name = ?)"
            params += [context["library"], f"stdlib/{context['library']}"]
        if context.get("ecosystem"):
            sql += " AND ecosystem = ?"
            params.append(context["ecosystem"])
        if context.get("env"):
            sql += " AND (env_id = ? OR env_id IS NULL)"
            params.append(context["env"])
        rows = [dict(r) for r in conn.execute(sql + " ORDER BY ecosystem, name, version, id", params).fetchall()]
        keys = [str(k) for k in job["keys"]]
        first: list[str] = []
        if keys:
            owners = {str(r["id"]): str(r["library_id"]) for r in conn.execute(
                f"SELECT id, library_id FROM entries WHERE id IN ({','.join('?' * len(keys))})", keys).fetchall()}
            for key in keys:
                lib = owners.get(key)
                if lib is not None and lib not in first:
                    first.append(lib)
        rank = {lib: i for i, lib in enumerate(first)}
        rows.sort(key=lambda r: rank.get(str(r["id"]), len(rank)))
        return rows, len(rows)

    def _entry_uris(self, conn: Any, library_id: str) -> dict[str, str]:
        cached = self._uris.get(library_id)
        if cached is not None and self._clock() - cached[0] < self._ttl_s:
            return cached[1]
        mapping = {item_uri("document", str(r["id"]), app=BABEL_APP): f"entry:{r['id']}"
                   for r in conn.execute("SELECT id FROM entries WHERE library_id = ?", (library_id,)).fetchall()}
        self._uris[library_id] = (self._clock(), mapping)
        return mapping

    def resolver(self, job: dict) -> Callable[[str], Optional[str]]:
        conn = self._connect()
        libraries, total = self._libraries(conn, job)
        asked = libraries[:self._max_scopes]
        job["_scopes"] = ([babel_scope(r["ecosystem"], r["name"], r["version"]) for r in asked], total)
        mapping: dict[str, str] = {}
        for r in asked:
            mapping.update(self._entry_uris(conn, str(r["id"])))
        return mapping.get

    def ask(self, recall: Callable, job: dict, timeout_s: float) -> tuple[list, dict]:
        scopes, total = job.get("_scopes") or ([], 0)
        envelopes = [recall(job["query"], min(FETCH_MAX, job["k"]), timeout_s, ["document"], scope) for scope in scopes]
        return envelopes, {"scopes_asked": len(scopes), "scopes_total": total}


class Shadow:
    def __init__(self, data_dir: Path, recall: Optional[Callable[..., dict]] = None, index: Any = None, *, lane: Any = None,
                 queue_size: int = QUEUE_SIZE, timeout_s: float = TIMEOUT_S, max_lines: int = MAX_LINES,
                 clock: Callable[[], float] = time.time):
        self.path = Path(data_dir) / LOG_NAME
        self._lane = lane if lane is not None else DesignLane(index)
        self._recall = recall or self._lane.default_recall
        self._index = index
        self._timeout_s, self._max_lines, self._clock = timeout_s, max_lines, clock
        self._queue: "queue.Queue[Optional[dict]]" = queue.Queue(maxsize=queue_size)
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._lines: Optional[int] = None
        self._stats = {"reads": 0, "fallbacks": 0, "comparisons": 0, "overlap_sum": 0.0, "errors": 0, "dropped": 0, "last_error": "", "reachable": None}

    # ------------------------------------------------------------------ request side (never blocks, never raises)
    def recall_ids(self, query: str, *, keys=(), context=None, rules=False) -> list[str]:
        """Resolve ranked central hits only to current, eligible libraries within one timeout."""
        if not query.strip():
            return []
        job = {"query": query, "keys": keys, "k": FETCH_MAX, "context": context, "rules": rules}
        deadline = time.monotonic() + self._timeout_s

        def bounded(q, limit, timeout, *args):
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError
            response = self._recall(q, limit, min(timeout, left), *args)
            data = response.get("result")
            if not response.get("ok") or isinstance(data, dict) and data.get("ok") is False:
                raise ValueError("recall failed")
            return response

        try:
            resolve = self._lane.resolver(job)
            responses, _ = self._lane.ask(bounded, job, self._timeout_s)
            hits = [hit for response in responses for hit in _hits(response)]
            if len(responses) > 1:
                hits.sort(key=_score, reverse=True)
            result = []
            for hit in hits:
                uri = hit.get("uri")
                local = resolve(uri) if isinstance(uri, str) else None
                if local and local.startswith("document:") and hit.get("locator") and self._index:
                    local = self._index.passage(local, hit["locator"])
                if local and local not in result:
                    result.append(local)
            reachable = True
        except Exception:
            result, reachable = [], False
        with self._lock:
            self._stats["reachable"] = reachable
            self._stats["reads" if result else "fallbacks"] += 1
        return result

    def submit(self, query: str, keys: list, local_ms: float, filtered: bool = False, limit: int = 8, rules: bool = False,
               context: Optional[dict] = None) -> bool:
        """Queue one comparison. ``context`` carries the lane's search filters (Babel: library, ecosystem, env)."""
        try:
            job = {"query": query, "keys": list(keys), "local_ms": round(local_ms, 1), "filtered": bool(filtered), "k": max(1, int(limit)),
                   "rules": bool(rules), "ts": self._clock()}
            if context:
                job["context"] = dict(context)
            self._queue.put_nowait(job)
        except queue.Full:
            with self._lock:
                self._stats["dropped"] += 1
            return False
        except Exception:  # noqa: BLE001
            return False
        self._ensure_worker()
        return True

    def _ensure_worker(self) -> None:
        with self._lock:
            if self._thread is None or not self._thread.is_alive():
                self._thread = threading.Thread(target=self._run, name=self._lane.thread_name, daemon=True)
                self._thread.start()

    def close(self, timeout: float = 2.0) -> None:
        thread = self._thread
        if thread is None or not thread.is_alive():
            return
        try:
            self._queue.put_nowait(None)
        except queue.Full:
            return
        thread.join(timeout)

    def drain(self, timeout: float = 5.0) -> bool:
        """Wait until the queued comparisons are done (tests)."""
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if self._queue.unfinished_tasks == 0:
                return True
            time.sleep(0.01)
        return False

    # ------------------------------------------------------------------ worker
    def _run(self) -> None:
        while True:
            job = self._queue.get()
            try:
                if job is None:
                    return
                self._compare(job)
            except Exception as exc:  # noqa: BLE001 - the worker must survive anything
                self._fail(f"{type(exc).__name__}: {exc}"[:200])
            finally:
                self._queue.task_done()

    def _compare(self, job: dict) -> None:
        lane = self._lane
        k = job["k"]
        local = lane.local_ids(job)
        resolve = lane.resolver(job)
        started = time.perf_counter()
        error = ""
        extra: dict = {}
        mopple: list[str] = []
        unmapped: list[str] = []
        try:
            envelopes, extra = lane.ask(self._recall, job, self._timeout_s)
        except Exception as exc:  # noqa: BLE001
            envelopes = [{"ok": False, "error": f"{type(exc).__name__}: {exc}"}]
        mopple_ms = round((time.perf_counter() - started) * 1000, 1)
        hits: list[dict] = []
        for envelope in envelopes:                              # any failed question fails the whole comparison
            if not isinstance(envelope, dict):
                error = "bad_envelope"
            elif not envelope.get("ok"):
                error = str(envelope.get("kind") or envelope.get("error") or "error")[:120]
            else:
                hits.extend(_hits(envelope))
                continue
            break
        if not error:
            if len(envelopes) > 1:                              # several scopes: one ranking by Mopple's own score
                hits.sort(key=lambda hit: -_score(hit))
            for hit in hits:
                uri = hit.get("uri")
                if not isinstance(uri, str) or not uri.startswith(lane.prefix):
                    continue                                    # another app's item
                local_id = resolve(uri)
                if local_id is None:
                    unmapped.append(uri[:200])
                elif local_id not in mopple:
                    mopple.append(local_id)
            mopple = mopple[:k]
        overlap = None
        if not error:
            union = max(len(local), len(mopple))
            overlap = 1.0 if union == 0 else round(len(set(local) & set(mopple)) / union, 4)
        row = {"ts": round(job["ts"], 3), "query_sha": hashlib.sha256(job["query"].strip().lower().encode("utf-8")).hexdigest()[:12],
               "query_len": len(job["query"]), "filtered": job["filtered"], "local_ids": local, "mopple_ids": mopple,
               "overlap_at_k": overlap, "k": k, "missing_in_mopple": [i for i in local if i not in mopple] if not error else [],
               "missing_in_local": [i for i in mopple if i not in local], "unmapped_mopple_uris": unmapped,
               "local_ms": job["local_ms"], "mopple_ms": mopple_ms, "error": error}
        if lane.name != DesignLane.name:                        # design rows keep their original shape
            row = {"lane": lane.name, **row, **{key: value for key, value in (extra or {}).items() if isinstance(value, int)}}
        self._append(row)
        with self._lock:
            self._stats["comparisons"] += 1
            self._stats["reachable"] = not error
            if error:
                self._stats["errors"] += 1
                self._stats["last_error"] = error
            else:
                self._stats["overlap_sum"] += overlap or 0.0

    def _fail(self, message: str) -> None:
        with self._lock:
            self._stats["errors"] += 1
            self._stats["last_error"] = message
        log.warning("shadow comparison failed: %s", message)

    def _append(self, row: dict) -> None:
        line = json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n"
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8", newline="\n") as handle:
                handle.write(line)
            self._lines = (self._lines if self._lines is not None else self._count()) + 1
            if self._lines > self._max_lines + 200:
                self._trim()
        except OSError as exc:
            self._fail(f"log: {exc}"[:200])

    def _count(self) -> int:
        with open(self.path, "rb") as handle:
            return sum(1 for _ in handle)

    def _trim(self) -> None:
        with open(self.path, "r", encoding="utf-8", newline="\n") as handle:
            keep = handle.readlines()[-self._max_lines:]
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8", newline="\n") as handle:
            handle.writelines(keep)
        os.replace(tmp, self.path)
        self._lines = len(keep)

    # ------------------------------------------------------------------ status
    def summary(self, backend: str) -> dict[str, Any]:
        with self._lock:
            s = dict(self._stats)
        done = s["comparisons"] - s["errors"]
        out = {"backend": backend, "effective": effective(backend), "comparisons": s["comparisons"],
               "mean_overlap": round(s["overlap_sum"] / done, 4) if done > 0 else None, "errors": s["errors"],
               "last_error": s["last_error"], "mopple_reachable": s["reachable"], "dropped": s["dropped"]}
        if self._lane.name != DesignLane.name:
            out["lane"] = self._lane.name
        if backend == "mopple":
            out.update(reads=s["reads"], fallbacks=s["fallbacks"])
        return out

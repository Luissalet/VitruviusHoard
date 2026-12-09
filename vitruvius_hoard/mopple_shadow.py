"""Shadow comparison of design_search against Mopple's Hoard (the family's central memory).

``knowledge_backend`` is ``local`` (default: nothing here runs), ``shadow`` (the local answer is returned unchanged and the same
question is asked to Mopple in a background worker, only to compare) or ``mopple`` (not built yet: behaves as ``shadow``).
The comparison log holds ids, counts and timings only, never passage text or snippets.

Local ids are ``document:<documents.id>`` (a search hit is a passage; it counts for the document it belongs to) and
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
QUEUE_SIZE = 16
TIMEOUT_S = 5.0
MAX_LINES = 2000
FETCH_MAX = 50                              # most hits asked of Mopple per comparison
MAP_TTL_S = 60.0                            # how long the uri -> local id map is reused


def effective(backend: str) -> str:
    """What actually answers and is compared: ``mopple`` is not built, so it shadows."""
    return "local" if backend not in BACKENDS else ("shadow" if backend == "mopple" else backend)


def _digest(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def item_uri(kind: str, *identity: Any) -> str:
    """The importer's name for an item: ``kind`` is ``document`` or ``rule``; identity as listed in `LocalIndex.uri_map`."""
    return f"{APP_PREFIX}{kind}/{_digest(identity)}"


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


class Shadow:
    def __init__(self, data_dir: Path, recall: Optional[Callable[[str, int, float, list], dict]] = None, index: Any = None, *,
                 queue_size: int = QUEUE_SIZE, timeout_s: float = TIMEOUT_S, max_lines: int = MAX_LINES,
                 clock: Callable[[], float] = time.time):
        self.path = Path(data_dir) / LOG_NAME
        self._recall = recall or _default_recall
        self._index = index
        self._timeout_s, self._max_lines, self._clock = timeout_s, max_lines, clock
        self._queue: "queue.Queue[Optional[dict]]" = queue.Queue(maxsize=queue_size)
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._lines: Optional[int] = None
        self._stats = {"comparisons": 0, "overlap_sum": 0.0, "errors": 0, "dropped": 0, "last_error": "", "reachable": None}

    # ------------------------------------------------------------------ request side (never blocks, never raises)
    def submit(self, query: str, keys: list, local_ms: float, filtered: bool = False, limit: int = 8, rules: bool = False) -> bool:
        try:
            job = {"query": query, "keys": list(keys), "local_ms": round(local_ms, 1), "filtered": bool(filtered), "k": max(1, int(limit)),
                   "rules": bool(rules), "ts": self._clock()}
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
                self._thread = threading.Thread(target=self._run, name="vitruvius-mopple-shadow", daemon=True)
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
        k = job["k"]
        local = self._index.ids_of(job["keys"]) if self._index is not None else [str(key) for key in job["keys"]]
        mapping = self._index.uri_map() if self._index is not None else {}
        kinds = ["document", "rule"] if job["rules"] else ["document"]
        started = time.perf_counter()
        error = ""
        mopple: list[str] = []
        unmapped: list[str] = []
        try:
            envelope = self._recall(job["query"], min(FETCH_MAX, k), self._timeout_s, kinds)
        except Exception as exc:  # noqa: BLE001
            envelope = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
        mopple_ms = round((time.perf_counter() - started) * 1000, 1)
        if not isinstance(envelope, dict):
            error = "bad_envelope"
        elif not envelope.get("ok"):
            error = str(envelope.get("kind") or envelope.get("error") or "error")[:120]
        else:
            for hit in _hits(envelope):
                uri = hit.get("uri")
                if not isinstance(uri, str) or not uri.startswith(APP_PREFIX):
                    continue                                    # another app's item
                local_id = mapping.get(uri)
                if local_id is None:
                    unmapped.append(uri[:200])
                elif local_id not in mopple:
                    mopple.append(local_id)
            mopple = mopple[:k]
        overlap = None
        if not error:
            union = max(len(local), len(mopple))
            overlap = 1.0 if union == 0 else round(len(set(local) & set(mopple)) / union, 4)
        row = {"ts": round(job["ts"], 3), "query": job["query"], "filtered": job["filtered"], "local_ids": local, "mopple_ids": mopple,
               "overlap_at_k": overlap, "k": k, "missing_in_mopple": [i for i in local if i not in mopple] if not error else [],
               "missing_in_local": [i for i in mopple if i not in local], "unmapped_mopple_uris": unmapped,
               "local_ms": job["local_ms"], "mopple_ms": mopple_ms, "error": error}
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
        if backend == "mopple":
            out["note"] = "mopple answers are not built yet: behaves as shadow (local answers)"
        return out

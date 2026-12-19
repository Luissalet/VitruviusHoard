"""docs_search of the Babel module against Mopple in shadow mode: the local answer never changes, the comparison is ids/counts/timings
only, and each library is asked under the scope the importer filed it in. Mopple is never contacted: every recall is a fake."""

from __future__ import annotations

import hashlib
import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from babels_hoard.api import create_app
from babels_hoard.hoard_link import tokens
from vitruvius_hoard.mopple_shadow import LOG_NAME, BabelLane, Shadow

PORT = 8811
NOW = "2026-12-09T00:00:00Z"


def entry_uri(entry_id: str) -> str:      # the importer's rule, written out independently of the module under test
    return "hoard://babel/document/" + hashlib.sha256(json.dumps([entry_id], separators=(",", ":")).encode("utf-8")).hexdigest()


def project(ecosystem: str, name: str, version: str) -> str:
    return "babel:" + json.dumps([ecosystem, name, version])


LIBS = (("lib-a", "python", "alpha", "1.0", "done"), ("lib-b", "python", "beta", "2.1", "done"),
        ("lib-c", "js", "gamma", "0.3", "partial"), ("lib-old", "python", "alpha", "0.9", "superseded"))
ENTRIES = (("a.frob", "lib-a", "frobnicate", "alpha.frobnicate", "function", "Frobnicate the widget carefully."),
           ("a.frobber", "lib-a", "Frobber", "alpha.Frobber", "class", "A frobnicate helper class."),
           ("b.frob", "lib-b", "frobnicate_all", "beta.frobnicate_all", "function", "Frobnicate every item in turn."),
           ("c.frob", "lib-c", "frobnicateAsync", "gamma.frobnicateAsync", "function", "Frobnicate without blocking."),
           ("old.frob", "lib-old", "frobnicate", "alpha.frobnicate", "function", "Old frobnicate."),
           ("b.other", "lib-b", "unrelated", "beta.unrelated", "function", "Nothing to see."))


def seed(app) -> None:
    conn = app.state.database.conn()
    for lib_id, eco, name, version, status in LIBS:
        conn.execute("INSERT INTO libraries(id, ecosystem, name, version, source, status, created_at) VALUES (?, ?, ?, ?, 'test', ?, ?)",
                     (lib_id, eco, name, version, status, NOW))
    for entry_id, lib_id, name, qualname, kind, summary in ENTRIES:
        conn.execute("INSERT INTO entries(id, library_id, name, qualname, kind, signature, summary, doc) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (entry_id, lib_id, name, qualname, kind, f"{name}()", summary, summary))
    conn.commit()


class FakeMopple:
    """Answers per scope project: ``hits`` maps a project to the hits returned there."""

    def __init__(self, hits=None, envelope=None, raises=None):
        self.hits, self.envelope, self.raises = hits or {}, envelope, raises
        self.calls: list[dict] = []
        self.gate = threading.Event()
        self.gate.set()

    def __call__(self, query, limit, timeout_s, kinds, scope):
        self.calls.append({"query": query, "limit": limit, "timeout_s": timeout_s, "kinds": list(kinds), "scope": dict(scope)})
        self.gate.wait(5)
        if self.raises:
            raise self.raises
        if self.envelope is not None:
            return self.envelope
        return {"ok": True, "via": "mopple", "result": {"ok": True, "hits": self.hits.get(scope.get("project"), [])}}


def rows_in(directory):
    path = directory / LOG_NAME
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


@pytest.fixture
def client(tmp_path):
    app = create_app(tmp_path, None, port=PORT)
    seed(app)
    token = tokens.read_token(tmp_path / "mcp-token")
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}", headers={"Authorization": f"Bearer {token}"}) as c:
        c.dir = tmp_path
        c.shadow = app.state.knowledge
        yield c


def use(client, fake, backend="shadow"):
    client.shadow._recall = fake
    assert client.put("/api/settings", json={"knowledge_backend": backend}).json() == {"knowledge_backend": backend}


def search(client, query="frobnicate", **params):
    return client.get("/api/search", params={"q": query, **params}).json()


def tool(client, **args):
    response = client.post("/api/agent/docs_search", json={"query": "frobnicate", **args})
    assert response.status_code == 200, response.text
    return response.json()


def test_mopple_returns_live_entries_over_http_and_agent(client):
    fake = FakeMopple(hits={project("python", "beta", "2.1"): [{"uri": entry_uri("b.other")}]})
    use(client, fake, "mopple")
    assert search(client, limit=1)["results"][0]["id"] == "b.other"
    assert tool(client, limit=1)["results"][0]["id"] == "b.other"
    assert search(client, library="alpha")["results"][0]["id"] != "b.other"
    fake.raises = TimeoutError()
    assert tool(client, limit=1)["results"][0]["id"] != "b.other"


def test_default_is_local_and_touches_nothing(client):
    fake = FakeMopple()
    client.shadow._recall = fake
    assert client.get("/api/settings").json() == {"knowledge_backend": "local"}
    assert search(client)["count"] >= 3 and tool(client)["count"] >= 3
    assert fake.calls == [] and client.shadow._thread is None and not (client.dir / LOG_NAME).exists()
    knowledge = client.get("/api/health").json()["knowledge"]
    assert knowledge["backend"] == "local" and knowledge["effective"] == "local" and knowledge["comparisons"] == 0
    assert knowledge["lane"] == "babel"


def test_the_setting_is_validated_and_kept_in_babels_own_settings(client):
    assert client.put("/api/settings", json={"knowledge_backend": "both"}).status_code == 400
    assert client.get("/api/settings").json() == {"knowledge_backend": "local"}
    for value in ("shadow", "mopple", "local"):
        assert client.put("/api/settings", json={"knowledge_backend": value}).json() == {"knowledge_backend": value}
    assert client.put("/api/settings", json={}).json() == {"knowledge_backend": "local"}
    conn = client.app.state.database.conn()
    conn.execute("UPDATE settings SET value = 'garbage' WHERE key = 'knowledge_backend'")
    conn.commit()
    assert client.get("/api/settings").json() == {"knowledge_backend": "local"}
    assert client.get("/api/health").json()["knowledge"]["effective"] == "local"
    client.put("/api/settings", json={"knowledge_backend": "mopple"})
    knowledge = client.get("/api/health").json()["knowledge"]
    assert knowledge["backend"] == "mopple" and knowledge["effective"] == "mopple" and knowledge["reads"] == 0


def test_shadow_returns_exactly_the_local_answer_and_records_a_comparison(client):
    before_ui, before_tool = search(client), tool(client)
    local = [hit["id"] for hit in before_tool["results"]]
    fake = FakeMopple(hits={project("python", "alpha", "1.0"): [{"uri": entry_uri("a.frob"), "score": 0.9}],
                            project("python", "beta", "2.1"): [{"uri": entry_uri("b.frob"), "score": 0.5}],
                            project("js", "gamma", "0.3"): [{"uri": entry_uri("c.frob"), "score": 0.7}]})
    use(client, fake)
    assert tool(client) == before_tool
    assert client.shadow.drain()
    (row,) = rows_in(client.dir)
    assert set(row) == {"lane", "ts", "query_sha", "query_len", "filtered", "local_ids", "mopple_ids", "overlap_at_k", "k", "missing_in_mopple",
                        "missing_in_local", "unmapped_mopple_uris", "local_ms", "mopple_ms", "error", "scopes_asked", "scopes_total"}
    assert row["lane"] == "babel" and row["local_ids"] == [f"entry:{i}" for i in local] and "entry:old.frob" not in row["local_ids"]
    assert row["mopple_ids"] == ["entry:a.frob", "entry:c.frob", "entry:b.frob"]         # merged across scopes by Mopple's score
    assert row["scopes_asked"] == 3 and row["scopes_total"] == 3 and row["k"] == 8 and row["filtered"] is False and row["error"] == ""
    assert row["overlap_at_k"] == round(len(set(row["local_ids"]) & set(row["mopple_ids"])) / max(len(row["local_ids"]), 3), 4)
    assert {c["scope"]["project"] for c in fake.calls} == {project("python", "alpha", "1.0"), project("python", "beta", "2.1"),
                                                           project("js", "gamma", "0.3")}
    assert all(c["kinds"] == ["document"] and c["limit"] == 8 and c["timeout_s"] == 5.0 and c["scope"]["sphere"] == "personal"
               for c in fake.calls)
    owner = {e[0]: e[1] for e in ENTRIES}
    first = [owner[i] for i in local]
    asked = [{"python:alpha:1.0": "lib-a", "python:beta:2.1": "lib-b", "js:gamma:0.3": "lib-c"}[":".join(json.loads(c["scope"]["project"][6:]))]
             for c in fake.calls]
    assert asked[:len(dict.fromkeys(first))] == list(dict.fromkeys(first))          # the libraries of the local hits are asked first
    assert search(client) == before_ui
    assert client.shadow.drain() and len(rows_in(client.dir)) == 2
    knowledge = client.get("/api/health").json()["knowledge"]
    assert knowledge["effective"] == "shadow" and knowledge["comparisons"] == 2 and knowledge["errors"] == 0
    assert knowledge["mopple_reachable"] is True and knowledge["lane"] == "babel"


def test_filters_narrow_the_scopes_and_the_cap_holds(client):
    fake = FakeMopple()
    use(client, fake)
    tool(client, library="alpha")
    assert client.shadow.drain()
    assert [c["scope"]["project"] for c in fake.calls] == [project("python", "alpha", "1.0")]   # the superseded 0.9 is never asked
    row = rows_in(client.dir)[-1]
    assert row["filtered"] is True and row["scopes_asked"] == 1 and row["scopes_total"] == 1
    fake.calls.clear()
    tool(client, ecosystem="js")
    assert client.shadow.drain() and [c["scope"]["project"] for c in fake.calls] == [project("js", "gamma", "0.3")]
    capped = Shadow(client.dir / "capped", FakeMopple(), lane=BabelLane(client.app.state.database.conn, max_scopes=2))
    capped.submit("frobnicate", ["b.frob"], 1.0)
    assert capped.drain()
    (row,) = rows_in(client.dir / "capped")
    assert row["scopes_asked"] == 2 and row["scopes_total"] == 3
    assert capped._recall.calls[0]["scope"]["project"] == project("python", "beta", "2.1")
    capped.close()


def test_id_mapping_follows_the_importers_rule(client):
    hits = {project("python", "alpha", "1.0"): [
        {"uri": entry_uri("a.frobber"), "score": 3},
        {"uri": entry_uri("old.frob"), "score": 2},                      # a superseded library's entry: not among the asked libraries
        {"uri": entry_uri("missing"), "score": 1.5},                     # no such entry here: unmapped
        {"uri": "hoard://vitruvius/document/" + "0" * 64, "score": 1},   # another app's item: ignored
        {"uri": "hoard://babel/library/" + "0" * 64, "score": 0.5},      # not an entry: unmapped
        {"uri": entry_uri("a.frobber"), "score": 0.4},                   # duplicate: counted once
        {"uri": entry_uri("a.frob"), "score": 0.3}]}
    use(client, FakeMopple(hits=hits))
    tool(client, library="alpha")
    assert client.shadow.drain()
    row = rows_in(client.dir)[-1]
    assert row["mopple_ids"] == ["entry:a.frobber", "entry:a.frob"]
    assert row["unmapped_mopple_uris"] == [entry_uri("old.frob"), entry_uri("missing"), "hoard://babel/library/" + "0" * 64]


def test_mopple_down_never_changes_the_answer_and_is_recorded(client):
    before = tool(client)
    use(client, FakeMopple(envelope={"ok": False, "kind": "hub_down", "error": "no hub", "via": "mopple"}))
    assert tool(client) == before
    assert client.shadow.drain()
    (row,) = rows_in(client.dir)
    assert row["error"] == "hub_down" and row["overlap_at_k"] is None and row["mopple_ids"] == [] and row["missing_in_mopple"] == []
    knowledge = client.get("/api/health").json()["knowledge"]
    assert knowledge["errors"] == 1 and knowledge["last_error"] == "hub_down" and knowledge["mopple_reachable"] is False
    assert knowledge["mean_overlap"] is None


def test_a_raising_client_is_recorded_not_raised(client):
    before = search(client)
    use(client, FakeMopple(raises=RuntimeError("boom")))
    assert search(client) == before
    assert client.shadow.drain()
    assert "RuntimeError" in rows_in(client.dir)[0]["error"] and client.get("/api/health").json()["knowledge"]["errors"] == 1


def test_a_hanging_mopple_does_not_delay_the_answer(client):
    before = tool(client)
    fake = FakeMopple()
    fake.gate.clear()
    use(client, fake)
    started = time.perf_counter()
    for _ in range(3):
        assert tool(client) == before
    assert time.perf_counter() - started < 3.0
    fake.gate.set()
    assert client.shadow.drain(15) and len(rows_in(client.dir)) == 3


def test_the_log_holds_ids_and_numbers_never_entry_text(client):
    use(client, FakeMopple(hits={project("python", "alpha", "1.0"): [{"uri": entry_uri("a.frob"), "snippet": "Frobnicate the widget"}]}))
    tool(client)
    search(client, "helper class")
    assert client.shadow.drain()
    raw = (client.dir / LOG_NAME).read_text(encoding="utf-8")
    assert len(rows_in(client.dir)) == 2
    for text in ("widget", "carefully", "alpha.frobnicate", "beta.frobnicate_all", "every item", "Frobber"):
        assert text not in raw


def test_an_empty_store_compares_without_asking(tmp_path):
    fake = FakeMopple()
    app = create_app(tmp_path, None, port=PORT)
    shadow = Shadow(tmp_path, fake, lane=BabelLane(app.state.database.conn))
    shadow.submit("anything", [], 1.0)
    assert shadow.drain()
    (row,) = rows_in(tmp_path)
    assert fake.calls == [] and row["overlap_at_k"] == 1.0 and row["scopes_asked"] == 0 and row["error"] == ""
    shadow.close()
    app.state.database.close_all()


def test_shutdown_stops_the_worker(tmp_path):
    app = create_app(tmp_path, None, port=PORT)
    seed(app)
    token = tokens.read_token(tmp_path / "mcp-token")
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}", headers={"Authorization": f"Bearer {token}"}) as c:
        app.state.knowledge._recall = FakeMopple()
        c.put("/api/settings", json={"knowledge_backend": "shadow"})
        c.post("/api/agent/docs_search", json={"query": "frobnicate"})
        assert app.state.knowledge.drain()
        thread = app.state.knowledge._thread
        assert thread is not None and thread.is_alive() and thread.name == "babel-mopple-shadow"
    thread.join(3)
    assert not thread.is_alive()


def test_default_client_asks_the_scope_and_origin_app_and_falls_back_without_it(monkeypatch):
    from vitruvius_hoard import mopple_shadow
    from vitruvius_hoard.hoard_link import fam_know

    scope = mopple_shadow.babel_scope("python", "alpha", "1.0")
    assert scope == {"sphere": "personal", "project": 'babel:["python", "alpha", "1.0"]'}
    seen = {}
    monkeypatch.setattr(fam_know, "_read", lambda op, args, timeout_s: seen.update(op=op, args=args, timeout_s=timeout_s) or {"ok": True}, raising=False)
    assert mopple_shadow._babel_recall("frobnicate", 8, 5.0, ["document"], scope) == {"ok": True}
    assert seen == {"op": "recall", "timeout_s": 5.0,
                    "args": {"query": "frobnicate", "scope": scope, "kinds": ["document"], "limit": 8, "source_app": "babel"}}
    monkeypatch.delattr(fam_know, "_read")
    got = {}
    monkeypatch.setattr(fam_know, "recall", lambda query, **kw: got.update(query=query, **kw) or {"ok": True})
    mopple_shadow._babel_recall("q", 8, 5.0, ["document"], scope)
    assert got["limit"] == 24 and got["scope"] == scope and got["timeout_s"] == 5.0
    assert mopple_shadow.item_uri("document", "a.frob", app="babel") == entry_uri("a.frob")

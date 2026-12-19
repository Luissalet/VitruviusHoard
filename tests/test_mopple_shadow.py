"""design_search against Mopple in shadow mode: the local answer never changes, the comparison is ids/counts/timings only.
Mopple is never contacted: every recall is a fake."""

from __future__ import annotations

import hashlib
import json
import threading
import time

import pytest
from conftest import make_services

from vitruvius_hoard import library
from vitruvius_hoard.mopple_shadow import LOG_NAME, Shadow


def _digest(identity: list) -> str:      # the importer's rule, written out independently of the module under test
    return hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def doc_uri(source: str, path: str, occurrence: int = 1) -> str:
    return "hoard://vitruvius/document/" + _digest([source, path, occurrence])


def rule_uri(source: str, area: str, check_id, title: str, occurrence: int = 1) -> str:
    return "hoard://vitruvius/rule/" + _digest([source, area, check_id, title, occurrence])


def seed(svc) -> dict:
    db = svc.db
    for sid in ("src1", "src2"):
        db.execute("INSERT INTO sources(id, kind, url, license, status) VALUES (?, 'git', 'u', 'MIT', 'ready')", (sid,))
    ids = {}
    for name, source, path, texts in (
            ("a", "src1", "AGENTS.md", ["Text must have sufficient contrast against its background.", "Use eased transitions for UI motion."]),
            ("a2", "src1", "AGENTS.md", ["Contrast ratio of four and a half to one is the minimum for body text."]),   # same path twice
            ("b", "src2", "type/typography.md", ["Pair fonts by contrast in weight and width, never in decoration."]),
            ("orphan", "gone", "x.md", ["Contrast checks for a source that no longer exists."])):
        ids[name] = db.execute("INSERT INTO documents(source_id, path, title, kind) VALUES (?, ?, ?, 'guide')", (source, path, name)).lastrowid
        for i, text in enumerate(texts):
            db.execute("INSERT INTO chunks(document_id, heading, ordinal, text) VALUES (?, ?, ?, ?)", (ids[name], f"H{i}", i, text))
    for source, area, title, check in (("src1", "color", "Check contrast", "color.contrast"), ("src1", "color", "Check contrast", "color.contrast"),
                                       ("src2", "color", "Contrast in dark mode", None)):
        db.execute("INSERT INTO rules(source_id, area, severity, title, text, check_id) VALUES (?, ?, 'warn', ?, ?, ?)",
                   (source, area, title, f"Keep contrast high enough: {title} ({source}) #{len(db.query('SELECT id FROM rules'))}.", check))
    ids["rules"] = [r["id"] for r in db.query("SELECT id FROM rules ORDER BY id")]
    return ids


class FakeMopple:
    def __init__(self, hits=None, envelope=None, raises=None):
        self.hits, self.envelope, self.raises = hits, envelope, raises
        self.calls: list[dict] = []
        self.gate = threading.Event()
        self.gate.set()

    def __call__(self, query, limit, timeout_s, kinds):
        self.calls.append({"query": query, "limit": limit, "timeout_s": timeout_s, "kinds": list(kinds)})
        self.gate.wait(5)
        if self.raises:
            raise self.raises
        return self.envelope if self.envelope is not None else {"ok": True, "via": "mopple", "result": {"ok": True, "hits": self.hits or []}}


def log_rows_in(directory):
    path = directory / LOG_NAME
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


@pytest.fixture
def svc(tmp_path):
    service = make_services(tmp_path)
    service.ids = seed(service)
    yield service
    service.stop()


def use(svc, fake, backend="shadow"):
    svc.shadow._recall = fake
    svc.update_settings({"knowledge_backend": backend})


def test_mopple_hydrates_semantic_matches_and_preserves_filters(svc):
    fake = FakeMopple(hits=[{"uri": doc_uri("src2", "type/typography.md"), "text": "old"}])
    use(svc, fake, "mopple")
    result = svc.library_search("lettering")
    assert result[0]["source"] == "src2" and "Pair fonts" in result[0]["text"] and "typography" in result[0]["cite"]
    assert svc.library_search("lettering", source="src1") == []
    fake.raises = TimeoutError()
    assert svc.library_search("contrast") and svc.knowledge_status()["fallbacks"] == 1


def test_mopple_resolves_the_precise_section_and_skips_stale_locators(svc):
    hit = {"uri": doc_uri("src1", "AGENTS.md"), "locator": "section:1:1:H1"}
    use(svc, FakeMopple(hits=[hit]), "mopple")
    result = svc.library_search("lettering")
    assert result[0]["heading"] == "H1" and "transitions" in result[0]["text"]
    assert svc.library_search("contrast", limit=1)[0]["heading"] == "H1"
    hit["locator"] = "section:5:1:gone"
    assert not svc.library_search("lettering")


def test_default_is_local_and_touches_nothing(svc):
    fake = FakeMopple()
    svc.shadow._recall = fake
    assert svc.get_settings()["knowledge_backend"] == "local"
    assert svc.library_search("contrast")
    assert fake.calls == [] and svc.shadow._thread is None and not (svc.config.data_dir / LOG_NAME).exists()
    status = svc.knowledge_status()
    assert status["backend"] == "local" and status["effective"] == "local" and status["comparisons"] == 0
    assert svc.status()["knowledge"] == status


def test_local_answer_does_not_depend_on_the_trace(svc):
    assert library.search(svc.db, "contrast", limit=8) == library.search(svc.db, "contrast", limit=8, trace=[])


def test_shadow_returns_exactly_the_local_answer_and_records_a_comparison(svc):
    before = svc.library_search("contrast", limit=8)
    assert len(before) >= 3
    d = svc.ids
    fake = FakeMopple(hits=[{"uri": doc_uri("src1", "AGENTS.md", 1)}, {"uri": doc_uri("src1", "AGENTS.md", 2)}, {"uri": doc_uri("src2", "type/typography.md")}])
    use(svc, fake)
    assert svc.library_search("contrast", limit=8) == before
    assert svc.shadow.drain()
    (row,) = log_rows_in(svc.config.data_dir)
    assert set(row) == {"ts", "query_sha", "query_len", "filtered", "local_ids", "mopple_ids", "overlap_at_k", "k", "missing_in_mopple", "missing_in_local",
                        "unmapped_mopple_uris", "local_ms", "mopple_ms", "error"}
    assert row["mopple_ids"] == [f"document:{d['a']}", f"document:{d['a2']}", f"document:{d['b']}"]
    assert sorted(row["local_ids"]) == sorted(set(row["local_ids"])) and row["k"] == 8 and row["filtered"] is False
    assert row["error"] == "" and row["unmapped_mopple_uris"] == [] and row["local_ms"] >= 0 and row["mopple_ms"] >= 0
    assert row["overlap_at_k"] == round(len(set(row["local_ids"]) & set(row["mopple_ids"])) / max(len(row["local_ids"]), 3), 4)
    assert fake.calls == [{"query": "contrast", "limit": 8, "timeout_s": 5.0, "kinds": ["document"]}]
    status = svc.knowledge_status()
    assert status["effective"] == "shadow" and status["comparisons"] == 1 and status["errors"] == 0 and status["mopple_reachable"] is True
    assert status["mean_overlap"] == row["overlap_at_k"]


def test_id_mapping_follows_the_importers_rule(svc):
    d = svc.ids
    r1, r2, r3 = d["rules"]
    hits = [{"uri": doc_uri("src1", "AGENTS.md", 2)},                  # second document with that path
            {"uri": rule_uri("src1", "color", "color.contrast", "Check contrast", 2)},   # second rule with that identity
            {"uri": rule_uri("src2", "color", None, "Contrast in dark mode")},           # no check id: null in the identity
            {"uri": doc_uri("src1", "AGENTS.md", 3)},                  # no such document: unmapped
            {"uri": doc_uri("gone", "x.md")},                          # its source is gone, the importer skips it: unmapped
            {"uri": "hoard://coase/document/" + _digest(["x"])},       # another app's item: ignored
            {"uri": "hoard://vitruvius/style/abc"},                    # not a kind the search returns: unmapped
            {"uri": doc_uri("src1", "AGENTS.md", 1)}]
    use(svc, FakeMopple(hits=hits))
    svc.library_search("contrast", area="color", limit=10)
    assert svc.shadow.drain()
    (row,) = log_rows_in(svc.config.data_dir)
    assert row["mopple_ids"] == [f"document:{d['a2']}", f"rule:{r2}", f"rule:{r3}", f"document:{d['a']}"]
    assert row["unmapped_mopple_uris"] == [doc_uri("src1", "AGENTS.md", 3), doc_uri("gone", "x.md"), "hoard://vitruvius/style/abc"]
    assert row["filtered"] is True and f"rule:{r1}" in row["local_ids"] and f"rule:{r2}" in row["local_ids"]


def test_kinds_asked_follow_the_search(svc):
    fake = FakeMopple()
    use(svc, fake)
    svc.library_search("contrast")
    svc.library_search("contrast", area="color")
    assert svc.shadow.drain()
    assert [c["kinds"] for c in fake.calls] == [["document"], ["document", "rule"]]


def test_mopple_down_never_changes_the_answer_and_is_recorded(svc):
    before = svc.library_search("contrast")
    use(svc, FakeMopple(envelope={"ok": False, "kind": "hub_down", "error": "no hub", "via": "mopple"}))
    assert svc.library_search("contrast") == before
    assert svc.shadow.drain()
    (row,) = log_rows_in(svc.config.data_dir)
    assert row["error"] == "hub_down" and row["overlap_at_k"] is None and row["mopple_ids"] == [] and row["missing_in_mopple"] == []
    status = svc.knowledge_status()
    assert status["errors"] == 1 and status["last_error"] == "hub_down" and status["mopple_reachable"] is False and status["mean_overlap"] is None


def test_a_raising_client_is_recorded_not_raised(svc):
    before = svc.library_search("contrast")
    use(svc, FakeMopple(raises=RuntimeError("boom")))
    assert svc.library_search("contrast") == before
    assert svc.shadow.drain()
    assert "RuntimeError" in log_rows_in(svc.config.data_dir)[0]["error"] and svc.knowledge_status()["errors"] == 1


def test_a_hanging_mopple_does_not_delay_the_answer(svc):
    before = svc.library_search("contrast")
    fake = FakeMopple()
    fake.gate.clear()                                                  # Mopple hangs until released
    use(svc, fake)
    started = time.perf_counter()
    for _ in range(3):
        assert svc.library_search("contrast") == before
    assert time.perf_counter() - started < 2.0
    fake.gate.set()
    assert svc.shadow.drain() and len(log_rows_in(svc.config.data_dir)) == 3


def test_the_queue_is_bounded_and_drops_when_full(tmp_path):
    fake = FakeMopple()
    fake.gate.clear()
    shadow = Shadow(tmp_path, fake, queue_size=2)
    started = time.perf_counter()
    accepted = [shadow.submit(f"q{i}", [("rule", 1)], 1.0) for i in range(12)]
    assert time.perf_counter() - started < 1.0                         # submit never waits for the worker
    assert 2 <= sum(accepted) <= 3 and accepted.count(False) >= 9
    assert shadow.summary("shadow")["dropped"] == accepted.count(False)
    fake.gate.set()
    assert shadow.drain()
    assert len(log_rows_in(tmp_path)) == sum(accepted)
    shadow.close()


def test_the_log_is_capped(tmp_path):
    shadow = Shadow(tmp_path, FakeMopple(), max_lines=5)
    for i in range(260):
        shadow._append({"i": i})
    rows = log_rows_in(tmp_path)
    assert 5 <= len(rows) <= 205 and rows[-1] == {"i": 259}


def test_the_log_holds_ids_and_numbers_never_passage_text(svc):
    use(svc, FakeMopple())
    for query in ("contrast", "transitions"):
        svc.library_search(query)
    assert svc.shadow.drain()
    raw = (svc.config.data_dir / LOG_NAME).read_text(encoding="utf-8")
    assert len(log_rows_in(svc.config.data_dir)) == 2
    for text in ("sufficient contrast", "eased transitions", "never in decoration", "AGENTS.md", "typography"):
        assert text not in raw


def test_the_backend_setting_is_validated(svc, tmp_path):
    from fastapi.testclient import TestClient
    from vitruvius_hoard.main import create_app

    assert svc.get_settings()["knowledge_backend"] == "local"
    for value in ("shadow", "mopple", "local"):
        assert svc.update_settings({"knowledge_backend": value})["knowledge_backend"] == value
    with pytest.raises(ValueError):
        svc.update_settings({"knowledge_backend": "both"})
    assert svc.get_settings()["knowledge_backend"] == "local"
    svc.db.set_setting("knowledge_backend", "garbage")                 # an unknown stored value reads as local
    assert svc.get_settings()["knowledge_backend"] == "local" and svc.knowledge_status()["effective"] == "local"
    svc.update_settings({"knowledge_backend": "mopple"})
    status = svc.knowledge_status()
    assert status["backend"] == "mopple" and status["effective"] == "mopple" and status["reads"] == 0
    with TestClient(create_app(svc.config, svc), base_url="http://127.0.0.1") as client:
        assert client.put("/api/settings", json={"knowledge_backend": "both"}).status_code == 400
        assert client.put("/api/settings", json={"knowledge_backend": "shadow"}).json()["knowledge_backend"] == "shadow"
        assert client.get("/api/health").json()["knowledge"]["effective"] == "shadow"
        assert client.get("/api/status").json()["knowledge"]["backend"] == "shadow"


def test_default_client_asks_for_the_origin_app_and_falls_back_without_it(monkeypatch):
    from vitruvius_hoard import mopple_shadow
    from vitruvius_hoard.hoard_link import fam_know

    seen = {}
    monkeypatch.setattr(fam_know, "_read", lambda op, args, timeout_s: seen.update(op=op, args=args, timeout_s=timeout_s) or {"ok": True}, raising=False)
    assert mopple_shadow._default_recall("typography contrast", 8, 5.0, ["document"]) == {"ok": True}
    assert seen["op"] == "recall" and seen["timeout_s"] == 5.0
    assert seen["args"] == {"query": "typography contrast", "scope": {"sphere": "personal"}, "kinds": ["document"], "limit": 8, "source_app": "vitruvius"}
    monkeypatch.delattr(fam_know, "_read")
    got = {}
    monkeypatch.setattr(fam_know, "recall", lambda query, **kw: got.update(query=query, **kw) or {"ok": True})
    mopple_shadow._default_recall("q", 8, 5.0, ["document", "rule"])
    assert got["limit"] == 24 and got["kinds"] == ["document", "rule"] and got["timeout_s"] == 5.0

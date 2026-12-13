"""Scroll grammars, motion rules with ids, the family legacy review and the automatic choice of model views."""
import asyncio
from pathlib import Path

from vitruvius_hoard import craft
from vitruvius_hoard.craft import model_views, motion_rules, scroll
from vitruvius_hoard.craft.tools import execute
from vitruvius_hoard.webguide import family


def test_three_scroll_grammars_are_searchable_and_render_without_scroll_listeners():
    hits = craft.search("gramática de scroll fijado", kind="scroll")["items"]
    assert {h["id"] for h in hits} == {"pinned-story", "horizontal-gallery", "stacked-chapters"}
    for g in scroll.GRAMMARS:
        page = craft.page("scroll", g["id"], {"items": [{"title": "Uno", "text": "a"}, {"title": "Dos", "text": "b"}, {"title": "Tres", "text": "c"}]})
        assert "addEventListener('scroll'" not in page["html"] and "onscroll" not in page["html"]
        assert ">Uno<" in page["html"] and ">Tres<" in page["html"]
        assert "prefers-reduced-motion" in page["html"]
    read = craft.read("scroll", "stacked-chapters")
    assert read["standard"] and read["cite"] == "[vitruvius: craft/scroll/stacked-chapters]"


def test_stacked_chapters_name_one_timeline_per_following_chapter():
    html = scroll.page("stacked-chapters")["html"]
    assert "timeline-scope:--c1,--c2,--c3" in html and "animation-timeline:--c1" in html and "animation-timeline:--c3" in html


def test_motion_rules_have_ids_and_the_check_cites_them():
    ids = {r["id"] for r in motion_rules.RULES}
    assert {"motion.ease.enter", "motion.safe.9x16", "motion.duration.read"} <= ids
    comp = {"title": "t", "width": 720, "height": 1280, "scenes": [
        {"name": "A", "duration": 1.2, "layers": [{"kind": "text", "text": "Un titular bastante largo para leerlo", "x": 0.5, "y": 0.06, "width": 0.9, "size": 60, "effect": "rise", "enter": 2.5}]}]}
    found = {f["rule"] for f in motion_rules.check(comp)["findings"]}
    assert {"motion.safe.9x16", "motion.duration.entrance", "motion.duration.read", "motion.duration.hold-end"} <= found
    good = {"title": "t", "width": 1280, "height": 720, "scenes": [{"name": "A", "duration": 4, "layers": [{"kind": "text", "text": "Hola", "x": 0.5, "y": 0.5, "size": 56, "effect": "fade", "enter": 0.6}]}]}
    assert motion_rules.check(good)["ok"]


def test_css_check_reads_shorthand_durations_and_the_reduced_motion_fallback():
    css = ".a{transition:opacity 40ms ease, transform .6s linear}"
    rules = [f["rule"] for f in motion_rules.check(css=css)["findings"]]
    assert rules.count("motion.duration.micro") == 1 and "motion.duration.surface" in rules and "motion.ease.no-linear" in rules and "motion.reduce" in rules
    assert motion_rules.check(css=".a{transition:opacity .2s}@media(prefers-reduced-motion:reduce){.a{transition:none}}")["ok"]


def test_motion_check_tool_and_board():
    out = asyncio.run(execute(None, "craft_motion_check", {"css": ".a{transition:all 20ms}"}))
    assert out["findings"][0]["cite"].startswith("[vitruvius: craft/motion-rule/")
    assert "Zonas seguras" in craft.page("motion-rule", "motion.safe.16x9")["html"]


def test_ranking_prefers_filled_detailed_uncropped_views_that_differ():
    rows = [{"name": n, "azimuth": az, "elevation": el, "distance": 1.75, "lens": 42, "coverage": cov, "detail": det, "silhouette": sil, "cropped": crop}
            for n, az, el, cov, det, sil, crop in [("a", 0, 24, 0.38, 0.02, 6, False), ("b", 20, 24, 0.38, 0.02, 6, False), ("c", 180, 24, 0.3, 0.015, 5, False),
                                                    ("d", 90, 6, 0.6, 0.03, 7, True), ("e", 270, 48, 0.01, 0.0, 0, False)]]
    _, chosen = model_views.rank(rows, 3)
    names = [c["name"] for c in chosen]
    assert names[0] in {"a", "b"} and not {"a", "b"} <= set(names) and "e" not in names
    assert [c["chosen"] for c in chosen] == list(range(1, len(chosen) + 1))


def test_family_review_scans_sibling_repositories(tmp_path, monkeypatch):
    repo = tmp_path / "Hoards" / "Demo Hoard"
    (repo / ".git").mkdir(parents=True)
    (repo / "ui").mkdir()
    (repo / "ui" / "page.html").write_text("<div class='modal'></div><script>alert('x')</script>", encoding="utf-8")
    (repo / "node_modules").mkdir()
    (repo / "node_modules" / "x.js").write_text("alert(1)", encoding="utf-8")
    me = tmp_path / "Hoards" / "Me"
    (me / ".git").mkdir(parents=True)
    monkeypatch.setattr(family, "REPO_ROOT", me)
    monkeypatch.setattr(family, "REPORT", tmp_path / "report.json")
    report = family.scan()
    demo = next(a for a in report["apps"] if a["app"] == "Demo Hoard")
    assert demo["files_scanned"] == 1 and "modal-div" in demo["by_rule"]
    assert Path(tmp_path / "report.json").exists() and family.last()["hits"] == report["hits"]


def test_block_names_use_layout_traits_before_numbers():
    from vitruvius_hoard.template_catalog.block_names import distinct_names
    html = {"a": '<div class="grid grid-cols-1 lg:grid-cols-[1fr_120px]"><div class="h-32"></div><div class="h-32"></div></div>',
            "b": '<div class="grid grid-cols-1 lg:grid-cols-[120px_1fr]"><div class="h-32"></div><div class="h-32"></div></div>',
            "c": '<div class="flex"><span class="size-3 animate-bounce [animation-delay:0.2s]"></span></div>',
            "d": '<div class="flex"><span class="size-3 animate-bounce"></span></div>'}
    rows = [{"id": "a", "name": "Cuadrículas · 1", "origin": "imported"}, {"id": "b", "name": "Cuadrículas · 2", "origin": "imported"},
            {"id": "c", "name": "Indicadores · 1", "origin": "imported"}, {"id": "d", "name": "Indicadores · 2", "origin": "imported"}]
    names = distinct_names(rows, lambda r: html[r["id"]])
    assert "derecha" in names["a"] and "izquierda" in names["b"] and "escalonado" in names["c"]
    assert not any(n[-1].isdigit() for n in names.values())

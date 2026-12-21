"""From a measured fault to the line that fixes it, and from there to a proposal on the canvas."""
import pytest

from vitruvius_hoard.look import check, repair
from vitruvius_hoard.look.mend import write

CSS = """/* page */
.tag { display: inline-block; border-radius: 999px; padding: 4px 14px;
  background: linear-gradient(90deg, #7c3aed, #ec4899) }
.card{border-radius:24px;box-shadow:0 0 40px rgba(124,58,237,.45);color:#fff}
@media (max-width: 760px) { .card { border-radius: 30px } }
.low{color:#777}
"""


def change(selector, new, was, media=(), **more):
    return {"kind": "css", "file": "/a.css", "media": list(media), "selector": selector, "set": new, "was": was, "why": [], **more}


def test_a_change_touches_only_its_declaration():
    out = repair.edit(CSS, change(".tag", {"border-radius": "6px"}, {"border-radius": "999px"}))
    assert out == CSS.replace("999px", "6px")
    out = repair.edit(CSS, change(".tag", {"background": "#b84ac7"}, {"background-image": "linear-gradient(90deg, rgb(124, 58, 237), rgb(236, 72, 153))"}))
    assert "background: #b84ac7" in out and "gradient" not in out and out.count("border-radius: 999px") == 1
    out = repair.edit(CSS, change(".card", {"box-shadow": "none"}, {"box-shadow": "x"}))
    assert ".card{border-radius:24px;box-shadow:none;color:#fff}" in out
    out = repair.edit(CSS, change(".card", {"border-radius": "16px"}, {"border-top-left-radius": "30px"}, ["@media (max-width:760px)"]))
    assert "{ .card { border-radius: 16px } }" in out and ".card{border-radius:24px" in out
    out = repair.edit(CSS, change(".low", {"color": "#555", "min-height": "40px"}, {"color": "#777"}))
    assert ".low{color:#555;min-height:40px}" in out
    assert repair.edit(CSS, change(".gone", {"color": "#555"}, {})) is None


def test_ink_moves_only_as_far_as_reading_needs():
    for ink, paper in (("#9aa0a6", "#ffffff"), ("#5a5a5a", "#212120"), ("#e0a0ff", "#ffffff"), ("#777777", "#7a7a7a")):
        found = repair.readable(ink, paper)
        assert repair._contrast(found, paper) >= 4.5
    assert repair._contrast(repair.readable("#9aa0a6", "#ffffff"), "#ffffff") < 5.2


def test_words_are_fixed_in_the_page():
    files = {"layout.html": "<html></html>", "pages/index.html": "<h1>🚀 Hola</h1><p>Todo en un solo sitio para tu equipo</p><p>Uno · dos</p>"}
    text = lambda rule, value, new: write(files, {"kind": "remove" if new is None else "text", "text": value, "new": new, "why": []})  # noqa: E731
    assert text("emoji", "🚀 Hola", repair._said("emoji", "🚀 Hola"))["pages/index.html"].startswith("<h1>Hola</h1>")
    assert "Uno, dos" in text("middot", "Uno · dos", repair._said("middot", "Uno · dos"))["pages/index.html"]
    assert "Todo en" not in text("explaining-subtitle", "Todo en un solo sitio para tu equipo", None)["pages/index.html"]


PAGE = """<!doctype html><html lang="es"><head><title>x</title><style>
body{margin:0;background:#fff;color:#111;font:16px/1.5 sans-serif}
.pill{border-radius:999px;background:#eee;padding:4px 16px;display:inline-block;height:20px}
.hero{height:200px;width:600px;background:linear-gradient(90deg,#7c3aed,#ec4899)}
.box{width:300px;height:80px;border:1px solid #ccc;box-shadow:0 0 30px rgba(124,58,237,.6)}
p.pale{color:#b5b5b5}
.box:hover{transform:translateY(-4px)}
</style></head><body><h1>Pedidos</h1><span class="pill">Nuevo</span><div class="hero"></div><div class="box"><p class="pale">Texto que casi no se lee en esta página</p></div></body></html>"""


@pytest.mark.skipif("not __import__('importlib').util.find_spec('playwright')")
def test_the_page_says_where_each_value_is_written():
    try:
        rep = check("", html=PAGE, widths=[1000], limits_={"profile": "app"})
    except Exception as error:  # noqa: BLE001
        pytest.skip(f"no browser here: {error}")
    edits = {e["selector"]: e for e in rep["fixes"] if e["kind"] == "css"}
    assert edits[".pill"]["set"] == {"border-radius": "6px"} and edits[".pill"]["file"] == "<style>"
    assert edits[".hero"]["set"]["background"].startswith("#") and "gradient" in str(edits[".hero"]["was"])
    assert edits[".box"]["set"]["box-shadow"] == "none"
    assert edits[".box:hover"]["set"] == {"transform": "none"}
    assert repair._contrast(edits["p.pale"]["set"]["color"], "#ffffff") >= 4.5 and "1" in edits["p.pale"]["why"][0]["measured"]
    fixed = {"layout.html": "", "pages/index.html": PAGE}
    for e in rep["fixes"]:
        fixed.update(write(fixed, e))
    again = check("", html=fixed["pages/index.html"], widths=[1000], limits_={"profile": "app"})
    left = {f["rule"] for f in again["findings"]}
    assert not left & {"pill", "gradient", "glow", "contrast", "hover-lift"} and again["score"] < rep["score"]

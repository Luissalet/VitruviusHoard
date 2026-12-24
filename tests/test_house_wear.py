"""A stylesheet written by hand, said again with the family theme."""
import re

import pytest

from vitruvius_hoard import house
from vitruvius_hoard.house_wear import Wardrobe, colour, wear

BRIDGED = dict(re.findall(r"(--(?!hoard-)[\w-]+):(var\(--hoard-[\w-]+\))", house._BRIDGE))
CSS = """:root{--brand:#355c9d;--night:#222;--sheet:#fff;--round:18px;color-scheme:light}
body{margin:0;background:#f4f3ed;color:#222d30;font:16px/1.6 system-ui,sans-serif}
h1{font:italic 300 clamp(34px,5vw,64px)/1.1 Georgia,serif;letter-spacing:-.02em;margin:48px 0}
.hero{background:linear-gradient(135deg,#4c1d95,#1e3a8a);color:#fff;padding:96px 24px}
.btn{background:var(--night);color:var(--sheet);border-radius:999px;padding:14px 28px;box-shadow:0 8px 30px rgba(0,0,0,.2)}
.btn:hover{transform:translateY(-2px);background:#000}
.btn-primary{background:var(--brand)}
.card{background:var(--sheet);border:1px solid #ddd;border-radius:var(--round);box-shadow:0 1px 3px #0002}
.photo{background:linear-gradient(#0008,#0000),url(/a.jpg) center/cover}
.muted{color:#6b7280;font-size:.8rem;text-transform:uppercase}
.avatar{width:32px;height:32px;border-radius:50%}
.modal{position:fixed;box-shadow:0 20px 60px rgba(0,0,0,.4)}
.nav a.active{color:var(--brand)}
.name{background:linear-gradient(90deg,red,blue);-webkit-background-clip:text;color:transparent}
.row{color:#444;&:hover{background:#eee}}
@media(max-width:600px){.card{background:#fafafa}}
@font-face{font-family:A;src:url(a.woff2)}
.chart{fill:#355c7d;--share:.5}
"""


def worn(css, scheme="dark"):
    return wear({"assets/style.css": css}, BRIDGED, scheme).get("assets/style.css", css)


def rule(css, selector):
    return re.search(rf"(?:^|[\n}}{{]){re.escape(selector)}\{{([^{{}}]*)", css).group(1)


def test_each_value_goes_to_the_variable_with_its_job():
    css = worn(CSS)
    assert rule(css, "body") == "margin:0;background:var(--hoard-base);color:var(--hoard-tinta);font:var(--hoard-f2)/1.6 var(--hoard-sans)"
    assert rule(css, "h1") == "font:700 var(--hoard-f4)/1.3 var(--hoard-display);letter-spacing:normal;margin:24px 0"
    assert rule(css, ".hero") == "background:var(--hoard-alza);color:var(--hoard-tinta);padding:24px 24px"
    assert rule(css, ".btn") == "background:var(--hoard-tecla);color:var(--hoard-tinta);border-radius:var(--hoard-r2);padding:4px 14px;box-shadow:none"
    assert rule(css, ".btn:hover") == "background:var(--hoard-tecla-alta)"
    assert rule(css, ".btn-primary") == "background:var(--brand);color:var(--hoard-sobre-acento)" and "--brand:var(--hoard-acento)" in css
    assert rule(css, ".muted") == "color:var(--hoard-tinta-2);font-size:var(--hoard-f1);text-transform:none"
    assert rule(css, ".modal") == "position:fixed;box-shadow:var(--hoard-s3)"
    assert rule(css, ".nav a.active") == "color:var(--hoard-acento-tinta)"
    assert "color:var(--hoard-tinta)" in rule(css, ".name") and "gradient" not in rule(css, ".name")
    assert "&:hover{background:var(--hoard-pasar)}" in css and "@media(max-width:600px){.card{background:var(--hoard-alza)}}" in css


def test_pictures_data_and_circles_stay():
    css = worn(CSS)
    for kept in (".photo{background:linear-gradient(#0008,#0000),url(/a.jpg) center/cover}", ".avatar{width:32px;height:32px;border-radius:50%}", "@font-face{font-family:A;src:url(a.woff2)}", ".chart{fill:#355c7d;--share:.5}"):
        assert kept in css


@pytest.mark.parametrize("scheme", ["dark", "light"])
def test_wearing_it_twice_changes_nothing(scheme):
    once = worn(CSS, scheme)
    assert worn(once, scheme) == once


def test_drawings_and_the_ink_on_a_picture_stay():
    kept = """.poster::after{content:"";background:linear-gradient(90deg,#101c29 2%,rgba(16,28,41,.85) 28%,transparent 58%)}
.landscape{background:linear-gradient(155deg,#d9e2d4 45%,#839788 45% 59%,#496b60 59% 71%,#263d37 71%)}
.scope{background:linear-gradient(90deg,var(--rule) 1px,transparent 1px) 0 0/25% 100%}
.bars{background:repeating-linear-gradient(90deg,#222 0 5px,transparent 5px 9px)}"""
    css = worn(":root{--cream:#f8efd8;--rule:#ccc}body{background:#fff}\n" + kept + "\n.poster h2{color:var(--cream)}.hero{background:radial-gradient(circle at 20% 0,#7c3aed,#1e3a8a)}.hero::before{background:radial-gradient(circle,rgba(124,58,237,.4),transparent)}")
    assert kept in css and rule(css, ".poster h2") == "color:#f8efd8"
    assert rule(css, ".hero") == "background:var(--hoard-alza)" and "gradient" not in rule(css, ".hero::before")


def test_a_dark_page_keeps_its_order():
    css = worn("body{background:#0b0b14;color:#eee}.panel{background:#1b1b28;color:#fff}.dim{color:#8a8aa0}button{background:#7c3aed;color:#fff}.note{background:#fff;color:#111}")
    assert rule(css, "body") == "background:var(--hoard-base);color:var(--hoard-tinta)"
    assert rule(css, ".panel") == "background:var(--hoard-alza);color:var(--hoard-tinta)"
    assert rule(css, "button") == "background:var(--hoard-acento);color:var(--hoard-sobre-acento)"
    assert rule(css, ".note") == "background:var(--hoard-pozo);color:var(--hoard-tinta)"


def test_the_styles_inside_a_page_wear_it_too():
    page = "<html><head><style>body{background:#fff}h2{font-size:30px}</style></head><body><p style=\"color:red\">x</p></body></html>"
    out = wear({"pages/a.html": page, "assets/hoard-theme.css": "body{background:#fff}"}, BRIDGED)
    assert out == {"pages/a.html": page.replace("background:#fff", "background:var(--hoard-base)").replace("font-size:30px", "font-size:var(--hoard-f4)")}


@pytest.mark.parametrize("text,expected", [("#fff", (1, 1, 1, 1)), ("rgb(255 0 0 / 50%)", (1, 0, 0, .5)), ("rgba(0,0,0,.2)", (0, 0, 0, .2)), ("hsl(120,100%,50%)", (0, 1, 0, 1)), ("white", (1, 1, 1, 1)), ("currentColor", None), ("rgb(var(--x))", None)])
def test_written_colours_are_read(text, expected):
    got = colour(text)
    assert got is None if expected is None else got == pytest.approx(expected, abs=0.01)


def test_a_length_that_depends_on_the_window_counts_as_its_biggest():
    room = Wardrobe(["html{font-size:62.5%}body{font-size:1.6rem}"])
    assert room.rem == 10 and room.body == 16
    assert room.size("clamp(2rem,5vw,4rem)") == "var(--hoard-f4)" and room.size("1.4rem") == "var(--hoard-f1)" and room.size("1em") == "var(--hoard-f2)"


def test_a_name_is_a_button_when_the_pages_put_it_on_buttons():
    files = {"pages/index.html": '<h2 class="lead">Hoy</h2><button id="save" class="big">Guardar</button><div class="big">x</div><input class="who">',
             "assets/a.css": "#save{background:#355c9d;color:#fff}.big{background:#355c9d}.lead{font:300 40px Georgia,serif}.who{background:#fff}"}
    css = wear(files, BRIDGED)["assets/a.css"]
    assert css == "#save{background:var(--hoard-acento);color:var(--hoard-sobre-acento)}.big{background:var(--hoard-alza)}.lead{font:700 var(--hoard-f4) var(--hoard-display)}.who{background:var(--hoard-campo)}"

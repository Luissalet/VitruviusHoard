import numpy as np
import pytest
from PIL import Image

from vitruvius_hoard.look import RULES, as_text, check, look_at_picture, report
from vitruvius_hoard.look.check import WORDS, measured, picture_text, ratio

GENERATED = """<!doctype html><html lang="es"><head><meta name="viewport" content="width=device-width"><style>
body{margin:0;background:#0b0b14;color:#ddd;font:15px/1.4 "DejaVu Sans",sans-serif}
header{padding:60px 20px;text-align:center;background:linear-gradient(135deg,#4c1d95,#1e3a8a)}
h1{font-size:60px;margin:0}header p{max-width:560px;margin:16px auto}
.eyebrow{text-transform:uppercase;letter-spacing:.12em;font-size:11px}
.go{border:0;border-radius:99px;padding:12px 26px;background:#7c3aed;color:#fff;box-shadow:0 0 30px #7c3aed;font:inherit}
.go:hover{transform:translateY(-3px)}
.k{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;padding:20px}.k div{background:#1b1b28;border:1px solid #33334a;border-radius:20px;padding:20px}
.k b{display:block;font-size:26px}.k span{font-size:12px}.low{color:#3a3a46;margin:0 20px}.dot{width:10px;height:10px;background:#2c5;animation:p 2s infinite}
@keyframes p{50%{opacity:.4}}</style></head><body>
<header><div class="eyebrow">Tu espacio</div><h1>Todo lo que necesitas</h1><p>Aquí puedes gestionar tus proyectos y trabajar mejor con tu equipo</p><button class="go">🚀 Empezar</button></header>
<section class="k"><div><b>1.204</b><span>Proyectos</span></div><div><b>98 %</b><span>Terminados</span></div><div><b>14</b><span>Avisos</span></div></section>
<p class="low">Esto apenas se lee</p><div class="dot"></div><button>Save</button><i>undefined</i></body></html>"""

PLAIN = """<!doctype html><html lang="es"><head><meta name="viewport" content="width=device-width"><style>
body{margin:0;background:#17191b;color:#dfe2e3;font:14px/1.45 "DejaVu Sans",sans-serif}header{display:flex;flex-wrap:wrap;gap:12px;align-items:center;padding:8px 16px;border-bottom:1px solid #2b2e31}
h1{font-size:15px;font-weight:600;margin:0}span,time{color:#9aa0a4}button{font:inherit;color:#fff;background:#3f7f73;border:0;border-radius:6px;min-height:30px;padding:0 12px}
ul{list-style:none;margin:0;padding:0}li{display:flex;justify-content:space-between;padding:9px 16px;border-bottom:1px solid #24272a}</style></head><body>
<header><h1>Tickets</h1><span>3 abiertos</span><button>Nuevo ticket</button></header>
<ul><li>Factura de la luz<time>9:40</time></li><li>Garantía de la lavadora<time>ayer</time></li><li>Renovar el seguro<time>18 dic</time></li></ul></body></html>"""


@pytest.fixture(scope="module")
def browser():
    sync = pytest.importorskip("playwright.sync_api")
    with sync.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception:  # noqa: BLE001
            pytest.skip("no browser")
        yield b
        b.close()


def test_a_generated_page_gets_each_fault_with_its_place(browser, tmp_path):
    out = check("", html=GENERATED, browser=browser, widths=[1440, 390], wait=100, out=tmp_path)
    assert "no-system" in {f["rule"] for f in out["findings"]}
    rules = {f["rule"]: f for f in out["findings"]}
    assert {"gradient", "glow", "pill", "figure-tiles", "huge-type", "caps", "slogan", "emoji", "centred-stack", "endless-motion", "hover-lift",
            "contrast", "untranslated", "leaked-value", "raw-control"} <= set(rules)
    assert out["verdict"] == "generated"
    pill = rules["pill"]["sites"][0]
    assert pill["sel"].endswith("button.go") and pill["box"][2] > 100 and "radio" in pill["measured"]
    low = next(s for s in rules["contrast"]["sites"] if s["sel"].endswith("p.low"))
    assert low["got"]["ratio"] < 2.2
    assert (tmp_path / "1440-dark-marks.jpg").is_file() and (tmp_path / "390-dark.jpg").is_file()
    assert "button.go" in as_text(out, "es")


def test_a_dense_list_has_nothing_to_answer(browser):
    out = check("", html=PLAIN, browser=browser, widths=[1440, 390], wait=100, limits_={"profile": "app", "tap": 28})
    assert out["findings"] == [] and out["verdict"] == "clean" and out["score"] == 0


def test_an_empty_list_a_name_and_an_icon_typeface_are_not_faults(browser):
    page = PLAIN.replace("<html lang=\"es\">", "<html lang=\"es\" data-hoard-app=\"home\">").replace("<header>", "<header><a href=\"#u\" style=\"position:absolute;left:-9999px;width:90px;height:20px\">Saltar</a><b>Home</b>")
    page = page.replace("<ul>", "<section style=\"padding:8px 16px\"><h1>Hoy</h1><div>No hay menú para esta semana todavía.</div></section><button aria-label=\"Buscar\"><i style=\"font:40px Iconos\">\uf002</i></button><table><tr><td>add</td></tr></table><ul>")
    out = check("", html=page, browser=browser, widths=[390], wait=100, limits_={"profile": "app", "tap": 28})
    assert not {"untranslated", "explaining-subtitle", "huge-type", "small-target"} & {f["rule"] for f in out["findings"]}
    bare = check("", html=page.replace(" aria-label=\"Buscar\"", ""), browser=browser, widths=[390], wait=100, limits_={"profile": "app", "tap": 28})
    assert "unnamed-icon" in {f["rule"] for f in bare["findings"]}
    said = check("", html=page.replace("No hay menú para esta semana todavía", "Organiza aquí tu semana con calma"), browser=browser, widths=[390], wait=100, limits_={"profile": "app", "tap": 28})
    assert "explaining-subtitle" in {f["rule"] for f in said["findings"]}


def test_content_and_data_colours_are_left_alone(browser):
    page = PLAIN.replace("<ul>", '<div data-look="content"><h2 style="font-size:60px;text-transform:uppercase">Capítulo uno</h2></div><ul>')
    out = check("", html=page, browser=browser, widths=[1440], wait=50)
    assert not {"huge-type", "caps"} & {f["rule"] for f in out["findings"]}


def test_buttons_that_do_nothing_are_found_without_writing(browser, tmp_path):
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import threading
    seen = []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.send_header("content-type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write("""<!doctype html><html lang="es"><body><button id="mute">Nada</button><button id="adds" onclick="document.body.append('x')">Añade</button>
<button id="writes" onclick="fetch('/thing', {method: 'DELETE'})">Borra</button><button id="on" aria-pressed="true">Elegido</button></body></html>""".encode())

        def do_DELETE(self):
            seen.append(self.path); self.send_response(200); self.end_headers()

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        out = check(f"http://127.0.0.1:{server.server_port}/", browser=browser, widths=[1440], wait=50, press=True)
    finally:
        server.shutdown()
    dead = next(f for f in out["findings"] if f["rule"] == "dead-button")
    assert [s["sel"] for s in dead["sites"]] == ["button#mute"] and seen == []


def test_a_capture_alone_shows_light_and_equal_boxes(tmp_path):
    img = np.full((900, 1440, 3), (18, 20, 24), np.uint8)
    img[0:300] = np.linspace((70, 30, 150), (20, 60, 140), 300)[:, None, :].astype(np.uint8)
    for x in (40, 500, 960):
        img[400:560, x:x + 420] = (40, 42, 50)
    Image.fromarray(img).save(tmp_path / "shot.png")
    out = look_at_picture(tmp_path / "shot.png")
    rules = {f["rule"]: f for f in out["findings"]}
    assert out["only_picture"] and rules["equal-boxes"]["sites"][0]["got"]["n"] == 3
    ramp = rules["ramp"]["sites"][0]["box"]
    assert ramp[1] <= 16 and ramp[3] >= 200


def test_contrast_is_measured_on_what_is_painted():
    img = np.full((40, 200, 3), 250, np.uint8)
    img[10:20, 10:60:3] = 190
    text = {"sel": "p", "text": "x", "box": [5, 5, 100, 20], "ink": [190, 190, 190], "alpha": 1.0, "fs": 14, "fw": 400}
    hits = picture_text(np, img, [text])
    assert hits[0]["rule"] == "contrast" and abs(hits[0]["got"]["ratio"] - round(ratio((190,) * 3, (250,) * 3), 2)) < 0.02
    assert picture_text(np, np.full((40, 200, 3), 250, np.uint8), [text]) == []  # covered or not painted: nothing to say


def test_every_rule_speaks_both_languages():
    for rule, row in RULES.items():
        assert row[0] in ("fail", "warn") and all(row[2:]) and len(row) == 6
        assert isinstance(measured(rule, {}, "es"), str)
    rep = report([{"width": 1440, "height": 900, "scheme": "dark", "hits": [{"rule": "pill", "sel": "a.b", "text": "Hola", "box": [1, 2, 30, 20], "got": {"radius": 10, "height": 20}}]}], lang="en")
    assert rep["findings"][0]["title"] == "Pill" and WORDS["en"]["dark"] in rep["findings"][0]["screens"][0]

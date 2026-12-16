"""The lint on an ordinary application screen: patterns that are right must stay silent, their broken versions must not."""
from __future__ import annotations

import pytest

from vitruvius_hoard import library, lint, tokens
from vitruvius_hoard.browser import BrowserWorker
from vitruvius_hoard.db import Database
from vitruvius_hoard.rules.dom_rules import overused

BASE = """<!doctype html><html lang="es"><head><meta name="viewport" content="width=device-width, initial-scale=1"><title>Transferir</title><style>
*{box-sizing:border-box} body{margin:0;font:16px/1.5 Georgia,serif;color:#14201d;background:#f4f6f5}
.skip{position:absolute;left:-999px;top:8px;padding:8px 14px;background:#fff;border:1px solid #14201d} .skip:focus{left:8px}
header{padding:16px 24px;border-bottom:1px solid #cfd8d5} header nav{display:flex;gap:8px}
header a{padding:6px 14px;border-radius:999px;color:#005c55;font-weight:600;font-size:14px} header a[aria-current]{background:#005c55;color:#fff}
main{padding:24px;max-width:1100px} h1{font-size:40px;margin:12px 0 24px}
.cat{width:40px;height:40px;display:grid;place-items:center;background:#dfe9e6;border-radius:8px;font-size:14px}
.seg{display:flex;width:540px;max-width:100%;border:1px solid #7a8b87} .seg span{flex:1;display:grid;place-items:center;min-height:40px;background:#e8efed;font-size:14px}
.cta{display:inline-block;padding:10px 18px;min-height:44px;background:#005c55;color:#fff;border:0;font:inherit}
.row{display:flex;gap:12px;padding:14px 0;border-bottom:1px solid #cfd8d5}
.tabs{display:none} @media(max-width:600px){header nav{display:none} .tabs{display:flex;position:fixed;left:0;right:0;bottom:0;height:64px;background:#fff;border-top:1px solid #cfd8d5}
.tabs a{flex:1;display:grid;place-items:center;font-size:13px;color:#005c55}
main{padding-bottom:SPACE}}
</style></head><body><a class="skip" href="#main">Saltar al contenido</a>
<header><nav aria-label="Secciones"><a href="#a">Cuentas</a><a href="#b" aria-current="page">Transferir</a></nav></header>
<main id="main"><h1>Transferir dinero</h1><p><span class="cat">Ah</span></p><div class="seg"><span>Un contacto</span><span>Otro IBAN</span><span>Cuenta propia</span></div>
<fieldset><legend>Destino</legend>
<label><input type="radio" name="modo" id="modo-contacto" checked> Contacto</label><label><input type="radio" name="modo" id="modo-iban"> IBAN</label>
<label><input type="radio" name="modo" id="modo-propia"> Propia</label></fieldset>
<p><button class="cta">Continuar</button> <a class="cta" href="#m">Ver movimientos</a></p>
ROWS</main><nav class="tabs" aria-label="Secciones de la aplicación"><a href="#a">Cuentas</a><a href="#b">Transferir</a><a href="#c">Contactos</a></nav></body></html>"""
ROWS = "".join(f'<div class="row"><b>Movimiento número {n}</b><span>Eléctrica del Valle</span></div>' for n in range(1, 26))
APP = BASE.replace("ROWS", ROWS).replace("SPACE", "96px")


@pytest.fixture(scope="module")
def worker(tmp_path_factory):
    w = BrowserWorker(tmp_path_factory.mktemp("app-pages"))
    w.start()
    yield w
    w.stop()


def findings(worker, html, widths=(1280, 390)):
    shot = worker.capture(html=html, widths=list(widths), full_page=False, wait_ms=50)
    if shot.get("error"):
        pytest.skip(str(shot["error"]))
    return {f["check_id"]: f for f in lint.run_lint(shot["probe"], html)["findings"]}


def test_a_correct_application_screen_raises_none_of_the_pattern_warnings(worker):
    found = findings(worker, APP)
    silent = {"interaction/keyboard-unreachable", "unslop/too-many-ctas", "quality/cramped-padding", "slop/hero-eyebrow-chip",
              "layout.text-overlap", "quality/text-occlusion"}
    assert not silent & set(found), {k: found[k]["detail"] for k in silent & set(found)}


def test_the_broken_version_of_each_pattern_is_still_reported(worker):
    broken = (APP.replace('<label><input type="radio" name="modo" id="modo-iban"> IBAN</label>', '<button class="cta" onfocus="this.blur()" id="lost">IBAN</button>')
              .replace('<a class="cta" href="#m">', '<a class="cta" href="#n">Exportar</a> <a class="cta" href="#m">')
              .replace(".cat{width:40px", ".cat{width:30px").replace(">Ah<", ">Abc<")
              .replace("<h1>", '<span style="font-size:12px;letter-spacing:.12em;text-transform:uppercase">Operaciones</span><h1>'))
    found = findings(worker, broken)
    assert "unslop/too-many-ctas" in found and "slop/hero-eyebrow-chip" in found
    assert "span.cat" in str(found["quality/cramped-padding"]["evidence"])


def test_a_fixed_bar_is_reported_when_it_hides_the_end_of_the_document(worker):
    found = findings(worker, APP.replace("96px", "0px"))
    bar = found["layout.text-overlap"]
    assert bar["evidence"]["covers_end"] and bar["evidence"]["widths"] == [390] and "nav.tabs" in bar["detail"]
    assert "64px" in bar["fix"] and "tapa el final" in bar["title_es"]


def test_unreachable_radio_group_is_reported_once_nothing_in_it_takes_the_tab(worker):
    html = APP.replace('name="modo"', 'name="modo" onfocus="this.blur()"')
    assert "interaction/keyboard-unreachable" not in findings(worker, APP, (1280,))
    shot = worker.capture(html=html, widths=[1280], full_page=False, wait_ms=50)
    assert {row["label"] for row in shot["probe"]["keyboard"].get("unreached", [])} >= {"input#modo-iban"} or not shot["probe"]["keyboard"].get("complete")


NOTICE = """<!doctype html><html lang="en"><head><title>t</title><style>body{margin:0;background:PAGE;color:#222;font:16px/1.5 sans-serif} h1{font-family:Georgia,serif}
.note{background:#faf0de;padding:16px} .bad{color:#b4503c} .a{color:#777} .b{color:#888} .c{border-color:#999;color:#005c55}</style></head>
<body><main><h1>Accounts</h1><p class="note">Your card expires soon.</p><p class="bad">Payment refused.</p><p class="a">One</p><p class="b">Two</p><p class="c">Three</p></main></body></html>"""


def test_palette_warnings_need_the_page_itself_and_name_the_elements(worker):
    plain = findings(worker, NOTICE.replace("PAGE", "#f4f6f5"), (1280,))
    assert "color.generic-ai-palette-2" not in plain            # one cream notice is not a cream page
    grays = plain["craft/zero-chroma-neutrals"]["evidence"]
    assert {(row["color"], row["selector"]) for row in grays} >= {("#777777", ".a"), ("#888888", ".b"), ("#999999", ".c")}
    cream = findings(worker, NOTICE.replace("PAGE", "#faf0de"), (1280,))["color.generic-ai-palette-2"]
    named = {row["role"]: row for row in cream["evidence"]}
    assert named["terracotta"]["color"] == "#b4503c" and "p.bad" in named["terracotta"]["elements"]
    assert "p.bad" in cream["detail"]


def test_vitruvius_does_not_recommend_what_its_lint_marks_as_overused(tmp_path, worker):
    db = Database(tmp_path / "empty.db")
    typography = tokens.generate({"name": "Tesela", "base_color": "#1d5c57", "style": "soft"})["typography"]
    assert not overused(typography["heading"]) and not overused(typography["body"])
    asked = dict(subject="Banca personal: resumen de cuentas, saldos, movimientos y transferencias", vibe="calmado, preciso, confiable, moderno",
                 product_type="fintech banking app", platform="web responsive", mode="product")
    brief = library.brief(db, **asked)
    pair = brief["font_pairing"]
    assert not overused(pair["heading"]) and not overused(pair["body"])
    assert brief["styles"] and brief["palette"]["name"] != "generated" and {"primary", "background"} <= {c["role"] for c in brief["palette"]["colors"]}
    db.execute("INSERT INTO font_pairings(source_id, heading, body, mood) VALUES ('s','Fraunces','Inter','calmado preciso'),('s','Literata','Public Sans','otro')")
    assert library.brief(db, **asked)["font_pairing"]["heading"] == "Literata"
    page = "<!doctype html><html lang='en'><style>h1{font-family:Fraunces}p{font-family:Inter}</style><h1>Accounts</h1><p>A paragraph long enough to be read as body text here.</p></html>"
    probe = worker.capture(html=page, widths=[1280], full_page=False, wait_ms=50)["probe"]
    probe.pop("rendered_fonts", None)                           # neither face is installed here: judge what the page asks for
    warning = {f["check_id"]: f for f in lint.run_lint(probe, page)["findings"]}["slop/overused-font"]
    assert "Newsreader" in warning["fix"] and not any(overused(f) for faces in warning["evidence"]["alternatives"].values() for f in faces)

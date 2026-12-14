"""Application template catalogue integration and offline import normalization."""

import json
import re

from PIL import Image
import pytest

from vitruvius_hoard.template_catalog import bootstrap_kit, ingest
from vitruvius_hoard.template_catalog.catalog import catalog_dir, detail, document
from vitruvius_hoard.template_catalog.content_signals import describe_markup
from vitruvius_hoard.template_catalog.dedup import Duplicates, bundle_shape, scripts_digest
from vitruvius_hoard.template_catalog.ingest import metadata, save
from vitruvius_hoard.template_catalog.markup import annotate, page_shape
from vitruvius_hoard.template_catalog.multisite import normalize_site
from vitruvius_hoard.template_catalog.normalize import MEDIA, infer_tokens, normalize, vector_data
from vitruvius_hoard.template_catalog.recommendation import interpret, prioritize
from vitruvius_hoard.template_catalog.site_curation import adapt_site

PATH = "/api/app-template-catalog"


def test_recommend_and_create_from_the_catalog(client, services):
    rows = client.get(PATH, params={"origin": "original", "limit": 100}).json()["templates"]
    assert len(rows) >= 24
    assert {row["kind"] for row in rows} == {"application", "page"}
    response = client.post(PATH + "/recommend", json={"description": "Quiero banca y finanzas con saldo y gastos"})
    results = response.json()["recommendations"]
    assert len(results) == 3
    assert results[0]["id"] == "margen"
    assert results[0]["reason"]
    default = client.get(f"{PATH}/margen", params={"include_files": True}).json()
    response = client.post(f"{PATH}/margen/projects", json={"name": "Cuenta de prueba", "style": "nocturne",
                                                              "include_files": True})
    assert response.status_code == 201, response.text
    project = response.json()
    assert services.app_projects.get(project["id"])["revision"] == project["revision"]
    assert json.loads(project["files"]["project.json"])["catalog_template"]["style"] == "nocturne"
    assert "color-scheme:dark" in project["files"]["assets/starter-tokens.css"]
    assert project["files"]["pages/index.html"] == default["files"]["pages/index.html"]
    assert client.get(f"{PATH}/margen/thumbnail?style=nocturne").headers["content-type"] == "image/webp"
    mobile = client.get(default["thumbnail_mobile"].removeprefix("/design"))
    assert mobile.status_code == 200 and mobile.headers["content-type"] == "image/webp"
    assert client.get(f"{PATH}/margen/thumbnail?width=123").status_code == 400
    assert client.post(f"{PATH}/margen/projects", json={"style": "bad"}).status_code == 400
    assert client.get(f"{PATH}/desconocido").status_code == 404


@pytest.mark.parametrize(("description", "colors"), [
    ("Caja de ritmos con color de marca #A3F", ("#aa33ff",)),
    ("Room planner, brand colour: #69FbD3.", ("#69fbd3",)),
    ("Primary color #000 or #FFF", ("#000000", "#ffffff")),
    ("Festival, colores de marca #3af, #33aaff y #002266", ("#33aaff", "#002266")),
    ("A light palette #abcdef / #321", ("#abcdef", "#332211")),
    ("Sin usar el color #def, con acento HEX #09f", ("#0099ff",)),
    ("Avoid brand colour #ABC. Accent: #933", ("#993333",)),
    ("No quiero el color #123", ()),
    ("Evitar el color #123 y el acento #666, usar color HTML #129", ("#112299",)),
    ("Sin tablas ni color #abc, pero con acentos #112233", ("#112233",)),
    ("Avoid brand colour #09f and accent #ff0, use primary color #123", ("#112233",)),
    ("Don't use primary color #abc", ()),
    ("Sin paleta #09f ni tablas", ()),
    ("Informe #123 con la tarea #abcdef y https://example.test/color#FFF", ()),
    ("Brand #12, color #12345, accent #12345678, color #222extra", ()),
])
def test_brief_colors_have_explicit_cues_and_distinct_valid_values(description, colors):
    brief = interpret(description, None)
    assert brief.brand_colors == colors
    for color in colors:
        assert color not in brief.semantic_query.lower()


@pytest.mark.parametrize(("description", "excluded", "colors"), [
    ("Drum machine without charts or brand color #f00", ["grafica"], []),
    ("A drum machine, no tables or color #abc", ["tabla"], []),
    ("No tables or accent #fed for a drum machine", ["tabla"], []),
    ("No tables for my drum machine", ["tabla"], []),
    ("Sin color #ffe para caja de ritmos", [], []),
    ("No quiero el color #f90 ni el acento #dfa para mi caja de ritmos", [], []),
    ("Sin gráficos y sin acento #fa1 para mi caja de ritmos", ["grafica"], []),
    ("Without charts nor brand color #f00 for my drum machine", ["grafica"], []),
    ("A drum machine without tables, charts, or accent #fed", ["grafica", "tabla"], []),
    ("A drum machine without tables or color #fed, brand color #abc", ["tabla"], ["#aabbcc"]),
    ("Una caja de ritmos sin tablas ni diálogos con acento #abc", ["dialogo", "tabla"], ["#aabbcc"]),
    ("A drum machine without tables or dialogs and with brand colour #09f", ["dialogo", "tabla"], ["#0099ff"]),
])
def test_brief_negative_lists_preserve_target_and_controls(client, services, description, excluded, colors):
    from vitruvius_hoard.agent_tools import call_tool

    body = {"description": description}
    result = client.post(PATH + "/recommend", json=body).json()
    assert result == call_tool(services, "app_template_catalog_recommend", body)
    assert result["brand_colors"] == colors
    assert result["excluded_features"] == excluded
    row = result["recommendations"][0]
    assert row["id"] == "pulso"
    assert row["suggested_style"].startswith("color-") == bool(colors)


def test_palette_description_also_preserves_the_mode_instruction():
    for text, mode in [("paleta clara #f90", "light"), ("paleta oscura #f90", "dark")]:
        result = interpret(text, None)
        assert result.mode == mode and result.brand_colors == ("#ff9900",)
    result = interpret("without a dark palette #abc", None)
    assert result.mode == "light" and not result.brand_colors


def test_brief_color_matches_preview_and_created_tokens_through_api_and_tools(client, services):
    from vitruvius_hoard.agent_tools import call_tool, tool_catalog
    from vitruvius_hoard.software.host import catalog

    tool = "app_template_catalog_recommend"
    native = next(row for row in tool_catalog() if row["name"] == tool)
    cold = next(row for row in catalog() if row["name"] == tool)
    assert native == {key: value for key, value in cold.items() if key != "module"}
    for query, mode in [
        ("Caja de ritmos sin modo oscuro, color de marca #69FBD3, sin tablas ni diálogos", "light"),
        ("Dark mode drum machine with brand colour #69fbd3, without tables or dialogs", "dark"),
    ]:
        body = {"description": query}
        result = client.post(PATH + "/recommend", json=body).json()
        assert result == call_tool(services, tool, body)
        assert result["brand_colors"] == ["#69fbd3"]
        assert result["excluded_features"] == ["dialogo", "tabla"]
        best = result["recommendations"][0]
        assert best["id"] == "pulso" and best["feature_coverage"] == {"matched": 1, "requested": 1}
        assert best["suggested_style"] == f"color-69fbd3-{mode}"
        choice = next(style for style in best["styles"] if style["id"] == best["suggested_style"])
        assert min(choice["ratios"].values()) >= 4.5
        assert choice["adjusted"] == (mode == "light")
        options = client.get(PATH + "/pulso", params={"color": "#69fbd3"}).json()["styles"]
        preview = next(style for style in options if style["id"] == choice["id"])
        assert all(preview[k] == v for k, v in choice.items())
        assert choice["id"] in preview["thumbnail_mobile"]
        saved = call_tool(services, "app_template_catalog_create", {
            "id": best["id"], "style": best["suggested_style"], "description": query, "include_files": True})
        assert choice["colors"]["primary"] in saved["files"]["assets/starter-tokens.css"]
        assert json.loads(saved["files"]["project.json"])["catalog_template"]["style"] == choice["id"]


def test_several_brief_colours_do_not_force_a_choice_or_modify_ordinary_search(client):
    description = "A drum machine in dark mode"
    plain = client.post(PATH + "/recommend", json={"description": description}).json()
    variants = client.post(PATH + "/recommend", json={"description": description + ", palette #FA0 or #ABC"}).json()
    assert variants["brand_colors"] == ["#ffaa00", "#aabbcc"]
    for result in (plain, variants):
        row = result["recommendations"][0]
        assert row["id"] == "pulso" and row["suggested_style"] == "nocturne"
        assert not any(style.get("seed") for style in row["styles"])
    # A previous call must not attach brand variants to shared catalogue metadata.
    assert not any(style.get("seed") for style in client.get(PATH + "/pulso").json()["styles"])


def test_imported_brief_retains_its_own_style_and_functional_match(client, services):
    row = dict(ingest.ORIGINALS["intervalo"][0], id="sample-settings-table", kind="block",
               origin="imported", features=["tabla"], style_modes=True)
    ingest.save(catalog_dir(services.config.data_dir), row, {"pages/index.html": "<table></table>"}, {})
    response = client.post(PATH + "/recommend", json={
        "description": "Un bloque de tabla en oscuro con acento #3af", "kind": "block",
    }).json()
    assert response["brand_colors"] == ["#33aaff"]
    imported = response["recommendations"][0]
    assert imported["id"] == row["id"] and imported["suggested_style"] == "nocturne"
    assert not any(style.get("seed") for style in imported["styles"])


def test_comparing_brand_colours_matches_independent_reads_without_choosing(client, services):
    from vitruvius_hoard.agent_tools import call_tool

    path = PATH + "/fase"
    base = client.get(path).json()
    projects = client.get("/api/app-projects").json()
    args = {"color": "#69FbD3", "compare_color": "c21"}
    paired = client.get(path, params=args).json()
    assert paired == call_tool(services, "app_template_catalog_get", {"id": "fase", **args})
    expected = list(base["styles"])
    for value in args.values():
        expected.extend(client.get(path, params={"color": value}).json()["styles"][-2:])
    assert paired["styles"] == expected
    assert [s["id"] for s in expected[-4:]] == [
        "color-69fbd3-light", "color-69fbd3-dark", "color-cc2211-light", "color-cc2211-dark"]
    assert paired["pages"] == base["pages"]
    for invalid in ({"compare_color": "#123"}, {"color": "aBc", "compare_color": "#aabbcc"},
                    {"color": "#123", "compare_color": "invalid"}):
        assert client.get(path, params=invalid).status_code == 400
    assert client.get(path).json() == base
    assert client.get("/api/app-projects").json() == projects


def test_brand_colour_options_reproduce_the_same_tokens_and_poster_before_creation(client, services):
    from vitruvius_hoard.agent_tools import call_tool
    from vitruvius_hoard.canvas_palette import palette_source
    from vitruvius_hoard.template_catalog.catalog import ORIGINALS, content

    before = client.get("/api/app-projects").json()
    response = client.get(PATH + "/fase", params={"color": "#F90"}).json()
    assert response == call_tool(services, "app_template_catalog_get", {"id": "fase", "color": "ff9900"})
    light, dark = response["styles"][-2:]
    assert light["adjusted"] and not dark["adjusted"]
    assert dark["colors"]["primary"] == "#ff9900"
    assert client.get(PATH + "/fase").json()["styles"] == response["styles"][:-2]
    for style in (light, dark):
        assert min(style["ratios"].values()) >= 4.5
        for size in ("thumbnail", "thumbnail_mobile"):
            preview = client.get(style[size].removeprefix("/design"))
            assert preview.status_code == 200 and preview.headers["content-type"] == "image/webp"
        for record, *_ in ORIGINALS.values():
            original = content(None, record, "original")
            files = content(None, record, style["id"])
            actual = palette_source(files)[3]
            assert actual == {"color-scheme": style["mode"],
                              **{"--vt-" + key: value for key, value in style["colors"].items()}}
            assert files["pages/index.html"] == original["pages/index.html"]
            assert files["layout.html"] == original["layout.html"]
            for key in ("--vt-heading", "--vt-body", "--vt-radius"):
                token = re.search(key + r":[^;}]+", original["assets/starter-tokens.css"])[0]
                assert token in files["assets/starter-tokens.css"]
    assert client.get(PATH + "/fase", params={"color": "#abc1234"}).status_code == 400
    for bad in ("color-abc-light", "color-ffffff-night", "color-ffffff-dark;"):
        assert client.get(PATH + "/fase/thumbnail", params={"style": bad}).status_code == 400
        assert client.post(PATH + "/fase/projects", json={"style": bad}).status_code == 400
    assert client.get("/api/app-projects").json() == before
    args = {"style": light["id"], "include_files": True}
    a = client.post(PATH + "/fase/projects", json=args).json()
    b = call_tool(services, "app_template_catalog_create", {"id": "fase", **args})
    assert a["revision"] == b["revision"] and a["files"] == b["files"]
    assert json.loads(a["files"]["project.json"])["catalog_template"]["style"] == light["id"]
    assert light["colors"]["primary"] in a["files"]["assets/onda.svg"]


def test_imported_assets_are_local_stable_and_searchable(client, services):
    row = metadata(dict(id="hyperui", title="Example blocks", license="MIT", author="Example",
                        url="https://example.test/blocks", version="example"), "public/examples/marketing/heroes/1.html")
    raw = '<section><h1>Trail routes</h1><p>Choose an itinerary.</p><img src="https://example.test/stock.jpg"></section>'
    files, assets = normalize(raw, row, "demo.html", lambda _: None,
                              {"https://example.test/demo.css": ':root{--color-green-700:#356d45;font-family:Georgia}'},
                              default_css="https://example.test/demo.css")
    assert set(assets) == {"assets/demo.css"}
    assert "https://example.test" not in document({**files, **assets})
    markup = files["pages/index.html"]
    assert annotate(markup) == markup
    ids = re.findall(r'data-vid="([^"]+)"', markup)
    assert len(ids) == len(set(ids)) and len(ids) >= 4
    row["tokens"] = infer_tokens(markup, assets)
    save(catalog_dir(services.config.data_dir), row, {**files, "LICENSE": "MIT"}, assets)
    found = client.get(PATH, params={"q": "portada", "origin": "imported"}).json()["templates"]
    assert [entry["id"] for entry in found] == [row["id"]]
    result = detail(catalog_dir(services.config.data_dir), row["id"], include_files=True)
    assert result["files"]["assets/demo.css"] == assets["assets/demo.css"]
    assert result["tokens"]["fonts"] == ["Georgia"]
    assert client.get(f"{PATH}/{row['id']}", params={"color": "#fff"}).status_code == 400
    assert client.post(f"{PATH}/{row['id']}/projects", json={"style": "color-ffffff-dark"}).status_code == 400
    assert client.post(f"{PATH}/{row['id']}/projects", json={}).status_code == 201


def test_pending_attribution_is_visible_without_reusable_source(client, services):
    row = metadata(dict(id="pico", title="Example pages", license="unverified", author="Example",
                        url="https://example.test/pages", version="example"), "v2-html/index.html")
    save(catalog_dir(services.config.data_dir), row, None, {})
    result = client.get(f"{PATH}/{row['id']}?include_files=true").json()
    assert result["provenance"]["license_status"] == "pending"
    assert "files" not in result
    assert client.post(f"{PATH}/{row['id']}/projects", json={}).status_code == 409


def test_description_prefers_the_requested_layout_and_style(client):
    description = "Una página de aterrizaje para presentar un producto oscuro y técnico"
    result = client.post(PATH + "/recommend", json={"description": description}).json()["recommendations"]
    assert result[0]["id"] == "cimbra"
    assert result[0]["suggested_style"] == "nocturne"
    assert result[0]["match"] == "text"
    assert len({(row["kind"], row["category"], row["provenance"]["origin"]) for row in result}) >= 2
    columns = client.post(PATH + "/recommend", json={
        "description": "Quiero una plantilla de la biblioteca para un tablero con columnas pendiente, en curso y hecho",
    }).json()["recommendations"]
    assert columns[0]["id"] == "tablones"


def test_stable_ids_and_canonical_duplicate_signature():
    source = '<main title="Conserva data-vid=manual"><button>Guardar</button><button data-vid="button">Salir</button></main>'
    html = annotate(source)
    assert 'title="Conserva data-vid=manual"' in html
    assert 'data-vid="button-2">Guardar' in html
    assert 'data-vid="button">Salir' in html
    assert annotate(html) == html
    first = '<button class="btn primary" data-vid="a" type="button">Guardar</button>'
    second = '<button type="button" class="primary btn" data-vid="b"> Guardar </button>'
    assert page_shape(first) == page_shape(second)
    assert page_shape(first)[0] != page_shape(first.replace("Guardar", "Publicar"))[0]


def test_dedup_needs_matching_structure_text_and_image_for_near_match(tmp_path):
    pixels = tmp_path / "thumb.png"
    Image.new("RGB", (20, 20), "white").save(pixels)
    colors = Duplicates(tmp_path, {})
    row = {"id": "first", "kind": "block", "category": "producto"}
    shape = page_shape('<section class="green"><h2>Fichas de papel para equipos de archivo</h2></section>')
    colors.add(row, shape, pixels)
    candidate = {**row, "id": "second"}
    similar = page_shape('<section class="red"><h2>Fichas de papel para equipos de archivo</h2></section>')
    assert colors.exact_match(candidate, shape) == "first"
    assert colors.exact_match(candidate, similar) is None
    assert colors.visual_match(candidate, similar, pixels) == "first"
    assert colors.visual_match({**candidate, "category": "otra familia"}, similar, pixels) == "first"
    assert colors.visual_match(candidate, page_shape("<p>Fichas de papel para equipos de archivo</p>"), pixels) is None


def test_linked_site_keeps_pages_and_supports_per_page_thumbnail(client, services):
    source = dict(id="novpix", title="Example sites", license="MIT", author="Example",
                  url="https://example.test/sites", version="example", adapter="linked-sites")
    home = "templates/business/index.html"
    contact = "templates/business/contact.html"
    head = '<html lang="es"><head><link rel="stylesheet" href="site.css"></head>'
    upstream = {
        home: head + '<body class="home"><h1>Un taller</h1><a href="contact.html#message">Contacto</a></body></html>',
        contact: head + '<body class="contact"><h1 id="message">Contacto</h1><form action="/_form/contact">'
                        '<label>Correo <input name="email"></label><button>Enviar</button></form></body></html>',
        "templates/business/site.css": ':root{--accent:#205653}body.contact{font-family:Georgia}',
    }
    row = metadata(source, home)
    files, assets, pages = normalize_site([home, contact], row, upstream.get, {})
    row["pages"] = pages
    row["features"], row["headings"] = describe_markup(files)
    row["tokens"] = infer_tokens(files["pages/index.html"], assets, files["layout.html"])
    assert 'href="/contact#message"' in files["pages/index.html"]
    assert 'data-starter-demo' in files["pages/contact.html"]
    assert '"class": "contact"' in files["pages/contact.html"]
    ids = re.findall(r'data-vid="([^"]+)"', files["pages/index.html"] + files["pages/contact.html"])
    assert len(set(ids)) == len(ids)
    assert any(identifier.startswith("page-contact-") and identifier.endswith("--email") for identifier in ids)
    assert "font-family:Georgia" in document({**files, **assets}, "pages/contact.html")
    save(catalog_dir(services.config.data_dir), row, {**files, "LICENSE": "MIT"}, assets)

    preview = client.get(f"{PATH}/{row['id']}").json()
    assert preview["page_count"] == 2 and "formulario" in preview["features"]
    contact_page = preview["pages"][1]
    assert contact_page["path"] == "/contact"
    mobile = client.get(contact_page["thumbnail_mobile"].removeprefix("/design"))
    assert mobile.status_code == 200 and mobile.headers["content-type"] == "image/webp"
    assert client.get(f"{PATH}/{row['id']}/thumbnail", params={"page": "/missing"}).status_code == 404
    selection = client.post(PATH + "/recommend", json={"description": "Un sitio con páginas de servicios y contacto"}).json()
    assert selection["recommendations"][0]["id"] == row["id"]
    assert "2 páginas enlazadas" in selection["recommendations"][0]["reason"]
    assert "Páginas solicitadas: contacto." in selection["recommendations"][0]["reason"]
    made = client.post(f"{PATH}/{row['id']}/projects", json={"style": "nocturne", "include_files": True})
    assert made.status_code == 201
    assert made.json()["files"]["pages/contact.html"] == files["pages/contact.html"]
    assert 'data-theme="dark"' in made.json()["files"]["layout.html"]


def test_curated_site_keeps_navigation_labels_and_destinations():
    source = adapt_site("novpix", "templates/business/index.html", "<main></main>")
    assert '<a href="services.html">Servicios</a>' in source
    assert '<a href="contact.html">Contacto</a>' in source


def test_import_keeps_completed_entries_after_source_failure(monkeypatch, tmp_path, services):
    def fake_collection(cache, source, extras):
        if source["id"] == "bootstrap":
            raise OSError("Dependency unavailable")
        if source["id"] == "hyperui":
            path = "public/examples/marketing/heroes/1.html"
            body = "<main><h1>Archivo de papel</h1><p>Clasifica el material por tamaño.</p></main>"
        else:
            path = "v2-html/index.html"
            body = "<main><h1>Taller de maquetas</h1><p>Organiza las mesas de montaje.</p></main>"
        yield path, body, lambda _: None, {"demo.css": "main{font-family:Georgia}"}, "MIT", "demo.css", []

    monkeypatch.setattr(ingest, "collection", fake_collection)
    root = catalog_dir(tmp_path)
    streamed = []
    report = ingest.ingested(root, services.browser, tmp_path, ["hyperui", "bootstrap", "pico"],
                             minimum=0, progress=streamed.append)
    assert report == streamed
    assert [row["status"] for row in report] == ["imported", "source_failed", "imported"]
    assert report[1]["source"] == "bootstrap"
    assert detail(root, report[0]["id"])["id"] == report[0]["id"]


def test_module_kit_requires_local_scripts_and_prefers_real_controls(services, client):
    collection = dict(id="colorlib-kit", adapter="bootstrap-kit", title="Example kit", license="MIT",
                      author="Example", url="https://example.test/kit", version="example")
    path = "bs6-dialogs/02-scrollable/index.html"
    source = ('<head><link href="theme.css" rel="stylesheet"><script type="module" src="remote.js"></script></head>'
              '<main><div class="variant-inner"><h1>Example</h1>'
              '<dialog class="dialog-scrollable"><h2>Texto de ejemplo</h2></dialog></div></main>')
    adapted = bootstrap_kit.adapt_example(path, source)
    assert "remote.js" not in adapted
    files, assets, pages = normalize_site([path], ingest.metadata(collection, path),
                                          lambda name: adapted if name == path else "body{color:teal}", {})
    assert pages[0]["path"] == "/"
    record = ingest.metadata(collection, path)
    record["features"], record["headings"] = describe_markup(files)
    assert "diálogo desplazable" in record["features"]
    tokens = infer_tokens("", {"assets/theme.css": ":root {--bs-primary-base:oklch(55% .15 180); --line:#9cb}"})
    assert tokens["variables"]["--bs-primary-base"] == "oklch(55% .15 180)"
    assert len(tokens["colors"]) == 2 and "#99ccbb" in tokens["colors"]
    scripts = {"bs6-dialogs/assets/js/base.js": "import { Dialog } from 'bootstrap'",
               "bs6-dialogs/assets/js/main.js": "import './base.js'"}
    modules = bootstrap_kit.module_assets(path, scripts.get, {"bootstrap-kit-module": "export const Dialog = 1"})
    assert "from './kit-components.js'" in modules["assets/base.js"]
    files["layout.html"] = files["layout.html"].replace("</body>", '<script type="module" src="/assets/kit-main.js"></script></body>')
    html = document({**files, **modules})
    assert html != document({**files, **modules, "assets/kit-components.js": "export const Dialog = 2"})
    ingest.save(catalog_dir(services.config.data_dir), record, files, {**assets, **modules})
    row = client.post(PATH + "/recommend", json={"description": "Un componente con un diálogo con scroll"}).json()
    assert row["recommendations"][0]["id"] == record["id"]
    assert "diálogo desplazable" in row["recommendations"][0]["reason"]


def test_linked_open_site_keeps_only_registered_local_vectors():
    entry = "camp/index.html"
    style = "<head><link rel=\"stylesheet\" href=\"theme.css\"></head>"
    source = (style + '<body><main><h1>Campamento</h1><img src="local.svg" alt="Pinar">'
              '<img src="../other.svg"><img src="external.svg"></main></body>')
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 20"><defs>'
           '<rect id="tree" width="40" height="20"/></defs><use href="#tree"/></svg>')
    unrelated = '<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.test/a.png"/></svg>'
    upstream = {entry: source, "camp/theme.css": ":root{--accent:#204d44}", "camp/local.svg": svg,
                "other.svg": svg, "camp/external.svg": unrelated}
    record = {"name": "Campamento", "mode": "light", "framework": "plain", "description": "Prueba de parcelas"}
    files, _, _ = normalize_site([entry], record,
                                  upstream.get, {}, allow_vectors=True)
    html = files["pages/index.html"]
    assert vector_data(svg) in html and "https://example.test" not in html
    assert html.count(MEDIA) == 2
    assert 'alt="Pinar" data-vid=' in html


def test_page_duplicate_requires_both_viewports(tmp_path):
    wide = tmp_path / "wide.png"
    narrow = tmp_path / "narrow.png"
    different = tmp_path / "different.png"
    Image.new("RGB", (20, 20), "white").save(wide)
    Image.new("RGB", (20, 20), "white").save(narrow)
    shade = Image.new("L", (20, 20))
    shade.putdata([255 - column * 12 for _ in range(20) for column in range(20)])
    shade.save(different)
    row = {"id": "site-one", "kind": "page"}
    candidate = {"id": "site-two", "kind": "page"}
    first = page_shape('<main class="first"><h1>Catálogo de muestras para un archivo de papel</h1></main>')
    second = page_shape('<main class="second"><h1>Catálogo de muestras para un archivo de papel</h1></main>')
    duplicate = Duplicates(tmp_path, {})
    duplicate.add(row, first, wide, narrow)
    assert duplicate.exact_match(candidate, second) is None
    assert duplicate.visual_match(candidate, second, wide, narrow) == "site-one"
    assert duplicate.visual_match(candidate, second, wide, different) is None
    assert duplicate.visual_match(candidate, second, wide) is None


def test_catalogue_creation_respects_selected_document_language(client):
    template = f"{PATH}/tablones"
    original = client.get(template, params={"include_files": True}).json()["files"]
    for locale in ("en", "es", None):
        body = {"include_files": True}
        if locale is not None:
            body["lang"] = locale
        response = client.post(template + "/projects", json=body)
        assert response.status_code == 201
        files = response.json()["files"]
        assert json.loads(files["project.json"]).get("lang") == locale
        assert f'<html lang="{locale or "es"}">' in files["layout.html"]
        assert files["pages/index.html"] == original["pages/index.html"]
        if locale == "en":
            assert '<body lang="es">' in files["layout.html"]
        else:
            assert files["layout.html"] == original["layout.html"]
    assert client.post(template + "/projects", json={"lang": "fr"}).status_code == 400


def test_duplicate_comparison_keeps_different_button_behaviors(tmp_path):
    screenshot = tmp_path / "thumb.png"
    Image.new("RGB", (20, 20), "white").save(screenshot)
    html = '<main><h1>Revisar el catálogo de muestras de papel</h1><button>Continuar</button></main>'
    row = {"id": "sample-one", "kind": "block"}
    candidate = {"id": "sample-two", "kind": "block"}
    first = bundle_shape({"pages/index.html": html}, {"assets/app.js": "digest-one"})
    second = bundle_shape({"pages/index.html": html}, {"assets/app.js": "digest-two"})
    duplicates = Duplicates(tmp_path, {})
    duplicates.add(row, first, screenshot)
    assert duplicates.exact_match(candidate, first) == "sample-one"
    assert duplicates.exact_match(candidate, second) is None
    assert duplicates.visual_match(candidate, second, screenshot) is None


def test_detects_the_validation_and_progress_controls_used_for_matching():
    features, _ = describe_markup({"pages/index.html": '<input aria-invalid="true"><ol><li data-rule></li></ol>'
                                   '<section data-step-panel="review"><button data-copy>Copiar</button></section>'})
    assert {"validación del campo", "lista de validación", "indicador de pasos", "copia de código"} <= set(features)


def test_duplicate_comparison_ignores_script_tag_formatting():
    first = {"pages/index.html": """<h1>Muestras</h1><script defer type="module">
start();
</script>"""}
    second = {"pages/index.html": """<h1>Muestras</h1><!-- <script>ignore()</script> -->
<script data-vid="module" type='module' defer=''>start();</script>"""}
    assert bundle_shape(first) == bundle_shape(second)


def test_native_control_configuration_distinguishes_visual_duplicates():
    first = '<p>Escoge el archivo del catálogo de colores.</p><input type="file">'
    second = '<p>Escoge el archivo del catálogo de colores.</p><input type="file" multiple>'
    assert page_shape(first)[1] != page_shape(second)[1]
    features, _ = describe_markup({"pages/index.html": second + '<ul class="govuk-error-summary__list"></ul>'})
    assert {"varios archivos", "resumen de errores"} <= set(features)


def test_exact_dedup_keeps_the_builtin_template_without_a_thumbnail(tmp_path):
    from vitruvius_hoard.template_catalog.catalog import content, load_record
    row = load_record(tmp_path, "intervalo")
    files = content(tmp_path, row, "original")
    shape = bundle_shape(files, scripts_digest(files))
    duplicates = Duplicates(tmp_path, {row["id"]: row})
    assert duplicates.exact_match({"id": "candidate"}, shape) == row["id"]


def test_english_description_uses_observed_controls_in_both_reasons(client, services):
    import copy

    row = copy.deepcopy(ingest.ORIGINALS["intervalo"][0])
    row.update(id="sample-paginated-list", kind="block", origin="imported", features=["paginación", "navegación"])
    ingest.save(catalog_dir(services.config.data_dir), row, {"pages/index.html": "<nav></nav>"}, {})
    result = client.post(PATH + "/recommend", json={
        "description": "A block for paginated results with page numbers in dark mode",
    }).json()["recommendations"][0]
    assert result["id"] == row["id"]
    assert "paginación" in result["reason"]
    assert "pagination" in result["features_en"] and "Includes pagination" in result["reason_en"]


def test_normalization_keeps_authored_names_ahead_of_placeholder_fallback():
    from vitruvius_hoard.template_catalog.normalize import normalize
    record = {"name": "Sample", "description": "Sample form", "kind": "block", "framework": "plain", "mode": "light"}
    source = """<html><head><link rel="stylesheet" href="theme.css"></head><body><main>
<input id="item-name" placeholder="Sample name"><label for="item-name">Item name</label>
<label>Notes<textarea placeholder="Example notes"></textarea></label>
<input aria-labelledby="item-team" placeholder="Team example"><p id="item-team">Team</p>
<input placeholder="Filter items"></main></body></html>"""
    files, _ = normalize(source, record, "index.html", lambda path: "main{color:teal}", {})
    page = files["pages/index.html"]
    assert 'aria-label="Sample name"' not in page
    assert 'aria-label="Example notes"' not in page
    assert 'aria-label="Team example"' not in page
    assert 'aria-label="Filter items"' in page


def test_download_reads_partial_chunks_and_publishes_only_verified_bytes(tmp_path, monkeypatch):
    from hashlib import sha256
    from io import BytesIO

    data = b"pinned collection split across several chunks"
    expected = sha256(data).hexdigest()

    class ChunkedResponse(BytesIO):
        def read(self, size=-1):
            return super().read(min(size, 7))

    monkeypatch.setattr(ingest, "urlopen", lambda *args, **kwargs: ChunkedResponse(data))
    path = ingest.downloaded(tmp_path, "sample.zip", "https://example.test/collection", expected)
    assert path.read_bytes() == data
    with pytest.raises(ValueError, match="Archivo distinto"):
        ingest.downloaded(tmp_path, "broken.zip", "https://example.test/collection", "0" * 64)
    assert list(tmp_path.iterdir()) == [path]


def test_rebuilt_template_supersedes_its_previous_duplicate_signature(tmp_path):
    thumb = tmp_path / "thumb.png"
    Image.new("RGB", (20, 20), "white").save(thumb)
    first = bundle_shape({"pages/index.html": "<p>Escoge una muestra de nuestro catálogo de papel.</p>"})
    second = bundle_shape({"pages/index.html": "<p>Consulta la próxima fecha disponible para el préstamo.</p>"})
    duplicate = Duplicates(tmp_path, {})
    row = {"id": "rebuilt", "kind": "block"}
    candidate = {"id": "candidate", "kind": "block"}
    duplicate.add(row, first, thumb)
    assert duplicate.exact_match(candidate, first) == "rebuilt"
    duplicate.add(row, second, thumb)
    assert duplicate.exact_match(candidate, first) is None
    assert duplicate.visual_match(candidate, first, thumb) is None
    assert duplicate.exact_match(candidate, second) == "rebuilt"


def test_classic_script_mime_and_boolean_spelling_do_not_create_duplicates():
    body = "<h1>Muestras</h1>"
    default = {"pages/index.html": body + "<script defer>run();</script>"}
    explicit = {"pages/index.html": body + '<script type="text/javascript" defer="defer">run();</script>'}
    module = {"pages/index.html": body + '<script type="module" defer>run();</script>'}
    assert bundle_shape(default) == bundle_shape(explicit)
    assert bundle_shape(default) != bundle_shape(module)


def test_recommendation_respects_excluded_controls_in_both_languages(client, services):
    import copy

    for id, features in [("sample-ledger-chart", ["tabla", "gráfica"]), ("sample-ledger-list", ["tabla"])]:
        row = copy.deepcopy(ingest.ORIGINALS["intervalo"][0])
        row.update(id=id, kind="block", origin="imported", features=features, name="Registro de muestras", style_modes=True)
        ingest.save(catalog_dir(services.config.data_dir), row, {"pages/index.html": "<table></table>"}, {})
    for description in ("Un bloque de registro con tabla sin gráficos y en oscuro",
                        "A block with a table without charts and in dark mode"):
        result = client.post(PATH + "/recommend", json={"description": description, "kind": "block"}).json()
        assert result["excluded_features"] == ["grafica"]
        assert result["excluded_labels"] == ["gráfica"]
        assert result["excluded_labels_en"] == ["chart"]
        assert result["recommendations"][0]["id"] == "sample-ledger-list"
        assert result["recommendations"][0]["suggested_style"] == "nocturne"
        assert all("gráfica" not in row["features"] for row in result["recommendations"])


def test_equivalent_html_flags_deduplicate_without_merging_distinct_control_states():
    default = {"pages/index.html": '<details open><summary>Ficha</summary><input required></details>'}
    explicit = {"pages/index.html": '<details open="open"><summary>Ficha</summary><input required="required"></details>'}
    collapsed = {"pages/index.html": '<details><summary>Ficha</summary><input required></details>'}
    assert bundle_shape(default) == bundle_shape(explicit)
    assert bundle_shape(default)[:2] != bundle_shape(collapsed)[:2]
    active = {"pages/index.html": '<button aria-pressed="true">Filtrar muestras</button>'}
    inactive = {"pages/index.html": '<button aria-pressed="false">Filtrar muestras</button>'}
    assert bundle_shape(active)[1] != bundle_shape(inactive)[1]


def test_short_inbox_description_reports_both_requested_controls(client, services):
    row = dict(ingest.ORIGINALS["intervalo"][0], id="sample-inbox-page", kind="page", origin="imported",
               name="Bandeja de ejemplo", features=["bandeja con lectura", "filtro de mensajes pendientes"])
    ingest.save(catalog_dir(services.config.data_dir), row, {"pages/index.html": "<main></main>"}, {})
    response = client.post(PATH + "/recommend", json={
        "description": "A page with a reading pane and unread message filter, without charts or dialogs",
    }).json()
    assert response["excluded_labels_en"] == ["dialog", "chart"]
    best = response["recommendations"][0]
    assert best["id"] == "sample-inbox-page"
    assert best["feature_coverage"] == {"matched": 2, "requested": 2}


def test_comma_separated_exclusions_preserve_following_requirements(client, services):
    row = dict(ingest.ORIGINALS["intervalo"][0], id="sample-inbox-page", kind="page", origin="imported", style_modes=True,
               name="Bandeja de ejemplo", features=["bandeja con lectura", "filtro de mensajes pendientes"])
    ingest.save(catalog_dir(services.config.data_dir), row, {"pages/index.html": "<main></main>"}, {})
    for description in (
        "Una página sin gráficos, tablas ni diálogos, con panel de lectura y filtro de mensajes pendientes y en oscuro",
        "A page with a reading pane and unread message filter without charts, tables, or dialogs and in dark mode",
        "Una página con panel de lectura y filtro de mensajes pendientes que no incluya gráficos, tablas ni diálogos y en oscuro",
        "A page with a reading pane and unread message filter with no charts, tables, or dialogs and in dark mode",
        "A page with a reading pane and unread message filter; don't include charts, tables, or dialogs and in dark mode",
    ):
        result = client.post(PATH + "/recommend", json={"description": description}).json()
        assert result["excluded_features"] == ["dialogo", "grafica", "tabla"]
        assert result["excluded_labels_en"] == ["dialog", "chart", "table"]
        first = result["recommendations"][0]
        assert first["id"] == "sample-inbox-page"
        assert first["suggested_style"] == "nocturne"
        assert first["feature_coverage"] == {"matched": 2, "requested": 2}


def test_near_duplicate_shape_keeps_form_payload_and_control_target():
    first = '<label for="sample">Muestra</label><input id="sample" name="lot" value="paper"><button aria-controls="summary">Ver</button>'
    exact, structure, _ = bundle_shape({"pages/index.html": first})
    for alternative in (first.replace('value="paper"', 'value="linen"'), first.replace('name="lot"', 'name="supply"'),
                        first.replace('for="sample"', 'for="another"'), first.replace('aria-controls="summary"', 'aria-controls="details"')):
        other_exact, other_structure, _ = bundle_shape({"pages/index.html": alternative})
        assert other_exact != exact and other_structure != structure


def test_duplicate_shape_preserves_preformatted_layout_and_field_contents():
    page = '<pre><code>id  estado\n14  listo</code></pre><textarea>nota\n  corta</textarea>'
    exact, structure, _ = bundle_shape({"pages/index.html": page})
    assert bundle_shape({"pages/index.html": page.replace("\n", "\r\n")})[:2] == (exact, structure)
    for changed in (page.replace("14  listo", "14 listo"), page.replace("\n  corta", " corta")):
        other_exact, other_structure, _ = bundle_shape({"pages/index.html": changed})
        assert other_exact != exact and other_structure != structure


def test_bank_account_brief_prefers_original_filtered_transaction_table(client):
    for description in (
        "Panel de cuentas de un banco con tabla de movimientos y filtros",
        "A bank account dashboard with a table of transactions and filters",
    ):
        result = client.post(PATH + "/recommend", json={"description": description}).json()
        first = result["recommendations"][0]
        assert first["id"] == "margen"
        assert first["feature_coverage"] == {"matched": 1, "requested": 1}
        assert "tabla con filtros" in first["features"] and "filterable table" in first["features_en"]
        assert "banking and finance" in first["reason_en"]


def test_near_duplicate_shape_keeps_implicit_option_values():
    first = '<label>Medida<select name="length"><option>Mediana</option></select></label>'
    implicit = first.replace("Mediana", "Grande")
    assert bundle_shape({"pages/index.html": first})[1] != bundle_shape({"pages/index.html": implicit})[1]
    explicit = first.replace("<option>", '<option value="medium">')
    assert bundle_shape({"pages/index.html": explicit})[1] == bundle_shape({"pages/index.html": explicit.replace("Mediana", "Medio")})[1]


def test_recommendation_reads_explicit_theme_and_english_named_style():
    assert interpret("Una lista clara de muebles para el taller", None).mode is None
    assert interpret("A light lunch menu", None).mode is None
    assert interpret("Una página en modo claro sobre el fondo oscuro de las fotos", None).mode == "light"
    requested = interpret("A dark subject in light mode with an industrial look", None)
    assert (requested.mode, requested.style) == ("light", "workshop")


@pytest.mark.parametrize(("attribute", "before", "after"), [
    ("min", "1", "3"), ("max", "12", "24"), ("step", "1", "2"),
    ("pattern", "[A-Z]+", "[0-9]+"), ("accept", "image/png", "image/webp"),
    ("maxlength", "20", "40"), ("list", "covers", "labels"),
])
def test_near_duplicate_shape_keeps_field_constraints(attribute, before, after):
    source = f'<label>Cajas <input {attribute}="{before}"></label>'
    changed = source.replace(f'="{before}"', f'="{after}"')
    assert bundle_shape({"pages/index.html": source})[1] != bundle_shape({"pages/index.html": changed})[1]


def test_recommendation_resolves_negative_and_positive_theme_requests():
    assert interpret("Una tabla con totales sin modo oscuro", None).mode == "light"
    assert interpret("A page with a chart without a dark theme", None).mode == "light"
    assert interpret("A page without a light theme", None).mode == "dark"
    assert interpret("Una página sin modo oscuro y en modo claro", None).mode == "light"


def test_css_chart_does_not_count_as_a_table_in_the_description():
    source = '<table class="charts-css column" data-switchable-series><tr><td>12</td></tr></table>'
    assert describe_markup({"pages/index.html": source})[0] == ["gráfica", "series de gráfica seleccionables"]
    assert describe_markup({"pages/index.html": source + '<table><tr><td>Salidas</td></tr></table>'})[0][-1] == "tabla"


def test_near_duplicate_shape_keeps_table_header_bindings():
    source = '<table><tr><th id="matte" scope="col">Mate</th><td headers="matte">6</td></tr></table>'
    for changed in (source.replace('scope="col"', 'scope="row"'), source.replace('headers="matte"', 'headers="gloss"'),
                    source.replace("<td ", '<td colspan="2" ')):
        assert page_shape(source)[1] != page_shape(changed)[1]


def test_recommendation_reads_negative_controls_and_affirmative_follow_up():
    spanish = interpret("Un bloque sin diálogos. No quiero tablas ni gráficas y sí un selector de semana numerada", None)
    assert spanish.excluded == ("dialogo", "grafica", "tabla")
    assert spanish.features == ("selector de semana numerada",)
    english = interpret("A page with a calendar. Don't use tables or charts but with a calendar with a date range", None)
    assert english.excluded == ("grafica", "tabla")
    assert "calendario con intervalo de fechas" in english.features
    assert interpret("No quiero modo oscuro; necesito un calendario", None).mode == "light"


def test_duplicates_distinguish_link_and_form_actions():
    link = '<a href="partes.pdf" download="partes.pdf" target="_self">Partes</a>'
    assert page_shape(link)[1] != page_shape(link.replace('download="partes.pdf" ', ""))[1]
    assert page_shape(link)[1] != page_shape(link.replace("_self", "_blank"))[1]
    form = '<form enctype="multipart/form-data"><button formmethod="post">Guardar</button></form>'
    assert page_shape(form)[1] != page_shape(form.replace("multipart/form-data", "text/plain"))[1]
    assert page_shape(form)[1] != page_shape(form.replace("post", "get"))[1]


def test_recommendation_reads_exclusions_after_conjunctions():
    english = interpret("A page with a range slider with two handles and no charts, tabs, or tables and in dark mode", None)
    assert english.excluded == ("grafica", "pestanas", "tabla")
    assert "intervalo con dos tiradores" in english.features and english.mode == "dark"
    spanish = interpret("Un bloque con deslizador con marcas pero no tablas, con estilo tinta", None)
    assert spanish.excluded == ("tabla",)
    assert "deslizador con marcas" in spanish.features and spanish.style == "ledger-ink"


def test_near_duplicate_shape_keeps_slider_and_focus_semantics():
    source = '<div role="slider" aria-orientation="vertical" aria-valuemin="0" aria-valuemax="100" aria-valuenow="50" tabindex="0"></div>'
    for changed in (source.replace("vertical", "horizontal"), source.replace("100", "80"),
                    source.replace("50", "75"), source.replace('tabindex="0"', 'tabindex="-1"')):
        assert page_shape(source)[1] != page_shape(changed)[1]


def test_recommendation_excludes_the_qualified_control_only():
    spanish = interpret("Una página sin tabla con filtros y con degradado editable con ángulo", None)
    assert spanish.excluded == ("tabla con filtros",)
    assert spanish.features == ("degradado editable con angulo",)
    english = interpret("A block with a numeric keypad with backspace but no slider with tick marks and in dark mode", None)
    assert english.excluded == ("deslizador con marcas",)
    assert english.features == ("teclado numerico con borrado",) and english.mode == "dark"


def test_near_duplicate_shape_keeps_keyboard_hints_and_spoken_values():
    source = '<input type="text" inputmode="numeric" enterkeyhint="done" aria-valuetext="Expanded">'
    for changed in (source.replace('inputmode="numeric"', 'inputmode="text"'),
                    source.replace('enterkeyhint="done"', 'enterkeyhint="search"'),
                    source.replace("Expanded", "Compact")):
        assert page_shape(source)[1] != page_shape(changed)[1]


def test_recommendation_prioritizes_the_requested_control_over_an_empty_format_match():
    brief = interpret("A block with a numeric keypad with backspace but no slider with tick marks and in dark mode", None)
    common = {"origin": "imported", "category": "herramientas", "mode": "dark", "provenance": {"origin": "Fixture"}}
    counter = {**common, "id": "counter", "name": "Contador", "kind": "block", "tags": ["numeric"],
               "features": ["cantidad con botones de incremento"]}
    keypad = {**common, "id": "keypad", "name": "Teclado", "kind": "page", "tags": ["keypad"],
              "features": ["teclado numérico con borrado"]}
    picked = prioritize([counter, keypad], brief, ["counter", "keypad"], {"counter"}, [], lambda _: [])
    assert picked[0][0] == "keypad"



@pytest.mark.parametrize("wording", ["borrado", "retroceso", "tecla de retroceso"])
def test_spanish_keypad_brief_keeps_control_exclusion_and_dark_mode(wording):
    brief = interpret(f"Un bloque con teclado numérico con {wording}, sin deslizador con marcas y en modo oscuro", None)
    assert (brief.kind, brief.mode) == ("block", "dark")
    assert brief.features == ("teclado numerico con borrado",)
    assert brief.excluded == ("deslizador con marcas",)


def test_recommendation_explains_unmatched_controls_in_both_languages(client):
    result = client.post(PATH + "/recommend", json={
        "description": "Un teclado numérico con retroceso", "kind": "page",
    }).json()["recommendations"]
    assert result
    for row in result:
        assert row["feature_coverage"] == {"matched": 0, "requested": 1}
        assert "Falta el control solicitado." in row["reason"]
        assert "The requested control is missing." in row["reason_en"]


def test_near_duplicate_shape_keeps_help_and_option_group_associations():
    source = ('<select aria-describedby="hint" aria-labelledby="name">'
              '<optgroup label="Morning"><option value="1">One</option></optgroup></select>')
    for changed in (source.replace('"hint"', '"warning"'), source.replace('"name"', '"title"'),
                    source.replace('"Morning"', '"Evening"')):
        assert page_shape(source)[1] != page_shape(changed)[1]



@pytest.mark.parametrize("wording", ["multi-select", "multi select", "multi‑select"])
def test_english_control_labels_ignore_hyphen_variants(wording):
    label = f"{wording} with a selection limit"
    included = interpret(f"A page with a {label} in dark mode", None)
    assert (included.kind, included.mode, included.features) == ("page", "dark", ("seleccion multiple con limite",))
    excluded = interpret(f"A page with a local file queue but no {label} and in dark mode", None)
    assert excluded.excluded == ("seleccion multiple con limite",)
    assert excluded.features == ("cola local de archivos",)


def test_near_duplicate_shape_keeps_file_and_validation_behavior():
    source = ('<input id="files" type="file" accept=".csv" capture="environment" webkitdirectory'
              ' aria-invalid="true" aria-errormessage="error"><output for="files"></output>')
    for changed in (source.replace(".csv", ".tsv"), source.replace("environment", "user"),
                    source.replace(" webkitdirectory", ""), source.replace('"true"', '"false"'),
                    source.replace('"error"', '"next"'), source.replace('for="files"', 'for="source"')):
        assert page_shape(source)[1] != page_shape(changed)[1]



@pytest.mark.parametrize("separator", [",", ";"])
def test_comma_delimited_control_exclusion_keeps_format_and_style(separator):
    brief = interpret(f"A page with a pan and zoom floor plan{separator} no stacked panels with adjustable height, charts or tables, in dark mode", None)
    assert (brief.kind, brief.mode, brief.style) == ("page", "dark", "nocturne")
    assert brief.features == ("plano con zoom y desplazamiento",)
    assert brief.excluded == ("grafica", "paneles apilados con altura ajustable", "tabla")


def test_punctuation_exclusion_in_spanish_with_qualified_control():
    brief = interpret("Un bloque con paneles apilados con altura ajustable, no un plano con zoom y desplazamiento, en oscuro", None)
    assert brief.features == ("paneles apilados con altura ajustable",)
    assert brief.excluded == ("plano con zoom y desplazamiento",)
    assert (brief.kind, brief.mode) == ("block", "dark")
    assert not interpret("Una página con un plano, no solo una tabla", None).excluded
    assert not interpret("A page with a plan, not only a chart", None).excluded


def test_near_duplicate_shape_keeps_keyboard_shortcuts_and_live_region_priority():
    source = '<div role="separator" aria-keyshortcuts="ArrowLeft ArrowRight"><output aria-live="polite"></output></div>'
    assert page_shape(source)[1] != page_shape(source.replace("ArrowLeft ArrowRight", "ArrowUp ArrowDown"))[1]
    assert page_shape(source)[1] != page_shape(source.replace("polite", "assertive"))[1]



@pytest.mark.parametrize("verb", ["omit", "skip", "leave out"])
def test_conversational_exclusion_keeps_requested_control_and_style(verb):
    brief = interpret(f"A page with a waveform player with cue points. Please {verb} audio range selection, charts or tables, in dark mode", None)
    assert (brief.kind, brief.mode, brief.style) == ("page", "dark", "nocturne")
    assert brief.features == ("reproductor de onda con puntos de escucha",)
    assert brief.excluded == ("grafica", "seleccion de un fragmento de audio", "tabla")


def test_spanish_exclusion_of_a_qualified_control_with_contracted_article():
    brief = interpret("Un bloque con selección de un fragmento de audio. Prescinde del comparador de revisiones por palabras, en oscuro", None)
    assert brief.features == ("seleccion de un fragmento de audio",)
    assert brief.excluded == ("comparador de revisiones por palabras",)
    assert (brief.kind, brief.mode) == ("block", "dark")


def test_near_duplicate_shape_keeps_media_controls_and_caption_behavior():
    source = ('<video controls muted preload="metadata" playsinline src="sample.webm">'
              '<track kind="captions" srclang="es" src="captions.vtt" default></video>')
    for changed in (source.replace(" controls", " autoplay"), source.replace(" muted", " loop"),
                    source.replace("metadata", "none"), source.replace('captions"', 'subtitles"'),
                    source.replace('"es"', '"en"'), source.replace(' default', '')):
        assert page_shape(source)[1] != page_shape(changed)[1]



@pytest.mark.parametrize(("description", "kind", "feature"), [
    ("A block with synchronized zoom for two views", "block", "aumento sincronizado de dos vistas"),
    ("A block with synchronised zoom for two views", "block", "aumento sincronizado de dos vistas"),
    ("A page with three panes with adjustable dividers", "page", "separadores ajustables en tres paneles"),
    ("A page with three panels with adjustable dividers", "page", "separadores ajustables en tres paneles"),
])
def test_conversational_workspace_labels_report_the_control_even_when_missing(client, description, kind, feature):
    brief = interpret(description, None)
    assert (brief.kind, brief.features) == (kind, (feature,))
    suggestions = client.post(PATH + "/recommend", json={"description": description}).json()["recommendations"]
    assert suggestions
    assert all(row["feature_coverage"] == {"matched": 0, "requested": 1} for row in suggestions)

"""Application template catalogue integration and offline import normalization."""

import json
import re

from PIL import Image

from vitruvius_hoard.template_catalog.catalog import catalog_dir, detail, document
from vitruvius_hoard.template_catalog.dedup import Duplicates
from vitruvius_hoard.template_catalog.ingest import metadata, save
from vitruvius_hoard.template_catalog.markup import annotate, page_shape
from vitruvius_hoard.template_catalog.normalize import infer_tokens, normalize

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
    assert colors.visual_match(candidate, page_shape("<p>Fichas de papel para equipos de archivo</p>"), pixels) is None

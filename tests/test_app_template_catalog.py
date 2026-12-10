"""Application template catalogue integration and offline import normalization."""

import json
import re

from vitruvius_hoard.template_catalog.catalog import catalog_dir, detail, document
from vitruvius_hoard.template_catalog.ingest import metadata, save
from vitruvius_hoard.template_catalog.markup import annotate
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

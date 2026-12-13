"""Imported templates show their English sample copy in Spanish; the authored English stays available."""

import json

from vitruvius_hoard.template_catalog import catalog, sample_es

LAYOUT = '<!doctype html><html lang="en"><head><title>Sign in</title></head><body>{{content}}</body></html>'
PAGE = ('<main><h1>Sign in</h1><form><label>Email address <input placeholder="you@company.com" aria-label="Email address">'
        '</label><button>Continue</button></form><p>Use this space for the details readers need. Quas, eos!</p>'
        '<pre><code>Sign in</code></pre><p>Northwind Traders Ltd</p></main>')


def test_text_nodes_and_readable_attributes_are_translated_and_code_is_left_alone():
    out = sample_es.spanish(PAGE)
    assert "<h1>Iniciar sesión</h1>" in out
    assert 'aria-label="Correo electrónico"' in out and "Correo electrónico <input" in out
    assert 'placeholder="you@company.com"' in out                      # not in the table: untouched
    assert "<button>Continuar</button>" in out
    assert "Usa este espacio para los detalles que necesita quien lee. Quas, eos!" in out
    assert "<code>Sign in</code>" in out                               # code samples keep their text
    assert "Northwind Traders Ltd" in out


def test_localize_marks_the_layout_spanish_only_when_something_changed():
    files, changed = sample_es.localize({"layout.html": LAYOUT, "pages/index.html": PAGE, "LICENSE": "MIT"})
    assert changed and '<html lang="es">' in files["layout.html"] and "<title>Sign in</title>" in files["layout.html"]
    same, changed = sample_es.localize({"layout.html": LAYOUT, "pages/index.html": "<p>Hola</p>"})
    assert not changed and same["layout.html"] == LAYOUT


def _catalogue(tmp_path):
    root = tmp_path / "app-template-catalog"
    entry = root / "entries" / "ui-login-1"
    entry.mkdir(parents=True)
    record = {"id": "ui-login-1", "name": "Inicio de sesión", "origin": "imported", "kind": "block", "source_key": "src",
              "provenance": {"license_status": "verified", "license": "MIT"}, "assets": {}}
    (entry / "record.json").write_text(json.dumps(record), encoding="utf-8")
    (entry / "src.json").write_text(json.dumps({"layout.html": LAYOUT, "pages/index.html": PAGE}), encoding="utf-8")
    return root, record


def test_catalogue_content_is_spanish_by_default_and_original_on_request(tmp_path, monkeypatch):
    root, record = _catalogue(tmp_path)
    monkeypatch.setattr(catalog, "styled_layout", lambda layout, record, style: layout)
    monkeypatch.setattr(catalog, "css_for", lambda record, style: "")
    spanish = catalog.content(root, record, "original")
    original = catalog.content(root, record, "original", sample="original")
    assert "<h1>Iniciar sesión</h1>" in spanish["pages/index.html"] and 'lang="es"' in spanish["layout.html"]
    assert "<h1>Sign in</h1>" in original["pages/index.html"] and 'lang="en"' in original["layout.html"]
    assert catalog.sample_localized(root, record) is True
    assert catalog.sample_localized(root, {**record, "origin": "original"}) is False


def test_every_table_entry_is_a_non_empty_translation():
    table = {k: v for k, v in sample_es.table().items() if not k.startswith("_")}
    assert len(table) > 600
    assert all(isinstance(v, str) and v.strip() and v != k for k, v in table.items())


def test_an_imported_english_name_is_shown_in_spanish_and_the_stored_one_is_kept(tmp_path):
    root, record = _catalogue(tmp_path)
    entry = root / "entries" / "ui-login-1" / "record.json"
    entry.write_text(json.dumps({**record, "name": "Sticky footer"}), encoding="utf-8")
    shown = catalog.load_record(root, "ui-login-1")
    assert shown["name"] == "Pie fijo" and shown["stored_name"] == "Sticky footer"

"""A site on a real project: pages, linked pieces and content through the operations the canvas and the agents use."""
import base64
import io
import json
import re
from types import SimpleNamespace

import pytest

from vitruvius_hoard import canvas_blocks, canvas_operations, project_revisions
from vitruvius_hoard.app_projects import AppProjects
from vitruvius_hoard.hoard_link.agentkit import AppError
from vitruvius_hoard.sites import linked, pages, service
from vitruvius_hoard.sites.service import ContentBody, LinkBody, PageBody, PieceBody

HOME = """<main data-vid="canvas" data-canvas-page aria-label="Lienzo">
<header data-vid="v-head" class="top"><strong>Taller Roble</strong> <nav aria-label="Menú"><a href="/">Inicio</a> <a href="#">Tienda</a> <a href="#">Contacto</a></nav></header>
<section data-vid="v-hero"><h1>Muebles de madera</h1><p>Hechos a mano.</p><button data-vid="v-go" type="button" style="color:red">Ver la tienda</button></section>
<section data-vid="v-cards" class="row"><article data-vid="v-c1" class="card"><img src="data:image/svg+xml,x" alt="Mesa"><h3>Mesa</h3><p>10,00 €</p><a href="#">Ver</a></article>
<article class="card"><img src="data:image/svg+xml,y" alt="Silla"><h3>Silla</h3><p>5,00 €</p><a href="#">Ver</a></article></section>
<footer data-vid="v-foot"><p>Calle Mayor, 1</p></footer>
</main>
"""
LAYOUT = ('<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{{name}}</title>'
          '<link rel="stylesheet" href="/assets/style.css"></head><body>{{content}}</body></html>')
TABLE = "Producto;Precio;Foto;Descripción;Madera\nMesa grande;1.200,50 €;;Una mesa para ocho.;Roble\nBanco;80;;Un banco.;Pino\nLámpara;45,5;;Luz cálida.;Haya\n"


@pytest.fixture
def app(tmp_path):
    projects = AppProjects(tmp_path)
    services = SimpleNamespace(app_projects=projects, config=SimpleNamespace(data_dir=tmp_path))
    project = projects.create("Taller Roble", "static-page", lang="es", files={
        "layout.html": LAYOUT, "pages/index.html": HOME, "assets/style.css": "button { background: green; padding: 4px; }\n:root{--accent:green}"})

    class App:
        id = project["id"]
        service_ = services
        store = projects

        def files(self):
            return projects.get(self.id)["files"]

        def page(self, **body):
            return service.change_page(services, self.id, PageBody(**body))

        def link(self, target, to):
            return service.change_link(services, self.id, LinkBody(targets=[target], to=to))

        def piece(self, action, **body):
            return service.change_piece(services, self.id, PieceBody(action=action, **body))

        def content(self, action, **body):
            return service.change_content(services, self.id, ContentBody(action=action, **body))

        def edit(self, name, old, new):
            files = self.files()
            assert old in files[name], (old, files[name])
            current = projects.get(self.id)
            return projects.update(self.id, {name: files[name].replace(old, new, 1)}, current["revision"])

        def site(self):
            return service.overview(services, self.id)
    yield App()
    projects.close()


def test_four_pages_share_a_header_and_a_menu_changed_once(app):
    made = app.page(action="from_menu")
    assert made["made"] == ["/tienda", "/contacto"]
    app.page(action="add", title="Quiénes somos", description="Quién hace los muebles.")
    site = app.site()
    assert [(page["path"], page["title"]) for page in site["pages"]] == [
        ("/", "Inicio"), ("/tienda", "Tienda"), ("/contacto", "Contacto"), ("/quienes-somos", "Quiénes somos")]
    assert not any(page["broken"] for page in site["pages"] if page["path"] != "/")
    assert all(page["reached"] for page in site["pages"])
    names = {piece["key"]: [copy["page"] for copy in piece["copies"]] for piece in site["pieces"]}
    assert sorted(names["cabecera"]) == sorted(names["pie"]) == ["/", "/contacto", "/quienes-somos", "/tienda"]
    files = app.files()
    for name in ("index", "tienda", "contacto", "quienes-somos"):
        assert re.search(r'<a[^>]* href="/quienes-somos"[^>]*>Quiénes somos</a>', files[f"pages/{name}.html"]), name
        assert files[f"pages/{name}.html"].count("<main") == 1 and files[f"pages/{name}.html"].count("<h1") == 1
    assert re.search(r'<a aria-current="page" href="/tienda">Tienda</a>', files["pages/tienda.html"])
    vids = [vid for name in pages.page_files(files) for vid in re.findall(r'data-vid="([^"]+)"', files[name]) if vid != "canvas"]
    assert len(vids) == len(set(vids))
    # The menu is edited once, on the page that is open.
    app.edit("pages/contacto.html", ">Tienda</a>", ">Muebles</a>")
    files = app.files()
    assert all(">Muebles</a>" in files[name] and ">Tienda</a>" not in files[name] for name in pages.page_files(files))


def test_pages_are_renamed_moved_copied_and_removed_with_their_links(app):
    app.page(action="from_menu")
    app.link('[data-vid="v-go"]', "/tienda")
    files = app.files()
    link = re.search(r'<a [^>]*data-vid="v-go"[^>]*>', files["pages/index.html"])[0]
    assert 'href="/tienda"' in link and 'class="as-button"' in link and "type=" not in link and 'style="color:red"' in link
    assert "a.as-button {background: green; padding: 4px;}" in files["assets/site.css"].replace(" { ", " {").replace("; }", ";}")
    app.page(action="rename", page="/tienda", title="Catálogo", path="catalogo")
    files = app.files()
    assert "pages/tienda.html" not in files and 'href="/catalogo"' in re.search(r'<a [^>]*data-vid="v-go"[^>]*>', files["pages/index.html"])[0]
    assert ">Catálogo</a>" in files["pages/contacto.html"]
    app.page(action="move", page="/contacto", before="/catalogo")
    assert [page["path"] for page in app.site()["pages"]] == ["/", "/contacto", "/catalogo"]
    app.page(action="copy", page="/contacto", title="Visítanos")
    assert "<h1>Visítanos</h1>" in app.files()["pages/visitanos.html"]
    gone = app.page(action="remove", page="/catalogo")
    assert gone["still_linked_from"] == ["Inicio"]
    files = app.files()
    assert "pages/catalogo.html" not in files and ">Catálogo</a>" not in files["pages/contacto.html"]
    app.link('[data-vid="v-go"]', None)
    assert re.search(r'<button [^>]*data-vid="v-go"', app.files()["pages/index.html"])
    with pytest.raises(AppError, match="portada"):
        app.page(action="remove", page="/")
    with pytest.raises(AppError, match="No hay ninguna página en /nada"):
        app.link('[data-vid="v-go"]', "/nada")


def test_undo_gives_back_every_page_at_once(app):
    before = app.files()
    saved = app.page(action="from_menu")
    app.store.undo(app.id, **{key: value for key, value in saved["undo"]["arguments"].items() if key != "id"})
    assert app.files() == before


def test_a_copy_keeps_its_words_and_goes_back(app):
    app.page(action="from_menu")
    foot = re.search(r'data-vid="(v-foot[^"]*)"', app.files()["pages/tienda.html"])[1]
    target = f'[data-vid="{foot}"] '
    source = app.files()["pages/tienda.html"]
    vsrc = lambda needle: (lambda at: f"pages/tienda.html:{source.count(chr(10), 0, at) + 1}:{at - source.rfind(chr(10), 0, at)}")(source.index(needle))  # noqa: E731
    revision = app.store.get(app.id)["revision"]
    ref = {"selector": target + "p", "vsrc": vsrc("<p>Calle Mayor"), "tag": "p", "revision": revision}
    app.piece("own", targets=[ref])
    app.edit("pages/tienda.html", "Calle Mayor, 1", "Polígono Sur, nave 4")
    app.edit("pages/index.html", "Calle Mayor, 1", "Calle Mayor, 12")
    files = app.files()
    assert "nave 4" in files["pages/tienda.html"] and "Mayor, 12" in files["pages/contacto.html"]
    pie = next(piece for piece in app.site()["pieces"] if piece["key"] == "pie")
    assert [copy["page"] for copy in pie["copies"] if copy.get("keeps")] == ["/tienda"]
    vid = re.search(r'data-own="content"[^>]*data-vid="([^"]+)"|data-vid="([^"]+)"[^>]*data-own="content"', files["pages/tienda.html"])
    app.piece("share", targets=[f'[data-vid="{vid[1] or vid[2]}"]'])
    assert "Mayor, 12" in app.files()["pages/tienda.html"]
    # Loose, changed, and back with its own words.
    app.piece("unlink", targets=[f'[data-vid="{foot}"]'])
    app.edit("pages/tienda.html", "Calle Mayor, 12", "Solo aquí")
    assert "Solo aquí" not in app.files()["pages/index.html"]
    back = app.piece("relink", targets=[f'[data-vid="{foot}"]'])
    assert back["piece"] == "pie" and back["kept"]
    assert "Solo aquí" in app.files()["pages/tienda.html"]


def test_linking_a_card_finds_the_ones_made_like_it(app):
    made = app.piece("link", targets=['[data-vid="v-c1"]'], name="Tarjeta")
    assert made["copies"] == 2
    source = app.files()["pages/index.html"]
    assert ">Mesa<" in source and ">Silla<" in source and source.count('data-piece="tarjeta"') == 2
    app.edit("pages/index.html", 'class="card"', 'class="card" style="padding:9px"')
    assert app.files()["pages/index.html"].count("padding:9px") == 2


def test_a_table_fills_a_list_and_each_row_has_its_page(app):
    brought = app.content("import", text=TABLE, name="Productos")
    assert brought["collection"] == "productos" and brought["records"] == 3
    assert [field["type"] for field in brought["fields"]] == ["text", "price", "image", "text", "text"]
    placed = app.content("place", collection="productos", targets=['[data-vid="v-c1"]'])
    source = app.files()["pages/index.html"]
    cards = linked.copies(app.files(), placed["piece"], names=["pages/index.html"])
    assert [card.record for card in cards] == ["productos/mesa-grande", "productos/banco", "productos/lampara"]
    assert ">1.200,50 €<" in source and ">Silla<" not in source
    # A page for each record, with the header everyone shares.
    detail = app.content("detail", collection="productos")
    files = app.files()
    assert detail["open"] == "/productos/mesa-grande" and detail["made"] == 3
    assert "<h1 data-slot=\"producto\">Banco</h1>" in files["pages/productos/banco.html"]
    assert 'data-go="ficha" href="/productos/banco"' in files["pages/index.html"]
    assert "Taller Roble" in files["pages/productos/banco.html"]
    # What is typed on a card goes to the record, its page and back.
    app.edit("pages/index.html", ">Banco<", ">Banco de pino<")
    files = app.files()
    assert json.loads(files["content/productos.json"])["records"][1]["producto"] == "Banco de pino"
    assert ">Banco de pino</h1>" in files["pages/productos/banco.html"]
    app.edit("pages/productos/banco.html", "80,00 €", "95 €")
    files = app.files()
    assert json.loads(files["content/productos.json"])["records"][1]["precio"] == 95
    assert "95,00 €" in files["pages/index.html"]
    # The look of one card is the look of all; one design for every page.
    app.edit("pages/productos/lampara.html", "<h1 ", '<h1 style="color:navy" ')
    assert 'style="color:navy"' in app.files()["pages/productos/banco.html"]


def test_the_rows_of_a_list_can_be_filtered_sorted_removed_and_added(app):
    app.content("import", text=TABLE, name="Productos")
    app.content("place", collection="productos")
    names = lambda: [copy.record.split("/")[1] for copy in linked.copies(app.files(), names=["pages/index.html"]) if copy.record]  # noqa: E731
    assert names() == ["mesa-grande", "banco", "lampara"]
    inner = re.search(r'<div [^>]*data-list="productos"[^>]*>', app.files()["pages/index.html"])[0]
    app.edit("pages/index.html", inner, inner[:-1] + ' data-vid="v-list">')
    app.content("list", targets=['[data-vid="v-list"]'], sort="-precio", show=2)
    assert names() == ["mesa-grande", "banco"]
    app.content("list", targets=['[data-vid="v-list"]'], sort="", show=0, only="Madera:Haya".replace("Madera", "madera"))
    assert names() == ["lampara"]
    app.content("list", targets=['[data-vid="v-list"]'], only="")
    app.content("detail", collection="productos")
    app.content("rows", collection="productos", rows=[{"producto": "Taburete", "precio": "30"}, {"id": "banco", "precio": 70}], remove=["lampara"])
    assert names() == ["mesa-grande", "banco", "taburete"]
    files = app.files()
    assert "pages/productos/lampara.html" not in files and "30,00 €" in files["pages/productos/taburete.html"]
    # The table comes again: matched by name, what was added here stays out only if it is not in the table.
    more = TABLE.replace("Banco;80", "Banco;99") + "Mecedora;300;;Se mece.;Nogal\n"
    back = app.content("import", collection="productos", text=more)
    assert (back["added"], back["changed"], back["removed"]) == (2, 1, 1)
    assert "pages/productos/mecedora.html" in app.files()
    app.content("delete", collection="productos")
    files = app.files()
    assert not any(name.startswith(("content/", "pages/productos/")) for name in files)
    assert "Mecedora" in files["pages/index.html"] and "data-record" not in files["pages/index.html"]


def test_deleting_duplicating_and_moving_a_card_on_the_canvas(app):
    app.content("import", text=TABLE, name="Productos")
    app.content("place", collection="productos")
    name = "pages/index.html"
    shown = lambda: [copy for copy in linked.copies(app.files(), names=[name]) if copy.record]  # noqa: E731
    cards = shown()
    source = app.files()[name]
    app.edit(name, cards[0].html, "")
    assert [card.record for card in shown()] == ["productos/banco", "productos/lampara"]
    assert 'data-list-skip="mesa-grande"' in app.files()[name] and len(json.loads(app.files()["content/productos.json"])["records"]) == 3
    current = app.store.get(app.id)
    app.store.update(app.id, {name: source}, current["revision"])
    cards = shown()
    app.edit(name, cards[1].html, cards[1].html + cards[1].html)
    assert [card.record.split("/")[1] for card in shown()] == ["mesa-grande", "banco", "banco-2", "lampara"]
    source, cards = app.files()[name], shown()
    app.store.update(app.id, {name: source.replace(cards[3].html, "").replace(cards[0].html, cards[3].html + cards[0].html)},
                     app.store.get(app.id)["revision"])
    assert [row["id"] for row in json.loads(app.files()["content/productos.json"])["records"]] == ["lampara", "mesa-grande", "banco", "banco-2"]


def test_pictures_are_files_and_travel_with_the_preview_and_the_zip(app, tmp_path):
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (3000, 2000), "teal").save(out, "PNG")
    data = "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()
    app.content("import", text=TABLE, name="Productos")
    app.content("rows", collection="productos", rows=[{"id": "banco", "foto": data, "foto_alt": "Banco de pino"}])
    record = json.loads(app.files()["content/productos.json"])["records"][1]
    assert re.fullmatch(r"/assets/media/banco-[0-9a-f]{10}\.webp", record["foto"])
    app.content("place", collection="productos")
    assert f'src="{record["foto"]}" alt="Banco de pino"' in app.files()["pages/index.html"]
    status = app.store.preview(app.id)
    import urllib.request

    with urllib.request.urlopen(status["url"] + record["foto"]) as answer:
        assert Image.open(io.BytesIO(answer.read())).size == (2400, 1600)
    import zipfile

    with zipfile.ZipFile(app.store.export(app.id)["path"]) as bundle:
        assert record["foto"].lstrip("/") in bundle.namelist()


def test_a_variant_keeps_the_pictures(app):
    done = app.store.keep_media(app.id, base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="), "mesa")
    current = app.store.get(app.id)
    current = app.store.update(app.id, {"pages/index.html": current["files"]["pages/index.html"].replace("data:image/svg+xml,x", done)}, current["revision"])
    copy = project_revisions.create_variant(app.store, app.id, current["revision"], "Otra", author=None)
    assert (app.store.media_folder(copy["id"]) / done.rsplit("/", 1)[1]).is_file()
    # a kept piece takes its pictures along to any other project
    kept = canvas_operations.copy_piece(app.service_, app.id, ["[data-vid='v-c1']"])
    pieces = canvas_blocks.BlockSource(app.service_.config.data_dir).pieces
    assert done in pieces.prepare(kept["id"], project_id=app.id, revision_layout=current["files"]["layout.html"]).html
    assert "data:image/png;base64,iVBOR" in pieces.prepare(kept["id"], project_id="0" * 16).html


@pytest.mark.parametrize("own", ['[1, {"a": "ñ"}]', "{a: 1} // notas", '{"a": 1}', '{"fields": "x", "records": [1]}', '{"records": [{"titulo": "ñ"}]}'])
def test_json_a_project_already_kept_in_content_is_left_alone(app, own):
    current = app.store.get(app.id)
    current = app.store.update(app.id, {"content/datos.json": own}, current["revision"])
    current = app.store.update(app.id, {"content/datos.json": own + "\n", "pages/index.html": HOME.replace("Hechos", "Hecho")}, current["revision"])
    assert current["files"]["content/datos.json"] == own + "\n"
    assert service.overview(app.service_, app.id)["pages"]


def test_a_collection_broken_by_hand_is_said(app):
    current = app.store.get(app.id)
    current = app.store.update(app.id, {"content/datos.json": '{"fields": [{"name": "a"}], "records": [{"id": "x", "a": "1"}]}'}, current["revision"])
    for broken in ("{", '{"fields": [{}]}', "[]"):
        with pytest.raises((ValueError, LookupError), match="datos.json"):
            app.store.update(app.id, {"content/datos.json": broken}, current["revision"])


def test_an_agent_edit_reaches_every_copy_and_its_proposal_too(app):
    app.page(action="from_menu")
    current = app.store.get(app.id)
    app.store.patch(app.id, current["revision"], [{"file": "pages/index.html", "old": "Taller Roble", "new": "Roble y Cía"}],
                    author={"kind": "agent", "id": "a"})
    assert all("Roble y Cía" in app.files()[name] for name in pages.page_files(app.files()))

"""Linked pieces: the design follows the copy where someone worked, and each copy keeps what is its own."""
import re

import pytest

from vitruvius_hoard.sites import linked
from vitruvius_hoard.sites.linked import adopt, canonical, copies, released, spread, with_slots, write

HEADER = ('<header id="top" class="bar">\n  <a href="/">Taller Roble</a>\n  <nav aria-label="Menú"><a href="/">Inicio</a>'
          '<a href="/tienda">Tienda</a><a href="/contacto">Contacto</a></nav>\n</header>')
CARD = '<article class="card" data-vid="v-card"><img src="/a.jpg" alt="Mesa"><h3>Mesa</h3><p class="price">120,00 €</p></article>'


def site(**pages):
    files = {"layout.html": "<html><body>{{content}}</body></html>", linked.path("cabecera"): HEADER}
    for name, copy in pages.items():
        file = f"pages/{name}.html"
        files[file] = write(HEADER, piece="cabecera", copy=copy, page=linked.route_of(file)) + f"\n<main><h1>{name}</h1></main>\n"
    return files


def change(files, name, old, new):
    assert old in files[name]
    return {**files, name: files[name].replace(old, new, 1)}


def test_a_copy_reads_back_as_the_design_it_came_from():
    files = site(index="aa", tienda="bb")
    assert '<a aria-current="page" href="/">Taller' in files["pages/index.html"]
    assert '<a aria-current="page" href="/tienda">' in files["pages/tienda.html"]
    for copy in copies(files):
        assert canonical(copy.html, HEADER, names=linked.identities(copy.html, HEADER)) == HEADER


def test_one_edit_of_the_menu_reaches_every_page_and_nothing_else_moves():
    files = site(index="aa", tienda="bb", contacto="cc", nosotros="dd")
    after = spread(files, change(files, "pages/tienda.html", ">Contacto<", ">Escríbenos<"))
    for name in ("index", "tienda", "contacto", "nosotros"):
        page = after[f"pages/{name}.html"]
        assert ">Escríbenos<" in page and ">Contacto<" not in page
        assert page.endswith(f"<main><h1>{name}</h1></main>\n")
        assert page.count('aria-current="page"') == (2 if name == "index" else 0 if name == "nosotros" else 1)
    assert after[linked.path("cabecera")] == HEADER.replace("Contacto", "Escríbenos")
    assert spread(after, after) is after


def test_a_structural_change_spreads_too():
    files = site(index="aa", tienda="bb")
    after = spread(files, change(files, "pages/index.html", '<a href="/contacto">Contacto</a>',
                                 '<a href="/contacto">Contacto</a><a href="/blog" data-vid="v-new">Blog</a>'))
    assert '<a href="/blog" data-vid="v-new">Blog</a>' in after["pages/index.html"]       # the selected element keeps its name
    assert '<a href="/blog" data-vid="v-new-bb">Blog</a>' in after["pages/tienda.html"]


def test_what_a_copy_keeps_stays_and_its_look_still_follows():
    files = site(index="aa", tienda="bb")
    # «Solo aquí» on the name in the shop page, then its own words.
    marked = spread(files, change(files, "pages/tienda.html", '<a href="/">Taller', '<a data-slot="nombre" data-own="content" href="/">Taller'))
    assert 'data-slot="nombre" href="/">Taller' in marked[linked.path("cabecera")]
    assert "data-own" not in marked["pages/index.html"]
    own = spread(marked, change(marked, "pages/tienda.html", "Taller Roble", "Tienda del taller"))
    assert "Taller Roble" in own["pages/index.html"] and "Tienda del taller" in own["pages/tienda.html"]
    styled = spread(own, change(own, "pages/index.html", 'data-slot="nombre"', 'data-slot="nombre" style="color:red"'))
    assert 'style="color:red"' in styled["pages/tienda.html"] and "Tienda del taller" in styled["pages/tienda.html"]
    renamed = spread(styled, change(styled, "pages/index.html", "Taller Roble", "Roble y Cía"))
    assert "Tienda del taller" in renamed["pages/tienda.html"] and "Roble y Cía" in renamed["pages/index.html"]


def test_a_picture_kept_by_a_copy_keeps_its_framing_and_takes_the_shape():
    design = with_slots(CARD)
    page = "<main>" + "".join(write(design, piece="tarjeta", copy=c) for c in ("aa", "bb")) + "</main>"
    files = {"layout.html": "{{content}}", linked.path("tarjeta"): design, "pages/index.html": page}
    second = page.index('data-copy="bb"')
    own = page[:second] + page[second:].replace('data-slot="foto" src="/a.jpg" alt="Mesa"',
                                                'data-slot="foto" data-own="content" src="/b.jpg" alt="Silla" style="object-position:10% 0%"')
    files = spread(files, {**files, "pages/index.html": own})
    assert "b.jpg" not in files[linked.path("tarjeta")]
    after = spread(files, change(files, "pages/index.html", 'src="/a.jpg" alt="Mesa"', 'src="/a.jpg" alt="Mesa" style="aspect-ratio:1"'))
    second = after["pages/index.html"].split('data-copy="bb"')[1]
    assert 'src="/b.jpg"' in second and "aspect-ratio:1" in second and "object-position:10% 0%" in second


def test_copies_on_one_page_never_share_names():
    design = ('<form id="f" data-vid="v-1"><label for="mail">Correo</label><input id="mail" name="mail"><a href="#mail">Ir</a></form>')
    page = write(design, piece="alta", copy="aa")
    page += write(design, piece="alta", copy="bb", taken=frozenset({"f", "mail"}))
    assert re.findall(r' id="([^"]+)"', page) == ["f", "mail", "f-bb", "mail-bb"]
    assert 'for="mail-bb"' in page and 'href="#mail-bb"' in page
    files = {"layout.html": "{{content}}", linked.path("alta"): design, "pages/index.html": page}
    after = spread(files, change(files, "pages/index.html", ">Ir<", ">Escribir<"))
    assert re.findall(r' id="([^"]+)"', after["pages/index.html"]) == ["f", "mail", "f-bb", "mail-bb"]
    assert after["pages/index.html"].count(">Escribir<") == 2
    assert after[linked.path("alta")] == design.replace(">Ir<", ">Escribir<")


def test_a_duplicated_copy_gets_a_name_of_its_own_and_a_free_piece_keeps_its_words():
    design = with_slots(CARD)
    one = write(design, piece="tarjeta", copy="aa")
    files = {"layout.html": "{{content}}", linked.path("tarjeta"): design, "pages/index.html": one}
    twice = {**files, "pages/index.html": one + one.replace("v-card-aa", "v-card-aa-1234")}
    after = spread(files, twice, free={"tarjeta"})
    first, second = copies(after, "tarjeta", names=["pages/index.html"])
    assert first.copy == "aa" and second.copy not in ("aa", "")
    assert "data-own" not in first.html and second.html.count('data-own="content"') == 3
    assert "v-card-aa-1234" in second.html        # the piece the person has selected
    changed = spread(after, change(after, "pages/index.html", ">Mesa<", ">Mesa grande<"), free={"tarjeta"})
    assert ">Mesa<" in copies(changed, "tarjeta", names=["pages/index.html"])[1].html


def test_a_piece_inside_another_reaches_every_level():
    sheet = '<main class="ficha">\n' + write(HEADER, piece="cabecera", copy="n1") + "\n<h1>Ficha</h1></main>"
    files = {**site(index="aa"), linked.path("ficha"): sheet}
    for name in ("mesa", "silla"):
        files[f"pages/productos/{name}.html"] = write(sheet, piece="ficha", copy=name, page=f"/productos/{name}")
    after = spread(files, change(files, "pages/index.html", ">Tienda<", ">Catálogo<"))
    for name in (linked.path("cabecera"), linked.path("ficha"), "pages/productos/mesa.html", "pages/productos/silla.html"):
        assert ">Catálogo<" in after[name] and ">Tienda<" not in after[name], name
    # And from the inner copy of a detail page outwards.
    again = spread(after, change(after, "pages/productos/silla.html", ">Catálogo<", ">Piezas<"))
    assert all(">Piezas<" in again[name] for name in again if name not in ("layout.html",))
    # The outer design still follows its own edits.
    outer = spread(again, change(again, "pages/productos/mesa.html", "<h1>Ficha</h1>", "<h1>Ficha</h1><p>Hecho a mano</p>"))
    assert "Hecho a mano" in outer["pages/productos/silla.html"] and "Hecho a mano" in outer[linked.path("ficha")]


def test_two_edits_in_one_save_both_stay():
    files = site(index="aa", tienda="bb", contacto="cc")
    both = change(change(files, "pages/index.html", "Taller Roble", "Roble y Cía"), "pages/tienda.html", ">Contacto<", ">Hablemos<")
    after = spread(files, both)
    for name in ("index", "tienda", "contacto"):
        assert "Roble y Cía" in after[f"pages/{name}.html"] and ">Hablemos<" in after[f"pages/{name}.html"]


def test_the_design_file_can_be_edited_on_its_own():
    files = site(index="aa", tienda="bb")
    after = spread(files, change(files, linked.path("cabecera"), ">Inicio<", ">Portada<"))
    assert ">Portada<" in after["pages/index.html"] and ">Portada<" in after["pages/tienda.html"]


def test_unlinking_and_linking_again():
    files = site(index="aa", tienda="bb")
    copy = copies(files, "cabecera", names=["pages/tienda.html"])[0]
    loose = released(copy.html)
    assert "data-piece" not in loose and 'data-was="cabecera"' in loose
    loose = loose.replace("Taller Roble", "Solo tienda")
    own, design = adopt(loose, HEADER)
    back = write(design, piece="cabecera", copy="zz", own=own, page="/tienda")
    assert "Solo tienda" in back and 'data-own="content"' in back and 'aria-current="page" href="/tienda"' in back
    assert adopt("<header><p>Otra cosa</p></header>", HEADER) is None


@pytest.mark.parametrize("markup, names", [
    (CARD, ["foto", "titulo", "precio"]),
    ('<section><h2>Uno</h2><p>Texto <strong>fuerte</strong></p><a class="b" href="#">Ver</a><p>Otro</p></section>',
     ["titulo", "texto", "boton", "texto-2"]),
])
def test_slots_are_named_after_what_they_hold(markup, names):
    assert re.findall(r'data-slot="([^"]+)"', with_slots(markup)) == names

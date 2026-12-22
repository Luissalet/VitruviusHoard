import re

import pytest

from vitruvius_hoard.proposal_cuts import css_cuts, cuts, html_cuts, in_english, splice, tag_changes, with_labels

PAGE = """<main>
  <h1>Taller de cerámica</h1>
  <p class="lead">Cursos <b>pequeños</b> de tarde.</p>
  <ul>
    <li data-vid="a">Torno</li>
    <li data-vid="b">Esmalte</li>
    <li data-vid="c">Horno</li>
  </ul>
  <button class="go" style="color:#fff;border-radius:999px">Reservar</button>
</main>
"""


def rebuilt(before, after, found):
    return re.sub(r"\s+", "", splice(before, [(c["start"], c["end"], c["after"]) for c in found])) == re.sub(r"\s+", "", after)


@pytest.mark.parametrize("change, whats", [
    (lambda s: s.replace("border-radius:999px", "border-radius:6px"), ["tag"]),
    (lambda s: s.replace("Taller de cerámica", "Taller de barro"), ["text"]),
    (lambda s: s.replace('    <li data-vid="b">Esmalte</li>\n', ""), ["delete"]),
    (lambda s: s.replace("  </ul>", '    <li data-vid="d">Raku</li>\n  </ul>'), ["insert"]),
    (lambda s: s.replace("Taller de cerámica", "Barro").replace("999px", "6px").replace("Horno", "Hornada"), ["text", "text", "tag"]),
])
def test_each_change_is_one_cut_on_its_element(change, whats):
    after = change(PAGE)
    found = html_cuts(PAGE, after)
    assert [c["what"] for c in found] == whats and rebuilt(PAGE, after, found)


def test_moving_is_one_change_and_not_two():
    row = '    <li data-vid="a">Torno</li>\n'
    after = PAGE.replace(row, "").replace("  </ul>", row + "  </ul>")
    found = html_cuts(PAGE, after)
    assert [c["what"] for c in found] == ["move"] and rebuilt(PAGE, after, found)
    assert with_labels("pages/index.html", PAGE, found)[0]["label"] == "Mover elemento de la lista «Torno»"


def test_taking_one_out_does_not_confuse_its_neighbours():
    before = '<div>\n  <p data-vid="p">Rótulo</p>\n  <h1 data-vid="h">Piezas de mesa</h1>\n  <p data-vid="q">Gres en series cortas.</p>\n</div>'
    after = '<div>\n  <h1 data-vid="h">Tazas, cuencos y platos</h1>\n  <p data-vid="q">Hechos en el torno.</p>\n</div>'
    found = with_labels("p.html", before, html_cuts(before, after))
    assert [c["what"] for c in found] == ["delete", "text", "text"] and rebuilt(before, after, found)
    assert found[0]["label"] == "Quitar texto «Rótulo»" and found[1]["after"] == "Tazas, cuencos y platos"


def test_wrapping_and_deep_rewrites_still_rebuild_the_page():
    after = PAGE.replace("<ul>", '<section class="x"><ul>').replace("</ul>", "</ul></section>").replace("<b>pequeños</b>", "<i>muy</i> pequeños")
    assert rebuilt(PAGE, after, cuts("pages/index.html", PAGE, after))


def test_labels_say_what_changes_in_both_languages():
    after = PAGE.replace("color:#fff;border-radius:999px", "color:#222;border-radius:6px")
    found = html_cuts(PAGE, after)
    assert with_labels("p.html", PAGE, found)[0]["label"] == "Botón «Reservar»: color del texto, esquinas"
    assert with_labels("p.html", PAGE, found, "en")[0]["label"] == "Button “Reservar”: text colour, corners"
    assert tag_changes(PAGE[found[0]["start"]:found[0]["end"]], found[0]["after"])[1] == {"property": "border-radius", "before": "999px", "after": "6px"}


def test_styles_are_cut_by_rule_and_inside_a_media_query():
    before = "/* base */\n.a{color:red}\n.b{color:blue}\n@media (max-width:600px){.a{color:pink}.b{top:0}}\n"
    after = before.replace("blue", "navy").replace("top:0", "top:4px") + ".c{gap:4px}\n"
    found = css_cuts(before, after)
    assert [c["name"] for c in found] == [".b", "@media (max-width:600px) .b", ".c"] and rebuilt(before, after, found)


def test_a_label_kept_in_spanish_is_said_in_english_without_touching_what_it_quotes():
    assert in_english("Quitar texto «Quitar de la lista»") == "Remove text “Quitar de la lista”"
    assert in_english("Enlace «Ver colección»: fondo, color del texto, esquinas") == "Link “Ver colección”: background, text colour, corners"
    assert in_english("Estilo .texto-largo, .price") == "Style .texto-largo, .price"
    assert in_english("Mover bloque «Plato»") == "Move block “Plato”" and in_english("Cambio en app.js") == "Change in app.js"

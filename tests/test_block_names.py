"""Proper names for numbered or repeated imported blocks (vitruvius_hoard/template_catalog/block_names.py)."""

from vitruvius_hoard.template_catalog.block_names import distinct_names

BLOCKS = {
    "ui-buttons-1": '<a class="rounded-full bg-indigo-600 px-8 py-3 text-white">Go</a>',
    "ui-buttons-2": '<a class="rounded-full border border-indigo-600 px-8 py-3"><svg></svg>Go</a>',
    "ui-buttons-3": '<a class="rounded-none bg-gray-900 px-8 py-3 text-white">Go</a>',
    "neo-buttons-1": '<a class="rounded-full bg-indigo-600 px-8 py-3 text-white">Go</a>',
}


def rows():
    out = [{"id": id, "name": "Botones · " + id[-1], "origin": "imported"} for id in BLOCKS]
    out += [{"id": "a-login", "name": "Inicio de sesión", "origin": "imported"},
            {"id": "b-login", "name": "Inicio de sesión", "origin": "imported"},
            {"id": "own", "name": "Margen", "origin": "original"}]
    return out


def markup(row):
    return {**BLOCKS, "a-login": '<form><input><button class="shadow">Entrar</button></form>',
            "b-login": "<form><input><button>Entrar</button></form>"}.get(row["id"], "")


def test_numbered_and_repeated_names_become_distinct_descriptions():
    names = distinct_names(rows(), markup)
    assert set(names) == {*BLOCKS, "a-login", "b-login"}
    assert len(set(names.values())) == len(names)
    assert all(name.startswith("Botones · ") and not name.split(" · ")[-1].isdigit()
               for id, name in names.items() if id in BLOCKS)
    assert "con icono" in names["ui-buttons-2"] and "fondo oscuro" in names["ui-buttons-3"]
    assert names["a-login"] == "Inicio de sesión · con sombra"
    assert names["b-login"] == "Inicio de sesión · sin sombra"


def test_names_of_original_entries_stay():
    assert "own" not in distinct_names(rows(), markup)

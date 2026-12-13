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


TIMELINES = {
    "ui-timelines-1": '<ol class="relative space-y-8 before:h-full before:w-0.5"><li><h3>Kickoff</h3></li></ol>',
    "ui-timelines-2": '<ol class="relative space-y-8 before:h-full before:w-0.5"><li class="odd:-me-3"><h3>Kickoff</h3></li></ol>',
    "ui-timelines-3": '<ol class="relative flex gap-8 before:h-0.5 before:w-full"><li><h3>Kickoff</h3></li></ol>',
}


def test_a_block_whose_traits_all_match_its_siblings_is_named_by_its_direction_never_by_a_number():
    rows = [{"id": id, "name": "Cronologías · " + id[-1], "origin": "imported"} for id in TIMELINES]
    names = distinct_names(rows, lambda row: TIMELINES[row["id"]])
    assert names["ui-timelines-3"] == "Cronologías · en horizontal"
    assert names["ui-timelines-1"] == "Cronologías · en vertical"
    assert names["ui-timelines-2"] == "Cronologías · a rayas"
    for name in names.values():
        assert "variante" not in name and not name[-1].isdigit()


def test_identical_twins_fall_back_to_their_own_words_and_then_to_a_lettered_model():
    same = '<div class="p-4"><h3>Plan anual</h3></div>'
    rows = [{"id": f"ui-cards-{n}", "name": f"Tarjetas · {n}", "origin": "imported"} for n in (1, 2, 3)]
    names = distinct_names(rows, lambda row: same)
    # The first takes its markup depth, the next its own words, the rest a lettered model: never a bare number.
    assert set(names.values()) == {"Tarjetas · 1 bloque", "Tarjetas · «Plan anual»", "Tarjetas · modelo A"}
    for name in names.values():
        assert "variante" not in name and not name[-1].isdigit()

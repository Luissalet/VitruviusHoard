"""Everyday groups of the template catalogue: every category lands in one, and the listing filters and counts by them."""

from vitruvius_hoard.template_catalog.groups import GROUPS, clean_category, group_of

PATH = "/api/app-template-catalog"

# Categories present in the bundled catalogue (kind, category), including the ones stored with a lost accent.
KNOWN = {
    "application": ["ajustes", "banca y finanzas", "caja de ritmos", "calendario", "chat", "editor de carteles", "educación",
                    "estructura de aplicación", "festival de música", "herramienta de escritorio", "inicio de sesión", "juego",
                    "kanban", "mapa con lista", "onboarding", "panel de datos", "planificador de interiores",
                    "recuperación de acceso", "registro", "reproductor", "reserva", "salud", "selector de butacas",
                    "tabla de administración", "tienda"],
    "block": ["acceso", "acordeones", "administración", "agenda", "ajustes", "anuncios", "avatares", "avisos", "ayuda",
              "barras de progreso", "bloques de código", "botones", "cabecera", "cabeceras de página", "calendario", "campos",
              "carga de archivos", "casillas", "catálogo", "colecciones de productos", "cronologías", "cuadrículas", "datos",
              "diálogo", "documentación", "editorial", "educación", "equipo", "estados vacíos", "estadísticas",
              "estructura de aplicación", "estudio creativo", "etiquetas", "filtros", "finanzas", "formulario", "formularios",
              "funciones destacadas", "galería", "galería de marcas", "grupos de botones", "herramientas", "indicadores",
              "indicadores de carga", "interruptores", "inventario", "listas de detalles", "llamadas a la acción", "mapa",
              "men? lateral", "men? vertical", "menús desplegables", "multimedia", "navegación", "notificaciones",
              "operaciones", "paginación", "pestañas", "pie", "precios", "preguntas frecuentes", "reproductor", "reservas",
              "ruta de navegación", "secciones de portada", "secuencias de pasos", "seguimiento", "selección exclusiva",
              "selectores", "separadores", "tabla", "tarjetas", "tarjetas de artículos", "tarjetas de producto",
              "testimonios", "tienda", "ventanas modales"],
    "page": ["administración", "agenda", "ajustes", "avisos", "blog", "contacto", "datos", "documentación", "estudio creativo",
             "evento", "facturación", "formulario largo", "formularios", "galería", "gestión", "gestión de tareas",
             "herramientas", "inicio de sesión", "landing de producto", "link in bio", "mapa", "masonry", "mensajes",
             "navegación", "onboarding", "operaciones", "perfil", "planes y precios", "portfolio", "precios", "reproductor",
             "reserva", "restaurante", "seguimiento", "sitio empresarial", "starter template", "sticky footer", "tienda",
             "v2 conditional styling"],
}


def test_every_known_category_has_a_group():
    ids = {group[0] for group in GROUPS}
    for kind, categories in KNOWN.items():
        for category in categories:
            group = group_of({"kind": kind, "category": category})
            assert group in ids and group != "other", (kind, category)


def test_broken_characters_are_repaired():
    assert clean_category("men? vertical") == "menú vertical"
    assert clean_category("men? lateral") == "menú lateral"
    assert clean_category("menÃº vertical") == "menú vertical"
    assert group_of("men? vertical") == "navigation"


def test_listing_filters_by_group_and_counts_each(client):
    everything = client.get(PATH, params={"limit": 1}).json()
    groups = everything["groups"]
    assert sum(item["count"] for item in groups) == everything["total"]
    assert {"id", "name", "name_en", "count"} <= set(groups[0])
    chosen = groups[0]
    filtered = client.get(PATH, params={"group": chosen["id"], "limit": 100}).json()
    assert filtered["total"] == chosen["count"]
    assert {row["group"] for row in filtered["templates"]} == {chosen["id"]}
    assert [item["count"] for item in filtered["groups"]] == [item["count"] for item in groups]
    assert client.get(PATH, params={"group": "nope"}).status_code == 400


def test_default_order_puts_originals_first_and_mixes_groups(client):
    rows = client.get(PATH, params={"limit": 100}).json()["templates"]
    origins = [row["origin"] for row in rows]
    assert origins == sorted(origins, key=lambda origin: origin != "original")
    originals = [row["group"] for row in rows if row["origin"] == "original"]
    if len(originals) >= 4:
        assert len(set(originals[:4])) > 1

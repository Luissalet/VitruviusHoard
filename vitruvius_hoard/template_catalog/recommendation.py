"""Interpret a starter brief and diversify close results."""

from dataclasses import dataclass
import re

from .markup import slug

DOMAINS = {
    "banca": ("finanzas", "saldo", "extracto bancario", "movimientos de cuenta", "mis gastos", "ahorrar dinero", "gestionar mi dinero"),
    "kanban": ("tablero de tareas", "mover tareas", "pendiente a en curso", "por hacer a hecho", "flujo de tareas"),
    "reserva": ("elegir fechas", "fechas de llegada", "habitaciones libres", "disponibilidad de alojamiento", "book a room"),
    "restaurant": ("carta de restaurante", "menu de platos", "comedor", "carta y precios"),
    "landing": ("pagina de aterrizaje", "presentar un producto", "landing page", "pagina de lanzamiento"),
    "documentacion": ("manual tecnico", "guia de referencia", "como usar la api"),
    "calendario": ("agenda mensual", "planificar citas", "calendario de equipo"),
    "reproductor": ("escuchar musica", "cambiar de pista", "reproducir audio", "escuchar una lista"),
    "mapa": ("lista de rutas", "buscar rutas", "ubicaciones cercanas", "marcar sitios"),
    "onboarding": ("asistente de bienvenida", "visita guiada", "primer arranque", "primer acceso guiado"),
    "ajustes": ("configuracion personal", "preferencias de usuario", "ajustes de pantalla"),
    "tienda": ("vender productos", "cesta de la compra", "escaparate online"),
    "administracion": ("gestionar registros", "tabla de inventario", "gestionar usuarios"),
}
MODE = re.compile(r"\b(?:modo |tema |estilo )?(oscur[oa]s?|dark|clar[oa]s?|light)\b")
BLOCK = re.compile(r"\b(?:un |una )?(?:bloque|componente|seccion|fragmento)\s+(?:de|para|con|reutilizable)\b")
PAGE = re.compile(r"\b(?:pagina completa|landing page|pagina de aterrizaje|sitio web)\b")
APP = re.compile(r"\b(?:aplicacion completa|aplicacion de escritorio|panel completo|entorno de trabajo)\b")
STYLE_PHRASES = {
    "field-notes": ("estilo cuaderno", "cuaderno editorial", "aire editorial"),
    "ledger-ink": ("estilo tinta", "aspecto de libro contable"),
    "clinic-calm": ("estilo calmo", "estilo calma", "tono sereno"),
    "workshop": ("estilo taller", "aspecto industrial"),
    "nocturne": ("estilo nocturno", "estetica nocturna"),
    "orchard": ("estilo huerto", "paleta otonal"),
    "harbor": ("estilo puerto", "paleta portuaria"),
    "civic": ("estilo civico", "estilo institucional"),
}


def words(text):
    return slug(text).replace("-", " ")


def contains(text, phrase):
    return f" {phrase} " in f" {text} "


@dataclass(frozen=True)
class Brief:
    text: str
    lexical_query: str
    domains: tuple[str, ...]
    kind: str | None
    mode: str | None
    style: str | None


def interpret(description, requested_kind):
    text = words(description)
    found_mode = MODE.search(text)
    mode = None if found_mode is None else (
        "dark" if found_mode[1].startswith("oscur") or found_mode[1] == "dark" else "light")
    kind = requested_kind
    if not kind:
        if APP.search(text):
            kind = "application"
        elif BLOCK.search(text) and not PAGE.search(text):
            kind = "block"
        elif PAGE.search(text):
            kind = "page"
    domains = tuple(name for name, phrases in DOMAINS.items() if any(contains(text, phrase) for phrase in phrases))
    style = next((name for name, phrases in STYLE_PHRASES.items() if any(contains(text, phrase) for phrase in phrases)), None)
    if mode == "dark" and style is None:
        style = "nocturne"
    return Brief(text, description + " " + " ".join(domains), domains, kind, mode, style)


def prioritize(rows, brief, text_order, exact, semantic_order, style_options):
    by_id = {row["id"]: row for row in rows}
    text_positions = {id: index for index, id in enumerate(text_order)}
    semantic_positions = {id: index for index, id in enumerate(semantic_order)}
    scored = []
    for row in rows:
        id = row["id"]
        topics = words(" ".join([row["name"], row["category"], *row["tags"]]))
        domains = [domain for domain in brief.domains if contains(topics, domain)]
        text_index = text_positions.get(id)
        meaning_index = semantic_positions.get(id)
        evidence = bool(domains) or text_index is not None or meaning_index is not None
        styles = style_options(row)
        requested = next((style for style in styles if style["id"] == brief.style and
                          (brief.mode is None or style["mode"] == brief.mode)), None)
        if requested is None and brief.mode and row["mode"] != brief.mode:
            requested = next((style for style in styles if style["mode"] == brief.mode), None)
        score = (1.8 / (15 + text_index) if text_index is not None else 0)
        score += (1.0 / (15 + meaning_index) if meaning_index is not None else 0)
        score += .05 * len(domains) + (.10 if id in exact else 0)
        if evidence:
            if brief.kind:
                score += .055 if brief.kind == row["kind"] else -.055
            elif row["kind"] == "block":
                score -= .015
            if brief.mode:
                score += .025 if row["mode"] == brief.mode else .012 if requested else -.025
            score += .001 * (row.get("quality") or {}).get("score", 0)
        match = ("both" if meaning_index is not None else "text") if text_index is not None or domains else (
            "semantic" if meaning_index is not None else "fallback")
        scored.append((evidence, score, id, domains, match, requested))
    scored.sort(key=lambda hit: (not hit[0], -hit[1], by_id[hit[2]]["origin"] != "original", hit[2]))

    choices = []
    groups = set()
    while scored and len(choices) < 3:
        best = scored[0]
        comparable = next((hit for hit in scored if hit[0] == best[0] and hit[1] >= best[1] - .035
                           and group(by_id[hit[2]]) not in groups), best)
        scored.remove(comparable)
        groups.add(group(by_id[comparable[2]]))
        choices.append(comparable[2:])
    return choices


def group(row):
    return row["kind"], slug(row["category"]), row["provenance"]["origin"]

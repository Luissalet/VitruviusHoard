"""Proper names for imported blocks that came in numbered ("Botones · 2") or under a name another entry already has.

The name says what sets the block apart from its siblings in the same group, read from its own markup: an icon, an
image, a dark background, rounded corners, an outline, the neobrutalist family… Only the traits that the siblings do
not all share are used, so two blocks of a group never end up with the same name."""

import re
from collections import defaultdict

NUMBERED = re.compile(r"^(?P<base>.+?) · \d+$")

# (key, label, test on the class list and markup). Earlier traits are preferred when several tell siblings apart.
TRAITS = [
    ("neo", "estilo neobrutalista", lambda c, h, r: "neobrutalism" in r.get("id", "")),
    ("neu", "estilo neumórfico", lambda c, h, r: "neumorphic" in r.get("id", "")),
    ("dark", "fondo oscuro", lambda c, h, r: bool(re.search(r"\bbg-(?:gray|slate|zinc|neutral|stone)-(?:8|9)\d\d\b|\bbg-black\b", c))),
    ("icon", "con icono", lambda c, h, r: "<svg" in h),
    ("image", "con imagen", lambda c, h, r: "<img" in h),
    ("avatar", "con avatar", lambda c, h, r: "<img" in h and bool(re.search(r"\brounded-full\b", c)) and bool(re.search(r"\b(?:size|h|w)-(?:6|8|10|12|14|16)\b", c))),
    ("gradient", "con degradado", lambda c, h, r: bool(re.search(r"\bbg-(?:linear|gradient)-to-", c))),
    ("pill", "bordes redondeados", lambda c, h, r: bool(re.search(r"\brounded-full\b", c))),
    ("square", "esquinas rectas", lambda c, h, r: bool(re.search(r"\brounded-none\b", c))),
    ("outline", "con contorno", lambda c, h, r: bool(re.search(r"\bborder(?:-2)?\b", c)) and not re.search(r"\bbg-(?!white|transparent)[a-z]+-[5-9]00\b", c)),
    ("shadow", "con sombra", lambda c, h, r: bool(re.search(r"\bshadow(?:-[a-z]+)?\b", c))),
    ("float", "etiqueta flotante", lambda c, h, r: "peer-placeholder-shown" in c or "peer-focus" in c),
    ("details", "desplegable", lambda c, h, r: "<details" in h),
    ("select", "con lista de opciones", lambda c, h, r: "<select" in h),
    ("button", "con botón", lambda c, h, r: "<button" in h and ("<input" in h or "<select" in h)),
    ("divide", "con separadores", lambda c, h, r: bool(re.search(r"\bdivide-[xy]\b", c))),
    ("stacked", "en vertical", lambda c, h, r: bool(re.search(r"\bflex-col\b", c))),
    ("small", "tamaño compacto", lambda c, h, r: bool(re.search(r"\btext-xs\b", c)) and not re.search(r"\btext-(?:lg|xl|\dxl)\b", c)),
    ("large", "tamaño grande", lambda c, h, r: bool(re.search(r"\btext-(?:lg|xl|\dxl)\b", c))),
    ("striped", "a rayas", lambda c, h, r: "odd:" in c or "even:" in c),
    ("sticky", "fijo al desplazar", lambda c, h, r: bool(re.search(r"\bsticky\b", c))),
]


COLOURS = {"red": "rojo", "orange": "naranja", "amber": "ámbar", "yellow": "amarillo", "lime": "lima", "green": "verde",
           "emerald": "esmeralda", "teal": "verde azulado", "cyan": "cian", "sky": "celeste", "blue": "azul",
           "indigo": "índigo", "violet": "violeta", "purple": "morado", "fuchsia": "fucsia", "pink": "rosa",
           "rose": "rosa intenso"}


def _counted(html, tag, one, many):
    n = len(re.findall(rf"<{tag}\b", html, re.I))
    return [(f"{tag}{n}", f"{n} {many}")] if n >= 2 else [(f"{tag}1", f"1 {one}")] if n == 1 and one else []


def traits(record, html):
    html = html or ""
    classes = " ".join(re.findall(r'class="([^"]*)"', html))
    found = []
    for key, label, test in TRAITS:
        if test(classes, html, record):
            found.append((key, label))
    extra = [("filled", "relleno de color", bool(re.search(r"\bbg-(?!white|black|transparent|gray|slate|zinc|neutral|stone)[a-z]+-[5-7]00\b", classes))),
             ("thick", "borde grueso", bool(re.search(r"\bborder-[248]\b", classes))),
             ("centered", "centrado", bool(re.search(r"\btext-center\b", classes))),
             ("wide", "espaciado amplio", bool(re.search(r"\b(?:gap|space-[xy])-(?:8|10|12|16)\b", classes))),
             ("tight", "espaciado ajustado", bool(re.search(r"\b(?:gap|space-[xy])-(?:0|0\.5|1)\b", classes))),
             ("ring", "con anillo de foco", bool(re.search(r"\bfocus(?:-within)?:ring\b", classes)))]
    found += [(key, label) for key, label, on in extra if on]
    more = [("caps", "en mayúsculas", bool(re.search(r"\buppercase\b", classes))),
            ("animated", "animado", bool(re.search(r"\banimate-|\btransition\b", classes))),
            ("hover", "con efecto al pasar", "hover:" in classes),
            ("glass", "translúcido", "backdrop-blur" in classes),
            ("overlay", "superpuesto", bool(re.search(r"\babsolute\b", classes))),
            ("underline", "subrayado", bool(re.search(r"\bunderline\b", classes))),
            ("italic", "en cursiva", bool(re.search(r"\bitalic\b", classes)))]
    found += [(key, label) for key, label, on in more if on]
    colours = re.findall(r"\b(?:bg|text|border|ring|from|to)-([a-z]+)-[1-9]00\b", classes)
    colours = [c for c in colours if c in COLOURS]
    if colours:
        main = max(set(colours), key=colours.count)
        found.append((f"colour-{main}", f"en {COLOURS[main]}"))
    columns = [int(n) for n in re.findall(r"\bgrid-cols-(\d+)\b", classes)]
    if max(columns, default=0) > 1:
        found.append((f"cols{max(columns)}", f"hasta {max(columns)} columnas"))
    spans = [int(n) for n in re.findall(r"\b(?:col|row)-span-(\d+)\b", classes)]
    if spans:
        found.append((f"span{max(spans)}", f"celdas de {max(spans)} de ancho"))
    found += _counted(html, "button", "", "botones") + _counted(html, "input", "", "campos")
    found += _counted(html, "li", "", "elementos") + _counted(html, "img", "", "imágenes")
    found += _counted(html, "details", "", "secciones plegables") + _counted(html, "article", "", "tarjetas")
    # Layout traits for siblings whose classes otherwise match (grids, segmented groups, staggered loaders).
    layout = [("joined", "piezas unidas", bool(re.search(r"(?:^|\s)-ms-px\b|\brounded-[se]-", classes))),
              ("side-right", "columna lateral a la derecha", bool(re.search(r"grid-cols-\[1fr_\d+px\]", classes))),
              ("side-left", "columna lateral a la izquierda", bool(re.search(r"grid-cols-\[\d+px_1fr\]", classes))),
              ("staggered", "escalonado", "animation-delay" in classes),
              ("title-start", "título a la izquierda", bool(re.search(r"\bps-\d+\b", classes)) and "h-px" in classes),
              ("title-centre", "título centrado", "h-px" in classes and not re.search(r"\bps-\d+\b", classes)
               and bool(re.search(r">\s*[^<\s][^<]{2,}<", html))),
              ("groups", "con grupos", len(re.findall(r"<strong\b|role=\"group\"|\buppercase\b", html)) >= 2),
              ("text", "con texto", len(re.sub(r"\s+", "", re.sub(r"<(script|style|svg)\b.*?</\1>|<[^>]+>", " ", html, flags=re.S | re.I))) >= 3)]
    found += [(key, label) for key, label, on in layout if on]
    # Which way the outer element runs: a timeline or a list laid out along a row or down a column.
    outer = re.search(r'class="([^"]*)"', html)
    outer = outer[1] if outer else ""
    if re.search(r"\bspace-x-\d|\bbefore:w-full\b", outer) or (re.search(r"(?:^|\s)flex(?:\s|$)", outer)
                                                                 and "flex-col" not in outer):
        found.append(("row", "en horizontal"))
    elif re.search(r"\bspace-y-\d|\bbefore:h-full\b|\bflex-col\b", outer):
        found.append(("column", "en vertical"))
    cells = re.findall(r'<div\b[^>]*class="([^"]*)"', html)
    wide = [i for i, c in enumerate(cells) if re.search(r"\bcol-span-\d+\b", c)]
    if wide and len(cells) > 2:
        found.append(("wide-first", "celda ancha delante") if wide[0] <= 1 else ("wide-last", "celda ancha detrás"))
    return found


def _first_words(html, limit=4):
    """The first heading (or label) of a block, a few words long; empty when it has no readable text."""
    html = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", html or "", flags=re.S | re.I)
    for pattern in (r"<h[1-6]\b[^>]*>(.*?)</h[1-6]>", r"<(?:strong|button|label|summary|a)\b[^>]*>(.*?)</", r">([^<>]*[A-Za-zÁÉÍÓÚáéíóúñÑ][^<>]*)<"):
        for found in re.findall(pattern, html, flags=re.S | re.I):
            text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", found)).strip()
            if re.search(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{2}", text):
                return " ".join(text.split()[:limit])
    return ""


def distinct_names(rows, html_of):
    """Map id -> name for numbered or repeated names; others keep theirs. `html_of(record)` gives its page markup."""
    counts = defaultdict(int)
    for row in rows:
        counts[row["name"]] += 1
    groups = defaultdict(list)
    for row in rows:
        numbered = NUMBERED.match(row["name"])
        if row.get("origin") != "imported" or not (numbered or counts[row["name"]] > 1):
            continue
        groups[numbered.group("base") if numbered else row["name"]].append(row)
    taken = {row["name"] for row in rows}
    names = {}
    for base, members in groups.items():
        found = {row["id"]: traits(row, html_of(row)) for row in members}
        shared = set.intersection(*(set(found[row["id"]]) for row in members)) if len(members) > 1 else set()
        used = set()
        for row in sorted(members, key=lambda r: r["id"]):
            own = [label for trait, label in found[row["id"]] if (trait, label) not in shared]
            # What siblings have and this one lacks also tells it apart ("sin icono").
            mine = {label for _, label in found[row["id"]]}
            own += sorted({"sin " + label[4:] for other in members for _, label in found[other["id"]]
                           if label.startswith("con ") and label not in mine})
            name = None
            for size in (1, 2, 3):
                if len(own) < size:
                    break
                candidate = f"{base} · {' · '.join(own[:size])}"
                if candidate not in used and candidate not in taken:
                    name = candidate
                    break
            if name is None:
                # Look past the first traits for one no sibling name has used yet.
                for label in own[3:]:
                    candidate = f"{base} · {' · '.join([*own[:1], label])}"
                    if candidate not in used and candidate not in taken:
                        name = candidate
                        break
            if name is None:
                # Same traits: the depth of the markup still differs between many siblings ("3 bloques").
                blocks = len(re.findall(r"<div\b", html_of(row) or ""))
                if blocks:
                    candidate = f"{base} · {' · '.join([*own[:1], f'{blocks} bloques' if blocks > 1 else '1 bloque'])}"
                    if candidate not in used and candidate not in taken:
                        name = candidate
            if name is None:
                # Its own words: the first heading or label of the block ("Cronologías · «Arranque»").
                words = _first_words(html_of(row))
                candidate = f"{base} · «{words}»" if words else None
                if candidate and candidate not in used and candidate not in taken:
                    name = candidate
            if name is None:
                # Never a bare number or «variante N»: a letter that reads as a model name.
                stem = f"{base} · {' · '.join(own[:2])}" if own else base
                for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                    candidate = f"{stem} · modelo {letter}"
                    if candidate not in used and candidate not in taken:
                        name = candidate
                        break
            used.add(name)
            names[row["id"]] = name
    return names

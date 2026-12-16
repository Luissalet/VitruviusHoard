"""Read the starter library and create regular editable application projects."""

from functools import lru_cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlencode

from .. import library
from ..app_project_results import project_source
from ..app_projects import _standalone_runtime
from ..hoard_link.agentkit import AppError
from . import cuenca, estancia, festival, oficio, platea, pliego, pulso, sample_es, veredas
from .block_names import distinct_names
from .groups import GROUPS, clean_category, clean_text, group_of
from .localization import FEATURES_EN, FEATURES_ES, english_reason, localized_features
from .markup import annotate, slug
from .originals import ORIGINALS
from .recommendation import GENERAL_FEATURES, PAGE_LABELS, interpret, matching_pages, prioritize, words
from .styles import color_options, css_for, options, preset_roles, styled_layout

HERE = Path(__file__).parent
PREFIX = "/design/api/app-template-catalog"
CUSTOM_STYLE = "assets/starter-tokens.css"
VERIFIED_LICENSES = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "CC0-1.0",
                     "CC-BY-3.0", "CC-BY-4.0", "Unlicense"}


def catalog_dir(data_dir):
    return Path(data_dir) / "app-template-catalog"


def record_path(root, id):
    if not id or slug(id) != id or len(id) > 160:
        raise LookupError("Plantilla desconocida.")
    return root / "entries" / id / "record.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=2048)
def cached_record(path, modified, size):
    return read_json(path)


_names = {}


def _page_markup(root, record):
    try:
        files = read_json(record_path(root, record["id"]).parent / (record["source_key"] + ".json"))
    except (KeyError, OSError, ValueError):
        return ""
    return files.get("pages/index.html", "") if isinstance(files, dict) else ""


def display_names(root):
    """Proper names for numbered or repeated imported blocks, worked out once per set of entries."""
    entries = root / "entries"
    try:
        stamp = (str(root), entries.stat().st_mtime_ns)
    except FileNotFoundError:
        return {}
    if _names.get("stamp") != stamp:
        ids = sorted(path.parent.name for path in entries.glob("*/record.json"))
        rows = [_stored_record(root, id) for id in ids]
        _names.update(stamp=stamp, names=distinct_names(rows, lambda record: _page_markup(root, record)))
    return _names["names"]


def load_record(root, id):
    record = _stored_record(root, id)
    category = clean_category(record.get("category"))
    if category != (record.get("category") or ""):
        record = {**record, "category": category, "description": clean_text(record.get("description"))}
    name = display_names(root).get(id) if record.get("origin") == "imported" else None
    if not name and record.get("origin") == "imported":
        name = sample_es.table().get(record["name"])      # an English name ("Sticky footer") reads in Spanish too
    name = clean_text(name or record["name"])
    if not name or name == record["name"]:
        return record
    # A renamed block carries its new name into the page titles that repeated the old one.
    pages = [{**page, "title": name} if page.get("title") == record["name"] else page for page in record.get("pages", [])]
    return {**record, "name": name, "stored_name": record["name"], **({"pages": pages} if "pages" in record else {})}


def _stored_record(root, id):
    path = record_path(root, id)
    try:
        version = path.stat()
        record = cached_record(path, version.st_mtime_ns, version.st_size)
        if id in ORIGINALS:
            authored = ORIGINALS[id][0]
            # Pre-rendered thumbnails, scores and metadata belong to a specific edition.
            provenance = record["provenance"]
            if (record["origin"] == "original" and provenance["license_status"] == "verified"
                    and provenance.get("version") != authored["provenance"]["version"]):
                return authored
            return {**record, "features": authored["features"], "headings": authored["headings"]}
        return record
    except FileNotFoundError:
        if id in ORIGINALS:
            return ORIGINALS[id][0]
        raise LookupError("Plantilla desconocida.") from None


def records(root):
    ids = set(ORIGINALS) | {path.parent.name for path in (root / "entries").glob("*/record.json")}
    return [load_record(root, id) for id in sorted(ids)]


def tile(record):
    keys = ("id", "name", "category", "kind", "tone", "density", "mode", "description", "tags", "origin", "provenance")
    quality = record.get("quality")
    thumbnail = f"{PREFIX}/{record['id']}/thumbnail"
    return {**{key: record[key] for key in keys}, "group": group_of(record), "quality": {"score": quality["score"]} if quality else None,
            "thumbnail": thumbnail, "thumbnail_mobile": thumbnail + "?width=390",
            "page_count": len(record.get("pages") or ["/"]), "features": record.get("features", []),
            "features_en": localized_features(record.get("features", [])), "styles": options(record)}


def content(root, record, style, sample="es"):
    """The files of a template. ``sample="es"`` (the default) shows an imported template's English sample copy in
    Spanish; ``sample="original"`` keeps the copy as it was authored."""
    id = record["id"]
    style_css = css_for(record, style)
    if id == platea.ID:
        files = platea.files(ORIGINALS[id][1])
    elif id == pulso.ID:
        files = pulso.files(ORIGINALS[id][1])
    elif id == estancia.ID:
        files = estancia.files(ORIGINALS[id][1])
    elif id == pliego.ID:
        files = pliego.files(ORIGINALS[id][1])
    elif id == cuenca.ID:
        files = cuenca.files(ORIGINALS[id][1])
    elif id == festival.ID:
        files = festival.files(record, style, ORIGINALS[id][1])
    elif id == oficio.ID:
        files = oficio.files(ORIGINALS[id][1])
    elif id == veredas.ID:
        files = veredas.files(ORIGINALS[id][1])
    elif id in ORIGINALS:
        _, body, custom = ORIGINALS[id]
        title = escape(record["name"])
        mast = annotate(f'<header class="mast" data-vid="starter-mast"><span data-vid="starter-brand">{title}</span></header>')
        layout = (
            '<!doctype html>\n<html lang="es"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{title}</title><link rel="stylesheet" href="{CUSTOM_STYLE}">'
            '<link rel="stylesheet" href="assets/starter.css"><script defer src="assets/starter.js"></script></head>'
            f'<body>{mast}{{{{content}}}}</body></html>\n'
        )
        # The mast and editable page use distinct explicit IDs.
        files = {"layout.html": layout,
                 "pages/index.html": body + "\n",
                 "assets/starter.css": (HERE / "starter.css").read_text(encoding="utf-8") + custom + "\n",
                 "assets/starter.js": (HERE / "starter.js").read_text(encoding="utf-8")}
    else:
        directory = record_path(root, id).parent
        files = read_json(directory / (record["source_key"] + ".json"))
        for path, digest in record.get("assets", {}).items():
            files[path] = (root / "blobs" / digest).read_text(encoding="utf-8")
        old = record.get("stored_name")
        if old and "layout.html" in files:
            # The imported layout still names the block as it came in; the project takes the name shown in the library.
            files["layout.html"] = re.sub(rf"(<title>)\s*{re.escape(escape(old))}\s*(</title>)",
                                          lambda m: m[1] + escape(record["name"]) + m[2], files["layout.html"], count=1)
        if sample == "es":
            files, _ = sample_es.localize(files)
    return {**files, "layout.html": styled_layout(files["layout.html"], record, style), CUSTOM_STYLE: style_css}


@lru_cache(maxsize=1024)
def _sample_changes(path, source_key, modified):
    files = read_json(path.parent / (source_key + ".json"))
    return sample_es.localize(files)[1]


def sample_localized(root, record):
    """Whether an imported template's sample copy is shown in Spanish instead of as authored."""
    if record.get("origin") != "imported" or record["id"] in ORIGINALS or not record.get("source_key"):
        return False
    path = record_path(root, record["id"])
    try:
        return _sample_changes(path, record["source_key"], path.stat().st_mtime_ns)
    except (OSError, ValueError):
        return False


def document(files, page="pages/index.html"):
    """Inline registered local assets for the same offline document in the headless renderer."""
    html = files["layout.html"].replace("{{content}}", files[page])
    html = re.sub(r'<link rel="stylesheet" href="([^"]+)">', lambda m:
                  "<style>" + files[m[1].lstrip("/")] + "</style>" if m[1].lstrip("/") in files else m[0], html)
    scripts = []

    def inline_script(match):
        key = match[1].lstrip("/")
        if key not in files:
            return match[0]
        scripts.append("<script>" + files[key].replace("</script", r"<\/script") + "</script>")
        return ""
    html = re.sub(r'<script defer src="([^"]+)"></script>', inline_script, html)
    if '<script type="module"' in html:
        # Modules load from the renderer's mounted assets instead of being inlined.
        assets = [source for key, source in sorted(files.items()) if key.startswith("assets/") and key.endswith(".js")]
        html += "<!-- module-assets " + sha256("\n".join(assets).encode()).hexdigest() + " -->"
    return html.replace("</body>", "\n".join(scripts) + "</body>")



def detail(root, id, include_files=False, color=None, compare_color=None):
    record = load_record(root, id)
    result = tile(record)
    if compare_color is not None and color is None:
        raise ValueError("Indica el primer color de marca para comparar.")
    if color is not None:
        first = color_options(record, color)
        result["styles"].extend(first)
        if compare_color is not None:
            second = color_options(record, compare_color)
            if first[0]["seed"] == second[0]["seed"]:
                raise ValueError("Elige dos colores de marca distintos.")
            result["styles"].extend(second)
    result["quality"] = record.get("quality")
    if record["provenance"]["license_status"] == "verified":
        for style in result["styles"]:
            query = urlencode({"style": style["id"]})
            style["thumbnail"] = result["thumbnail"] + "?" + query
            style["thumbnail_mobile"] = result["thumbnail_mobile"] + "&" + query
    result["pages"] = [
        {"path": item["path"], "title": item["title"],
         "thumbnail": result["thumbnail"] + "?" + urlencode({"page": item["path"]}),
         "thumbnail_mobile": result["thumbnail"] + "?" + urlencode({"page": item["path"], "width": 390})}
        for item in record.get("pages", [{"path": "/", "title": record["name"]}])
    ]
    result["tokens"] = (preset_roles(record["preset"], record["mode"], serif=record["tone"] == "editorial")
                        if record["origin"] == "original" else record.get("tokens", {}))
    if include_files and record["provenance"]["license_status"] == "verified":
        result["files"] = content(root, record, "original")
    return result


def document_language(layout, lang):
    opening = re.search(r"<html\b[^>]*>", layout, re.I)
    source = re.search(r'\slang="([^"]+)"', opening[0], re.I)
    if source and source[1] == lang:
        return layout
    tag = re.sub(r'\slang="[^"]*"', "", opening[0], flags=re.I)
    layout = layout[:opening.start()] + tag[:-1] + f' lang="{lang}">' + layout[opening.end():]
    if source:
        # Sample copy keeps its authored language for assistive technology.
        layout = re.sub(r"<body\b([^>]*)>", lambda m: m[0] if re.search(r"\slang\s*=", m[1], re.I)
                        else m[0][:-1] + f' lang="{escape(source[1], quote=True)}">', layout, count=1, flags=re.I)
    return layout


def create(services, id, name=None, style="original", description=None, *, author=None, include_files=False, lang=None):
    root = catalog_dir(services.config.data_dir)
    record = load_record(root, id)
    provenance = record["provenance"]
    if provenance["license_status"] != "verified" or provenance["license"] not in VERIFIED_LICENSES:
        raise AppError("license_unverified", "La licencia de la plantilla está por comprobar.", status=409)
    name = record["name"] if name is None else name.strip()
    if not name:
        raise ValueError("Escribe un nombre para el proyecto.")
    # English keeps the sample copy as authored; Spanish (and the default) shows it in Spanish.
    files = content(root, record, style, sample="original" if lang == "en" else "es")
    spec = {"format": "vitruvius-app/v1", "name": name, "fields": [],
            "description": record["description"] if description is None else description,
            "template": id, "catalog_template": {"id": id, "style": style, "provenance": provenance}}
    if lang is not None:
        if lang not in {"es", "en"}:
            raise ValueError("El idioma de la aplicación debe ser es o en.")
        files["layout.html"] = document_language(files["layout.html"], lang)
        spec["lang"] = lang
    files["project.json"] = json.dumps(spec, ensure_ascii=False, indent=2) + "\n"
    files["server.py"] = _standalone_runtime()
    if "LICENSE" not in files:
        files["LICENSE"] = (HERE.parent / "LICENSE").read_text(encoding="utf-8")
    project = services.app_projects.create(name, id, files=files, author=author, lang=lang or "en")
    return project_source(project, include_files=include_files, include_all_files=include_files)


def lexical(rows, query):
    """Use Vitruvius's shared query expansion and FTS5 ranking over template metadata."""
    words = library._tokens(query)
    strict = library._fts_query(" ".join(words), "and") if words else ""
    loose = library._fts_query(" ".join(words), "or") if words else ""
    if not strict and not loose:
        return [], set()
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE VIRTUAL TABLE starters USING fts5(id UNINDEXED, name, category, tags, description, headings, features, features_en)")
        db.executemany("INSERT INTO starters VALUES(?,?,?,?,?,?,?,?)", (
            (row["id"], row["name"], row["category"], " ".join(row["tags"]), row["description"],
             " ".join(row.get("headings", [])), " ".join(row.get("features", [])),
             " ".join(localized_features(row.get("features", [])))) for row in rows
        ))
        sql = "SELECT id FROM starters WHERE starters MATCH ? ORDER BY bm25(starters,0,9,10,5,1,.65,1.5,1.5), id"
        exact = [id for (id,) in db.execute(sql, (strict,))] if strict else []
        broad = [id for (id,) in db.execute(sql, (loose,))] if loose else []
    return list(dict.fromkeys(exact + broad)), set(exact)


def _mixed(rows):
    """Originals and best-scored first, taking turns between groups so the first screen is not one family."""
    def rank(row):
        return (-(row.get("quality") or {}).get("score", 0), row["name"])
    seen, keyed = {}, []
    for row in sorted(rows, key=rank):
        slot = (row["origin"] == "original", group_of(row))
        position = seen[slot] = seen.get(slot, -1) + 1
        keyed.append((row["origin"] != "original", position, [g[0] for g in GROUPS].index(slot[1]), rank(row), row))
    return [item[-1] for item in sorted(keyed, key=lambda item: item[:-1])]


def browse(root, q="", kind=None, mode=None, origin=None, limit=24, offset=0, group=None):
    rows = [row for row in records(root) if all(not value or row[key] == value for key, value in (
        ("kind", kind), ("mode", mode), ("origin", origin)))]
    if q.strip():
        order, _ = lexical(rows, q)
        by_id = {row["id"]: row for row in rows}
        rows = [by_id[id] for id in order]
    else:
        rows = _mixed(rows)
    counts = {}
    for row in rows:
        counts[group_of(row)] = counts.get(group_of(row), 0) + 1
    if group:
        rows = [row for row in rows if group_of(row) == group]
    return {"templates": [tile(row) for row in rows[offset:offset + limit]], "total": len(rows),
            "offset": offset, "limit": limit,
            "groups": [{"id": id, "name": es, "name_en": en, "count": counts[id]} for id, es, en in GROUPS if counts.get(id)]}


@lru_cache(maxsize=4)
def vectors(embedder, model, descriptions):
    return [vector for i in range(0, len(descriptions), 32)
            for vector in embedder.embed(list(descriptions[i:i + 32]))]


def semantic(rows, text, embedder):
    if not rows or embedder is None:
        return []
    try:
        if not (embedder.ready() or (getattr(embedder, "cached", lambda: False)() and embedder.ensure_loaded())):
            return []
        import numpy as np
        descriptions = tuple(" · ".join((row["name"], row["category"], row["description"], ", ".join(row["tags"])))
                             for row in rows)
        matrix = np.asarray(vectors(embedder, str(getattr(embedder, "model", "")), descriptions))
        query = np.asarray(embedder.embed_query(text))
        norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(query)
        scores = np.divide(matrix @ query, norms, out=np.zeros(len(rows), dtype=float), where=norms > 0)
        return [rows[int(i)]["id"] for i in np.argsort(-scores)[:30] if scores[i] > 0.18]
    except (OSError, RuntimeError, TypeError, ValueError, ImportError):
        return []


def recommend(services, description, kind=None):
    brief = interpret(description, kind)
    excluded = set(brief.excluded)
    rows = [row for row in records(catalog_dir(services.config.data_dir))
            if (not kind or kind == row["kind"]) and row["provenance"]["license_status"] == "verified"
            and excluded.isdisjoint(map(words, row.get("features", [])))]
    by_id = {row["id"]: row for row in rows}
    text_order, exact = lexical(rows, brief.lexical_query)
    semantic_order = semantic(rows, brief.semantic_query, getattr(services, "embedder", None))
    results = []
    terms = set(words(brief.lexical_query).split())
    requested = set(brief.features) - GENERAL_FEATURES
    for id, domains, match, suggested in prioritize(rows, brief, text_order, exact, semantic_order, options):
        row = by_id[id]
        labels = [tag for tag in [row["category"], *row["tags"]] if terms & set(words(tag).split())][:3]
        reason = row["description"]
        related_pages = matching_pages(row, brief)
        features = [feature for feature in row.get("features", []) if words(feature) in brief.features]
        covered = {"matched": len(requested.intersection(map(words, features))), "requested": len(requested)}
        if match == "fallback":
            reason = "Alternativa general. " + reason
        elif labels or domains:
            reason += " Coincide con " + ", ".join(dict.fromkeys(labels or domains)) + "."
        if match != "fallback":
            if brief.multipage and len(row.get("pages", [])) > 1:
                reason += f" Incluye {len(row['pages'])} páginas enlazadas."
                if related_pages:
                    reason += " Páginas solicitadas: " + ", ".join(PAGE_LABELS[page] for page in related_pages) + "."
            if features:
                reason += " Contiene " + ", ".join(features) + "."
        if covered["requested"] == 1 and not covered["matched"]:
            reason += " Falta el control solicitado."
        elif covered["requested"] > 1:
            reason += f" Abarca {covered['matched']} de los {covered['requested']} controles solicitados."
        entry = tile(row)
        # The tile displays the active brand swatch separately, even after a manual switch.
        named_style = None if brief.brand_colors and row["origin"] == "original" else suggested
        if len(brief.brand_colors) == 1 and row["origin"] == "original":
            variants = color_options(row, brief.brand_colors[0])
            entry["styles"].extend(variants)
            mode = brief.mode or (suggested or row)["mode"]
            suggested = next(option for option in variants if option["mode"] == mode)
        if named_style:
            reason += f" Estilo sugerido: {named_style['name']}."
        reason_en = english_reason(match, row["kind"], len(row.get("pages", [])), related_pages,
                                    localized_features(features or row.get("features", [])[:3]), named_style, covered, domains)
        results.append({**entry, "reason": reason, "reason_en": reason_en, "match": match, "feature_coverage": covered,
                        "suggested_style": suggested["id"] if suggested else "original"})
    return {"recommendations": results, "search": "hybrid" if semantic_order else "text",
            "brand_colors": list(brief.brand_colors), "excluded_features": list(brief.excluded),
            "excluded_labels": [FEATURES_ES.get(key, key) for key in brief.excluded],
            "excluded_labels_en": [FEATURES_EN.get(key, key) for key in brief.excluded]}


def thumbnail_key(html):
    return sha256(html.encode("utf-8")).hexdigest()[:20]

"""FTS5 search over the criterion library, and deterministic brief composition."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Optional

from . import brief_content
from .db import Database
from .hoard_link.docs import citations, textsearch
from .hoard_link.docs.vecmath import rrf

DEFAULT_ANTI_PATTERNS = [
    "Do not default to the generic hero + three feature cards layout.",
    "Do not use Inter/Roboto/Arial as the only font family; pick a distinctive pairing.",
    "Avoid the stock purple-to-blue gradient button.",
    "Avoid near-black text on white paired with an acid-green accent, or cream+terracotta+serif, as the default palette.",
    "Do not leave Lorem ipsum or 'Your Company' placeholder copy in the final page.",
    "Put a simulation notice in the page footer only when the commission explicitly asks for it.",
    "Do not disable focus outlines without a :focus-visible replacement.",
]

DEFAULT_CHECKLIST = [
    "Before building, compare the three library directions in Alternatives and record the chosen direction.",
    "Run render_preview at 390/1024/1440 and check for horizontal overflow.",
    "Run design_lint and fix every error-severity finding.",
    "Check text/background contrast is at least 4.5:1 for body text.",
    "Confirm a real content language (no Lorem ipsum, no 'Your Company').",
    "Confirm prefers-reduced-motion is respected.",
    "Confirm the page does not use the default hero+3-cards shape unless asked.",
]


# Words that make a question rather than name a topic, on top of the function words `textsearch.fts_query` already drops.
_QUESTION_WORDS = {"cuánto", "cuanto", "cuánta", "debe", "debo", "puedo", "uso", "usar", "hago", "should", "do", "does", "can", "use",
                   "be", "much", "long"}


def _fts_query(query: str, mode: str) -> str:
    """The MATCH expression for a question (`hoard_link.docs.textsearch.fts_query`): `and` needs every content word as a whole word,
    `or` is any of them, prefix-expanded. Function words are dropped unless the question is only function words; the wider `or`
    net also drops generic words (`app`, `page`, `use`, `cuánto` ...) while there are topic words left."""
    if mode != "and":
        topic = [w for w in re.findall(r"\w+", query or "") if w.lower() not in _STOP and w.lower() not in _QUESTION_WORDS]
        if topic:
            query = " ".join(topic)
    return textsearch.fts_query(query, mode=mode)


def _cite(source_id: str, path: str, heading: str) -> str:
    """`[vitruvius: <source>/<path> § <heading>]` (`hoard_link.docs.citations.cite`, kind `code`)."""
    return f"[vitruvius: {citations.cite('code', f'{source_id}/{path}', section=heading, lang='en')}]"


def _chunk_rows(db: Database, ids: list[int], kind: Optional[str], source: Optional[str]) -> dict[int, Any]:
    if not ids:
        return {}
    sql = (
        "SELECT c.id AS chunk_id, c.document_id, c.heading, c.text, d.path, d.kind AS doc_kind, d.source_id, s.license "
        "FROM chunks c JOIN documents d ON d.id = c.document_id JOIN sources s ON s.id = d.source_id "
        f"WHERE c.id IN ({','.join('?' * len(ids))})"
    )
    params: list[Any] = list(ids)
    if kind:
        sql += " AND d.kind = ?"
        params.append(kind)
    if source:
        sql += " AND d.source_id = ?"
        params.append(source)
    return {int(r["chunk_id"]): r for r in db.query(sql, params)}


def search(db: Database, query: str, *, kind: Optional[str] = None, source: Optional[str] = None,
           area: Optional[str] = None, limit: int = 8, dense: Any = None, mode: str = "auto",
           trace: Optional[list] = None, central_ids: Optional[list[str]] = None) -> list[dict[str, Any]]:
    """bm25 over FTS5, fused by reciprocal rank with multilingual dense vectors when they exist.

    mode: auto (hybrid when vectors exist, else bm25), hybrid, bm25, dense.
    trace: when given, receives one key per returned item (("chunk", chunk id) or ("rule", rule id)); the answer is the same.
    """
    items: list[dict[str, Any]] = []
    keys: list[tuple] = []  # what each item is, parallel to items (read only when `trace` is given)
    loose_bm25 = False  # True when no passage had every word and bm25 fell back to any-word matches
    fts_and = _fts_query(query, "and")
    rows: list[Any] = []
    use_dense = dense is not None and mode in ("auto", "hybrid", "dense") and dense.usable()
    if fts_and and mode != "dense":
        sql = (
            "SELECT c.id AS chunk_id, c.document_id, c.heading, c.text, d.path, d.kind AS doc_kind, d.source_id, "
            "s.license, bm25(chunks_fts) AS rank "
            "FROM chunks_fts JOIN chunks c ON c.id = chunks_fts.rowid "
            "JOIN documents d ON d.id = c.document_id JOIN sources s ON s.id = d.source_id "
            "WHERE chunks_fts MATCH ?"
        )
        params: list[Any] = [fts_and]
        if kind:
            sql += " AND d.kind = ?"
            params.append(kind)
        if source:
            sql += " AND d.source_id = ?"
            params.append(source)
        sql += " ORDER BY rank LIMIT ?"
        params.append(max(limit * 3, 30 if use_dense else limit * 3))  # over-fetch: duplicates are folded below
        rows = db.query(sql, params)
        if not rows:
            fts_or = _fts_query(query, "or")
            if fts_or and fts_or != fts_and:
                params[0] = fts_or
                rows = db.query(sql, params)
                loose_bm25 = True

    by_id = {int(r["chunk_id"]): r for r in rows}
    bm25_ids = [int(r["chunk_id"]) for r in rows]
    dense_ids: list[int] = []
    dense_scores: dict[int, float] = {}
    if use_dense:
        try:
            hits = dense.query(query, k=max(50, limit * 6))
        except Exception:  # noqa: BLE001 - a broken model never breaks keyword search
            hits = []
        missing = [cid for cid, _ in hits if cid not in by_id]
        by_id.update(_chunk_rows(db, missing, kind, source))
        dense_ids = [cid for cid, _ in hits if cid in by_id]
        dense_scores = {cid: sc for cid, sc in hits}

    if dense_ids:
        # Any-word keyword hits are weak evidence (one shared word like «lateral»): they still count,
        # but a passage the model ranks first by meaning should not lose to them.
        order = rrf([bm25_ids, dense_ids], [0.3 if loose_bm25 else 1.0, 1.0]) if bm25_ids else rrf([dense_ids])
        bm25_set, dense_set = set(bm25_ids), set(dense_ids)
        for cid, fused in order:
            r = by_id[cid]
            match = "both" if cid in bm25_set and cid in dense_set else ("bm25" if cid in bm25_set else "dense")
            items.append({
                "cite": _cite(r["source_id"], r["path"], r["heading"]),
                "source": r["source_id"], "license": r["license"], "score": round(fused * 1000, 3),
                "text": r["text"], "kind": r["doc_kind"], "heading": r["heading"], "match": match,
                "similarity": round(dense_scores[cid], 3) if cid in dense_scores else None,
                "open_path": f"#/library/item?kind=document&id={r['document_id']}&chunk={cid}",
            })
            keys.append(("chunk", cid))
    else:
        for r in rows:
            items.append({
                "cite": _cite(r["source_id"], r["path"], r["heading"]),
                "source": r["source_id"],
                "license": r["license"],
                "score": round(-float(r["rank"]), 4),
                "text": r["text"],
                "kind": r["doc_kind"],
                "heading": r["heading"],
                "match": "bm25",
                "open_path": f"#/library/item?kind=document&id={r['document_id']}&chunk={r['chunk_id']}",
            })
            keys.append(("chunk", int(r["chunk_id"])))

    if central_ids:
        # A passage locator wins. Only documents with no locator and no local match use their opening.
        present = {row["document_id"] for row in by_id.values()}
        docs = [int(key.split(":")[1]) for key in central_ids if key.startswith("document:")]
        chunks = [int(key.split(":")[1]) for key in central_ids if key.startswith("chunk:")]
        if mode == "auto":
            if docs:
                openings = db.query(f"SELECT min(id) AS id, document_id FROM chunks WHERE document_id IN ({','.join('?' * len(docs))}) "
                                    "GROUP BY document_id", docs)
                chunks.extend(r["id"] for r in openings if r["document_id"] not in present)
            for cid, row in _chunk_rows(db, [cid for cid in chunks if cid not in by_id], kind, source).items():
                by_id[cid] = row
                items.append({
                    "cite": _cite(row["source_id"], row["path"], row["heading"]), "source": row["source_id"],
                    "license": row["license"], "text": row["text"], "kind": row["doc_kind"], "heading": row["heading"],
                    "score": 0.0, "match": "mopple", "open_path": f"#/library/item?kind=document&id={row['document_id']}&chunk={cid}",
                })
                keys.append(("chunk", cid))

    if area:
        rule_sql = "SELECT id, source_id, title, text, severity, check_id FROM rules WHERE area = ?"
        rule_args = [area]
        if source:
            rule_sql += " AND source_id = ?"
            rule_args.append(source)
        rule_ids = [int(key.split(":")[1]) for key in central_ids or () if key.startswith("rule:")]
        if rule_ids:
            rule_sql += f" ORDER BY id IN ({','.join('?' * len(rule_ids))}) DESC"
            rule_args.extend(rule_ids)
        rule_rows = db.query(rule_sql + " LIMIT ?", [*rule_args, limit if rule_ids else max(0, limit - len(items))])
        for r in rule_rows:
            items.append({
                "cite": f"[vitruvius: {r['source_id']} rule]", "source": r["source_id"], "license": "",
                "score": 0.0, "text": r["text"], "kind": "rule", "heading": r["title"],
                "severity": r["severity"], "check_id": r["check_id"],
                "open_path": f"#/library/item?kind=rule&id={r['id']}",
            })
            keys.append(("rule", int(r["id"])))

    if central_ids and items:
        positions = {key: i for i, key in enumerate(central_ids)}

        def priority(pair):
            tag, ident = pair[1]
            key = f"document:{by_id[ident]['document_id']}" if tag == "chunk" else f"rule:{ident}"
            return positions.get(f"{tag}:{ident}", positions.get(key, len(positions)))

        items, keys = zip(*sorted(zip(items, keys), key=priority))

    # The same passage vendored twice in a repo (plugin/ and skill/ copies) counts once.
    seen: set[str] = set()
    unique = []
    unique_keys = []
    for item, item_key in zip(items, keys):
        key = re.sub(r"\s+", " ", (item.get("text") or "")[:400]).strip().lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
        unique_keys.append(item_key)
    if trace is not None:
        trace.extend(unique_keys[:limit])
    return unique[:limit]


def list_rules(db: Database, *, area: Optional[str] = None, severity: Optional[str] = None,
               source: Optional[str] = None, limit: int = 30) -> list[dict[str, Any]]:
    sql = "SELECT id, source_id, area, severity, title, text, check_id FROM rules WHERE 1=1"
    params: list[Any] = []
    if area:
        sql += " AND area = ?"
        params.append(area)
    if severity:
        sql += " AND severity = ?"
        params.append(severity)
    if source:
        sql += " AND source_id = ?"
        params.append(source)
    sql += " ORDER BY id LIMIT ?"
    params.append(limit)
    rows = [dict(r) for r in db.query(sql, params)]
    return rows or list(_bundled_rules(area, severity, source))[:limit]


def _bundled_rules(area=None, severity=None, source=None):
    from .lint import ensure_rules
    from .rules.registry import AREA_OF_SCOPE, LEGACY_SEVERITY, list_rules as registered_rules

    ensure_rules()
    for rule in registered_rules():
        rule_area = AREA_OF_SCOPE[rule["scope"]]
        level = LEGACY_SEVERITY[rule["severity"]]
        if (area and area != rule_area) or (severity and severity != level) or (source and source != rule["source"]):
            continue
        yield {**rule, "source_id": rule["source"], "area": rule_area, "severity": level,
               "title": rule["name"], "text": rule["description"], "check_id": rule["id"]}


def _hue_from_text(text: str) -> float:
    digest = hashlib.sha1((text or "").encode("utf-8")).hexdigest()
    return int(digest[:4], 16) % 360


_STOP = {"the", "a", "an", "for", "of", "and", "or", "with", "app", "page", "site", "web", "una", "un", "para", "de", "la",
         "el", "los", "las", "y", "con", "que", "in", "on", "to", "is", "it", "as", "at", "by", "from", "this", "that"}
# Spanish/English synonyms so «sobria», «lujo» or «cálido» find catalog rows written in English.
_SYNONYMS = {
    "calm": ["calm", "serene", "quiet", "minimal", "clean", "soft"], "calma": ["calm", "serene", "quiet"],
    "editorial": ["editorial", "magazine", "serif", "typographic"], "lujo": ["luxury", "premium", "elegant"],
    "luxury": ["luxury", "premium", "elegant"], "sobrio": ["minimal", "clean", "restrained"], "sobria": ["minimal", "clean", "restrained"],
    "oscuro": ["dark", "oled", "night"], "dark": ["dark", "oled", "night"], "juguetón": ["playful", "fun", "colorful"],
    "playful": ["playful", "fun", "colorful", "bold"], "brutalista": ["brutalist", "brutalism", "raw"],
    "brutalist": ["brutalist", "brutalism", "raw"], "cálido": ["warm", "organic", "earth"], "warm": ["warm", "organic", "earth"],
    "tech": ["tech", "futuristic", "cyber", "industrial"], "finanzas": ["finance", "fintech", "banking"],
    "fintech": ["finance", "fintech", "banking"], "finance": ["finance", "fintech", "banking"],
    "tienda": ["ecommerce", "e-commerce", "shop", "retail"], "ecommerce": ["ecommerce", "e-commerce", "shop", "retail"],
    "salud": ["health", "medical", "wellness"], "health": ["health", "medical", "wellness"],
    "portfolio": ["portfolio", "creative", "personal"], "landing": ["landing", "marketing", "hero"],
    "saas": ["saas", "dashboard", "product", "b2b"], "juego": ["gaming", "game"], "gaming": ["gaming", "game"],
    "cripto": ["crypto", "web3"], "crypto": ["crypto", "web3"], "educación": ["education", "learning"],
    "education": ["education", "learning"], "glass": ["glass", "glassmorphism", "frosted"],
    "bank": ["finance", "fintech", "banking"], "banking": ["finance", "fintech", "payments"], "banca": ["finance", "fintech", "banking"],
    "banco": ["finance", "fintech", "banking"], "bancaria": ["finance", "fintech", "banking"], "pagos": ["payments", "finance"],
    "facturas": ["invoices", "invoicing", "accounting"], "contabilidad": ["accounting", "bookkeeping", "finance"],
    "presupuesto": ["budget", "finance"], "ahorro": ["budget", "finance"], "inversiones": ["finance", "fintech"],
    "clínica": ["clinic", "health", "care"], "clinica": ["clinic", "health", "care"], "restaurante": ["restaurant", "food", "menu"],
    "comida": ["food", "recipes"], "viajes": ["travel", "maps", "guides"], "mapa": ["maps", "routes"], "rutas": ["routes", "outdoor"],
    "música": ["music", "audio"], "musica": ["music", "audio"], "noticias": ["news", "journalism"], "periódico": ["news", "journalism"],
    "colegio": ["school", "education"], "escuela": ["school", "education"], "niños": ["kids", "family"], "familia": ["family"],
    "museo": ["museum", "archive"], "biblioteca": ["library", "archive"], "panel": ["dashboard", "operations"],
    "cuadro": ["dashboard"], "inventario": ["operations", "internal tool"], "envíos": ["shipping", "logistics", "tracking"],
    "logística": ["logistics", "shipping"], "ayuntamiento": ["council", "government"], "trámites": ["forms", "public service"],
    "vino": ["wine", "winery"], "cerámica": ["ceramics", "pottery"], "transporte": ["transit", "metro"], "deporte": ["sport", "outdoor"],
    "retro": ["retro", "vintage", "nostalgic"], "neón": ["neon", "cyberpunk"], "neon": ["neon", "cyberpunk"],
}


def _tokens(*parts: Optional[str]) -> list[str]:
    """Lower-case word tokens (≥3 chars) of the given strings, expanded with synonyms."""
    out: list[str] = []
    for part in parts:
        for tok in re.findall(r"[a-záéíóúñü0-9][a-záéíóúñü0-9\-]+", (part or "").lower()):
            if tok in _STOP or len(tok) < 3:
                continue
            out.append(tok)
            out.extend(_SYNONYMS.get(tok, []))
    seen: set[str] = set()
    return [t for t in out if not (t in seen or seen.add(t))]


def _score(tokens: list[str], *fields: Any, weights: Optional[list[float]] = None) -> float:
    """How many query tokens appear in each field (name-ish fields weigh more)."""
    score = 0.0
    for i, field in enumerate(fields):
        text = (json.dumps(field) if not isinstance(field, str) else field).lower()
        w = weights[i] if weights and i < len(weights) else 1.0
        for tok in tokens:
            if tok in text:
                score += w
    return score


def _rank(rows: list[dict], tokens: list[str], fields: list[str], weights: Optional[list[float]] = None,
          limit: int = 3) -> list[dict]:
    scored = [(_score(tokens, *[r.get(f, "") for f in fields], weights=weights), i, r) for i, r in enumerate(rows)]
    scored.sort(key=lambda t: (-t[0], t[1]))
    hits = [r for s, _, r in scored if s > 0]
    return (hits or [r for _, _, r in scored])[:limit]


BUNDLED = "bundled-design-library"


def _presets_for(*parts: Any) -> list[dict]:
    """The packaged presets whose keywords name what the brief asks for, best first (empty when none does)."""
    from . import presets
    return [p for _, p, hits in presets.keyword_rank(" ".join(_tokens(*parts))) if hits]


def _with_preset_words(rows: list[dict], column: str) -> list[dict]:
    """Rows written by the packaged library name a preset but not its subjects: add them so a brief can match «finance»."""
    if not any(r.get("source_id") == BUNDLED for r in rows):
        return rows
    from . import presets
    words = {p["title"]: " ".join(p["keywords"]) for p in presets.catalogue()}
    return [{**r, "_words": words.get(r.get(column) or "", "")} if r.get("source_id") == BUNDLED else r for r in rows]


def _public(row: dict) -> dict:
    return {k: v for k, v in row.items() if not k.startswith("_")}


def _find_styles(db: Database, subject: str, vibe: Optional[str], limit: int = 3,
                 product_type: Optional[str] = None) -> list[dict]:
    rows = [dict(r) for r in db.query("SELECT * FROM styles ORDER BY id")]
    tokens = _tokens(vibe, subject, product_type)
    if not rows:
        return [{"id": None, "source_id": BUNDLED, "name": p["title"], "slug": p["name"], "description": p["character"],
                 "keywords": p["keywords"], "colors": [], "typography": p["tokens"]["fonts"]["families"], "raw": "{}"}
                for p in _presets_for(subject, product_type, vibe)[:limit]]
    return _rank(rows, tokens, ["name", "keywords", "description", "best_for", "raw"], [3, 2, 1, 2, 0.5], limit)


def _find_palette(db: Database, product_type: Optional[str], subject: str, vibe: Optional[str] = None) -> dict:
    direction = (vibe or "").casefold()
    if re.search(r"\b(ivory|marfil)\b", direction) and re.search(r"\b(ink blue|azul tinta)\b", direction):
        return {"id": None, "name": "Ivory and ink blue", "product_type": product_type or "",
                "notes": "Colours requested in the brief.",
                "colors": [{"role": "primary", "hex": "#18364d"}, {"role": "background", "hex": "#f7f4eb"},
                           {"role": "foreground", "hex": "#162c3e"}]}
    rows = _with_preset_words([dict(r) for r in db.query("SELECT * FROM palettes ORDER BY id")], "name")
    tokens = _tokens(product_type, subject, vibe)
    if rows:
        ranked = _rank(rows, tokens, ["product_type", "name", "_words", "notes"], [3, 3, 3, 1], 1)
        if ranked and _score(tokens, ranked[0].get("product_type", ""), ranked[0].get("name", ""), ranked[0].get("_words", ""),
                             ranked[0].get("notes", "")) > 0:
            return _public(ranked[0])
    near = _presets_for(subject, product_type, vibe)
    if near:
        mode = "dark" if near[0]["dark_first"] else "light"
        colours = near[0]["tokens"]["colors"][mode]
        return {"id": None, "source_id": BUNDLED, "name": near[0]["title"], "product_type": product_type or "",
                "notes": f"Packaged preset {near[0]['name']} ({mode}): {near[0]['character']}",
                "colors": [{"role": role, "hex": colours[role]} for role in ("primary", "background", "card", "muted", "foreground")]}
    from . import tokens as T
    hue = _hue_from_text(subject)
    ramp = T.make_ramp(hue, 0.16)
    return {"id": None, "name": "generated", "product_type": product_type or "", "notes": "generated (no catalog palette available)",
            "colors": [{"role": "primary", "hex": ramp["500"]}, {"role": "primary-dark", "hex": ramp["700"]},
                      {"role": "primary-light", "hex": ramp["200"]}]}


def _find_font_pairing(db: Database, vibe: Optional[str], subject: Optional[str] = None,
                       product_type: Optional[str] = None) -> dict:
    from .rules.dom_rules import overused

    rows = _with_preset_words([dict(r) for r in db.query("SELECT * FROM font_pairings ORDER BY id")], "notes")
    # Never recommend a pair the lint then marks as overused while the catalogue holds another one.
    rows = [r for r in rows if not overused(r["heading"]) and not overused(r["body"])] or rows
    tokens = _tokens(vibe, product_type, subject)
    if rows:
        return _public(_rank(rows, tokens, ["mood", "_words", "notes", "category", "heading", "body"], [3, 3, 2, 1, 1, 1], 1)[0])
    for preset in _presets_for(subject, product_type, vibe):
        faces = preset["tokens"]["fonts"]["families"]
        if not overused(faces["heading"]) and not overused(faces["body"]):
            return {"id": None, "source_id": BUNDLED, "heading": faces["heading"], "body": faces["body"], "mono": faces["mono"],
                    "category": preset["genre"], "mood": vibe or "", "google_fonts_url": "", "notes": f"Packaged preset {preset['name']}"}
    return {"id": None, "heading": "Newsreader", "body": "Hanken Grotesk", "mono": "IBM Plex Mono", "category": "serif+sans",
            "mood": vibe or "", "google_fonts_url": "", "notes": "generated (no catalog font pairing available)"}


def _loads(value: Any, default: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return default
    return value if value is not None else default


def _clean_style(row: dict) -> dict:
    raw = _loads(row.get("raw"), {}) or {}
    return {"id": row.get("id"), "source_id": row.get("source_id"), "name": row.get("name"), "slug": row.get("slug"),
            "description": row.get("description", ""), "keywords": _loads(row.get("keywords"), []),
            "colors": _loads(row.get("colors"), []), "typography": _loads(row.get("typography"), {}),
            "effects": _loads(row.get("effects"), []), "best_for": _loads(row.get("best_for"), []),
            "avoid": _loads(row.get("avoid"), []), "css_hints": row.get("css_hints", ""),
            "accessibility": raw.get("Accessibility", ""), "performance": raw.get("Performance", ""),
            "era": raw.get("Era/Origin", ""), "complexity": raw.get("Complexity", "")}


def _clean_palette(row: dict) -> dict:
    row = dict(row)
    row["colors"] = _loads(row.get("colors"), [])
    return row


def brief(db: Database, *, subject: str, vibe: Optional[str] = None, product_type: Optional[str] = None,
         platform: Optional[str] = None, mode: str = "marketing", knobs: Optional[dict] = None,
         use_model: bool = False, link: Any = None, lang: Optional[str] = None,
         show_simulation_notice: Optional[bool] = None, allow_typical_direction: bool = False) -> dict[str, Any]:
    knobs = knobs or {}
    cites: list[str] = []

    styles = [_clean_style(s) for s in _find_styles(db, subject, vibe, product_type=product_type)]
    for s in styles:
        cites.append(f"[vitruvius: {s['source_id']} style/{s['slug']}]")

    palette = _clean_palette(_find_palette(db, product_type, subject, vibe))
    if palette.get("id") is not None:
        cites.append(f"[vitruvius: {palette['source_id']} palette/{palette['name']}]")

    font_pairing = _find_font_pairing(db, vibe, subject, product_type)
    if font_pairing.get("id") is not None:
        cites.append(f"[vitruvius: {font_pairing['source_id']} fonts/{font_pairing['heading']}+{font_pairing['body']}]")

    areas = ["typography", "color", "layout", "motion", "a11y"] if mode == "marketing" else \
        ["typography", "color", "layout", "motion", "a11y", "forms"]
    rules: list[dict] = []
    subject_tokens = _tokens(subject, vibe, product_type, platform)
    for area in areas:
        pool = [dict(r) for r in db.query(
            "SELECT id, source_id, area, severity, title, text, check_id FROM rules WHERE area = ? ORDER BY "
            "CASE WHEN source_id IN ('hyperframes', 'bang-motion', 'nullmotion', 'claude-design-skillstack') THEN 1 ELSE 0 END, "
            "CASE severity WHEN 'error' THEN 0 WHEN 'warn' THEN 1 ELSE 2 END, length(text) DESC", (area,))]
        if not pool:
            pool = list(_bundled_rules(area))
        # Relevant to the brief first, then the strongest general rules of the area.
        relevant = _rank(pool, subject_tokens, ["title", "text"], [2, 1], 2) if subject_tokens else []
        picked = [r for r in relevant if _score(subject_tokens, r["title"], r["text"]) > 0]
        for r in pool:
            if len(picked) >= 2:
                break
            if r not in picked:
                picked.append(r)
        rules.extend(picked)
    rules = rules[:12]
    for r in rules:
        cites.append(f"[vitruvius: {r['source_id']} rule/{r['id']}]")

    motion_chunks = search(db, "motion easing duration reduced motion", limit=4)
    for c in motion_chunks:
        cites.append(c["cite"])

    anti_patterns = list(DEFAULT_ANTI_PATTERNS)
    generic_rules = db.query(
        "SELECT source_id, id, text FROM rules WHERE lower(title) LIKE '%generic%' OR lower(title) LIKE '%avoid%' LIMIT 6"
    )
    for r in generic_rules:
        anti_patterns.append(r["text"])
        cites.append(f"[vitruvius: {r['source_id']} rule/{r['id']}]")

    result: dict[str, Any] = {
        "subject": subject, "vibe": vibe, "product_type": product_type, "platform": platform, "mode": mode,
        "styles": styles, "palette": palette, "font_pairing": font_pairing, "rules": rules,
        "motion_guidance": motion_chunks, "anti_patterns": anti_patterns[:10], "checklist": list(DEFAULT_CHECKLIST),
        "cites": sorted(set(cites)),
    }
    result.update(brief_content.build(subject, product_type=product_type, lang=lang,
                                      show_simulation_notice=show_simulation_notice,
                                      allow_typical_direction=allow_typical_direction))
    result["cites"] = sorted(set(result["cites"]) | set(result["content_cites"]))

    if use_model and link is not None:
        try:
            prompt = (f"Write a 150-word art direction paragraph for a {mode} {product_type or 'page'} about "
                     f"'{subject}', vibe '{vibe or 'unspecified'}', platform '{platform or 'web'}'. "
                     f"Reference the chosen style names ({', '.join(s['name'] for s in styles) or 'n/a'}), "
                      f"the palette and the font pairing. Use the content and facts of the commission. "
                      f"Simulation notice requested: {result['simulation_notice']['show']}. If requested, use the footer. "
                      "Plain prose, no headings.")
            chat_result = link.chat([{"role": "user", "content": prompt}], effort="medium")
            result["direction"] = getattr(chat_result, "text", None) or (
                chat_result.get("text") if isinstance(chat_result, dict) else str(chat_result))
        except Exception as error:  # noqa: BLE001
            result["direction"] = None
            result["direction_error"] = str(error)

    return result

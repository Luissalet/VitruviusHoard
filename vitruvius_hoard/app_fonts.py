"""Typefaces that travel inside an application project.

A project is text, so a face is stored as ``@font-face`` with its data in ``assets/project-fonts.css`` and its licence in
``assets/fonts/``. Families come from the two faces packaged here, from a file on this computer or, the first time a family is
asked for, from the open Fontsource catalogue (kept afterwards in ``<data>/fonts``). Nothing in the saved project or its ZIP
points at a font service.
"""
from __future__ import annotations

import base64
import html
import json
import re
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qs, unquote_plus, urlsplit

from .canvas_typefaces import ASSETS as BUNDLED_ASSETS
from .canvas_typefaces import DECLARATION, type_source
from .hoard_link.agentkit import AppError
from .hoard_link.atomic import write_json_atomic

FILE = "assets/project-fonts.css"
LINK = '<link rel="stylesheet" href="/assets/project-fonts.css">'
META = "https://api.fontsource.org/v1/fonts/{id}"
VARIABLE = "https://cdn.jsdelivr.net/fontsource/fonts/{id}:vf@{version}/{subset}-wght-{style}.woff2"
LICENCE = "https://raw.githubusercontent.com/google/fonts/main/{folder}/{id}/{file}"
MAX_FONT = 1_500_000
BUNDLED = {"barlow": ("Barlow", "Barlow.ttf", "OFL-Barlow.txt"),
           "instrument-serif": ("Instrument Serif", "InstrumentSerif.ttf", "OFL-InstrumentSerif.txt")}
SERVICE = r"fonts\.(?:googleapis|gstatic)\.com|fonts\.bunny\.net"
LINKS = re.compile(rf"[ \t]*<link\b[^>]*\bhref\s*=\s*[\"']?(?:https?:)?//(?:{SERVICE})[^>]*>[ \t]*\n?", re.I)
IMPORTS = re.compile(rf"[ \t]*@import\s+(?:url\(\s*)?[\"']?(?:https?:)?//(?:{SERVICE})[^;]*;[ \t]*\n?", re.I)
ADDRESS = re.compile(rf"(?:https?:)?//(?:{SERVICE})[^\s\"'<>)]*", re.I)
BLOCK = re.compile(r"/\* face: (?P<family>[^|*]+) \| (?P<licence>[^*]*?) \*/\n.*?/\* end face \*/\n?", re.S)
HEADING_TOKENS = ("--vt-heading", "--font-heading", "--heading-font", "--font-display", "--display-font", "--font-title")
BODY_TOKENS = ("--vt-body", "--font-body", "--body-font", "--font-sans", "--font-text", "--font-base")
SERIFS = re.compile(r"serif|garamond|caslon|vollkorn|literata|newsreader|lora|merriweather|playfair|baskerville|georgia|spectral|crimson", re.I)
FORMATS = {b"wOF2": ("woff2", "font/woff2"), b"wOFF": ("woff", "font/woff"), b"OTTO": ("opentype", "font/otf"),
           b"\x00\x01\x00\x00": ("truetype", "font/ttf"), b"true": ("truetype", "font/ttf")}


def slug(family: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", family.strip().lower()).strip("-")


def _says(lang, es, en):
    return es if lang == "es" else en


def download(url: str) -> bytes:
    import httpx

    with httpx.Client(timeout=25, follow_redirects=True) as client:
        response = client.get(url)
        if response.status_code == 404:
            raise LookupError(url)
        response.raise_for_status()
        if len(response.content) > MAX_FONT:
            raise ValueError("The font file is too large")
        return response.content


def _face(family, data, *, weight, style, unicode_range=""):
    kind = FORMATS.get(bytes(data[:4]))
    if kind is None:
        raise ValueError(f"{family}: this is not a WOFF2, WOFF, TTF or OTF font")
    encoded = base64.b64encode(data).decode("ascii")
    ranged = f"unicode-range:{unicode_range};" if unicode_range else ""
    return (f'@font-face{{font-family:"{family}";font-style:{style};font-weight:{weight};font-display:swap;{ranged}'
            f'src:url("data:{kind[1]};base64,{encoded}") format("{kind[0]}")}}')


def _licence(row: dict, get: Callable[[str], bytes]) -> str:
    compact = row["id"].replace("-", "")
    for folder, file in (("ofl", "OFL.txt"), ("apache", "LICENSE.txt"), ("ufl", "UFL.txt")):
        try:
            return get(LICENCE.format(folder=folder, id=compact, file=file)).decode("utf-8").strip()
        except (LookupError, UnicodeDecodeError):
            continue
    return f"{row['family']}: {row.get('license') or 'see source'}. {row.get('source') or ''}".strip()


def fetch(folder: Path, family: str, weights=None, styles=("normal",), *, get: Callable[[str], bytes] = download) -> dict:
    """{family, licence_id, licence, faces: [{weight, style, data, unicode_range}]}, read from disk after the first time."""
    key = slug(family)
    if not key:
        raise ValueError("Name a font family")
    if key in BUNDLED:
        name, font, licence = BUNDLED[key]
        return {"family": name, "licence_id": "OFL-1.1", "licence": (BUNDLED_ASSETS / licence).read_text(encoding="utf-8").strip(),
                "faces": [{"weight": "400", "style": "normal", "unicode_range": "", "data": (BUNDLED_ASSETS / font).read_bytes()}]}
    home = folder / key
    record = home / "family.json"
    row = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else None
    if row is None:
        meta = json.loads(get(META.format(id=key)))
        row = {"id": key, "family": meta["family"], "license": meta.get("license") or "", "source": meta.get("source") or "",
               "variable": bool(meta.get("variable")), "weights": sorted(int(w) for w in meta.get("weights") or [400]),
               "styles": meta.get("styles") or ["normal"], "subset": meta.get("defSubset") or "latin",
               "range": (meta.get("unicodeRange") or {}).get(meta.get("defSubset") or "latin", ""), "version": "latest",
               "variants": {w: {s: (v.get(s, {}).get(meta.get("defSubset") or "latin", {}).get("url") or {}).get("woff2")
                                for s in v} for w, v in (meta.get("variants") or {}).items()}}
        home.mkdir(parents=True, exist_ok=True)
        (home / "LICENCE.txt").write_text(_licence(row, get), encoding="utf-8")
        write_json_atomic(record, row)

    def stored(name, url):
        path = home / name
        if not path.is_file():
            data = get(url)
            path.write_bytes(data)
        return path.read_bytes()

    styles = [s for s in styles if s in row["styles"]] or [row["styles"][0]]
    wanted = sorted({min(row["weights"], key=lambda have, w=w: (abs(have - w), have)) for w in weights or (400, 600)})
    faces = []
    for style in styles:
        if row["variable"]:
            try:
                data = stored(f"variable-{style}.woff2", VARIABLE.format(id=key, version=row["version"], subset=row["subset"], style=style))
                faces.append({"weight": f"{row['weights'][0]} {row['weights'][-1]}", "style": style, "unicode_range": row["range"], "data": data})
                continue
            except LookupError:
                pass                                    # a variable family without a weight axis keeps its static cuts
        for weight in wanted:
            url = (row["variants"].get(str(weight)) or {}).get(style)
            if url:
                faces.append({"weight": str(weight), "style": style, "unicode_range": row["range"],
                              "data": stored(f"{weight}-{style}.woff2", url)})
    if not faces:
        raise LookupError(f"{row['family']} has no usable font file")
    return {"family": row["family"], "licence_id": row["license"], "licence": (home / "LICENCE.txt").read_text(encoding="utf-8").strip(), "faces": faces}


def requested(address: str) -> list[dict]:
    """The families, weights and styles a font service address asks for (both generations of the address)."""
    out = []
    for value in parse_qs(urlsplit(html.unescape(address)).query).get("family", []):
        for item in value.split("|"):
            name, _, axes = unquote_plus(item).partition(":")
            weights, styles = set(), {"normal"}
            if "@" in axes:
                names, _, rows = axes.partition("@")
                names = names.split(",")
                for row in rows.split(";"):
                    values = dict(zip(names, row.split(",")))
                    if values.get("ital") == "1":
                        styles.add("italic")
                    low, _, high = values.get("wght", "").partition("..")
                    weights.update(int(w) for w in ([low] if not high else [w for w in range(100, 1000, 100) if int(low) <= w <= int(high)]) if str(w).isdigit())
            else:
                for cut in axes.split(","):
                    weights.update(int(w) for w in re.findall(r"\d{3}", cut))
                    if "i" in cut.lower():
                        styles.add("italic")
            if name.strip():
                out.append({"family": name.strip(), "weights": sorted(weights) or None, "styles": sorted(styles, reverse=True)})
    return out


def _text_files(files):
    return {name: source for name, source in files.items() if isinstance(source, str) and name.endswith((".html", ".css")) and name != FILE}


def status(project: dict) -> dict:
    """What the project carries, what it still asks a font service for and which declared families nobody supplies."""
    files = project["files"]
    sheet = files.get(FILE, "")
    included = [{"family": m["family"], "licence": m["licence"], "weights": re.findall(r"font-weight:([0-9 ]+)", m[0]), "bytes": len(m[0])}
                for m in BLOCK.finditer(sheet)]
    external = []
    for name, source in _text_files(files).items():
        for address in dict.fromkeys(ADDRESS.findall(source)):
            external.append({"file": name, "address": html.unescape(address), "families": [r["family"] for r in requested(address)]})
    return {"id": project["id"], "revision": project["selected_revision"], "file": FILE if sheet else None,
            "included": included, "external": external, "self_contained": not external}


def _stack(family):
    tail = "ui-serif, Georgia, serif" if SERIFS.search(family) and "sans" not in family.lower() else (
        "ui-monospace, Consolas, monospace" if "mono" in family.lower() else "ui-sans-serif, system-ui, sans-serif")
    return f'"{family}", {tail}'


def assign(files: dict, heading: Optional[str], body: Optional[str]) -> list[dict]:
    """Point the project's own heading and body variables at the families. Returns what changed (files is edited in place)."""
    changed = []
    chosen = {role: _stack(family) for role, family in (("heading", heading), ("body", body)) if family}
    source = type_source(files) if chosen else None
    if source:
        # A catalogue sheet keeps its pair and its packaged faces together: rewrite both as the Canvas does.
        from .canvas_typefaces import FILE as TOKENS, _bundle, _families
        root, old, current = source
        values = {**current, **{f"--vt-{role}": stack for role, stack in chosen.items()}}
        new = DECLARATION.sub(lambda m: m[0][:m.start(2) - m.start()] + values[m[1]], root) + _bundle(_families(values))
        files[TOKENS] = files[TOKENS].replace(old, new, 1)
        return [{"file": TOKENS, "variable": f"--vt-{role}", "value": stack} for role, stack in chosen.items()]
    for role, names in (("heading", HEADING_TOKENS), ("body", BODY_TOKENS)):
        for token in names if role in chosen else ():
            pattern = re.compile(rf"(?<![\w-])({re.escape(token)}\s*:\s*)([^;}}]+)")
            hits = [name for name, text in _text_files(files).items() if pattern.search(text)]
            if hits:
                for name in hits:
                    files[name] = pattern.sub(lambda m: m[1] + chosen[role], files[name])
                    changed.append({"file": name, "variable": token, "value": chosen[role]})
                break
    return changed


def include(svc, id: str, expected_revision: str, families=(), *, localize=True, font_files=(), heading=None, body=None,
            lang="es", actor=None, author=None, get: Callable[[str], bytes] = download) -> dict:
    projects = svc.app_projects
    project = projects.get(id)
    if project["revision"] != expected_revision:
        raise AppError("conflict", _says(lang, "El proyecto ha cambiado. Vuelve a leerlo antes de incluir tipografías.",
                                         "The project has changed. Read it again before including typefaces."), status=409)
    files = dict(project["files"])
    wanted: dict[str, dict] = {}

    def want(family, weights=None, styles=("normal",)):
        row = wanted.setdefault(slug(family), {"family": family, "weights": set(), "styles": set()})
        row["weights"].update(weights or ())
        row["styles"].update(styles or ("normal",))

    if localize:
        for source in _text_files(files).values():
            for address in ADDRESS.findall(source):
                for row in requested(address):
                    want(row["family"], row["weights"], row["styles"])
    for item in families:
        row = {"family": item} if isinstance(item, str) else dict(item)
        want(row["family"], row.get("weights"), row.get("styles"))
    carried = {slug(m["family"]) for m in BLOCK.finditer(files.get(FILE, ""))}
    local = {slug(row["family"]) for row in font_files}
    for name in (heading, body):
        if name and slug(name) not in carried | local | set(wanted):
            want(name)
    if not wanted and not font_files and not heading and not body:
        raise AppError("invalid_arguments", _says(lang, "No hay tipografías externas que incluir. Indica families o files.",
                                                  "There are no external typefaces to include. Pass families or files."))
    folder = Path(svc.config.data_dir) / "fonts"
    packages, failed = [], []
    for row in wanted.values():
        try:
            packages.append(fetch(folder, row["family"], sorted(row["weights"]) or None, sorted(row["styles"], reverse=True), get=get))
        except LookupError:
            failed.append({"family": row["family"], "reason": _says(lang, "No está en el catálogo abierto. Pásala como fichero con files.",
                                                                    "Not in the open catalogue. Pass it as a file with files.")})
        except Exception as error:  # noqa: BLE001 - offline or a refused download: keep the rest and say which one is missing
            failed.append({"family": row["family"], "reason": str(error)[:200]})
    grouped: dict[str, dict] = {}
    for row in font_files:
        path = Path(row["path"]).expanduser()
        if not path.is_absolute() or not path.is_file() or path.stat().st_size > MAX_FONT:
            raise AppError("invalid_arguments", _says(lang, f"No puedo leer la fuente {row['path']} (ruta absoluta, hasta 1,5 MB).",
                                                      f"Cannot read the font {row['path']} (absolute path, up to 1.5 MB)."))
        entry = grouped.setdefault(slug(row["family"]), {"family": row["family"].strip(), "licence_id": row.get("licence") or "supplied file",
                                                         "licence": row.get("licence") or "", "faces": []})
        entry["faces"].append({"weight": str(row.get("weight") or 400), "style": row.get("style") or "normal", "unicode_range": "", "data": path.read_bytes()})
    packages += grouped.values()
    missing = {slug(row["family"]) for row in failed}
    if not packages and failed:
        raise AppError("unavailable", failed[0]["family"] + ": " + failed[0]["reason"], details={"failed": failed})
    sheet = files.get(FILE, "")
    for package in packages:
        family = re.sub(r"[\"\\{};|*\r\n]", "", package["family"]).strip()
        block = "".join([f"/* face: {family} | {re.sub(r'[*/|]', ' ', package['licence_id'])} */\n",
                         *(_face(family, f["data"], weight=f["weight"], style=f["style"], unicode_range=f["unicode_range"]) + "\n" for f in package["faces"]),
                         "/* end face */\n"])
        old = next((m[0] for m in BLOCK.finditer(sheet) if slug(m["family"]) == slug(family)), None)
        sheet = sheet.replace(old, block, 1) if old else sheet + block
        if package["licence"]:
            files[f"assets/fonts/{slug(family)}-licence.txt"] = package["licence"] + "\n"
    if sheet:
        files[FILE] = sheet
    for name, source in _text_files(files).items():
        if localize and not missing:
            source = IMPORTS.sub("", source) if name.endswith(".css") else IMPORTS.sub("", LINKS.sub("", source))
        if name.endswith(".html") and sheet and re.search(r"</head\s*>", source, re.I) and "/" + FILE not in source:
            at = re.search(r"[ \t]*(?:<link\b[^>]*stylesheet|<style\b|</head\s*>)", source, re.I).start()
            indent = re.match(r"[ \t]*", source[at:])[0]
            source = source[:at] + indent + LINK + "\n" + source[at:]
        files[name] = source
    assigned = assign(files, next((p["family"] for p in packages if heading and slug(p["family"]) == slug(heading)), heading),
                      next((p["family"] for p in packages if body and slug(p["family"]) == slug(body)), body))
    changes = {name: source for name, source in files.items() if project["files"].get(name) != source}
    if not changes:
        return {**status(project), "changed": False, "failed": failed}
    saved = projects.update(id, changes, expected_revision, actor=actor, author=author, lang=lang)
    return {**status(saved), "revision": saved["revision"], "changed": True, "changed_files": sorted(changes), "assigned": assigned,
            "failed": failed, "undo": saved["undo"]}

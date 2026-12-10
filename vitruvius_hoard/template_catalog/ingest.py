"""Repeatable import from pinned open HTML collections."""

from hashlib import sha256
from pathlib import Path, PurePosixPath
import json
import re
import tarfile
from urllib.request import urlopen
from zipfile import ZipFile

from ..hoard_link.atomic import write_json_atomic, write_text_atomic
from ..hoard_link.agentkit import AppError
from .catalog import HERE, VERIFIED_LICENSES, content, records
from .curated import adapt
from .markup import fingerprint, slug
from .normalize import TONE, infer_tokens, normalize
from .originals import ORIGINALS
from .render import QUALITY_MINIMUM, render

CATEGORIES = {
    "analytics-dashboard": "panel de datos, dashboard, indicadores, análisis",
    "dashboard": "panel de datos, dashboard, indicadores, administración",
    "storefront": "tienda, ecommerce, catálogo, productos",
    "product": "producto, landing, ficha, escaparate",
    "support-inbox": "chat, bandeja, soporte, mensajes",
    "pricing-page": "precios, tarifas, suscripción, comparativa",
    "pricing": "precios, tarifas, suscripción, comparativa",
    "checkout": "pago, formulario, pedido, compras",
    "sign-in": "inicio de sesión, acceso, cuenta, formulario",
    "portfolio": "portfolio, proyectos, diseño, galería",
    "saas-landing-page": "landing, producto, lanzamiento, presentación",
    "developer-tool": "herramienta, escritorio, utilidades, código",
    "blog": "blog, revista, editorial, artículos",
    "headers": "cabecera, navegación, menú, header",
    "footers": "pie, navegación, enlaces, footer",
    "heroes": "portada, presentación, hero, landing",
    "forms": "formulario, campos, registro, controls",
    "cards": "tarjetas, catálogo, perfil, cards",
    "tables": "tabla, administración, datos, table",
    "stats": "estadísticas, datos, indicadores, dashboard",
    "testimonials": "testimonios, reseñas, citas, clientes",
    "ecommerce": "tienda, cesta, productos, ventas",
    "calendar": "calendario, agenda, cita, fechas",
}
SPANISH_GROUPS = {
    "accordions": "acordeones", "alerts": "avisos", "announcements": "anuncios",
    "app-shells": "estructura de aplicaci?n", "avatars": "avatares", "badges": "etiquetas",
    "banners": "banners", "blog-cards": "tarjetas de art?culos", "breadcrumbs": "ruta de navegaci?n",
    "button-groups": "grupos de botones", "buttons": "botones", "carts": "cesta",
    "carousels": "carruseles", "charts": "gr?ficas", "checkboxes": "casillas",
    "code-blocks": "bloques de c?digo", "contact-forms": "formularios de contacto",
    "ctas": "llamadas a la acci?n", "details-list": "listas de detalles", "dividers": "separadores",
    "dropdown": "men?s desplegables", "dropdowns": "men?s desplegables",
    "empty-states": "estados vac?os", "faqs": "preguntas frecuentes", "feature-grids": "funciones destacadas",
    "file-uploaders": "carga de archivos", "filters": "filtros", "form-layouts": "formularios",
    "grids": "cuadr?culas", "inputs": "campos", "loaders": "indicadores de carga",
    "logo-clouds": "galer?a de marcas", "media": "multimedia", "modals": "ventanas modales",
    "newsletter-signup": "suscripci?n a bolet?n", "page-headers": "cabeceras de p?gina",
    "pagination": "paginaci?n", "product-cards": "tarjetas de producto",
    "product-collections": "colecciones de productos", "progress-bars": "barras de progreso",
    "radio-groups": "selecci?n exclusiva", "sections": "secciones de portada",
    "selects": "selectores", "side-menu": "men? lateral", "skip-links": "enlaces de salto",
    "steps": "secuencias de pasos", "tabs": "pesta?as", "team-sections": "equipo",
    "timelines": "cronolog?as", "toasts": "notificaciones", "toggles": "interruptores",
    "vertical-menu": "men? vertical",
}
BOOTSTRAP_BLOCKS = {"badges", "breadcrumbs", "buttons", "dropdowns", "features", "footers", "grid", "headers", "heroes",
                    "jumbotrons", "list-groups", "modals", "navbars", "offcanvas", "sidebars"}
BOOTSTRAP_APPS = {"dashboard", "checkout", "sign-in"}


def downloaded(cache, filename, url, expected):
    path = cache / filename
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        with urlopen(url, timeout=60) as response:
            data = response.read(64 * 1024 * 1024 + 1)
        if sha256(data).hexdigest() != expected.lower():
            raise ValueError(f"Archivo distinto del registrado: {filename}")
        path.write_bytes(data)
    if sha256(path.read_bytes()).hexdigest() != expected.lower():
        raise ValueError(f"Archivo distinto del registrado: {filename}")
    return path


def collection(cache, source, extras):
    archive = downloaded(cache, source["archive"], source["download"], source["sha256"])
    with ZipFile(archive) as bundle:
        prefix = bundle.namelist()[0].split("/")[0] + "/"
        members = {entry[len(prefix):] for entry in bundle.namelist() if entry.startswith(prefix)}

        def read(name):
            if name in members and name.endswith((".css", ".js", ".html", ".md")):
                return bundle.read(prefix + name).decode("utf-8-sig")
            return None

        def dependency(name):
            return downloaded(cache, name, *extras[name])

        def npm(name, member):
            with tarfile.open(dependency(name), "r:gz") as package:
                return package.extractfile("package/" + member).read().decode("utf-8")

        framework = source["id"]
        dependencies = {}
        default_css = None
        if framework == "hyperui":
            license_text = bundle.read(prefix + "LICENSE").decode()
            dependencies["/component.css"] = read("public/component.css")
            default_css = "/component.css"
            paths = [name for name in members if re.fullmatch(r"public/examples/[\w-]+/[\w-]+/\d+\.html", name)]
        elif framework == "bootstrap":
            license_text = dependency("bootstrap-LICENSE").read_text(encoding="utf-8")
            license_text += "\n\nContenido documental: CC BY 3.0\n\n" + dependency("bootstrap-DOCS-LICENSE").read_text(encoding="utf-8")
            chart = "chart-4.3.2.tgz"
            dependencies["https://cdn.jsdelivr.net/npm/chart.js@4.3.2/dist/chart.umd.js"] = npm(chart, "dist/chart.umd.js")
            license_text += "\n\nChart.js (MIT, 4.3.2)\n\n" + npm(chart, "LICENSE.md")
            paths = [name for name in members if re.fullmatch(r"[\w-]+/index.html", name) and not name.endswith("-rtl/index.html")]
        else:
            license_text = read("LICENSE.md")
            for version, package in (("2", "2.1.1"), ("1", "1.5.13")):
                for edition in ("pico", "pico.classless", "pico.conditional"):
                    css = f"css/{edition}.min.css"
                    try:
                        body = npm(f"pico-{package}.tgz", css)
                    except KeyError:
                        continue
                    for pin in (version, package):
                        dependencies[f"https://cdn.jsdelivr.net/npm/@picocss/pico@{pin}/{css}"] = body
            paths = [name for name in members if re.fullmatch(r"v[12]-[\w-]+/index.html", name)]
        for path in sorted(paths):
            yield path, read(path), read, dependencies, license_text, default_css


def metadata(source, path):
    collection_id = source["id"]
    posix = PurePosixPath(path)
    group = posix.parent.name
    sample = posix.stem
    family = posix.parent.parent.name
    kind = "block"
    if collection_id == "hyperui" and family == "templates":
        kind = "application" if group in {"analytics-dashboard", "support-inbox", "storefront", "developer-tool"} else "page"
    elif collection_id == "bootstrap":
        kind = "application" if group in BOOTSTRAP_APPS else "block" if group in BOOTSTRAP_BLOCKS else "page"
    elif collection_id == "pico":
        kind = "application" if "sign-in" in group else "page"
    label = group.replace("-", " ")
    id = slug("-".join((collection_id, family if collection_id == "hyperui" else "", group, sample)))
    category, *tags = CATEGORIES.get(group, SPANISH_GROUPS.get(group, label)).split(", ")
    collection_label = category[:1].upper() + category[1:]
    description = {"block": "Bloque de interfaz", "page": "Página de ejemplo",
                   "application": "Aplicación de ejemplo"}[kind] + f" de {collection_label.lower()}."
    provenance = {
        "origin": source["title"], "author": source["author"], "license": source["license"], "url": source["url"],
        "version": source["version"], "path": path,
        "license_status": "verified" if source["license"] in VERIFIED_LICENSES else "pending",
    }
    if collection_id == "bootstrap" and group == "dashboard":
        collection_label = "Operaciones semanales"
        description = "Panel de almac?n con una serie semanal y una tabla de ?rdenes ficticias."
        tags.extend(["almac?n", "operaciones", "gr?fica", "inventario"])
    if "content_license" in source:
        provenance["content_license"] = source["content_license"]
    if collection_id in {"hyperui", "pico"}:
        provenance["file_url"] = f'{source["url"]}/blob/{source["version"]}/{path}'
    return dict(id=id, name=collection_label + (f" · {sample}" if sample.isdigit() else ""), framework={
        "hyperui": "tailwind", "bootstrap": "bootstrap", "pico": "pico"}[collection_id],
        kind=kind, category=category, tone=TONE.get(family, "sobrio"), density="compacta" if family == "application" else "media",
        mode="light", tags=list(dict.fromkeys(filter(None, [label, *tags, collection_id, family]))),
        description=description, origin="imported", provenance=provenance)


def save(root, record, source, assets):
    directory = root / "entries" / record["id"]
    directory.mkdir(parents=True, exist_ok=True)
    if source is not None:
        record["assets"] = {}
        (root / "blobs").mkdir(parents=True, exist_ok=True)
        for path, text in assets.items():
            digest = sha256(text.encode("utf-8")).hexdigest()
            target = root / "blobs" / digest
            if not target.is_file():
                write_text_atomic(target, text)
            record["assets"][path] = digest
        content_key = sha256(json.dumps(source, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        write_json_atomic(directory / (content_key + ".json"), source)
        record["source_key"] = content_key
    write_json_atomic(directory / "record.json", record)


def ingested(root, browser, cache, source_ids, *, minimum=QUALITY_MINIMUM, maximum=None, rebuild=False, progress=None):
    registry = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    installed = {row["id"]: row for row in records(root)}
    seen = {row["fingerprint"]: id for id, row in installed.items() if row.get("fingerprint")}
    report = []
    for source in registry["sources"]:
        if source["id"] not in source_ids:
            continue
        candidates = collection(cache, source, registry["assets"])
        for index, (path, html, read, dependencies, license_text, default_css) in enumerate(candidates):
            if maximum is not None and index >= maximum:
                break
            row = metadata(source, path)
            if re.search(r"""data-(?:bs-)?theme=["']dark["']""", html):
                row["mode"] = "dark"
            id = row["id"]
            cached = installed.get(id, {})
            if row["provenance"]["license_status"] != "verified":
                save(root, row, None, {})
                report.append({"id": id, "status": "license_pending"})
                continue
            if (not rebuild and cached.get("provenance") == row["provenance"] and cached.get("score_min") == minimum
                    and cached.get("import_format") == 1
                    and (root / "thumbnails" / (cached["thumbnail_key"] + ".webp")).is_file()):
                if any(cached.get(key) != value for key, value in row.items()):
                    save(root, {**cached, **row}, None, {})
                report.append({"id": id, "status": "retained", "score": cached["quality"]["score"]})
                continue
            try:
                adapted = adapt(source["id"], path, html)
                files, assets = normalize(adapted, row, path, read, dependencies,
                                          default_css=default_css if "/component.css" not in html else None)
                signature = fingerprint(files["pages/index.html"])
                if signature in seen and seen[signature] != id:
                    report.append({"id": id, "status": "duplicate", "of": seen[signature]})
                    continue
                extracted = infer_tokens(files["pages/index.html"], assets)
                thumbnail, quality = render(browser, root, {**files, **assets}, inspect=True)
                unusable = {"quality/script-error", "quality/broken-image", "layout.horizontal-overflow",
                            "layout.sideways-scroll"}
                if quality["score"] < minimum or any(f["check_id"] in unusable for f in quality["findings"]):
                    report.append({"id": id, "status": "lint_rejected", "score": quality["score"],
                                   "findings": quality["findings"]})
                    continue
                notice = (f'{row["provenance"]["origin"]} · {row["provenance"]["author"]}\n'
                          f'{row["provenance"]["url"]} · {row["provenance"]["version"]}\n{path}\n\n'
                          'Adaptación: fuentes locales, contenido de muestra, identificadores de lienzo y variantes de estilo.\n')
                files.update(LICENSE=license_text, **{"ATTRIBUTION.txt": notice})
                row.update(fingerprint=signature, quality=quality, thumbnail_key=thumbnail.stem,
                           tokens=extracted, accent_families=extracted["accent_families"],
                           score_min=minimum, import_format=1)
                save(root, row, files, assets)
                seen[signature] = id
                report.append({"id": id, "status": "imported", "score": quality["score"]})
            except (ValueError, OSError, AppError) as error:
                report.append({"id": id, "status": "invalid", "error": str(error)})
            finally:
                if progress and report:
                    progress(report[-1])
    return report


def render_originals(root, browser):
    report = []
    for id, (source, _, _) in ORIGINALS.items():
        row = dict(source)
        path, quality = render(browser, root, content(root, row, "original"), inspect=True)
        row.update(quality=quality, thumbnail_key=path.stem)
        save(root, row, None, {})
        report.append({"id": id, "status": "original", "score": quality["score"]})
    return report

"""Repeatable import from pinned open HTML collections."""

from contextlib import nullcontext
from hashlib import file_digest, sha256
from pathlib import Path, PurePosixPath
import json
import re
import tarfile
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

from ..hoard_link.atomic import write_json_atomic, write_text_atomic
from ..hoard_link.agentkit import AppError
from . import bootstrap_kit, editorial_starters, open_curation, open_sites, reference_patterns
from .catalog import HERE, VERIFIED_LICENSES, content, document, record_path, records
from .curated import adapt
from .curated_more import adapt_more
from .content_signals import describe_markup
from .dedup import Duplicates, bundle_shape, scripts_digest
from .markup import slug
from .multisite import normalize_site
from .normalize import TONE, infer_tokens, normalize
from .originals import ORIGINALS
from .site_curation import adapt_site
from .render import QUALITY_MINIMUM, render, thumbnail_path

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
    "app-shells": "estructura de aplicación", "avatars": "avatares", "badges": "etiquetas",
    "banners": "banners", "blog-cards": "tarjetas de artículos", "breadcrumbs": "ruta de navegación",
    "button-groups": "grupos de botones", "buttons": "botones", "carts": "cesta",
    "carousels": "carruseles", "charts": "gráficas", "checkboxes": "casillas",
    "code-blocks": "bloques de código", "contact-forms": "formularios de contacto",
    "ctas": "llamadas a la acción", "details-list": "listas de detalles", "dividers": "separadores",
    "dropdown": "menús desplegables", "dropdowns": "menús desplegables",
    "empty-states": "estados vacíos", "faqs": "preguntas frecuentes", "feature-grids": "funciones destacadas",
    "file-uploaders": "carga de archivos", "filters": "filtros", "form-layouts": "formularios",
    "grids": "cuadrículas", "inputs": "campos", "loaders": "indicadores de carga",
    "logo-clouds": "galería de marcas", "media": "multimedia", "modals": "ventanas modales",
    "newsletter-signup": "suscripción a boletín", "page-headers": "cabeceras de página",
    "pagination": "paginación", "product-cards": "tarjetas de producto",
    "product-collections": "colecciones de productos", "progress-bars": "barras de progreso",
    "radio-groups": "selección exclusiva", "sections": "secciones de portada",
    "selects": "selectores", "side-menu": "menú lateral", "skip-links": "enlaces de salto",
    "steps": "secuencias de pasos", "tabs": "pestañas", "team-sections": "equipo",
    "timelines": "cronologías", "toasts": "notificaciones", "toggles": "interruptores",
    "vertical-menu": "menú vertical",
}
BOOTSTRAP_BLOCKS = {"badges", "breadcrumbs", "buttons", "dropdowns", "features", "footers", "grid", "headers", "heroes",
                    "jumbotrons", "list-groups", "modals", "navbars", "offcanvas", "sidebars"}
BOOTSTRAP_APPS = {"dashboard", "checkout", "sign-in"}


def source_ids():
    registry = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    return [source["id"] for source in registry["sources"]]


def downloaded(cache, filename, url, expected):
    path = cache / filename
    expected = expected.lower()
    if path.exists():
        with path.open("rb") as cached:
            if file_digest(cached, "sha256").hexdigest() != expected:
                raise ValueError(f"Archivo distinto del registrado: {filename}")
        return path

    cache.mkdir(parents=True, exist_ok=True)
    scratch = NamedTemporaryFile(dir=cache, prefix=f".{path.name}.", suffix=".part", delete=False)
    partial = Path(scratch.name)
    digest = sha256()
    try:
        try:
            with scratch as output, urlopen(url, timeout=60) as response:
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    output.write(chunk)
                    digest.update(chunk)
        except OSError as error:
            raise OSError(f"No se pudo descargar {filename}: {error}") from error
        if digest.hexdigest() != expected:
            raise ValueError(f"Archivo distinto del registrado: {filename}")
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    return path


def collection(cache, source, extras):
    references = source.get("reference_files", {})
    archive = None if references else downloaded(cache, source["archive"], source["download"], source["sha256"])
    with (ZipFile(archive) if archive else nullcontext()) as bundle:
        prefix = bundle.namelist()[0].split("/")[0] + "/" if bundle and source.get("archive_root") != "flat" else ""
        members = {entry[len(prefix):] for entry in bundle.namelist() if entry.startswith(prefix)} if bundle else set()

        def dependency(name):
            return downloaded(cache, name, *extras[name])

        def read(name):
            if name in references:
                return dependency(references[name]).read_text(encoding="utf-8-sig")
            if name in members and name.endswith((".css", ".js", ".html", ".md", ".svg", ".twig", ".njk", ".ts", ".scss", ".handlebars")):
                return bundle.read(prefix + name).decode("utf-8-sig")
            return None

        def npm(name, member):
            with tarfile.open(dependency(name), "r:gz") as package:
                return package.extractfile("package/" + member).read().decode("utf-8")

        framework = source.get("adapter", source["id"])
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
        elif framework == "html5up":
            license_text = bundle.read(prefix + source["license_path"]).decode("utf-8")
            paths = ["index.html"]
        elif framework in {"freeframe", "landing-atlas"}:
            license_text = bundle.read(prefix + source["license_path"]).decode("utf-8")
            if framework == "freeframe":
                paths = [f"{folder}/index.html" for folder in open_sites.FREEFRAME]
            else:
                paths = [f"designs/{folder}/index.html" for folder in open_sites.ATLAS]
        elif framework == "reference-patterns":
            id = source["id"]
            license_path = source["license_path"]
            license_text = read(license_path) if references else bundle.read(prefix + license_path).decode("utf-8")
            stylesheet = reference_patterns.STYLESHEET[id]
            compiled = source.get("compiled_stylesheet")
            if compiled:
                upstream_css = npm(*compiled)
                css = reference_patterns.css_only(upstream_css, source.get("standalone_css", False))
                if source["license"] == "Apache-2.0" and css != upstream_css:
                    css = "/* Modified for standalone previews: font rules and external resource references were removed. */\n" + css
            elif id in reference_patterns.AUTHORED_STYLES:
                css = reference_patterns.AUTHORED_STYLES[id]
            else:
                sheets = source.get("stylesheet_paths", [stylesheet])
                parts = [read(name) for name in sheets]
                if not all(parts):
                    raise ValueError(f"No se encontró la hoja de estilo {stylesheet}.")
                css = "\n".join(parts)
            runtime = source.get("compiled_script")
            if runtime:
                dependencies[PurePosixPath(runtime[1]).name] = npm(*runtime)
            if filename := source.get("compiled_license"):
                for archive in dict.fromkeys(entry[0] for entry in (compiled, runtime) if entry):
                    notice = npm(archive, filename)
                    if notice.strip() != license_text.strip():
                        license_text += "\n\n" + notice
            for notice in source.get("dependency_notices", []):
                license_text += "\n\n" + dependency(notice).read_text(encoding="utf-8")
            if not css:
                raise ValueError(f"No se encontró la hoja de estilo {stylesheet}.")
            dependencies[stylesheet] = css
            paths = [reference_patterns.example_path(key) for key in reference_patterns.PATTERNS[id]]
        elif framework == "linked-sites":
            license_text = bundle.read(prefix + source["license_path"]).decode("utf-8")
            region = "plain" if source["id"] == "pagehaus" else "templates"
            excluded = {"email-templates", "error-pages", "coming-soon", "real-estate"}
            paths = [name for name in members if re.fullmatch(region + r"/[\w-]+/index\.html", name)
                     and PurePosixPath(name).parent.name not in excluded]
        elif framework == "bulma":
            license_text = bundle.read(prefix + source["license_path"]).decode("utf-8")
            for version in ("1.0.2", "1.0.4"):
                artifact = f"bulma-{version}.tgz"
                dependencies[f"https://unpkg.com/bulma@{version}/css/bulma.min.css"] = npm(artifact, "css/bulma.min.css")
                license_text += f"\n\nBulma {version} (MIT)\n\n" + npm(artifact, "LICENSE")
            paths = [name for name in members if re.fullmatch(r"templates/[\w\[\]-]+\.html", name)
                     and name != "templates/index.html"]
        elif framework == "bootstrap-kit":
            license_text = bundle.read(prefix + source["license_path"]).decode("utf-8")
            for package in ("bootstrap-6.0.0-alpha.2", "floating-dom-1.8.0", "vanilla-calendar-3.4.0"):
                license_text += f"\n\n{package}\n\n" + npm(package + ".tgz", "LICENSE")
            bootstrap = "bootstrap-6.0.0-alpha.2.tgz"
            dependencies["bootstrap-kit-module"] = npm(bootstrap, "dist/js/bootstrap.bundle.min.js")
            dependencies["../assets/vendor/bootstrap6/css/bootstrap.min.css"] = npm(bootstrap, "dist/css/bootstrap.min.css")
            paths = [name for name in members if re.fullmatch(r"bs6-[\w-]+/[0-9]{2}-[\w-]+/index.html", name)
                     and bootstrap_kit.example(name)]
        elif framework in {"startbootstrap", "startbootstrap-editorial"}:
            license_text = bundle.read(prefix + source["license_path"]).decode("utf-8")
            bootstrap = "bootstrap-5.2.3.tgz"
            dependencies["https://cdn.jsdelivr.net/npm/bootstrap@5.2.3/dist/js/bootstrap.bundle.min.js"] = npm(
                bootstrap, "dist/js/bootstrap.bundle.min.js")
            license_text += "\n\nBootstrap 5.2.3 (MIT)\n\n" + npm(bootstrap, "LICENSE")
            if source["id"] == "start-admin":
                chart = "chart-2.8.0.tgz"
                grid = "datatables-7.1.2.tgz"
                dependencies["https://cdnjs.cloudflare.com/ajax/libs/Chart.js/2.8.0/Chart.min.js"] = npm(chart, "dist/Chart.min.js")
                dependencies["https://cdn.jsdelivr.net/npm/simple-datatables@7.1.2/dist/style.min.css"] = npm(grid, "dist/style.css")
                dependencies["https://cdn.jsdelivr.net/npm/simple-datatables@7.1.2/dist/umd/simple-datatables.min.js"] = npm(
                    grid, "dist/umd/simple-datatables.js")
                license_text += "\n\nChart.js 2.8.0 (MIT)\n\n" + npm(chart, "LICENSE.md")
                license_text += "\n\nSimple DataTables 7.1.2 (MIT)\n\n" + npm(grid, "LICENSE")
            paths = (["dist/index.html"] if framework == "startbootstrap-editorial" else
                     [name for name in members if re.fullmatch(r"dist/[\w-]+\.html", name)])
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
            linked_pages = []
            if framework == "reference-patterns":
                linked_pages = [path]
            elif framework == "freeframe":
                linked_pages = open_sites.site_variants(path)
            elif framework == "landing-atlas":
                linked_pages = [path]
            elif framework == "bootstrap-kit":
                linked_pages = [path]
            elif framework == "startbootstrap-editorial":
                linked_pages = [path]
                if source["id"] == "start-clean-blog":
                    linked_pages += [f"dist/{page}.html" for page in ("about", "contact", "post")]
            elif framework == "html5up":
                linked_pages = [path, *(["generic.html"] if source["id"] == "html5-editorial" else [])]
            elif framework == "linked-sites":
                parent = str(PurePosixPath(path).parent)
                pattern = re.compile(re.escape(parent) + r"/(?:[a-z0-9-]+/)*[a-z0-9-]+\.html")
                linked_pages = [path, *sorted(
                    candidate for candidate in members if candidate != path and pattern.fullmatch(candidate)
                    and not candidate.endswith(("/404.html", "/thanks.html"))
                    and re.search(r"<body\b", read(candidate) or "", re.I)
                )]
            yield path, read(path), read, dependencies, license_text, default_css, linked_pages


def metadata(source, path):
    collection_id = source["id"]
    posix = PurePosixPath(path)
    group = posix.parent.name
    sample = posix.stem
    adapter = source.get("adapter", collection_id)
    if adapter == "bulma":
        group = slug(sample)
    elif adapter == "startbootstrap-editorial":
        group = "perfil" if collection_id == "start-resume" else "blog"
    elif adapter == "startbootstrap":
        group = {"start-shop": "storefront", "start-sidebar": "app-shells", "start-blog": "blog"}.get(
            collection_id, "dashboard" if sample == "index" else sample)
    family = posix.parent.parent.name
    kind = "block"
    if collection_id == "hyperui" and family == "templates":
        kind = "application" if group in {"analytics-dashboard", "support-inbox", "storefront", "developer-tool"} else "page"
    elif collection_id == "bootstrap":
        kind = "application" if group in BOOTSTRAP_APPS else "block" if group in BOOTSTRAP_BLOCKS else "page"
    elif collection_id == "pico":
        kind = "application" if "sign-in" in group else "page"
    elif adapter in {"linked-sites", "html5up", "startbootstrap-editorial"}:
        kind = "page"
    elif adapter in {"freeframe", "landing-atlas"}:
        kind = "page" if adapter == "landing-atlas" else open_sites.FREEFRAME[group][2]
    elif adapter == "bulma":
        kind = "application" if group in {"admin", "inbox", "forum", "kanban", "kanban-search", "login",
                                          "loginpage", "newloginpage", "register", "search", "app-page"} else "page"
    elif adapter == "startbootstrap":
        kind = "application" if collection_id != "start-blog" and sample not in {"401", "404", "500"} else "page"
    label = group.replace("-", " ")
    id = slug("-".join((collection_id, family if collection_id == "hyperui" else "", group, sample)))
    category, *tags = CATEGORIES.get(group, SPANISH_GROUPS.get(group, label)).split(", ")
    if adapter in {"bulma", "startbootstrap"}:
        category, *extra_tags = {
            "dashboard": "panel de operaciones, gráficos, analítica, indicadores",
            "admin": "panel de operaciones, datos, administración, métricas",
            "app-shells": "estructura de aplicación, navegación lateral, menú",
            "app-page": "ficha de aplicación, producto, descarga, tienda",
            "blog-tailsaw": "blog, revista, portada editorial, artículos",
            "blogpost-tailsaw": "artículo, crónica, lectura, blog",
            "contact": "contacto, mensaje, formulario, consulta",
            "documentation": "documentación, manual, código, guía",
            "hero": "portada, landing, presentación, producto",
            "kanban-search": "kanban, tareas, tarjetas, tablero",
            "login": "inicio de sesión, acceso, cuenta",
            "loginpage": "inicio de sesión, acceso, cuenta",
            "newloginpage": "inicio de sesión, acceso, cuenta",
            "neumorphic-login": "inicio de sesión, acceso, cuenta",
            "register": "registro, alta, cuenta, formulario",
            "password": "recuperación de acceso, contraseña, cuenta",
            "401": "página de acceso restringido, estado, error",
            "404": "página no encontrada, estado, error",
            "500": "página de error, estado, servidor",
            "tables": "tabla de administración, inventario, registros",
        }.get(group, category).split(", ")
        tags.extend(extra_tags)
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
        description = "Panel de almacén con una serie semanal y una tabla de órdenes ficticias."
        tags.extend(["almacén", "operaciones", "gráfica", "inventario"])
        provenance["adaptation_version"] = "dashboard-es-1"
    curated = {
        ("start-shop", "index"): ("Almacén de papel", "Escaparate con productos, precios y cesta de ejemplo."),
        ("start-sidebar", "index"): ("Archivo del taller", "Aplicación con menú lateral plegable y dos secciones enlazadas."),
        ("start-blog", "index"): ("Notas de imprenta", "Portada editorial con artículo principal y un archivo de notas."),
        ("bulma-templates", "kanban"): ("Tablero de montaje", "Tablero de tres estados con tarjetas que se pueden mover."),
        ("bulma-templates", "documentation"): ("Manual del inventario", "Manual de almacén con navegación por operaciones y ejemplos."),
        ("bulma-templates", "contact"): ("Consulta de taller", "Página de contacto con correo, consulta y validación local."),
        ("start-admin", "login"): ("Acceso al espacio", "Formulario compacto de inicio de sesión con validación local."),
        ("start-admin", "password"): ("Recuperación de acceso", "Formulario de solicitud con validación del correo."),
        ("start-admin", "register"): ("Registro de cuenta", "Formulario de alta con campos de contacto y contraseña."),
    }.get((collection_id, sample))
    if curated:
        collection_label, description = curated
        if adapter == "bulma":
            provenance["adaptation"] = "curated"
    if adapter == "linked-sites":
        category, collection_label, description, *keywords = {
            ("pagehaus", "business"): ("restaurante", "Comedor de barrio", "Sitio de un negocio gastronómico con carta y contacto.", "cocina", "menú", "platos", "restaurante"),
            ("pagehaus", "event"): ("evento", "Encuentro local", "Sitio de un encuentro con información para asistentes.", "agenda", "programa", "evento", "inscripción"),
            ("pagehaus", "portfolio"): ("portfolio", "Muestra de trabajos", "Portfolio con proyectos, perfil y página de contacto.", "portfolio", "proyectos", "contacto"),
            ("pagehaus", "personal"): ("perfil", "Sitio personal", "Portada personal con un cuaderno de notas.", "perfil", "notas", "blog"),
            ("pagehaus", "blog"): ("blog", "Diario de huerto", "Blog con artículos, archivo y etiquetas temáticas.", "blog", "artículos", "recetas", "archivo"),
            ("novpix", "business"): ("sitio empresarial", "Planificación para talleres", "Sitio de empresa con servicios, presentación y contacto.", "empresa", "servicios", "negocio", "contacto"),
            ("novpix", "agency"): ("estudio creativo", "Agencia de diseño", "Sitio de un estudio con proyectos y contacto.", "agencia", "proyectos", "servicios"),
            ("novpix", "photography"): ("portfolio", "Estudio de fotografía", "Portfolio fotográfico con galerías y consulta de disponibilidad.", "fotografía", "galería", "reserva"),
            ("novpix", "personal-blog"): ("blog", "Cuadernos de taller", "Sitio editorial con portada, artículo y página de presentación.", "revista", "blog", "artículo"),
            ("novpix", "event-conference"): ("evento", "Congreso", "Página de conferencia con ponencias, horario y datos de inscripción.", "ponencias", "programa", "congreso", "evento"),
            ("novpix", "restaurant"): ("restaurante", "Cocina del olivar", "Portada gastronómica con carta en su propia página.", "carta", "menú", "platos", "restaurante"),
        }.get((collection_id, group), (category, collection_label, description))
        tags.extend(keywords)
    if adapter == "html5up":
        collection_label, category, description, *keywords = {
            "html5-miniport": ("Diseño de exposiciones", "portfolio", "Muestra de proyectos de diseño con formulario de contacto.", "portfolio", "proyectos", "contacto"),
            "html5-read-only": ("Archivo de proyectos", "perfil", "Perfil profesional con navegación lateral y trabajos seleccionados.", "perfil", "lateral", "trayectoria"),
            "html5-editorial": ("Revista del archivo", "blog", "Portada editorial con artículo y navegación en dos páginas.", "revista", "blog", "artículo"),
        }[collection_id]
        tags.extend(keywords)
    if adapter == "startbootstrap-editorial":
        collection_label, description, *keywords = {
            "start-resume": ("Cuaderno profesional", "Perfil profesional con navegación lateral, experiencia y formación.",
                             "perfil", "currículum", "experiencia", "navegación lateral", "formación"),
            "start-clean-blog": ("Cuaderno de tintas", "Revista de taller con portada, artículo, presentación y contacto.",
                                 "blog", "editorial", "artículo", "contacto"),
        }[collection_id]
        tags.extend(keywords)
    if adapter == "bootstrap-kit":
        pack = posix.parent.parent.name
        section = group.partition("-")[2]
        id = slug(f"{collection_id}-{pack.removeprefix('bs6-')}-{section}")
        candidate = bootstrap_kit.KIT_EXAMPLES.get(pack, {}).get(section)
        if not candidate:
            raise ValueError("Bloque desconocido del kit.")
        collection_label = candidate
        category, *tags = bootstrap_kit.EXAMPLE_GROUPS[pack]
        tags.extend([candidate, section])
        description = f"{candidate} en un bloque editable de {category}."
    if adapter == "freeframe":
        collection_label, category, _, description, _, keywords = open_sites.FREEFRAME[group]
        tags.extend(keywords.split(", "))
    elif adapter == "landing-atlas":
        collection_label, category, description, keywords = open_sites.ATLAS[group]
        tags.extend(keywords.split(", "))
    elif adapter == "reference-patterns":
        pattern = reference_patterns.example(collection_id, path)
        id = f"{collection_id}-{group}"
        collection_label, category, description = pattern.name, pattern.category, pattern.description
        kind = pattern.kind
        provenance["path"] = pattern.upstream
        if pattern.revision:
            provenance["adaptation_version"] = pattern.revision
        tags.extend([category, collection_label])
    if "content_license" in source:
        provenance["content_license"] = source["content_license"]
    if adapter == "reference-patterns" or re.fullmatch(r"[a-f0-9]{40}", source["version"]):
        provenance["file_url"] = f'{source["url"]}/blob/{source["version"]}/{provenance["path"]}'
    custom_theme = (adapter == "freeframe" and group in open_curation.GROUPS or
                    adapter == "landing-atlas" and group in open_curation.ATLAS_PIECES)
    return dict(id=id, name=collection_label + (f" · {sample}" if sample.isdigit() else ""), framework="plain" if custom_theme else {
        "hyperui": "tailwind", "bootstrap": "bootstrap", "pico": "pico",
        "bulma": "bulma", "startbootstrap": "bootstrap", "startbootstrap-editorial": "bootstrap",
        "linked-sites": "plain", "html5up": "plain", "bootstrap-kit": "bootstrap-kit",
        "freeframe": "tailwind", "landing-atlas": "plain", "reference-patterns": collection_id}[adapter],
        kind=kind, category=category, tone=TONE.get(family, "sobrio"), density="compacta" if family == "application" else "media",
        mode="dark" if adapter == "landing-atlas" and group in open_sites.ATLAS_DARK else "light",
        tags=list(dict.fromkeys(filter(None, [label, *tags, collection_id, family]))),
        description=description, origin="imported", provenance=provenance,
        **({"style_modes": ["light", "dark"]} if (
            custom_theme or adapter == "bulma" and curated or adapter in {"html5up", "bootstrap-kit", "reference-patterns"}
            or collection_id == "novpix" and group in {"business", "restaurant", "personal-blog", "event-conference"}
        ) else {}))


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


def rendered_entry_exists(root, cached):
    source_key = cached.get("source_key")
    if not source_key or not (record_path(root, cached["id"]).parent / (source_key + ".json")).is_file():
        return False
    fields = ("thumbnail_key", "thumbnail_mobile_key") if cached.get("pages") else ("thumbnail_key",)
    return all((root / "thumbnails" / (item.get(field, "") + ".webp")).is_file()
               for item in (cached.get("pages") or [cached]) for field in fields)


def available_candidates(cache, source, extras, publish):
    try:
        yield from collection(cache, source, extras)
    except (BadZipFile, tarfile.TarError, OSError, ValueError, KeyError) as error:
        publish({"source": source["id"], "status": "source_failed", "error": str(error)})


def ingested(root, browser, cache, source_ids, *, minimum=QUALITY_MINIMUM, maximum=None, rebuild=False, progress=None):
    registry = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    installed = {row["id"]: row for row in records(root)}
    seen = Duplicates(root, installed)
    report = []

    def publish(row):
        report.append(row)
        if progress:
            progress(row)

    for source in registry["sources"]:
        if source["id"] not in source_ids:
            continue
        candidates = available_candidates(cache, source, registry["assets"], publish)
        for index, (path, html, read, dependencies, license_text, default_css, linked_pages) in enumerate(candidates):
            if maximum is not None and index >= maximum:
                break
            row = metadata(source, path)
            if not (linked_pages and row.get("style_modes")) and re.search(r"""data-(?:bs-)?theme=["']dark["']""", html or ""):
                row["mode"] = "dark"
            id = row["id"]
            cached = installed.get(id, {})
            if row["provenance"]["license_status"] != "verified":
                save(root, row, None, {})
                publish({"id": id, "status": "license_pending"})
                continue
            if (not rebuild and cached.get("provenance") == row["provenance"] and cached.get("score_min") == minimum
                    and cached.get("import_format") in ({3} if linked_pages else {1, 2, 3})
                    and rendered_entry_exists(root, cached)):
                if any(cached.get(key) != value for key, value in row.items()):
                    save(root, {**cached, **row}, None, {})
                publish({"id": id, "status": "retained", "score": cached["quality"]["score"]})
                continue
            try:
                if linked_pages:
                    adapter = source.get("adapter")
                    def adapt_linked(file, raw):
                        if adapter == "bootstrap-kit":
                            return bootstrap_kit.adapt_example(file, raw)
                        if adapter == "startbootstrap-editorial":
                            return (editorial_starters.profile(raw) if source["id"] == "start-resume" else
                                    editorial_starters.journal(raw, file))
                        if adapter in {"freeframe", "landing-atlas"}:
                            curated_site = (open_curation.freeframe(file, raw) if adapter == "freeframe" else
                                            open_curation.atlas(file, raw, row["name"], row["description"]))
                            if curated_site:
                                return curated_site
                            return open_sites.refine(raw, row["name"] if file == path else None)
                        if adapter == "reference-patterns":
                            id = source["id"]
                            return reference_patterns.build(id, reference_patterns.example(id, file), read)
                        return adapt_site(source["id"], file, raw)

                    files, assets, pages = normalize_site(
                        linked_pages, row, read, dependencies, adapt=adapt_linked,
                        allow_vectors=adapter in {"freeframe", "landing-atlas"})
                    if adapter == "bootstrap-kit":
                        assets.update(bootstrap_kit.module_assets(path, read, dependencies))
                        files["layout.html"] = files["layout.html"].replace(
                            "</body>", '<script type="module" src="/assets/kit-main.js"></script></body>')
                    row["pages"] = pages
                else:
                    adapted = adapt_more(source["id"], path, adapt(source["id"], path, html))
                    files, assets = normalize(adapted, row, path, read, dependencies,
                                              default_css=default_css if "/component.css" not in html else None)
                    pages = [{"path": "/", "file": "pages/index.html"}]
                page = {**files, **assets}
                shape = bundle_shape(files, scripts_digest(assets))
                if row["kind"] == "page" and shape[2] <= {"start", "here", "hello", "world"}:
                    publish({"id": id, "status": "placeholder_only"})
                    continue
                duplicate = seen.exact_match(row, shape)
                if duplicate:
                    publish({"id": id, "status": "duplicate", "of": duplicate, "method": "canonical"})
                    continue
                extracted = infer_tokens(files["pages/index.html"], assets, files["layout.html"])
                scores = {}
                unusable = {"quality/script-error", "quality/broken-image", "layout.horizontal-overflow",
                            "layout.sideways-scroll"}
                minimum_report = None
                for item in pages:
                    thumb, quality = render(browser, root, page, inspect=True, kind=row["kind"], page_file=item["file"])
                    if item["path"] == "/":
                        thumbnail = thumb
                    if quality["score"] < minimum or any(f["check_id"] in unusable for f in quality["findings"]):
                        publish({"id": id, "status": "lint_rejected", "score": quality["score"],
                                 "page": item["path"], "findings": quality["findings"]})
                        break
                    scores[item["path"]] = quality["score"]
                    if minimum_report is None or quality["score"] < minimum_report["score"]:
                        minimum_report = quality
                    if linked_pages:
                        item["thumbnail_key"] = thumb.stem
                        item["thumbnail_mobile_key"] = thumbnail_path(
                            root, document(page, item["file"]), row["kind"], 390).stem
                if len(scores) != len(pages):
                    continue
                quality = {**minimum_report, **({"page_scores": scores} if linked_pages else {})}
                row["features"], row["headings"] = describe_markup(files)
                mobile = thumbnail_path(root, document(page), row["kind"], 390)
                duplicate = seen.visual_match(row, shape, thumbnail, mobile)
                if duplicate:
                    publish({"id": id, "status": "duplicate", "of": duplicate, "method": "structure-text-image"})
                    continue
                notice = (f'{row["provenance"]["origin"]} · {row["provenance"]["author"]}\n'
                          f'{row["provenance"]["url"]} · {row["provenance"]["version"]}\n{row["provenance"]["path"]}\n\n'
                          'Adaptación: fuentes locales, contenido de muestra, identificadores de lienzo y variantes de estilo.\n')
                files.update(LICENSE=license_text, **{"ATTRIBUTION.txt": notice})
                row.update(fingerprint=shape[0], quality=quality, thumbnail_key=thumbnail.stem, thumbnail_mobile_key=mobile.stem,
                           tokens=extracted, accent_families=extracted["accent_families"],
                           score_min=minimum, import_format=3)
                save(root, row, files, assets)
                seen.add(row, shape, thumbnail, mobile)
                publish({"id": id, "status": "imported", "score": quality["score"]})
            except (ValueError, OSError, AppError) as error:
                publish({"id": id, "status": "invalid", "error": str(error)})
    return report


def render_originals(root, browser):
    report = []
    for id, (source, _, _) in ORIGINALS.items():
        row = dict(source)
        page = content(root, row, "original", sample="original")
        path, quality = render(browser, root, page, inspect=True, kind=row["kind"])
        mobile = thumbnail_path(root, document(page), row["kind"], 390)
        row.update(quality=quality, thumbnail_key=path.stem, thumbnail_mobile_key=mobile.stem)
        row["features"], row["headings"] = describe_markup(page)
        save(root, row, None, {})
        report.append({"id": id, "status": "original", "score": quality["score"]})
    return report

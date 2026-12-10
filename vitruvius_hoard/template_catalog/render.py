"""Catalog thumbnails and quality reports use the normal headless design renderer."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os

from PIL import Image, ImageChops

from ..app_markup import validate_revision_markup
from ..lint import run_lint
from .catalog import content, document, load_record, thumbnail_key
from .styles import options

QUALITY_MINIMUM = 5.5
THUMBNAIL_WIDTHS = (390, 1180)
DEFAULT_THUMBNAIL_WIDTH = 1180


def thumbnail_path(root, html, kind, width):
    key = thumbnail_key(f"{html}\nthumbnail:2:{width}:{kind}")
    return root / "thumbnails" / (key + ".webp")


def crop_block(image):
    background = Image.new("RGB", image.size, image.getpixel((image.width - 1, image.height - 1)))
    bounds = ImageChops.difference(image, background).convert("L").point(lambda value: value > 12 and 255).getbbox()
    if bounds and bounds[3] < image.height - 40:
        return image.crop((0, max(0, bounds[1] - 24), image.width, min(image.height, max(bounds[3] + 24, 200))))
    return image


def render(browser, root, files, *, inspect=False, kind="page", width=DEFAULT_THUMBNAIL_WIDTH,
           page_file="pages/index.html"):
    validate_revision_markup(files, {}, preserve_h1=False, lang="es")
    html = document(files, page_file)
    destination = thumbnail_path(root, html, kind, width)
    if destination.exists() and not inspect:
        return destination, None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="capture-", dir=destination.parent) as scratch:
        workspace = Path(scratch)
        page = workspace / "index.html"
        page.write_text(files["layout.html"].replace("{{content}}", files[page_file]), encoding="utf-8")
        for name, value in files.items():
            if name.startswith("assets/"):
                asset = workspace / name
                asset.parent.mkdir(parents=True, exist_ok=True)
                asset.write_text(value, encoding="utf-8")
        widths = list(THUMBNAIL_WIDTHS) if inspect else [width]
        capture = browser.capture(html=html, page_path=page, widths=widths,
                                  full_page=False, wait_ms=0, out_dir=workspace)
        rendered = {item["width"]: item for item in capture.get("files", [])}
        for size in widths:
            if size not in rendered:
                raise OSError("Vitruvius no devolvió una captura de la plantilla.")
            with Image.open(rendered[size]["path"]) as screenshot:
                image = screenshot.convert("RGB")
                if kind == "block":
                    image = crop_block(image)
                image.thumbnail((600, 450), Image.Resampling.LANCZOS)
                candidate = Path(scratch) / f"thumbnail-{size}.webp"
                image.save(candidate, "WEBP", quality=83)
            os.replace(candidate, thumbnail_path(root, html, kind, size))
    if not inspect:
        return destination, None
    probe = {key: value for key, value in (capture.get("probe") or {}).items()
             if key not in {"html_text", "css_text"}}
    # Assess the template's authored markup and the rendered cascade. Static rules
    # should not flag declarations in a shared framework that the authored page never uses.
    markup = files["layout.html"].replace("{{content}}", files[page_file])
    report = run_lint(probe, markup)
    return destination, {
        "score": report["score"],
        "findings": [{key: finding.get(key) for key in ("check_id", "severity", "tier")} for finding in report["findings"]],
        "counts": report["counts"],
    }


def thumbnail(services, root, id, style, width=DEFAULT_THUMBNAIL_WIDTH, page="/"):
    if width not in THUMBNAIL_WIDTHS:
        raise ValueError("La miniatura admite anchuras de 390 y 1180 píxeles.")
    record = load_record(root, id)
    if style not in {variant["id"] for variant in options(record)}:
        raise ValueError("Estilo de plantilla desconocido.")
    entry = next((item for item in record.get("pages", []) if item["path"] == page), None)
    if entry is None and page != "/":
        raise LookupError("Página desconocida de la plantilla.")
    page_file = entry["file"] if entry else "pages/index.html"
    key = (entry or record).get("thumbnail_key" if width == DEFAULT_THUMBNAIL_WIDTH else "thumbnail_mobile_key")
    if style == "original" and key:
        path = root / "thumbnails" / (key + ".webp")
        if path.is_file():
            return path
    if record["provenance"]["license_status"] != "verified":
        raise LookupError("La plantilla pendiente de licencia no tiene miniatura.")
    return render(services.browser, root, content(root, record, style), kind=record["kind"], width=width,
                  page_file=page_file)[0]

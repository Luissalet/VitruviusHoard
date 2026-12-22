"""Catalog thumbnails and quality reports use the normal headless design renderer."""

from pathlib import Path
from tempfile import TemporaryDirectory
import logging
import os
import threading
import time

from PIL import Image, ImageChops

from ..app_markup import validate_revision_markup
from ..lint import run_lint
from .catalog import catalog_dir, content, document, load_record, sample_localized, thumbnail_key
from .originals import ORIGINALS
from .styles import mode_for

QUALITY_MINIMUM = 5.5
THUMBNAIL_WIDTHS = (390, 1180)
DEFAULT_THUMBNAIL_WIDTH = 1180
log = logging.getLogger("vitruvius.templates")
_guard = threading.Lock()
_busy = {}
_warmed = set()
# At start-up the pictures are made in the background's own time: nothing while the app opens, then a rest nine times
# as long as each picture took. Opening the catalogue, or asking for the warm-up by hand, ends the rests.
FIRST_REST = 15
LONGEST_REST = 20
RESTS_PER_PICTURE = 9
_hurry = threading.Event()


def thumbnail_path(root, html, kind, width):
    key = thumbnail_key(f"{html}\nthumbnail:2:{width}:{kind}")
    return root / "thumbnails" / (key + ".webp")


def crop_block(image):
    background = Image.new("RGB", image.size, image.getpixel((image.width - 1, image.height - 1)))
    bounds = ImageChops.difference(image, background).convert("L").point(lambda value: value > 12 and 255).getbbox()
    if bounds and bounds[3] < image.height - 40:
        return image.crop((0, max(0, bounds[1] - 24), image.width, min(image.height, max(bounds[3] + 24, 200))))
    return image


def fit_block(image, aspect=1.6, minimum=360, pad=32):
    """Frame a small block in both directions so a row of buttons fills the card instead of a white page."""
    background = Image.new("RGB", image.size, image.getpixel((image.width - 1, image.height - 1)))
    bounds = ImageChops.difference(image, background).convert("L").point(lambda value: value > 12 and 255).getbbox()
    if not bounds:
        return image
    left, top, right, bottom = bounds[0] - pad, bounds[1] - pad, bounds[2] + pad, bounds[3] + pad
    width, height = max(right - left, minimum), max(bottom - top, minimum / aspect)
    width, height = max(width, height * aspect), max(height, width / aspect)
    width, height = round(min(width, image.width)), round(min(height, image.height))
    cx, cy = (bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2
    # Centre the content; where the frame runs past the page edge, extend the page colour.
    x, y = round(cx - width / 2), round(cy - height / 2)
    box = (max(0, x), max(0, y), min(image.width, x + width), min(image.height, y + height))
    framed = Image.new("RGB", (width, height), background.getpixel((0, 0)))
    framed.paste(image.crop(box), (box[0] - x, box[1] - y))
    return framed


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
                elif kind == "block-frame":
                    image = fit_block(image)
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
    """One render per picture at a time: a visitor and the background warm-up asking for the same one share it."""
    with _guard:
        lock = _busy.setdefault((str(root), id, style, width, page), threading.Lock())
    with lock:
        return _thumbnail(services, root, id, style, width, page)


def hurry():
    """Somebody is looking at the catalogue: what is left of the warm-up goes on without rests."""
    _hurry.set()


def warm_originals(services, gentle=False):
    """Render the original templates' thumbnails in the background, once per process and catalogue.
    The stored pictures belong to an edition; after a new one nothing is cached until somebody renders it.
    ``gentle`` leaves the machine to whoever is using it, until a call without it asks for the pictures now."""
    if not gentle:
        hurry()
    root = catalog_dir(services.config.data_dir)
    with _guard:
        if str(root) in _warmed:
            return False
        _warmed.add(str(root))

    def work():
        if gentle:
            _hurry.wait(FIRST_REST)
        for width in (DEFAULT_THUMBNAIL_WIDTH, 390):
            for id in sorted(ORIGINALS):
                if getattr(services.browser, "stopping", False):
                    return
                began = time.monotonic()
                try:
                    thumbnail(services, root, id, "original", width)
                except Exception:  # noqa: BLE001 - warming never matters more than the request that follows
                    log.info("could not warm the thumbnail of %s", id, exc_info=True)
                if gentle:
                    _hurry.wait(min(LONGEST_REST, (time.monotonic() - began) * RESTS_PER_PICTURE))
    threading.Thread(target=work, name="template-thumbnails", daemon=True).start()
    return True


def _thumbnail(services, root, id, style, width=DEFAULT_THUMBNAIL_WIDTH, page="/"):
    if width not in THUMBNAIL_WIDTHS:
        raise ValueError("La miniatura admite anchuras de 390 y 1180 píxeles.")
    record = load_record(root, id)
    mode_for(record, style)  # Validate even when a thumbnail is already cached.
    entry = next((item for item in record.get("pages", []) if item["path"] == page), None)
    if entry is None and page != "/":
        raise LookupError("Página desconocida de la plantilla.")
    page_file = entry["file"] if entry else "pages/index.html"
    key = (entry or record).get("thumbnail_key" if width == DEFAULT_THUMBNAIL_WIDTH else "thumbnail_mobile_key")
    if record["kind"] == "block" and record["provenance"]["license_status"] == "verified":
        # Blocks are framed around their content (rendered once, then cached by their markup).
        files = content(root, record, style)
        fitted = thumbnail_path(root, document(files, page_file), "block-frame", width)
        if fitted.is_file():
            return fitted
        return render(services.browser, root, files, kind="block-frame", width=width, page_file=page_file)[0]
    # A stored thumbnail shows the copy as imported; one shown in Spanish is rendered (and cached) from its markup.
    if style == "original" and key and not sample_localized(root, record):
        path = root / "thumbnails" / (key + ".webp")
        if path.is_file():
            return path
    if record["provenance"]["license_status"] != "verified":
        raise LookupError("La plantilla pendiente de licencia no tiene miniatura.")
    return render(services.browser, root, content(root, record, style), kind=record["kind"], width=width,
                  page_file=page_file)[0]

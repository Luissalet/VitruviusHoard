"""Catalog thumbnails and quality reports use the normal headless design renderer."""

from pathlib import Path
from tempfile import TemporaryDirectory
import os

from PIL import Image

from ..app_markup import validate_revision_markup
from ..lint import run_lint
from .catalog import content, document, load_record, thumbnail_key
from .styles import options

QUALITY_MINIMUM = 5.5


def render(browser, root, files, *, inspect=False):
    validate_revision_markup(files, {}, preserve_h1=False, lang="es")
    html = document(files)
    destination = root / "thumbnails" / (thumbnail_key(html) + ".webp")
    if destination.exists() and not inspect:
        return destination, None
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="capture-", dir=destination.parent) as scratch:
        workspace = Path(scratch)
        page = workspace / "index.html"
        page.write_text(files["layout.html"].replace("{{content}}", files["pages/index.html"]), encoding="utf-8")
        for name, value in files.items():
            if name.startswith("assets/"):
                asset = workspace / name
                asset.parent.mkdir(parents=True, exist_ok=True)
                asset.write_text(value, encoding="utf-8")
        capture = browser.capture(html=html, page_path=page, widths=[390, 1180] if inspect else [1180],
                                  full_page=False, wait_ms=0, out_dir=workspace)
        desktop = next((file for file in capture.get("files", []) if file["width"] == 1180), None)
        if desktop is None:
            raise OSError("Vitruvius no devolvió una captura de la plantilla.")
        with Image.open(desktop["path"]) as image:
            image.thumbnail((600, 450), Image.Resampling.LANCZOS)
            candidate = Path(scratch) / "thumbnail.webp"
            image.convert("RGB").save(candidate, "WEBP", quality=83)
        os.replace(candidate, destination)
    if not inspect:
        return destination, None
    probe = {key: value for key, value in (capture.get("probe") or {}).items()
             if key not in {"html_text", "css_text"}}
    # Assess the template's authored markup and the rendered cascade. Static rules
    # should not flag declarations in a shared framework that the authored page never uses.
    markup = files["layout.html"].replace("{{content}}", files["pages/index.html"])
    report = run_lint(probe, markup)
    return destination, {
        "score": report["score"],
        "findings": [{key: finding.get(key) for key in ("check_id", "severity", "tier")} for finding in report["findings"]],
        "counts": report["counts"],
    }


def thumbnail(services, root, id, style):
    record = load_record(root, id)
    if style not in {variant["id"] for variant in options(record)}:
        raise ValueError("Estilo de plantilla desconocido.")
    if style == "original" and record.get("thumbnail_key"):
        path = root / "thumbnails" / (record["thumbnail_key"] + ".webp")
        if path.is_file():
            return path
    if record["provenance"]["license_status"] != "verified":
        raise LookupError("La plantilla pendiente de licencia no tiene miniatura.")
    return render(services.browser, root, content(root, record, style))[0]

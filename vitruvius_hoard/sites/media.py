"""Pictures of a site kept as files next to the project, and named by the pages as ``/assets/media/<name>``."""

from __future__ import annotations

import base64
import hashlib
import io
import os
import re
import shutil
from pathlib import Path

from .markup import slug

MEDIA = "assets/media"
MAX_BYTES = 25 * 1024 * 1024
MAX_SIDE = 2400
_NAME = re.compile(r"/?assets/media/([\w.-]+)")
_SUFFIX = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "GIF": ".gif"}


def names_in(files):
    """The pictures that the source names."""
    return sorted({name for path, text in files.items() if path != "server.py" for name in _NAME.findall(text) if ".." not in name})


def used_media(files, folder, target):
    """Put next to a running copy of the project the pictures it names."""
    names = names_in(files) if folder.is_dir() else []
    for name in names:
        source = folder / name
        if not source.is_file():
            continue
        target.mkdir(parents=True, exist_ok=True)
        try:
            os.link(source, target / name)
        except OSError:
            shutil.copyfile(source, target / name)


def carried(files, folder):
    """{address: data URL} of the pictures that some source names, for a piece that leaves the project."""
    found = {}
    for name in names_in(files) if folder.is_dir() else []:
        path = folder / name
        if path.is_file():
            kind = "svg+xml" if path.suffix == ".svg" else path.suffix[1:].replace("jpg", "jpeg")
            found[f"/{MEDIA}/{name}"] = f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode()
    return found


def unpacked(source, pictures):
    """The source with those pictures inside, so it shows them in any project."""
    for address, data in (pictures or {}).items():
        source = source.replace(address, data)
    return source


def keep_media(folder, source, name="imagen"):
    from PIL import Image

    data = _bytes(source)
    if data.lstrip()[:5].lower() in (b"<?xml", b"<svg ") or b"<svg" in data[:400]:
        return _write(folder, data, name, ".svg")
    try:
        with Image.open(io.BytesIO(data)) as image:
            kind, animated = image.format, getattr(image, "is_animated", False)
            large = max(image.size) > MAX_SIDE
            turned = image.getexif().get(274, 1) != 1
            if kind in _SUFFIX and (animated or not large and not turned and len(data) <= 1_200_000):
                return _write(folder, data, name, _SUFFIX[kind])
            from PIL import ImageOps

            image = ImageOps.exif_transpose(image)
            image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
            clear = image.mode in ("RGBA", "LA") or "transparency" in image.info
            out = io.BytesIO()
            image.convert("RGBA" if clear else "RGB").save(out, "WEBP", quality=86, method=5)
            return _write(folder, out.getvalue(), name, ".webp")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ValueError("Esta imagen no se puede leer. Prueba con PNG, JPEG o WebP / "
                         "This image cannot be read. Try PNG, JPEG or WebP") from error


def _bytes(source):
    if isinstance(source, bytes):
        data = source
    elif isinstance(source, Path):
        if source.stat().st_size > MAX_BYTES:
            raise ValueError("La imagen supera 25 MB / The image is larger than 25 MB")
        data = source.read_bytes()
    else:
        head, _, payload = str(source).partition(",")
        if not head.startswith("data:image/"):
            raise ValueError("Esto no es una imagen / This is not an image")
        if head.endswith(";base64"):
            data = base64.b64decode(payload)
        else:
            from urllib.parse import unquote_to_bytes

            data = unquote_to_bytes(payload)
    if len(data) > MAX_BYTES:
        raise ValueError("La imagen supera 25 MB / The image is larger than 25 MB")
    return data


def _write(folder, data, name, suffix):
    file = f"{slug(name, 'imagen')[:40]}-{hashlib.sha256(data).hexdigest()[:10]}{suffix}"
    target = Path(folder) / file
    if not target.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        stage = target.with_name(f".{file}.tmp")
        stage.write_bytes(data)
        stage.replace(target)
    return f"/{MEDIA}/{file}"

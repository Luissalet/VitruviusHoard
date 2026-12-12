"""Source-preserving image edits for literal canvas elements."""
from __future__ import annotations

import base64
from hashlib import sha256
from io import BytesIO
from typing import Literal

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field


MAX_BYTES = 2 * 1024 * 1024
MAX_PIXELS = 24_000_000
TYPES = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}


class ImageEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    data_url: str | None = Field(None, description="Embed the original PNG, JPEG or WebP data URL, up to 2 MiB. Include alt.")
    alt: str | None = Field(None, max_length=2000, description="Literal alternative text. Use an empty string for decorative images.")
    fit: Literal["cover", "contain", "fill", "none", "scale-down"] | None = None
    x: int | None = Field(None, strict=True, ge=0, le=100, description="Horizontal object-position percentage. Set together with y.")
    y: int | None = Field(None, strict=True, ge=0, le=100, description="Vertical object-position percentage. Set together with x.")
    ratio: Literal["1/1", "4/3", "3/2", "16/9", "4/5", "9/16"] | None = Field(
        None, description="Set the frame's aspect-ratio and height:auto while retaining its width.")


def _inspect(data_url, es, *, sample=None):
    header, _, payload = data_url.partition(",")
    mime = header.removeprefix("data:").removesuffix(";base64")
    if len(payload) > 4 * ((MAX_BYTES + 2) // 3):
        raise ValueError("La imagen supera 2 MiB." if es else "Image exceeds 2 MiB.")
    try:
        if mime not in TYPES or header != f"data:{mime};base64":
            raise ValueError
        data = base64.b64decode(payload, validate=True)
        if len(data) > MAX_BYTES or base64.b64encode(data).decode() != payload:
            raise ValueError
        # Probe only raster formats, then decode fully before accepting the bytes.
        with Image.open(BytesIO(data), formats=[TYPES[mime]]) as image:
            if image.width * image.height > MAX_PIXELS or getattr(image, "is_animated", False):
                raise ValueError
            image.load()
            if sample:
                return sample(image)
            return {"mime": mime, "bytes": len(data), "sha256": sha256(data).hexdigest(),
                    "width": image.width, "height": image.height}
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("Elige un PNG, JPEG o WebP válido sin animación de hasta 24 megapíxeles."
                         if es else "Choose a valid still PNG, JPEG or WebP up to 24 megapixels.") from error


def apply_image(page, nodes, edit, lang):
    es = lang == "es"
    if len(nodes) != 1 or page.locate(nodes[0]).name != "img":
        raise ValueError("Selecciona una sola imagen." if es else "Select a single image.")
    if not edit or not edit.model_dump(exclude_none=True):
        raise ValueError("Indica los cambios en image." if es else "Supply edits in image.")
    if (edit.x is None) != (edit.y is None):
        raise ValueError("Indica los dos porcentajes de posición." if es else "Supply both position percentages.")
    node = nodes[0]
    tag = page.locate(node)
    receipt = None
    if edit.data_url is not None:
        if "srcset" in dict(tag.attrs) or (tag.parent and tag.parent[0] == "picture"):
            raise ValueError("Edita las fuentes de picture o srcset en el código."
                             if es else "Edit picture or srcset sources in the code editor.")
        if edit.alt is None:
            raise ValueError("Indica el texto alternativo o marca la imagen como decorativa."
                             if es else "Provide alternative text or mark the image as decorative.")
        receipt = _inspect(edit.data_url, es)
    if edit.alt is not None:
        if "\0" in edit.alt:
            raise ValueError("Texto alternativo no válido." if es else "Invalid alternative text.")
        page.attribute(node, "alt", edit.alt)
    styles = {}
    if edit.fit is not None:
        styles["object-fit"] = edit.fit
    if edit.x is not None:
        styles["object-position"] = f"{edit.x}% {edit.y}%"
    if edit.ratio is not None:
        styles.update({"aspect-ratio": edit.ratio, "height": "auto"})
    if styles:
        page.styles(node, styles)
    if edit.data_url is not None:
        page.attribute(node, "src", edit.data_url)
    return receipt

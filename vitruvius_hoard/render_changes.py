"""Compare stored captures in their original coordinates, including added or removed rows."""

from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageChops

THRESHOLD = 16


def _save(image, path, **options):
    # Simultaneous comparisons may serve the same PNG while another request writes it.
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        image.save(temp, format="PNG", **options)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def _regions(mask):
    """Split at the largest blank horizontal gaps. Every marked pixel belongs to one band."""
    rows = mask.getprojection()[1]
    gaps = []
    last = -1
    for y, present in enumerate(rows):
        if not present:
            continue
        if last >= 0 and y - last > 12:
            gaps.append((y - last, y))
        last = y
    cuts = sorted(y for _, y in sorted(gaps, reverse=True)[:11])
    start = 0
    regions = []
    for stop in [*cuts, mask.height]:
        band = mask.crop((0, start, mask.width, stop))
        box = band.getbbox()
        if box:
            x0, y0, x1, y1 = box
            regions.append({"bbox": [x0, start + y0, x1, start + y1], "pixels": band.histogram()[255]})
        start = stop
    return regions


def _measure(a, b):
    width, height = max(a.width, b.width), max(a.height, b.height)
    shared_w, shared_h = min(a.width, b.width), min(a.height, b.height)
    overlap = shared_w * shared_h
    total = a.width * a.height + b.width * b.height - overlap
    outside = total - overlap
    delta = Image.new("RGB", (width, height))
    mask = Image.new("L", (width, height))
    # Start with the union. Unpaired pixels count even when the new footer is pure black.
    for image in (a, b):
        rect = (0, 0, image.width, image.height)
        delta.paste("white", rect)
        mask.paste(255, rect)
    raw = outside
    maximum = 0
    for y in range(0, shared_h, 256):
        rect = (0, y, shared_w, min(shared_h, y + 256))
        diff = ImageChops.difference(a.crop(rect).convert("RGB"), b.crop(rect).convert("RGB"))
        red, green, blue = diff.split()
        peak = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        raw += peak.width * peak.height - peak.histogram()[0]
        maximum = max(maximum, peak.getextrema()[1])
        delta.paste(diff, rect)
        mask.paste(peak.point([0] * THRESHOLD + [255] * (256 - THRESHOLD)), rect)

    changed = mask.histogram()[255]
    box = mask.getbbox()
    return delta, mask, {
        "width": width, "height": height,
        "size_a": list(a.size), "size_b": list(b.size),
        "total_pixels": total, "unpaired_pixels": outside,
        "exact_match": raw == 0, "raw_changed_pixels": raw, "max_channel_delta": maximum,
        "threshold": THRESHOLD, "changed_pixels": changed,
        "diff_pct": round(100 * changed / total, 4),
        "changed_bbox": list(box) if box else None,
        "regions": _regions(mask) if changed else [],
    }


def compare_captures(root, a, b, width=None):
    first = {item["width"]: item for item in a["files"]}
    second = {item["width"]: item for item in b["files"]}
    common = [w for w in first if w in second]
    if width is None and common:
        width = common[0]
    if width not in common:
        return {"error": "no screenshot to compare at a common width", "width": width,
                "common_widths": common, "diff_pct": None, "diff_image": None}

    left, right = first[width], second[width]
    try:
        with Image.open(left["path"]) as old, Image.open(right["path"]) as new:
            delta, mask, result = _measure(old, new)
    except (OSError, Image.DecompressionBombError):
        return {"error": "screenshot unavailable", "width": width, "diff_pct": None, "diff_image": None}

    directory = root / b["id"]
    diff_path = directory / f"diff-{a['id']}-{width}.png"
    mask_path = directory / f"changes-{a['id']}-{width}.png"
    _save(delta, diff_path)
    mask.putpalette([0, 0, 0] * 255 + [255, 40, 98])
    _save(mask, mask_path, transparency=0)
    return {
        **result, "viewport_width": width,
        "partial": any(item.get("truncated") or item.get("full_page") is False for item in (left, right)),
        "diff_image": str(diff_path), "mask_file": mask_path.name,
    }

"""Cross-check flat-colour text against the capture and suggest one ink across widths."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import math

from PIL import Image

from .tokens import contrast_ratio, hex_to_oklch, oklch_to_hex


def _confirmed(pixels, dimensions, sample):
    """Check background pixels and reject unrelated paint in the first few lines."""
    width, height = dimensions
    bg = bytes.fromhex(sample["bg"][1:])
    fg = bytes.fromhex(sample["fg"][1:])
    limits = [(min(a, b) - 3, max(a, b) + 3) for a, b in zip(bg, fg)]
    visible = max(abs(a - b) for a, b in zip(bg, fg)) <= 3
    for left, top, right, bottom in sample["samples"]:
        if left < 0 or top < 0 or right > width or bottom > height or right <= left or bottom <= top:
            return False
        count = paper = other = 0
        for y in range(top, bottom, max(1, (bottom - top) // 9)):
            for x in range(left, right, max(1, (right - left) // 24)):
                pixel = pixels[x, y]
                count += 1
                if all(abs(pixel[i] - bg[i]) <= 2 for i in range(3)):
                    paper += 1
                elif any(not lo <= pixel[i] <= hi for i, (lo, hi) in enumerate(limits)):
                    other += 1
                else:
                    visible = True
        if paper < count * .2 or other > count * .05:
            return False
    return visible and bool(sample["samples"])


def confirm_backgrounds(layout, path):
    """Do not publish estimates if the screenshot is missing or scaled."""
    probe = layout.pop("contrast", None)
    if not probe:
        return
    with Image.open(path) as image:
        if image.width != layout["width"] or image.mode not in ("RGB", "RGBA"):
            return
        pixels = image.load()
        pairs = []
        for sample in probe["candidates"]:
            if _confirmed(pixels, image.size, sample):
                pairs.append({k: v for k, v in sample.items() if k != "samples"})
    layout["contrast"] = {"pairs": pairs, "total": probe["total"], "limited": probe["limited"]}


def _threshold(sample):
    return 3.0 if sample["size"] >= 24 or (sample["size"] >= 18.66 and sample["weight"] >= 700) else 4.5


@lru_cache(maxsize=512)
def _ink(foreground, constraints):
    """Try both directions in OKLCH, checking the actual quantised sRGB result."""
    lightness, chroma, hue = hex_to_oklch(foreground)
    for step in range(1, 201):
        for direction in (-1, 1):
            level = lightness + direction * step / 200
            if not -.005 < level < 1.005:
                continue
            candidate = oklch_to_hex(level, chroma, hue)
            if all(contrast_ratio(candidate, bg) >= required for bg, required in constraints):
                return candidate
    return None


def _key(sample):
    target = sample.get("target")
    if target and sample["simple"]:
        return target["vsrc"], target["tag"], sample["text"], sample["fg"]
    return None


def _proposal(pairs, count):
    if len(pairs) != count:
        return None
    constraints = tuple(sorted({(p["bg"], _threshold(p)) for p in pairs}))
    return _ink(pairs[0]["fg"], constraints)


def _ratio(fg, bg):
    # A failing 4.499 must not be presented as a passing 4.5.
    return math.floor(contrast_ratio(fg, bg) * 100) / 100


def add_contrast(rows, layouts, revision):
    """Suggest only for a simple text element measured consistently at every width."""
    groups = defaultdict(list)
    same_page = len({row.get("page") for row in rows}) == 1
    for row in rows:
        data = layouts.get(str(row["width"]), {}).get("contrast")
        if "error" in row or not data:
            continue
        for sample in data["pairs"]:
            key = _key(sample)
            if key and same_page:
                groups[key].append(sample)

    for row in rows:
        data = layouts.get(str(row["width"]), {}).get("contrast")
        if "error" in row or not data:
            continue
        failed = []
        for sample in data["pairs"]:
            fg, bg = sample["fg"], sample["bg"]
            ratio, required = _ratio(fg, bg), _threshold(sample)
            if ratio < required:
                failed.append((ratio, required, sample))
        failed.sort(key=lambda result: result[0] / result[1])
        findings = []
        for ratio, required, sample in failed[:8]:
            finding = {"element": sample["el"], "text": sample["text"][:60], "foreground": sample["fg"],
                       "background": sample["bg"], "ratio": ratio, "required": required}
            if sample.get("target"):
                finding["target"] = {**sample["target"], "revision": revision}
            proposal = _proposal(groups.get(_key(sample), []), len(rows))
            if proposal:
                finding["suggestion"] = {"color": proposal, "ratio": _ratio(proposal, sample["bg"])}
            findings.append(finding)
        row["contrast"] = {"measured": len(data["pairs"]), "skipped": data["total"] - len(data["pairs"]),
                           "limited": data["limited"], "count": len(failed), "findings": findings}

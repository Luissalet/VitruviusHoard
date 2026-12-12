"""Sample local reference colours and derive readable project tokens in OKLCH."""
from __future__ import annotations

from collections import defaultdict
from math import dist, hypot

from .tokens import contrast_ratio, hex_to_oklch, oklch_to_hex, parse_hex, rgb01_to_oklab, to_hex


def image_colors(image):
    """Rank distinct swatches by coverage and chroma, ignoring transparent pixels."""
    from PIL import Image

    # Nearest-neighbour sampling keeps crisp logo edges free of invented colours.
    image.thumbnail((220, 220), Image.Resampling.NEAREST)
    bins = defaultdict(lambda: [0, 0, 0, 0])
    for r, g, b, alpha in image.convert("RGBA").getdata():
        if alpha < 32:
            continue
        bucket = bins[r >> 4, g >> 4, b >> 4]
        bucket[0] += alpha
        bucket[1] += alpha * r
        bucket[2] += alpha * g
        bucket[3] += alpha * b

    ranked = []
    for weight, r, g, b in bins.values():
        rgb = tuple(round(v / weight) / 255 for v in (r, g, b))
        lab = rgb01_to_oklab(*rgb)
        score = weight * (.04 + hypot(*lab[1:]))
        ranked.append((score, to_hex(*rgb), lab))
    chosen = {}
    for _, color, lab in sorted(ranked, reverse=True):
        if all(dist(lab, previous) >= .075 for previous in chosen.values()):
            chosen[color] = lab
            if len(chosen) == 6:
                break
    return list(chosen)


def seed_colors(color=None, data_url=None, lang="en"):
    es = lang == "es"
    if (color is None) == (data_url is None):
        raise ValueError("Indica un color o una imagen." if es else "Supply a colour or an image.")
    if color is not None:
        try:
            return [to_hex(*parse_hex(color))]
        except ValueError:
            raise ValueError("Usa un color HEX de 3 o 6 cifras." if es else "Use a 3 or 6 digit hex colour.") from None

    from .canvas_images import _inspect
    seeds = _inspect(data_url, es, sample=image_colors)
    if not seeds:
        raise ValueError("La imagen es transparente." if es else "The image is transparent.")
    return seeds


def colors_for(seed, scheme):
    lightness, chroma, hue = hex_to_oklch(seed)
    dark = scheme == "dark"
    neutral = min(.018, chroma * .16)

    def tone(level, tint=1):
        return oklch_to_hex(level, neutral * tint, hue)

    if dark:
        colors = dict(bg=tone(.18), panel=tone(.225), soft=tone(.28, 1.8),
                      line=tone(.39), fg=tone(.965, .4), muted=tone(.74))
    else:
        colors = dict(bg=tone(.978, .48), panel="#ffffff", soft=tone(.935, 1.3),
                      line=tone(.835), fg=tone(.225), muted=tone(.465))

    colors["on-primary"] = "#000000" if dark else "#ffffff"
    surfaces = [colors[k] for k in ("bg", "panel", "soft", "on-primary")]

    def readable(accent):
        return all(contrast_ratio(accent, bg) >= 4.5 for bg in surfaces)

    # Keep an exact brand colour when it works. Otherwise find the closest
    # passing lightness along its hue, measuring the actual rounded sRGB hex.
    accent = seed
    if not readable(seed):
        failed, passed = lightness, 1.0 if dark else 0.0
        accent = oklch_to_hex(passed, chroma, hue)
        for _ in range(13):
            mid = (failed + passed) / 2
            candidate = oklch_to_hex(mid, chroma, hue)
            if readable(candidate):
                passed, accent = mid, candidate
            else:
                failed = mid
    return {**colors, "primary": accent}

"""Deterministic design checks over a probe() dict + raw HTML — no model.

``run_lint(probe, html) -> {"findings": [...], "score": float, "counts": {...}}``.
Each check is ``(probe: dict, html: str) -> list[Finding]``, registered in
``CHECKS``. Every check catches its own errors so one bad probe never sinks
the rest.
"""

from __future__ import annotations

import re
from typing import Any, Callable, Optional

Finding = dict[str, Any]
CheckFn = Callable[[dict, str], list[Finding]]

_SEVERITY_WEIGHT = {"info": 0.5, "warn": 1.5, "error": 4.0}

_RGB_RE = re.compile(r"rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,\s]+([\d.]+))?\s*\)")


def _parse_rgb(value: str | None) -> tuple[int, int, int] | None:
    """Parses "rgb(r,g,b)"/"rgba(r,g,b,a)"; a fully transparent colour (a=0, e.g. an
    unset background) is treated as absent rather than as opaque black."""
    if not value:
        return None
    m = _RGB_RE.search(value)
    if not m:
        return None
    if m.group(4) is not None and float(m.group(4)) <= 0.01:
        return None
    return tuple(int(float(x)) for x in m.groups()[:3])  # type: ignore[return-value]


def _to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, c)) for c in rgb))


def _finding(check_id: str, area: str, severity: str, title: str, detail: str, evidence: Any = None,
             fix: str = "", rule_cite: str | None = None) -> Finding:
    f: Finding = {"check_id": check_id, "area": area, "severity": severity, "title": title, "detail": detail,
                 "evidence": evidence, "fix": fix}
    if rule_cite:
        f["rule_cite"] = rule_cite
    return f


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------


def check_font_generic_only(probe: dict, html: str) -> list[Finding]:
    gd = probe.get("generic_defaults") or {}
    if gd.get("fonts_only_generic"):
        families = ", ".join(dict.fromkeys(font["rendered"] for font in gd.get("fonts", [])))
        detail = f"Headings and reading text resolve to default faces ({families})." if families else (
            "Headings and reading text use only default faces.")
        finding = _finding("font.generic-only", "typography", "warn", "Only default system fonts", detail, gd,
                           "Load the chosen faces and check the heading and body fonts in the browser.")
        finding.update(
            title_es="Solo tipografías predeterminadas",
            detail_es=f"Los titulares y el texto se renderizan con tipografías predeterminadas ({families})."
            if families else "Los titulares y el texto usan solo tipografías predeterminadas.",
            fix_es="Carga las fuentes elegidas y comprueba en el navegador las de los titulares y el cuerpo.",
        )
        return [finding]
    return []


def check_font_too_many_families(probe: dict, html: str) -> list[Finding]:
    loaded = ((probe.get("fonts") or {}).get("loaded")) or []
    if len(loaded) > 4:
        return [_finding("font.too-many-families", "typography", "warn", "Too many font families",
                         f"{len(loaded)} font families loaded.", loaded,
                         "Keep to at most one heading font, one body font and one mono font.")]
    return []


def check_color_low_contrast(probe: dict, html: str) -> list[Finding]:
    from .tokens import contrast_ratio

    pairs = probe.get("contrast_pairs") or []
    worst = []
    for pair in pairs:
        fg = _parse_rgb(pair.get("color"))
        bg = _parse_rgb(pair.get("background"))
        if not fg or not bg:
            continue
        try:
            ratio = contrast_ratio(_to_hex(fg), _to_hex(bg))
        except Exception:  # noqa: BLE001
            continue
        size = float(pair.get("size") or 16)
        weight = int(str(pair.get("weight") or "400").replace("bold", "700").replace("normal", "400") or 400)
        large = size >= 24 or (size >= 18.66 and weight >= 700)
        threshold = 3.0 if large else 4.5
        if ratio < threshold:
            worst.append({"text": pair.get("text"), "ratio": round(ratio, 2), "required": threshold})
    if worst:
        worst.sort(key=lambda w: w["ratio"])
        return [_finding("color.low-contrast", "color", "error", "Low text contrast",
                         f"{len(worst)} text/background pair(s) below WCAG AA (4.5:1).", worst[:20],
                         "Increase contrast between text and its background to at least 4.5:1.")]
    return []


def _colors_flat(probe: dict) -> list[tuple[int, int, int]]:
    out = []
    for c in probe.get("colors") or []:
        for key in ("color", "background"):
            rgb = _parse_rgb(c.get(key))
            if rgb:
                out.append(rgb)
    return out


def _is_near_black(rgb):
    return max(rgb) < 30


def _is_acid_green(rgb):
    r, g, b = rgb
    return g > 200 and r < 100 and b < 100


def _is_cream(rgb):
    r, g, b = rgb
    # A warm off-white: clearly tinted (not plain white), red-leaning, not yellow.
    return r > 235 and g > 220 and 175 < b < 232 and 12 <= (r - b) < 70 and abs(r - g) < 25


def _is_terracotta(rgb):
    r, g, b = rgb
    return 150 <= r <= 215 and 55 <= g <= 115 and 35 <= b <= 95


def _is_grayscale(rgb):
    return (max(rgb) - min(rgb)) <= 8


def _is_indigo_blue(rgb):
    r, g, b = rgb
    return b > r and b > g and b > 120 and r < 140


def check_color_generic_ai_palette_1(probe: dict, html: str) -> list[Finding]:
    colors = _colors_flat(probe)
    if any(_is_near_black(c) for c in colors) and any(_is_acid_green(c) for c in colors):
        seen = _samples(probe, ("near-black", "background", _is_near_black), ("near-black", "color", _is_near_black),
                        ("acid green", "color", _is_acid_green), ("acid green", "background", _is_acid_green))
        return [_finding("color.generic-ai-palette-1", "color", "warn", "Generic AI palette: near-black + acid green",
                         f"Near-black text/background combined with an acid-green accent is a common model default: {_named(seen)}.",
                         seen, "Choose a palette derived from the brief's hue instead of a stock dark+neon combo.")]
    return []


def _backgrounds(probe: dict) -> list[tuple[int, int, int]]:
    out = []
    for c in probe.get("colors") or []:
        rgb = _parse_rgb(c.get("background"))
        if rgb:
            out.append(rgb)
    return out


def _samples(probe: dict, *tests: tuple[str, str, Callable]) -> list[dict]:
    """The measured elements behind a palette warning: colour, where it is used and one element that wears it."""
    out, seen = [], set()
    for c in probe.get("colors") or []:
        for role, key, matches in tests:
            rgb = _parse_rgb(c.get(key))
            if rgb and matches(rgb) and (role, rgb) not in seen:
                seen.add((role, rgb))
                out.append({"role": role, "color": _to_hex(rgb), "used_as": "text" if key == "color" else "background",
                            "elements": c.get("els") or []})
    return out


def _named(samples: list[dict]) -> str:
    rows = [f"{s['color']} ({', '.join(s['elements'][:2]) or s['used_as']})" for s in samples[:4]]
    return ", ".join(rows)


def _page_surfaces(probe: dict) -> Optional[list[tuple[int, int, int]]]:
    """What the page is painted on, when the capture measured it: the body (or root) and the largest fills."""
    rows = probe.get("surfaces")
    if not isinstance(rows, list):
        return None
    return [rgb for rgb in (_parse_rgb(r.get("background")) for r in rows) if rgb]


def _serif_heading(probe: dict) -> bool:
    fam = (((probe.get("fonts") or {}).get("h1")) or "").lower()
    parts = [p.strip().strip("'\"") for p in fam.split(",")]
    return "serif" in parts or any(
        name in fam for name in ("playfair", "fraunces", "georgia", "garamond", "lora", "merriweather", "cormorant", "libre baskerville", "dm serif", "instrument serif"))


def check_color_generic_ai_palette_2(probe: dict, html: str) -> list[Finding]:
    colors = _colors_flat(probe)
    surfaces = _page_surfaces(probe)
    # A cream notice on a white or green page is not a cream page: the page itself has to be painted cream.
    cream = any(_is_cream(c) for c in (_backgrounds(probe) if surfaces is None else surfaces))
    if cream and any(_is_terracotta(c) for c in colors) and _serif_heading(probe):
        seen = _samples(probe, ("cream", "background", _is_cream), ("terracotta", "color", _is_terracotta), ("terracotta", "background", _is_terracotta))
        return [_finding("color.generic-ai-palette-2", "color", "warn", "Generic AI palette: cream + terracotta + serif",
                         f"Cream background with a terracotta accent is a common generic 'editorial' default: {_named(seen)}.",
                         seen, "Vary the palette; do not default to cream+terracotta unless the brief asks for it.")]
    return []


def check_color_generic_ai_palette_3(probe: dict, html: str) -> list[Finding]:
    colors = _colors_flat(probe)
    gray = [c for c in colors if _is_grayscale(c)]
    indigo = [c for c in colors if _is_indigo_blue(c)]
    non_gray = [c for c in colors if not _is_grayscale(c)]
    if len(gray) >= 3 and indigo and len(non_gray) <= 2:
        seen = _samples(probe, ("indigo", "color", _is_indigo_blue), ("indigo", "background", _is_indigo_blue))
        return [_finding("color.generic-ai-palette-3", "color", "warn", "Generic AI palette: gray + one indigo accent",
                         f"Grayscale UI with a single indigo/blue accent is the default 'SaaS starter' look: {_named(seen)}.",
                         seen, "Use a palette generated from the brief's hue across the whole ramp, not just an accent.")]
    return []


def check_color_purple_blue_gradient(probe: dict, html: str) -> list[Finding]:
    gd = probe.get("generic_defaults") or {}
    if gd.get("purple_blue_gradient_buttons"):
        return [_finding("color.purple-blue-gradient", "color", "warn", "Purple-to-blue gradient buttons",
                         "Buttons use a purple-to-blue gradient, a very common generic default.", gd,
                         "Use a flat brand colour or a gradient derived from the generated ramp instead.")]
    return []


def check_layout_hero_three_cards(probe: dict, html: str) -> list[Finding]:
    card_count = len(re.findall(r'class="[^"]*\bcard\b', html, re.IGNORECASE))
    has_hero = bool(re.search(r'\bhero\b', html, re.IGNORECASE))
    if has_hero and card_count == 3:
        return [_finding("layout.hero-three-cards", "layout", "info", "Hero + exactly three cards",
                         "The page follows the generic 'hero section then three feature cards' shape.", None,
                         "Vary section counts and layout rhythm instead of the default hero+3-cards template.")]
    return []


def check_layout_no_max_width(probe: dict, html: str) -> list[Finding]:
    if not html.strip():
        return []  # a captured URL: its stylesheets were not read, so nothing can be said about max-width
    if "max-width" not in html and "max_width" not in html:
        return [_finding("layout.no-max-width", "layout", "warn", "No max-width constraint found",
                         "The document never sets a max-width, so text can stretch full width on large screens.", None,
                         "Constrain the main content column with a max-width (e.g. 72ch or a fixed px value).")]
    return []


def check_layout_horizontal_overflow(probe: dict, html: str) -> list[Finding]:
    if _layout_widths(probe):
        return []  # measured in the browser: check_layout_sideways_scroll says what really happens
    wide = re.search(r'width:\s*(\d{4,})px', html)
    if wide and int(wide.group(1)) >= 1600 and "overflow-x" not in html:
        return [_finding("layout.horizontal-overflow", "layout", "error", "Possible horizontal overflow",
                         f"A fixed width of {wide.group(1)}px was found with no overflow-x handling.", wide.group(0),
                         "Use relative widths (%, vw, max-width) or add overflow-x handling.")]
    return []


def _layout_widths(probe: dict) -> list[tuple[int, dict]]:
    """Widths the browser really measured. An entry the probe could not fill
    (`{"error": ...}` from the capture, or junk) is no evidence that the page
    fits, so it is left out and the HTML guess can still speak."""
    out = []
    for key, value in ((probe or {}).get("layout") or {}).items():
        if not isinstance(value, dict) or value.get("error"):
            continue
        px = value.get("overflow_px")
        if isinstance(px, bool) or not isinstance(px, (int, float)):
            continue
        try:
            out.append((int(key), value))
        except (TypeError, ValueError):
            continue
    return sorted(out, key=lambda kv: kv[0])


def check_layout_sideways_scroll(probe: dict, html: str) -> list[Finding]:
    out = []
    for width, m in _layout_widths(probe):
        px = int(m.get("overflow_px") or 0)
        if px <= 2:
            continue
        culprits = m.get("overflowing") or []
        named = ", ".join(f"{c.get('el')} (+{c.get('by')}px)" for c in culprits[:3]) or "no single element sticks out"
        out.append(_finding("layout.sideways-scroll", "layout", "error", f"Page scrolls sideways at {width}px",
                            f"The page is {m.get('page_width')}px wide in a {width}px viewport; sticking out: {named}.",
                            {"width": width, "overflow_px": px, "culprits": culprits[:6]},
                            "Let those elements shrink: max-width:100% on media, min-width:0 on flex and grid children, "
                            "overflow-wrap:anywhere for long words, or a scrolling box for wide tables and code."))
    return out


def check_layout_clipped_text(probe: dict, html: str) -> list[Finding]:
    widths: dict[str, list[int]] = {}
    first: dict[str, dict] = {}
    for width, m in _layout_widths(probe):
        for c in m.get("clipped") or []:
            if c.get("intended"):
                continue
            key = f"{c.get('el')}|{c.get('text')}"
            widths.setdefault(key, []).append(width)
            first.setdefault(key, c)
    out = []
    for key, c in list(first.items())[:8]:
        at = ", ".join(str(w) for w in widths[key])
        out.append(_finding("layout.clipped-text", "layout", "warn", f"Text cut off in {c.get('el')}",
                            f"\"{c.get('text')}...\": {c.get('lines_cut', 0)} line(s) cut at the edge and "
                            f"{c.get('lines_hidden', 0)} hidden below the box, at {at}px.",
                            {"widths": widths[key], **{k: c.get(k) for k in ("el", "axis", "lines_cut", "lines_hidden", "hidden_px")}},
                            "Let the box grow with its text (min-height instead of height), or truncate on purpose with "
                            "text-overflow: ellipsis or line-clamp and make the full text reachable."))
    return out


def check_layout_text_overlap(probe: dict, html: str) -> list[Finding]:
    widths: dict[str, list[int]] = {}
    first: dict[str, dict] = {}
    for width, m in _layout_widths(probe):
        for o in m.get("overlaps") or []:
            key = f"{o.get('a')}|{o.get('a_text')}|{o.get('b')}|{o.get('b_text')}"
            widths.setdefault(key, []).append(width)
            first.setdefault(key, o)
    out = []
    for key, o in list(first.items())[:8]:
        at = ", ".join(str(w) for w in widths[key])
        if o.get("covers_end"):
            found = _finding("layout.text-overlap", "layout", "warn", "The fixed bar hides the end of the page",
                             f"{o.get('a')} stays over \"{o.get('b_text')}\" ({o.get('b')}) when the page is scrolled to the end, at {at}px.",
                             {"widths": widths[key], "a": o.get("a"), "b": o.get("b"), "bar_px": o.get("bar_px"), "covers_end": True, "at": o.get("at")},
                             f"Leave at least {o.get('bar_px')}px of bottom padding on the scrolling content (plus env(safe-area-inset-bottom)).")
            found.update(title_es="La barra fija tapa el final de la página",
                         detail_es=f"{o.get('a')} queda sobre «{o.get('b_text')}» ({o.get('b')}) con la página desplazada hasta el final, a {at} px.",
                         fix_es=f"Deja al menos {o.get('bar_px')} px de relleno inferior en el contenido (más env(safe-area-inset-bottom)).")
            out.append(found)
            continue
        out.append(_finding("layout.text-overlap", "layout", "warn", "Text drawn over text",
                            f"\"{o.get('a_text')}\" ({o.get('a')}) and \"{o.get('b_text')}\" ({o.get('b')}) cover "
                            f"{o.get('share')}% of the smaller one, at {at}px.",
                            {"widths": widths[key], "a": o.get("a"), "b": o.get("b"), "share": o.get("share"), "at": o.get("at")},
                            "Give the two elements their own space (normal flow, gap, or a breakpoint that stacks them) "
                            "instead of absolute positions that collide at this width."))
    return out


def check_type_scale_flat(probe: dict, html: str) -> list[Finding]:
    sizes = set((probe.get("font_sizes")) or [])
    if len(sizes) > 0 and len(sizes) <= 2:
        return [_finding("type.scale-flat", "typography", "warn", "Flat type scale",
                         f"Only {len(sizes)} distinct font size(s) in use.", sorted(sizes),
                         "Use a proper type scale: distinct sizes for h1, h2, body and small text.")]
    return []


def check_type_line_length(probe: dict, html: str) -> list[Finding]:
    long_paragraphs = probe.get("long_paragraphs") or 0
    if long_paragraphs > 0:
        return [_finding("type.line-length", "typography", "warn", "Lines too long to read comfortably",
                         f"{long_paragraphs} paragraph(s) exceed ~90 characters per line.", long_paragraphs,
                         "Constrain paragraph width (max-width: 65-75ch) for readability.")]
    return []


def check_motion_no_reduced_motion(probe: dict, html: str) -> list[Finding]:
    if not probe.get("reduced_motion_css_present"):
        return [_finding("motion.no-reduced-motion", "motion", "warn", "No prefers-reduced-motion support",
                         "The page never checks prefers-reduced-motion.", None,
                         "Add an @media (prefers-reduced-motion: reduce) block that disables non-essential motion.")]
    return []


def check_motion_everything_animates(probe: dict, html: str) -> list[Finding]:
    count = probe.get("animations_count") or 0
    if count > 12:
        return [_finding("motion.everything-animates", "motion", "warn", "Too many concurrent animations",
                         f"{count} animations running on load.", count,
                         "Reduce simultaneous animations; stagger or trigger on interaction/scroll instead.")]
    return []


def check_motion_long_durations(probe: dict, html: str) -> list[Finding]:
    count = probe.get("long_transition_count") or 0
    if count > 0:
        return [_finding("motion.long-durations", "motion", "info", "Long transition durations",
                         f"{count} element(s) have transitions longer than 800ms.", count,
                         "Keep UI transitions under ~300ms; reserve longer durations for large, rare motions.")]
    return []


def check_motion_linear_easing(probe: dict, html: str) -> list[Finding]:
    count = probe.get("linear_easing_count") or 0
    if count > 0:
        return [_finding("motion.linear-easing", "motion", "info", "Linear easing in use",
                         f"{count} element(s) use linear easing.", count,
                         "Use an eased curve (standard/emphasized/decelerate) instead of linear for UI motion.")]
    return []


def check_a11y_missing_alt(probe: dict, html: str) -> list[Finding]:
    n = probe.get("images_without_alt") or 0
    if n > 0:
        return [_finding("a11y.missing-alt", "a11y", "error", "Images missing alt text",
                         f"{n} image(s) have no alt attribute.", n,
                         "Add descriptive alt text to every meaningful image (alt=\"\" for decorative ones).")]
    return []


def check_a11y_small_targets(probe: dict, html: str) -> list[Finding]:
    n = probe.get("small_tap_targets") or 0
    if n > 0:
        evidence = (probe.get("small_tap_target_details") or [])[:8]
        return [_finding("a11y.small-targets", "a11y", "warn", "Tap targets smaller than 44px",
                         f"{n} button(s)/link(s) are smaller than 44x44px.", evidence or n,
                         "Make interactive targets at least 44x44px, especially on mobile.")]
    return []


def check_a11y_heading_order(probe: dict, html: str) -> list[Finding]:
    order = probe.get("heading_order") or []
    issues = []
    if order.count(1) > 1:
        issues.append("more than one <h1>")
    for a, b in zip(order, order[1:]):
        if b - a > 1:
            issues.append(f"skip from h{a} to h{b}")
    if issues:
        return [_finding("a11y.heading-order", "a11y", "warn", "Heading order issues",
                         "; ".join(issues), order, "Use one <h1> and do not skip heading levels.")]
    return []


def check_a11y_no_lang(probe: dict, html: str) -> list[Finding]:
    if not probe.get("lang"):
        return [_finding("a11y.no-lang", "a11y", "warn", "Document language not set",
                         "<html> has no lang attribute.", None, 'Add lang="en" (or the right code) to <html>.')]
    return []


def check_a11y_no_focus_visible(probe: dict, html: str) -> list[Finding]:
    has_outline_none = bool(re.search(r'outline\s*:\s*none', html, re.IGNORECASE))
    has_focus_visible = ":focus-visible" in html
    if has_outline_none and not has_focus_visible:
        return [_finding("a11y.no-focus-visible", "a11y", "error", "Focus outline removed without replacement",
                         "outline: none is used without a :focus-visible style.", None,
                         "Keep or replace the focus ring with a visible :focus-visible style.")]
    return []


def check_content_lorem_ipsum(probe: dict, html: str) -> list[Finding]:
    if re.search(r'lorem ipsum', html, re.IGNORECASE):
        return [_finding("content.lorem-ipsum", "content", "error", "Lorem ipsum placeholder text",
                         "The page still contains Lorem ipsum text.", None, "Replace with real or realistic copy.")]
    return []


def check_content_emoji_icons(probe: dict, html: str) -> list[Finding]:
    gd = probe.get("generic_defaults") or {}
    if gd.get("emoji_icons"):
        return [_finding("content.emoji-icons", "content", "info", "Emoji used as icons",
                         "Emoji characters are used in place of a real icon set.", None,
                         "Use a proper icon set (SVG) instead of emoji for UI icons.")]
    return []


def check_content_placeholder_copy(probe: dict, html: str) -> list[Finding]:
    if re.search(r'your company|placeholder text|lorem\b', html, re.IGNORECASE):
        return [_finding("content.placeholder-copy", "content", "warn", "Placeholder copy left in",
                         "Generic placeholder copy (e.g. 'Your Company') was found.", None,
                         "Replace placeholder copy with content specific to the brief.")]
    return []


def check_perf_dom_size(probe: dict, html: str) -> list[Finding]:
    n = probe.get("dom_size") or 0
    if n > 1500:
        return [_finding("perf.dom-size", "perf", "warn", "Large DOM",
                         f"{n} DOM nodes.", n, "Simplify markup; large DOMs slow style/layout and CPU-bound devices.")]
    return []


def check_perf_images_unsized(probe: dict, html: str) -> list[Finding]:
    imgs = re.findall(r'<img\b[^>]*>', html, re.IGNORECASE)
    unsized = [i for i in imgs if not (re.search(r'\bwidth=', i, re.IGNORECASE) and re.search(r'\bheight=', i, re.IGNORECASE))]
    if unsized:
        return [_finding("perf.images-unsized", "perf", "warn", "Images without explicit dimensions",
                         f"{len(unsized)} <img> without width/height attributes.", len(unsized),
                         "Set width/height (or aspect-ratio) on images to avoid layout shift.")]
    return []


def check_perf_large_transfer(probe: dict, html: str) -> list[Finding]:
    total = probe.get("total_transfer_bytes")
    if isinstance(total, (int, float)) and total > 3_000_000:
        return [_finding("perf.large-transfer", "perf", "warn", "Large page weight",
                         f"~{int(total / 1_000_000)} MB transferred.", total,
                         "Compress images and defer non-critical scripts to cut page weight.")]
    return []


def check_viewport_missing(probe: dict, html: str) -> list[Finding]:
    if not probe.get("viewport_meta"):
        return [_finding("viewport.missing", "layout", "error", "Missing viewport meta tag",
                         "No <meta name=\"viewport\"> found.", None,
                         'Add <meta name="viewport" content="width=device-width, initial-scale=1">.')]
    return []


def check_dark_no_scheme(probe: dict, html: str) -> list[Finding]:
    if not probe.get("color_scheme_present"):
        return [_finding("dark.no-scheme", "color", "info", "No color-scheme declared",
                         "Neither color-scheme nor prefers-color-scheme is used.", None,
                         "Declare color-scheme and support prefers-color-scheme for light/dark.")]
    return []


def check_form_native_unstyled(probe: dict, html: str) -> list[Finding]:
    widths = (probe.get("form_controls") or {}).get("widths") or {}
    controls = {}
    for width, items in widths.items():
        for item in items:
            if not (probe.get("design_system") or item.get("tokenized")):
                continue
            key = (item["kind"], item["element"], item.get("label"), item.get("index"))
            evidence = {name: item[name] for name in ("kind", "element", "label") if item.get(name)}
            controls.setdefault(key, {**evidence, "widths": []})["widths"].append(int(width))
    if not controls:
        return []
    from .i18n import localize_finding

    count = len(controls)
    finding = _finding("form.native-unstyled", "layout", "warn", "Unstyled form controls",
                       f"{count} visible native field(s) use the default browser appearance on a page with tokens.",
                       list(controls.values())[:12],
                       "Apply the project's surface, border and focus tokens. See the form-controls design pattern.",
                       "Vitruvius form-controls")
    spanish = localize_finding(finding, "es")
    return [{**finding, **{f"{field}_es": spanish[field] for field in ("title", "detail", "fix")}}]


CHECKS: list[CheckFn] = [
    check_font_generic_only,
    check_font_too_many_families,
    check_color_low_contrast,
    check_color_generic_ai_palette_1,
    check_color_generic_ai_palette_2,
    check_color_generic_ai_palette_3,
    check_color_purple_blue_gradient,
    check_layout_hero_three_cards,
    check_layout_no_max_width,
    check_layout_horizontal_overflow,
    check_layout_sideways_scroll,
    check_layout_clipped_text,
    check_layout_text_overlap,
    check_type_scale_flat,
    check_type_line_length,
    check_motion_no_reduced_motion,
    check_motion_everything_animates,
    check_motion_long_durations,
    check_motion_linear_easing,
    check_a11y_missing_alt,
    check_a11y_small_targets,
    check_a11y_heading_order,
    check_a11y_no_lang,
    check_a11y_no_focus_visible,
    check_content_lorem_ipsum,
    check_content_emoji_icons,
    check_content_placeholder_copy,
    check_perf_dom_size,
    check_perf_images_unsized,
    check_perf_large_transfer,
    check_viewport_missing,
    check_dark_no_scheme,
    check_form_native_unstyled,
]

CHECK_IDS = [
    "font.generic-only", "font.too-many-families", "color.low-contrast", "color.generic-ai-palette-1",
    "color.generic-ai-palette-2", "color.generic-ai-palette-3", "color.purple-blue-gradient",
    "layout.hero-three-cards", "layout.no-max-width", "layout.horizontal-overflow", "layout.sideways-scroll",
    "layout.clipped-text", "layout.text-overlap", "type.scale-flat",
    "type.line-length", "motion.no-reduced-motion", "motion.everything-animates", "motion.long-durations",
    "motion.linear-easing", "a11y.missing-alt", "a11y.small-targets", "a11y.heading-order", "a11y.no-lang",
    "a11y.no-focus-visible", "content.lorem-ipsum", "content.emoji-icons", "content.placeholder-copy",
    "perf.dom-size", "perf.images-unsized", "perf.large-transfer", "viewport.missing", "dark.no-scheme", "form.native-unstyled",
]


def score_of(findings: list[Finding]) -> float:
    """Weight open findings on a curve that reaches 5/10 at a penalty of 10."""
    penalty = sum(f.get("score_weight", _SEVERITY_WEIGHT.get(f.get("severity"), 1.0))
                  for f in findings if not f.get("waived"))
    return round(10.0 / (1.0 + penalty / 10.0), 2)


def _register_core() -> None:
    """The built-in checks, registered as data (``rules/core.py``) with their functions."""
    from .rules.core import CORE_RULES
    from .rules.registry import Rule, get_rule, register_rule
    for spec, fn in zip(CORE_RULES, CHECKS):
        rid, engine, scope, severity, name, description, reference, fix = spec
        if get_rule(rid) is None:
            register_rule(Rule(id=rid, engine=engine, scope=scope, severity=severity, name=name, description=description,
                               reference=reference, fix=fix, pack="core", source="vitruvius", source_id=rid, check=fn))


def ensure_rules() -> None:
    from . import rules
    _register_core()
    rules.load_packs()


def selected_rules(*, packs=None, only=None, skip=None, engines=None):
    """The registered rules a run covers: every runnable rule, narrowed by pack / id / engine."""
    from .rules.registry import all_rules
    ensure_rules()
    packs, only, skip, engines = set(packs or ()), set(only or ()), set(skip or ()), set(engines or ())
    out = []
    for rule in all_rules():
        if rule.check is None or (packs and rule.pack not in packs) or (engines and rule.engine not in engines):
            continue
        if only and rule.id not in only:
            continue
        if rule.id in skip:
            continue
        out.append(rule)
    return out


def run_lint(probe: dict, html: str, *, tokens: dict | None = None, packs=None, only=None, skip=None, engines=None) -> dict[str, Any]:
    """Run every registered rule over a probe and the page source.

    ``tokens`` is a Vitruvius design system (``tokens_get``): with it the ``ds`` rules compare the page with the system, without
    it they are skipped. ``packs`` / ``only`` / ``skip`` / ``engines`` narrow the run. Findings keep the legacy ``severity``
    (info | warn | error) and carry ``level``, ``tier`` (floor | reflex | finish), ``engine``, ``scope`` and ``pack``.
    """
    from .rules.registry import enrich
    probe = dict(probe or {})
    html = html or ""
    if tokens:
        probe["design_system"] = tokens
    rules = selected_rules(packs=packs, only=only, skip=skip, engines=engines)
    if not tokens:
        rules = [r for r in rules if r.pack != "ds"]
    findings: list[Finding] = []
    for rule in rules:
        try:
            for f in rule.check(probe, html) or []:
                findings.append(enrich(f, rule) if f.get("check_id") == rule.id or not f.get("check_id") else f)
        except Exception as error:  # noqa: BLE001 — one bad check must not sink the rest
            findings.append(enrich(_finding(rule.id, "internal", "info", "Check failed", str(error)), rule))
    counts: dict[str, int] = {"info": 0, "warn": 0, "error": 0}
    tiers: dict[str, int] = {"floor": 0, "reflex": 0, "finish": 0}
    for f in findings:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
        if f.get("tier"):
            tiers[f["tier"]] = tiers.get(f["tier"], 0) + 1
    from .design_patterns import recommend
    suggested = recommend(html, has_form=(probe.get("form_controls") or {}).get("has_form"))
    result = {"findings": findings, "score": score_of(findings), "counts": counts, "tiers": tiers, "rules_run": len(rules),
              "design_system": bool(tokens)}
    if suggested:
        result["recommended_patterns"] = suggested
    if probe.get("rendered_fonts"):
        result["rendered_fonts"] = probe["rendered_fonts"]
    return result


_register_core()

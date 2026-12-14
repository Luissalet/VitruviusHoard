"""Adapt the existing design presets to starter source files."""

from colorsys import rgb_to_hls
import re

from .. import presets
from ..canvas_colors import colors_for, seed_colors
from ..tokens import contrast_ratio

VARIANTS = {
    "ledger-ink": ("Tinta", "light"),
    "field-notes": ("Cuaderno", "light"),
    "clinic-calm": ("Calma", "light"),
    "nocturne": ("Nocturno", "dark"),
    "workshop": ("Taller", "light"),
    "orchard": ("Huerto", "light"),
    "harbor": ("Puerto", "light"),
    "civic": ("Cívico", "light"),
}
ROLES = {
    "bg": "background", "fg": "foreground", "panel": "card", "soft": "accent",
    "muted": "muted-foreground", "line": "border", "primary": "primary",
    "on-primary": "primary-foreground",
}


def color_style(record, style):
    if record["origin"] == "original":
        return re.fullmatch(r"color-([0-9a-f]{6})-(light|dark)", style)
    return None


def color_options(record, color):
    if record["origin"] != "original":
        raise ValueError("El color de marca solo está disponible en las plantillas originales.")
    seed, = seed_colors(color=color, lang="es")
    result = []
    for mode, name in (("light", "Clara"), ("dark", "Oscura")):
        colors = colors_for(seed, mode)
        ratios = {label: round(contrast_ratio(colors[fg], colors[bg]), 2) for label, fg, bg in (
            ("text", "fg", "bg"), ("accent", "primary", "bg"), ("button", "on-primary", "primary"))}
        result.append({"id": f"color-{seed[1:]}-{mode}", "mode": mode, "name": f"{name} · {seed}",
                       "seed": seed, "colors": colors, "adjusted": colors["primary"] != seed, "ratios": ratios})
    return result


def mode_for(record, style):
    custom = color_style(record, style)
    if custom:
        return custom[2]
    if style not in {"original", *VARIANTS}:
        raise ValueError("Estilo de plantilla desconocido.")
    if style == "original" or (record["origin"] == "imported" and not record.get("style_modes")):
        return record["mode"]
    return VARIANTS[style][1]


def styled_layout(layout, record, style):
    if not record.get("style_modes") or style == "original":
        return layout
    mode = mode_for(record, style)
    def theme(match):
        tag = re.sub(r'\sdata-theme="[^"]*"', "", match[0])
        if record.get("framework") == "bootstrap-kit":
            tag = re.sub(r'\sdata-bs-theme="[^"]*"', "", tag)
            tag = tag[:-1] + f' data-bs-theme="{mode}">'
        return tag[:-1] + f' data-theme="{mode}">'
    return re.sub(r"<html\b[^>]*>", theme, layout, count=1)


def options(record):
    return [{"id": "original", "name": "Original", "mode": record["mode"]}, *(
        {"id": key, "name": label, "mode": mode_for(record, key),
         "preset": key}
        for key, (label, _) in VARIANTS.items()
    )]


def preset_roles(key, mode, *, serif=False):
    preset = presets.get(key)["tokens"]
    values = {f"--vt-{label}": preset["colors"][mode][role] for label, role in ROLES.items()}
    for role, stack in preset["fonts"].items():
        if isinstance(stack, str):
            fallback = "Georgia, serif" if role == "heading" and serif else "system-ui, sans-serif"
            values[f"--vt-{role}"] = f'{stack.split(",")[0]}, {fallback}' if role != "mono" else stack
    values["--vt-radius"] = preset["radius"]["md"]
    return values


def style_roles(record, style):
    mode = mode_for(record, style)
    custom = color_style(record, style)
    key = record["preset"] if style == "original" or custom else style
    values = preset_roles(key, mode, serif=record["tone"] == "editorial")
    if custom:
        # The token sheet and generated artwork share this colour mapping.
        colors = colors_for("#" + custom[1], mode)
        values.update({f"--vt-{label}": color for label, color in colors.items()})
    return values


def css_for(record, style):
    if style == "original" and record["origin"] == "imported":
        return ""
    imported = record["origin"] == "imported"
    mode = mode_for(record, style)
    values = style_roles(record, style)
    if imported:
        values.update({
            "--font-sans": "var(--vt-body)", "--font-serif": "var(--vt-heading)",
            "--bs-body-font-family": "var(--vt-body)", "--pico-font-family": "var(--vt-body)",
            "--font-family": "var(--vt-body)", "--radius-md": "var(--vt-radius)",
            "--bs-body-bg": "var(--vt-bg)", "--bs-body-color": "var(--vt-fg)",
            "--pico-background-color": "var(--vt-bg)", "--pico-color": "var(--vt-fg)",
            "--pico-primary": "var(--vt-primary)", "--pico-primary-background": "var(--vt-primary)",
            "--pico-primary-inverse": "var(--vt-on-primary)", "--bs-border-radius": "var(--vt-radius)",
        })
    if imported and record.get("framework") == "bulma":
        primary = values["--vt-primary"].lstrip("#")
        hue, lightness, saturation = rgb_to_hls(*(int(primary[i:i+2],16) / 255 for i in (0, 2, 4)))
        values.update({
            "--bulma-primary-h": f"{hue * 360:.1f}deg",
            "--bulma-primary-s": f"{saturation * 100:.1f}%",
            "--bulma-primary-l": f"{lightness * 100:.1f}%",
            "--bulma-family-primary": "var(--vt-body)",
            "--bulma-radius": "var(--vt-radius)",
            "--bulma-text": "var(--vt-fg)",
            "--bulma-text-strong": "var(--vt-fg)",
            "--bulma-body-background-color": "var(--vt-bg)",
            "--bulma-scheme-main": "var(--vt-panel)",
        })
    if imported and record.get("framework") == "plain":
        variables = record.get("tokens", {}).get("variables", {})
        aliases = {
            "paper": "bg", "bg": "bg", "card": "panel", "surface": "panel", "surface-2": "soft",
            "text": "fg", "muted": "muted", "line": "line", "accent": "primary", "brand": "primary",
            "radius": "radius", "font-body": "body", "font-display": "heading", "font-mono": "mono",
        }
        if "--paper" in variables:
            aliases["ink"] = "fg"
        values.update({f"--{name}": f"var(--vt-{role})" for name, role in aliases.items() if f"--{name}" in variables})
        values["--starter-on-accent"] = "var(--vt-on-primary)"
    if imported and record.get("framework") == "bootstrap-kit":
        values.update({"--brand": "var(--vt-primary)", "--bs-primary-contrast": "var(--vt-on-primary)",
                       "--bs-body-bg": "var(--vt-bg)", "--bs-body-color": "var(--vt-fg)",
                       "--bs-border-radius": "var(--vt-radius)"})
    if imported and record.get("framework") == "sumi-css":
        values.update({f"--s-{key}": f"var(--vt-{role})" for key, role in {
            "primary": "primary", "on-primary": "on-primary", "bg": "bg", "surface": "soft",
            "card": "panel", "text": "fg", "muted": "muted", "border": "line",
            "border-strong": "muted", "font-body": "body", "font-heading": "heading", "radius": "radius",
        }.items()})
    if imported and record.get("framework") == "simple-css":
        values.update({f"--{key}": f"var(--vt-{role})" for key, role in {
            "bg": "bg", "accent-bg": "soft", "accent-text": "on-primary", "text": "fg",
            "text-light": "muted", "border": "line", "accent": "primary", "accent-hover": "primary",
            "sans-font": "body", "serif-font": "heading", "standard-border-radius": "radius",
        }.items()})
    rules = ":root, :root[data-theme], :root[data-bs-theme] {color-scheme:" + mode + ";"
    rules += ";".join(name + ":" + value for name, value in values.items()) + "}\n"
    if imported:
        rules += """
html body {font-family:var(--vt-body);background-color:var(--vt-bg);color:var(--vt-fg)}
h1,h2,h3 {font-family:var(--vt-heading)}
.btn-primary {--bs-btn-bg:var(--vt-primary);--bs-btn-border-color:var(--vt-primary);
  --bs-btn-color:var(--vt-on-primary);--bs-btn-hover-bg:var(--vt-primary);--bs-btn-hover-color:var(--vt-on-primary)}
.button.is-primary {background-color:var(--vt-primary);color:var(--vt-on-primary)}
"""
        if record.get("style_modes") and mode == "dark":
            rules += ":root[data-theme=dark] :is(label,legend,output,.label) {color:var(--vt-fg)}\n"
        if record.get("framework") == "tailwind":
            # Keep each utility's lightness relationship (including text on fills).
            hue = presets.get(style)["hue"]["accent"]
            rules += ":root {"+ ";".join(f"--color-{family}-{step}:oklch({light}% {chroma} {hue})"
                for family in record.get("accent_families", [])
                for step, light, chroma in [(50,98,.018),(100,95,.04),(200,90,.07),(300,83,.10),
                  (400,73,.13),(500,64,.15),(600,54,.15),(700,47,.13),(800,39,.11),(900,31,.08),(950,23,.06)]) + "}\n"
    return rules

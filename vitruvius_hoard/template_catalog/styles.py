"""Adapt the existing design presets to starter source files."""

from .. import presets

VARIANTS = {
    "ledger-ink": ("Tinta", "light"),
    "field-notes": ("Cuaderno", "light"),
    "clinic-calm": ("Calma", "light"),
    "nocturne": ("Nocturno", "dark"),
    "workshop": ("Taller", "light"),
}
ROLES = {
    "bg": "background", "fg": "foreground", "panel": "card", "soft": "accent",
    "muted": "muted-foreground", "line": "border", "primary": "primary",
    "on-primary": "primary-foreground",
}

def options(record):
    return [{"id": "original", "name": "Original", "mode": record["mode"]}, *(
        {"id": key, "name": label, "mode": record["mode"] if record["origin"] == "imported" else mode,
         "preset": key}
        for key, (label, mode) in VARIANTS.items()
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


def css_for(record, style):
    if style not in {"original", *VARIANTS}:
        raise ValueError("Estilo de plantilla desconocido.")
    if style == "original" and record["origin"] == "imported":
        return ""
    imported = record["origin"] == "imported"
    key = record.get("preset") if style == "original" else style
    mode = record["mode"] if style == "original" or imported else VARIANTS[key][1]
    values = preset_roles(key, mode, serif=record["tone"] == "editorial")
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
    rules = ":root, :root[data-theme], :root[data-bs-theme] {color-scheme:" + mode + ";"
    rules += ";".join(name + ":" + value for name, value in values.items()) + "}\n"
    if imported:
        rules += """
html body {font-family:var(--vt-body);background-color:var(--vt-bg);color:var(--vt-fg)}
h1,h2,h3 {font-family:var(--vt-heading)}
.btn-primary {--bs-btn-bg:var(--vt-primary);--bs-btn-border-color:var(--vt-primary);
  --bs-btn-color:var(--vt-on-primary)}
"""
        if record.get("framework") == "tailwind":
            # Keep each utility's lightness relationship (including text on fills).
            hue = presets.get(key)["hue"]["accent"]
            rules += ":root {"+ ";".join(f"--color-{family}-{step}:oklch({light}% {chroma} {hue})"
                for family in record.get("accent_families", [])
                for step, light, chroma in [(50,98,.018),(100,95,.04),(200,90,.07),(300,83,.10),
                  (400,73,.13),(500,64,.15),(600,54,.15),(700,47,.13),(800,39,.11),(900,31,.08),(950,23,.06)]) + "}\n"
    return rules

"""Library of editable HTML fragments and one-click surface treatments."""

from html import escape
import re
from uuid import uuid4

import tinycss2

SURFACE = "var(--vt-panel, var(--surface, var(--panel, Canvas)))"
INK = "var(--vt-fg, var(--ink, var(--text, CanvasText)))"
ACCENT = "var(--vt-primary, var(--accent, Highlight))"
LINE = "var(--vt-line, var(--line, var(--border, color-mix(in srgb, currentColor 24%, transparent))))"

MATERIALS = {
    "glass": {
        "background": (f"linear-gradient(145deg, #ffffff73, #ffffff12 45%, #638fb84a) "
                       f"color-mix(in srgb, {SURFACE} 52%, #75accb88)"),
        "backdrop-filter": "blur(14px) saturate(135%)",
        "border": "1px solid #81a5bd",
        "box-shadow": "inset 0 1px 1px #ffffffd9, inset 0 -1px 2px #4c759852, 0 6px 18px #21384a29",
    },
    "matte": {"background": SURFACE, "border": f"1px solid {LINE}", "box-shadow": "none"},
    "metal": {
        "background": "linear-gradient(165deg, #f8fafc, #a4adb8 48%, #e6eaef 54%, #bbc3cf)",
        "color": "#16212d",
        "border": "1px solid #84909f",
        "box-shadow": "inset 0 1px #fff",
    },
    "paper": {
        "background": "#faf5e8",
        "color": "#362d22",
        "border": "1px solid #d6cbb3",
        "box-shadow": "0 2px 4px #473b2824",
    },
    "neon": {
        "background": "#151723",
        "color": "#f8fbff",
        "border": f"1px solid {ACCENT}",
        "box-shadow": f"0 0 14px color-mix(in srgb, {ACCENT} 65%, transparent)",
    },
    "soft": {
        "background": SURFACE,
        "box-shadow": "4px 4px 12px #0002, -3px -3px 9px #fff4",
        "border": f"1px solid {LINE}",
    },
    "outline": {"background": "transparent", "border": "2px solid currentColor", "box-shadow": "none"},
}


def material_styles(name):
    if name not in MATERIALS:
        raise ValueError("Material desconocido / Unknown material")
    defaults = {"backdrop-filter": "none"}
    if name != "glass":
        defaults["color"] = "inherit"
    return {**defaults, **MATERIALS[name]}


def material_style(authored, name):
    """Keep authored declarations around the preset so normal CSS order decides overrides."""
    styles = {} if name == "none" else material_styles(name)
    return _preset_style(authored, "material", name, styles)


def shape_style(authored, name, tag, diameter=None):
    radii = {"square": "0", "rounded": "12px", "pill": "999px", "circle": "50%"}
    if name not in radii:
        raise ValueError("Forma desconocida / Unknown shape")
    styles = {"border-radius": radii[name], "aspect-ratio": "1" if name == "circle" else "auto"}
    if name == "circle":
        if diameter:
            styles.update(width=diameter, height=diameter)
        else:
            styles.update({"height": "auto", "min-height": "0"})
    if name == "pill" and tag in {"article", "aside", "div", "footer", "form", "header", "main", "nav", "section"}:
        # Keep a text rectangle clear of the rounded corners, including on narrow cards.
        styles.update({"border-radius": "8rem", "padding-inline": "clamp(1.25rem, 15%, 2.5rem)",
                       "padding-block": "clamp(1.25rem, 15%, 2.5rem)"})
    styles["box-sizing"] = "border-box"
    return _preset_style(authored, "shape", name, styles)


def _preset_style(authored, kind, name, styles):
    base = authored
    if f"/* canvas-{kind} */" in authored:
        # A quoted custom property can contain the same characters. Only top-level CSS
        # comments delimit our block; keep the surrounding source spelling intact.
        lines = [0, *(match.end() for match in re.finditer(r"\r\n|[\r\n\f]", authored))]
        start = None
        for token in tinycss2.parse_component_value_list(authored):
            if token.type != "comment":
                continue
            offset = lines[token.source_line - 1] + token.source_column - 1
            if token.value == f" canvas-{kind} ":
                start = offset
            elif token.value == f" /canvas-{kind} " and start is not None:
                end = authored.find("*/", offset)
                base = authored[:start] + (authored[end + 2:] if end >= 0 else "")
                break
    if name == "none":
        return base
    declarations = tinycss2.parse_declaration_list(base, skip_comments=True, skip_whitespace=True)
    important = {d.lower_name for d in declarations if d.type == "declaration" and d.important}
    separator = ";" if base.strip() and not base.rstrip().endswith(";") else ""
    block = [f"/* canvas-{kind} */--canvas-{kind}:{name};"]
    for prop, value in styles.items():
        priority = " !important" if any(p == prop or p.startswith(prop + "-") for p in important) else ""
        block.append(f"{prop}:{value}{priority};")
    return base + separator + "".join(block) + f"/* /canvas-{kind} */"


def component_markup(kind, lang, label=None):
    """Create standalone elements using the project cascade and token fallbacks."""
    es = lang == "es"

    def words(en, spanish):
        return spanish if es else en

    names = {
        "button": words("Button", "Botón"),
        "button-group": words("Actions", "Acciones"),
        "topbar": words("Top bar", "Barra superior"),
        "sidebar": words("Side bar", "Barra lateral"),
        "tabs": words("Tabs", "Pestañas"),
        "card": words("Card", "Tarjeta"),
        "list": words("List", "Lista"),
        "table": words("Table", "Tabla"),
        "form": words("Form", "Formulario"),
        "field": words("Field", "Campo"),
        "image": words("Image", "Imagen"),
        "icon": words("Icon", "Icono"),
        "text": words("Text", "Texto"),
        "scroll": words("Scrollable area", "Zona desplazable"),
        "modal": words("Dialog", "Diálogo"),
        "divider": words("Divider", "Separador"),
    }
    if kind not in names:
        raise ValueError("Componente desconocido / Unknown component")
    title = escape(label or names[kind], quote=True)
    identity = "v-" + uuid4().hex[:12]
    attr = f'data-vid="{identity}"'
    gap = "var(--space-3, .75rem)"
    box = f"padding:var(--space-4, 1rem);background:{SURFACE};color:{INK};border:1px solid {LINE};border-radius:var(--radius, .5rem)"
    row = f"display:flex;align-items:center;gap:{gap};flex-wrap:wrap"

    def button(text):
        return f'<button type="button">{text}</button>'

    first, second = words("First", "Primero"), words("Second", "Segundo")
    activate = (
        "const chosen=event.target.closest('[role=tab]');if(!chosen)return;"
        "for(const tab of this.querySelectorAll('[role=tab]')){const active=chosen===tab;"
        "tab.setAttribute('aria-selected',active);tab.tabIndex=active?0:-1;"
        "const panel=document.getElementById(tab.getAttribute('aria-controls'));if(panel)panel.hidden=!active;}"
    )
    keys = (
        "if(!['ArrowLeft','ArrowRight','Home','End'].includes(event.key))return;event.preventDefault();"
        "const tabs=Array.from(this.querySelectorAll('[role=tab]'));const i=tabs.indexOf(event.target);"
        "const next=tabs[event.key==='Home'?0:event.key==='End'?tabs.length-1:"
        "(i+tabs.length+(event.key==='ArrowRight'?1:-1))%tabs.length];next.focus();next.click();"
    )
    tabs = (
        f'<section {attr}><div style="{row}" role="tablist" aria-label="{title}" onclick="{activate}" onkeydown="{keys}">'
        f'<button role="tab" type="button" id="{identity}-a" aria-controls="{identity}-one" aria-selected="true">{first}</button>'
        f'<button role="tab" type="button" id="{identity}-b" aria-controls="{identity}-two" aria-selected="false" tabindex="-1">{second}</button>'
        f'</div><div role="tabpanel" aria-labelledby="{identity}-a" id="{identity}-one">{first}</div>'
        f'<div role="tabpanel" aria-labelledby="{identity}-b" id="{identity}-two" hidden>{second}</div></section>'
    )
    snippets = {
        "button": f'<button {attr} type="button">{title}</button>',
        "button-group": f'<div {attr} role="group" aria-label="{title}" style="{row}">{button(first)} {button(second)}</div>',
        "topbar": f'<header {attr} style="{row};{box}"><strong>{title}</strong></header>',
        "sidebar": f'<aside {attr} style="{box};min-width:9rem"><strong>{title}</strong></aside>',
        "tabs": tabs,
        "card": f'<article {attr} style="{box}"><h3>{title}</h3><p>{words("Content", "Contenido")}</p></article>',
        "list": f'<ul {attr} aria-label="{title}"><li>{first}</li><li>{second}</li></ul>',
        "table": f'<table {attr}><caption>{title}</caption><thead><tr><th scope="col">{words("Name", "Nombre")}</th></tr></thead><tbody><tr><td>{first}</td></tr></tbody></table>',
        "form": f'<form {attr} aria-label="{title}"><label>{words("Name", "Nombre")} <input name="name"></label> <button type="submit">{words("Send", "Enviar")}</button></form>',
        "field": f'<label {attr}>{title} <input name="{identity}"></label>',
        "image": f'<img {attr} alt="{title}" width="240" height="144" src="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 240 144%27%3E%3Crect width=%27240%27 height=%27144%27 fill=%27%23dbe6eb%27/%3E%3Cpath d=%27M0 130L84 44l48 52 33-32 75 80H0z%27 fill=%27%23789099%27/%3E%3C/svg%3E">',
        "icon": f'<svg {attr} aria-label="{title}" role="img" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m5 12 4 4 10-10"/></svg>',
        "text": f"<p {attr}>{title}</p>",
        "scroll": f'<section {attr} aria-label="{title}" tabindex="0" style="overflow:auto;max-height:12rem;{box}"><p>{title}</p></section>',
        "modal": f'<div {attr}><button type="button" commandfor="{identity}-dialog" command="show-modal">{title}</button><dialog id="{identity}-dialog"><p>{title}</p><form method="dialog"><button>{words("Close", "Cerrar")}</button></form></dialog></div>',
        "divider": f'<hr {attr} aria-label="{title}">',
    }
    return identity, snippets[kind]

"""Recolour a small, unambiguous set of root variables without rebuilding a page."""
from __future__ import annotations

from functools import lru_cache
import re

from .hoard_link.agentkit import AppError
from .template_catalog.styles import ROLES, VARIANTS, preset_roles
from .tokens import contrast_ratio

_FILES = ("assets/starter-tokens.css", "assets/style.css")
_ROOT = re.compile(r"\s*(:root(?:, :root\[data-theme\], :root\[data-bs-theme\])?\s*\{([^{}]{1,1024})\})")
_HEX = re.compile(r"#[a-fA-F0-9]{6}")
_FAMILIES = (
    {"--vt-" + name: name for name in ROLES},
    {"--surface": "bg", "--ink": "fg", "--accent": "primary"},
    {"--bg": "bg", "--fg": "fg", "--primary": "primary", "--on-primary": "on-primary",
     "--muted": "muted", "--line": "line", "--panel": "panel", "--soft": "soft"},
)


def palette_source(files):
    """Recognise only simple literal declarations in the first rule of a project sheet."""
    path = next((name for name in _FILES if name in files), None)
    if not path:
        return None
    source = files[path]
    root = _ROOT.match(source)
    if not root or source.count(root[1]) != 1 or any(c in root[2] for c in ("/*", "\\", "!")):
        return None
    values = {}
    for part in root[2].split(";"):
        if not part.strip():
            continue
        name, _, value = part.partition(":")
        name, value = name.strip(), value.strip()
        if not re.fullmatch(r"(?:--)?[\w-]+", name) or not value or name in values:
            return None
        if value.count('"') % 2 or value.count("'") % 2:
            return None
        values[name] = value
    families = [family for family in _FAMILIES
                if {"bg", "fg", "primary"} <= {role for key, role in family.items() if key in values}]
    if len(families) != 1:
        return None
    roles = {key: role for key, role in families[0].items() if key in values}
    if not all(_HEX.fullmatch(values[key]) for key in roles):
        return None
    if "color-scheme" in values:
        if values["color-scheme"] not in ("light", "dark"):
            return None
        roles["color-scheme"] = "scheme"
    # A second declaration (including in a media query) needs manual review.
    declarations = re.compile(r"(?:^|[;{])\s*(" + "|".join(map(re.escape, roles)) + r")\s*:\s*([^;}]*?)(?=\s*[;}])")
    if len(declarations.findall(root[1])) != len(roles):
        return None
    if re.search(r"(?<![\w-])(?:" + "|".join(map(re.escape, roles)) + r")\s*:", source[root.end():]):
        return None
    return path, root[1], roles, {name: values[name] for name in roles}, declarations


@lru_cache(maxsize=16)
def _colors(preset, scheme):
    values = preset_roles(preset, scheme)
    return {role: values["--vt-" + role] for role in ROLES}


def _sample(roles, values):
    colors = {role: values[name] for name, role in roles.items()}
    ratios = {}
    for key, fg, bg in (("text", "fg", "bg"), ("accent", "primary", "bg"),
                        ("muted", "muted", "bg"), ("button", "on-primary", "primary")):
        if fg in colors and bg in colors:
            ratios[key] = round(contrast_ratio(colors[fg], colors[bg]), 2)
    return {"values": values, "ratios": ratios,
            "swatches": [colors[key] for key in ("bg", "fg", "primary")]}


def _option(project, source, scheme, key, label, colors, patches):
    path, old, roles, _, declarations = source
    values = {name: scheme if role == "scheme" else colors[role] for name, role in roles.items()}
    choice = {"id": f"{key}-{scheme}", "scheme": scheme, "name": label, **_sample(roles, values)}
    if patches:
        def replace(match):
            return match[0][:match.start(2) - match.start()] + values[match[1]]

        choice["patch"] = {"id": project["id"], "expected_revision": project["selected_revision"],
                           "file": path, "old": old, "new": declarations.sub(replace, old)}
    return choice


def palette_options(project, source, *, patches=False, seeds=None):
    path, _, roles, saved, _ = source
    options = []
    for scheme in ("light", "dark"):
        if seeds:
            from .canvas_colors import colors_for
            for seed in seeds:
                colors = colors_for(seed, scheme)
                choice = _option(project, source, scheme, "color-" + seed[1:], seed, colors, patches)
                options.append({**choice, "seed": seed, "adjusted": colors["primary"] != seed})
        else:
            for preset, (label, _) in VARIANTS.items():
                options.append(_option(project, source, scheme, preset, label, _colors(preset, scheme), patches))
    return {"file": path, "revision": project["selected_revision"],
            "current": _sample(roles, saved), "options": options}


def sample_palette(project, *, color=None, data_url=None, lang="en", patches=False):
    from .canvas_colors import seed_colors

    source = palette_source(project["files"])
    if not source:
        raise LookupError("No compatible palette")
    seeds = seed_colors(color, data_url, lang)
    return {"seeds": seeds, **palette_options(project, source, seeds=seeds, patches=patches)}


async def host_sample_palette(runtime, args):
    import asyncio

    project = await runtime.call("app_project_get", {"id": args["id"]})
    if not project.get("palette_file"):
        raise ValueError("No compatible palette")
    selected = await runtime.call("app_project_get", {"id": args["id"], "revision": project["revision"],
                                                       "file_paths": [project["palette_file"]]})
    return await asyncio.to_thread(sample_palette, selected, color=args.get("color"),
                                   data_url=args.get("data_url"), patches=True)


def apply_palette(projects, project_id, expected_revision, choice_id, lang):
    from .app_project_results import source_summary

    project = projects.get(project_id)
    if project["revision"] != expected_revision:
        raise AppError("conflict", "Vuelve a abrir la paleta. La página ha cambiado." if lang == "es"
                       else "Reopen the palette. The page has changed.", status=409)
    source = palette_source(project["files"])
    if not source:
        raise ValueError("No compatible palette")
    match = re.fullmatch(r"color-([0-9a-f]{6})-(?:light|dark)", choice_id)
    seeds = ["#" + match[1]] if match else None
    options = palette_options(project, source, patches=True, seeds=seeds)["options"]
    patch = next((row["patch"] for row in options if row["id"] == choice_id), None)
    if not patch:
        raise ValueError("Unknown palette")
    saved, paths = projects.patch(project_id, expected_revision, [patch], lang=lang, author={"kind": "person"})
    return source_summary(saved, changed_paths=paths)

"""Responsive canvas presets shared by the preview inspector and exported HTML."""
from __future__ import annotations

import re

LIMITS = (480, 768, 1024)
PRESETS = {
    "fit": {"box-sizing": "border-box", "min-width": "0", "max-width": "100%"},
    "wrap": {"white-space": "normal", "overflow-wrap": "anywhere", "min-width": "0"},
    "grow": {"height": "auto", "max-height": "none"},
    "stack": {"display": "flex", "flex-direction": "column", "flex-wrap": "nowrap"},
    "flow": {"display": "flex", "flex-direction": "row", "flex-wrap": "wrap"},
}


def rule(name, limit):
    body = " ".join(f"{key}: {value} !important;" for key, value in PRESETS[name].items())
    return f'@media (max-width: {limit}px) {{ [data-canvas-adapt~="{name}-{limit}"] {{ {body} }} }}'


def stylesheet():
    # A narrower breakpoint wins over a broader one regardless of edit order.
    css = "\n".join(rule(name, limit) for limit in reversed(LIMITS) for name in PRESETS)
    return f'<style data-canvas-breakpoints>\n{css}\n</style>'


def ensure_stylesheet(page, node):
    host = node.file if node.file.startswith("public/") or "layout.html" not in page.files else "layout.html"
    source = page.files[host]
    tags = page.parse(host).tags
    existing = [t for t in tags if t.name == "style" and "data-canvas-breakpoints" in dict(t.attrs)]
    if existing:
        if len(existing) != 1 or source[existing[0].start:existing[0].end].replace("\r\n", "\n") != stylesheet():
            raise ValueError("La hoja de adaptación cambió / The breakpoint stylesheet was edited")
        return
    head = next((t for t in tags if t.name == "head" and t.end is not None), None)
    if head:
        point = source.rfind("</", head.start, head.end)
    else:
        body = next((t for t in tags if t.name == "body"), None)
        first = re.match(r"\ufeff?\s*(?:<!doctype[^>]*>\s*)?(?:<html\b[^>]*>)?", source, re.I)
        point = body.start if body else first.end()
    page.files[host] = source[:point] + stylesheet() + source[point:]


def adapt(page, node, op):
    if op.value not in PRESETS or op.max_width not in LIMITS:
        raise ValueError("Elige un ajuste y un ancho máximo / Choose a preset and a maximum width")
    tag = page.locate(node)
    if tag.name in {"script", "style", "head", "meta", "link", "template", "title"}:
        raise ValueError("Elige una pieza visible / Choose a visible element")
    before = (dict(tag.attrs).get("data-canvas-adapt") or "").split()
    token = f"{op.value}-{op.max_width}"
    after = before.copy()
    if op.enabled:
        # Stack and flow express different layouts at the same width.
        if op.value in {"flow", "stack"}:
            other = "flow" if op.value == "stack" else "stack"
            after = [item for item in after if item != f"{other}-{op.max_width}"]
        if token not in after:
            after.append(token)
        ensure_stylesheet(page, node)
    else:
        after = [item for item in after if item != token]
    if before != after:
        page.attribute(node, "data-canvas-adapt", " ".join(after) or None)

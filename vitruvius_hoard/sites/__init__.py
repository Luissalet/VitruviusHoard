"""A website made on the canvas: its pages, the pieces they share and the content that fills them.

It is all ordinary project source (``pages/``, ``pieces/``, ``content/`` and ``site.json``), so the history, the preview and
every canvas tool work on it as on any other project. :func:`settle` is the step that each save goes through."""

from __future__ import annotations


def settle(previous, files, *, keep=None):
    """`files` with every linked piece and every list up to date after a change. Returns the same object when nothing moves."""
    if not any(name.startswith(("pieces/", "content/")) for name in files):
        return files
    from . import content, linked, pages

    site = pages.read_site(files)
    lang = pages.language(files)
    free = {key for key, row in site["pieces"].items() if isinstance(row, dict) and row.get("each")}
    files = content.absorb(previous, files, lang, keep)
    files = linked.spread(previous, files, free=free)
    return content.refresh(previous, files, lang)

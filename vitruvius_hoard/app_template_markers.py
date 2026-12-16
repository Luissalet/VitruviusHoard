"""Markers a project's templates use that its runtime does not fill, so ``{{id}}`` never reaches a page in silence."""
from __future__ import annotations

import json
import re
from pathlib import PurePosixPath

MARKER = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}")
SEGMENT = re.compile(r"\[([A-Za-z_][A-Za-z0-9_]*)\]")
COMMON = {"name", "description", "query"}
RECORDS = {"table", "form", "count", "record_title"}
# A client template keeps its own markers for a script to fill.
CLIENT = re.compile(r"<(script|template)\b.*?</\1\s*>", re.I | re.S)


def unknown_markers(files: dict[str, str]) -> list[dict]:
    """[{file, marker, line, use, available}] for every unfilled marker of ``layout.html`` and ``pages/**/*.html``."""
    try:
        typed = json.loads(files.get("project.json", "{}")).get("format") == "vitruvius-app/v2"
    except (ValueError, AttributeError):
        return []
    common = COMMON | (set() if typed else RECORDS)
    pages = {name: set(SEGMENT.findall(str(PurePosixPath(name).with_suffix("")))) for name in files
             if name.startswith("pages/") and name.endswith(".html")}
    every = set().union(*pages.values()) if pages else set()
    out = []
    for name, segments in {"layout.html": every, **pages}.items():
        source = files.get(name)
        if not isinstance(source, str) or "{{" not in source:
            continue
        known = common | {"param_" + segment for segment in segments} | ({"content"} if name == "layout.html" else set())
        visible = CLIENT.sub(lambda match: re.sub(r"[^\n]", " ", match[0]), source)
        seen = set()
        for match in MARKER.finditer(visible):
            marker = match[1]
            if marker in known or marker in seen:
                continue
            seen.add(marker)
            use = "param_" + marker if marker in segments else None
            if use is None and marker.startswith("param_") and len(segments) == 1:
                use = "param_" + next(iter(segments))
            row = {"file": name, "marker": match[0], "line": source.count("\n", 0, match.start()) + 1, "available": ["{{" + key + "}}" for key in sorted(known)]}
            if use:
                row["use"] = "{{" + use + "}}"
            out.append(row)
    return out

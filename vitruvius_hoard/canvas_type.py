"""Responsive type suggestions from isolated browser measurements."""
from __future__ import annotations

from collections import defaultdict


def fluid_size(first, last, small, large):
    """CSS interpolation bounded at the first and last measured viewport."""
    if small == large:
        return f"{small}px"
    slope = (large - small) / (last - first)
    return f"clamp({small}px, calc({small - first * slope:.6f}px + {100 * slope:.6f}vw), {large}px)"


def _fit(samples):
    if not any(item.get("needs_fit") for item in samples.values()):
        return None
    caps = {width: item.get("cap", 0) for width, item in samples.items()}
    first, last = min(caps), max(caps)
    if first == last or min(caps.values()) < 20:
        return None
    # Maximise the mean of both endpoints subject to *every* width's cap.
    # A two-column tablet layout can be narrower than the phone layout.
    def upper(low):
        return min(low + (cap - low) * (last - first) // (width - first)
                   for width, cap in caps.items() if width != first)

    small, large = max(((low, upper(low)) for low in range(20, min(caps.values()) + 1)),
                       key=lambda pair: (sum(pair), pair[0]))
    return {"from_width": first, "to_width": last, "from_px": small, "to_px": large,
            "styles": {"font-size": fluid_size(first, last, small, large)}}


def _ratio(lines):
    return round(100 * min(lines) / max(lines))


def _add_balance(matches):
    """Offer one normal CSS declaration only when it helps without a measured trade-off."""
    if len(matches) < 2:
        return
    improved = False
    for sample, heading in matches.values():
        before = heading.get("line_px")
        after = sample.get("balanced_px")
        if not before or not after or len(after) != len(before) or min(after) <= 0:
            return
        if min(after) / max(after) < min(before) / max(before):
            return
        if _ratio(before) < 67 and _ratio(after) >= _ratio(before) + 12:
            improved = True
    if improved:
        for sample, heading in matches.values():
            heading["balance"] = {
                "line_px": sample["balanced_px"], "ratio_pct": _ratio(sample["balanced_px"]),
                "styles": {"text-wrap-style": "balance"},
            }


def add_headings(rows, layouts, revision):
    """Require one identical, editable literal heading on the same page at all widths."""
    groups = defaultdict(dict)
    for row in rows:
        width = row["width"]
        entries = layouts.get(str(width), {}).get("headings", [])
        if "error" in row or not entries:
            continue
        row["headings"] = headings = []
        for sample in entries:
            heading = {"element": sample["el"], "text": sample["text"][:80], "lines": sample["lines"],
                       "font_px": sample["size"], "available_px": sample["space"]}
            if (lines := sample.get("line_px")) and len(lines) == sample["lines"] and min(lines) > 0:
                # Preserve the complete measured text for the live preview guard.
                heading.update(text=sample["text"], line_px=lines, ratio_pct=_ratio(lines))
            headings.append(heading)
            if target := sample.get("target"):
                heading["target"] = {**target, "revision": revision}
                key = (row["page"], target["vsrc"], target["tag"], sample["text"])
                groups[key][width] = (sample, heading)

    for matches in groups.values():
        if len(matches) == len(rows):
            _add_balance(matches)
            fit = _fit({width: sample for width, (sample, _) in matches.items()})
            if fit:
                for _, heading in matches.values():
                    heading["fit"] = fit

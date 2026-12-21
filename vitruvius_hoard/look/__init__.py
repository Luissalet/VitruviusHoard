"""Does a screen look generated? Faults with their place, measured in the DOM and in the picture, without a model.

``check`` and ``report`` are self-contained (``check.py`` + ``probe.js`` + ``limits.json``): the folder runs on its own.
``service`` keeps the reports of the app."""

from .check import PROFILES, RULES, as_text, check, check_page, limits, look_at_picture, report

__all__ = ["PROFILES", "RULES", "as_text", "check", "check_page", "limits", "look_at_picture", "report"]

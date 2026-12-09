"""How Vitruvius mounts the shared copilot relay: its options, kept in the app instead of in the vendored package."""
import logging
import os

from .copilot_canvas import stream_hook
from .copilot_canvas_page import LAUNCHER_JS
from .hoard_link.copilot import PANEL_LOAD_TIMEOUT, RELAY_HEADER_TIMEOUT

#: The design app's relay: the live canvas's stream hook, the endpoints probed together with a short head start for the
#: preferred one, bounded waits for an answer's headers and for the panel module, and the shared launcher followed by
#: the live canvas's page script (``copilot_canvas_page``).
RELAY_OPTIONS = dict(stream_hook=stream_hook, probe_head_start=0.15, header_timeout=RELAY_HEADER_TIMEOUT,
                     panel_timeout=PANEL_LOAD_TIMEOUT, launcher_js=LAUNCHER_JS)


def install_app_copilot(app, data_dir, *, app_name):
    """Give the design app the copilot with ``RELAY_OPTIONS`` before ``install_spa`` would add the plain one.

    Same rules as the shared automatic install: ``HOARD_COPILOT=0`` leaves it out, an app that already has a relay keeps
    it, and a failure is logged without stopping the app."""
    if os.environ.get("HOARD_COPILOT", "1").strip().lower() in ("0", "false", "no", "off"):
        return
    try:
        from .hoard_link.copilot import has_copilot, install_copilot
        if not has_copilot(app):
            install_copilot(app, "vitruvius", data_dir, app_name=app_name, **RELAY_OPTIONS)
    except Exception:  # noqa: BLE001 - the copilot is an addition; it must not stop the app
        logging.getLogger("vitruvius").warning("copilot not installed", exc_info=True)

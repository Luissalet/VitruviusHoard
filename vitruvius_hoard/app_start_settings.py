"""Store the validated starting state of an interactive original as one project edit."""
import json
import re

from .app_project_results import source_summary
from .app_source_map import _HTML
from .hoard_link.agentkit import AppError

# The six footprints in Estancia's room-art.js, in centimetres.
FOOTPRINTS = ((220, 90), (90, 90), (120, 60), (150, 40), (60, 60), (50, 50))


def _int(value, low, high, step=1):
    return type(value) is int and low <= value <= high and value % step == 0


def _song(data):
    return (set(data) == {"bpm", "swing", "rows", "mute"} and
            _int(data["bpm"], 60, 180) and _int(data["swing"], 0, 60) and
            isinstance(data["mute"], str) and re.fullmatch("[01]{4}", data["mute"]) and
            isinstance(data["rows"], list) and len(data["rows"]) == 4 and
            all(isinstance(row, str) and re.fullmatch("[012]{16}", row) for row in data["rows"]))


def _room(data):
    room = data.get("room")
    if not (set(data) == {"room", "plan", "grid"} and isinstance(data["plan"], bool) and isinstance(data["grid"], bool) and
            isinstance(room, dict) and set(room) == {"w", "d", "rug", "items"} and
            type(room["rug"]) is bool and isinstance(room["items"], list) and len(room["items"]) <= 18 and
            all(_int(room[key], 300, 700, 10) for key in ("w", "d"))):
        return False
    boxes = []
    for item in room["items"]:
        if not (isinstance(item, dict) and set(item) == {"kind", "finish", "r", "x", "y"} and
                _int(item["kind"], 0, len(FOOTPRINTS) - 1) and _int(item["finish"], 0, 5) and
                _int(item["r"], 0, 3) and all(_int(item[key], 0, 700, 10) for key in ("x", "y"))):
            return False
        x, y = item["x"], item["y"]
        w, d = FOOTPRINTS[item["kind"]]
        if item["r"] % 2:
            w, d = d, w
        if x + w > room["w"] or y + d > room["d"]:
            return False
        if any(x < right and y < bottom and x + w > left and y + d > top for left, top, right, bottom in boxes):
            return False
        boxes.append((x, y, x + w, y + d))
    return True


def _programme(data):
    prices = data.get("prices")
    shows = data.get("performances")
    if not (set(data) == {"prices", "performances"} and isinstance(prices, list) and len(prices) == 3
            and all(_int(price, 0, 9999) for price in prices) and isinstance(shows, list) and 1 <= len(shows) <= 8):
        return False
    seen = set()
    for show in shows:
        if not isinstance(show, dict) or set(show) != {"label", "taken"}:
            return False
        label, taken = show["label"], show["taken"]
        # Match the generated page's JS string length, including non-BMP characters.
        if (not isinstance(label, str) or re.search(r"[\x00-\x1f\ud800-\udfff\ufeff]", label)
                or len(label.encode("utf-16-le")) > 96 or not label.strip() or label.strip() in seen):
            return False
        seen.add(label.strip())
        if not isinstance(taken, str) or re.search(r"[^A-H0-9 \n\r\t]", taken):
            return False
        if not all(re.fullmatch(r"[A-H](?:[1-9]|10)", seat) for seat in taken.split()):
            return False
    return True


VALIDATORS = {"pulso": _song, "estancia": _room, "platea": _programme}


def _block(project):
    """Only replace the contents of a single inert JSON script in the original head."""
    template = project["template"]
    if template in VALIDATORS:
        source = project["files"]["layout.html"]
        key = template + "-v1"
        tags = [t for t in _HTML(source).tags if ("id", key) in t.attrs]
        if len(tags) == 1:
            tag = tags[0]
            if (tag.name == "script" and tag.parent and tag.parent[0] == "head" and tag.end and
                    len(tag.attrs) == 2 and ("type", "application/json") in tag.attrs and len(tag.text) == 1):
                return tag.text[0]
    raise AppError("unsupported_start", "This project has no compatible starting state. / "
                   "Este proyecto no admite guardar el inicio.", status=400)


def _check(template, data):
    if not isinstance(data, dict) or not VALIDATORS[template](data):
        if template == "platea":
            raise AppError("invalid_start", "Check the Platea prices, show names and occupied seats in layout.html. / "
                           "Revisa los precios, los nombres de las funciones y las butacas ocupadas en layout.html.", status=400)
        raise AppError("invalid_start", "Check the pattern or the furniture and room measurements. / "
                       "Comprueba el patrón o las medidas y la colocación de los muebles.", status=400)


def _current(projects, project_id, revision):
    project = projects.get(project_id)
    if project["revision"] != revision:
        raise AppError("conflict", "The project changed. Check the preview again. / "
                       "El proyecto ha cambiado. Vuelve a comprobar la vista previa.",
                       status=409, details={"revision": project["revision"]})
    return project


def _stored(raw):
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        return None


def _programme_settings(raw):
    # The editor owns only the two known keys. Never drop manually added data.
    def unique_keys(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError
        return dict(pairs)

    try:
        saved = json.loads(raw, object_pairs_hook=unique_keys)
    except (ValueError, RecursionError):
        saved = None
    _check("platea", saved)
    return saved


def live_start(projects, project_id):
    # The programme is project data. Visitor selections belong to a single browser session.
    project = projects.get(project_id)
    if project["template"] == "platea":
        from .template_catalog.platea import SHOWS

        left, right = _block(project)
        saved = _programme_settings(project["files"]["layout.html"][left:right])
        return {"id": project_id, "revision": project["revision"], "template": "platea",
                "start_settings": saved, "example_settings": SHOWS, "uses_example": saved == SHOWS}

    response = projects.canvas.start_settings(project_id)
    data = response.get("result")
    if not response.get("ok") or not isinstance(data, dict):
        error = response.get("error") or {}
        multiple = error.get("code") == "multiple_previews"
        raise AppError("multiple_previews" if multiple else "no_start_preview",
                       "Keep one preview open for this project. / Deja una sola vista previa del proyecto abierta."
                       if multiple else "Open the interactive preview and try again. / "
                       "Abre la vista previa interactiva y vuelve a intentarlo.", status=409)
    project = _current(projects, project_id, data.get("revision"))
    left, right = _block(project)
    template = project["template"]
    saved, live = data.get("saved_settings"), data.get("start_settings")
    _check(template, live)
    _check(template, saved)
    result = {"id": project_id, "revision": project["revision"], "template": template,
              "start_settings": live, "saved_settings": saved, "changed": saved != live,
              "uses_example": _stored(project["files"]["layout.html"][left:right]) == {}}
    if template == "estancia":
        result["footprints"] = FOOTPRINTS
    return result


def save_start(projects, project_id, revision, settings, *, author, actor=None):
    """An empty object restores the starter's own example."""
    with projects.lock:
        project = _current(projects, project_id, revision)
        left, right = _block(project)
        if settings != {}:
            _check(project["template"], settings)
        source = project["files"]["layout.html"]
        if project["template"] == "platea":
            from .template_catalog.platea import SHOWS

            previous = _programme_settings(source[left:right])
            settings = settings or SHOWS
            if previous == settings:
                return source_summary(project, changed_paths=[])
            # Keep the template's field order even if an MCP client reorders JSON keys.
            programme = {
                "prices": settings["prices"],
                "performances": [{"label": show["label"], "taken": show["taken"]}
                                 for show in settings["performances"]],
            }
            encoded = json.dumps(programme, ensure_ascii=False, indent=2)
            encoded = encoded.replace("<", r"\u003c").replace("{{", r"\u007b\u007b")
        else:
            encoded = json.dumps(settings, separators=(",", ":"), sort_keys=True)
            previous = _stored(source[left:right])
            if previous == settings and (settings == {} or VALIDATORS[project["template"]](previous)):
                return source_summary(project, changed_paths=[])
        changes = {"layout.html": source[:left] + encoded + source[right:]}
        saved = projects.update(project_id, changes, revision, actor=actor, author=author)
        return source_summary(saved, changed_paths=list(changes))

"""Canvas orders in plain language, applied without a model.

The Conversation tab of the canvas sends every message here first. Frequent orders about the selected pieces
(material, shape, size, flexible size, pinning, scrolling, nesting, rows, inserting, duplicating, deleting, aligning)
become the same `canvas_operations` the handles use, in one undoable revision, and the result is measured in the open
preview before the reply says it worked. Anything else (or anything with words this module does not understand) goes to
the agent, which then receives the selection pinned at send time (`pin` / `pinned`), so "this" never depends on the
canvas still being in Select mode when the agent's tool call arrives.
"""

from __future__ import annotations

import re
import threading
import time
import unicodedata
import uuid
from dataclasses import dataclass, field

from . import canvas_replies as english

PIN_SECONDS = 900
SEND_SECONDS = 60       # between pinning the selection and the first byte of the answer
_pins: dict[str, dict] = {}
_turns: dict[str, dict] = {}        # project -> {turn under way: its pin}
_pins_lock = threading.Lock()


def pin(project_id: str, snapshot: dict | None) -> None:
    """Remember the selection the person had when they sent an order; an empty one clears the pin, so an older
    selection is never taken for «this»."""
    items = [item for item in (snapshot or {}).get("selection", []) if not item.get("expired")]
    with _pins_lock:
        if items:
            now = time.monotonic()
            _pins[project_id] = {"selection": items, "revision": (snapshot or {}).get("revision"), "at": now,
                                 "until": now + PIN_SECONDS}
        else:
            _pins.pop(project_id, None)


def pinned(project_id: str) -> dict | None:
    with _pins_lock:
        entry = _pins.get(project_id)
        if entry and entry["until"] > time.monotonic():
            return {"selection": entry["selection"], "revision": entry["revision"]}
        _pins.pop(project_id, None)
        return None


def hold(project_id: str, *, resumed=False) -> str | None:
    """A turn starts (or its stream is picked up again): until `release`, «this» is what was pinned when it was sent,
    whatever the person selects meanwhile. Returns the turn to release, or None when it pinned nothing."""
    with _pins_lock:
        entry = _pins.get(project_id)
        now = time.monotonic()
        if not entry or entry["until"] <= now or (not resumed and entry["at"] + SEND_SECONDS < now):
            return None
        turn = uuid.uuid4().hex
        _turns.setdefault(project_id, {})[turn] = entry
        return turn


def release(project_id: str, turn: str, *, finished=False) -> None:
    """The stream closed. `finished`: the turn itself ended, so what it pinned is nobody's «this» any more; a stream that
    was cut keeps it, because the run goes on without the panel."""
    with _pins_lock:
        turns = _turns.get(project_id, {})
        entry = turns.pop(turn, None)
        if not turns:
            _turns.pop(project_id, None)
        if finished and entry and _pins.get(project_id) is entry:
            del _pins[project_id]


def turn_selection(project_id: str) -> dict | None:
    """What was selected when the turn under way was sent (the last one, if several), or None."""
    with _pins_lock:
        for entry in reversed(_turns.get(project_id, {}).values()):
            if entry["until"] > time.monotonic():
                return {"selection": entry["selection"], "revision": entry["revision"]}
        return None


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    text = re.sub(r"[¡!¿?,;:.()\[\]]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


MATERIALS = [
    (r"cristal\w*|vidrio|glass|translucid\w*|esmerilad\w*|transparente", "glass"),
    (r"\bmate\b|matte|opac[oa]", "matte"),
    (r"metal\w*|acero|cromad\w*", "metal"),
    (r"\bpapel\b|paper", "paper"),
    (r"\bneon\b", "neon"),
    (r"relieve|\bsuave\b|soft|acolchad\w*", "soft"),
    (r"contorno|outline|solo (?:el )?borde|perfilad\w*", "outline"),
]
MATERIAL_ES = {"glass": "cristal", "matte": "mate", "metal": "metal", "paper": "papel", "neon": "neón",
               "soft": "relieve", "outline": "contorno", "none": "sin material"}
GLASS = r"(?:(?:cristal|vidrio) )?"
GLASS_VARIANTS = [
    (GLASS + r"(?:esmerilad\w*|frosted|escarchad\w*)", "frosted"),
    (GLASS + r"(?:(?:tipo|como|efecto|de) (?:una )?)?(?:lente|lupa|liquid[oa]|refract\w*)\b"
     r"|deform\w*(?: en| de)? (?:los )?bordes", "lens"),
    (GLASS + r"(?:con )?(?:reflejos?|destellos?)\b", "glare"),
    (GLASS + r"transparente\b|(?:cristal|vidrio) (?:claro|limpio)\b", "clear"),
    (GLASS + r"\b(?:tintad\w*|tenid\w*)", "tinted"),
]
GLASS_VARIANT_ES = {"frosted": "esmerilado", "lens": "tipo lente", "glare": "con reflejos", "clear": "transparente",
                    "tinted": "tintado"}
GLASS_TINTS = {"verde": "#22c55e", "azul": "#3b82f6", "rojo": "#ef4444", "rosa": "#ec4899", "morado": "#8b5cf6",
               "violeta": "#8b5cf6", "lila": "#a78bfa", "naranja": "#f97316", "amarillo": "#eab308",
               "dorado": "#d4a017", "gris": "#64748b", "negro": "#111827", "blanco": "#ffffff", "cian": "#06b6d4",
               "turquesa": "#14b8a6", "celeste": "#38bdf8"}
SHAPES = [
    (r"pildora|pastilla|capsula|\bpill\b", "pill"),
    (r"circul\w*|circular|redond[oa] del todo", "circle"),
    (r"esquinas? rectas?|\brect[oa]s?\b|cuadrad\w*|sin redonde\w*|quita\w* (?:el |los )?redonde\w*", "square"),
    (r"redonde\w*|redond[oa]s?\b|esquinas? suaves", "rounded"),
]
SHAPE_ES = {"pill": "píldora", "circle": "círculo", "square": "esquinas rectas", "rounded": "esquinas redondeadas"}
COMPONENTS = [
    (r"grupo de botones|botonera", "button-group"),
    (r"botone?s?|boton", "button"),
    (r"barra superior|barra de navegacion|cabecera|menu superior", "topbar"),
    (r"barra lateral|menu lateral|panel lateral", "sidebar"),
    (r"pestanas?", "tabs"),
    (r"tarjetas?|ficha", "card"),
    (r"listas?", "list"),
    (r"tablas?", "table"),
    (r"formularios?", "form"),
    (r"campos?(?: de texto)?|entrada|input", "field"),
    (r"imagen(?:es)?|foto", "image"),
    (r"iconos?", "icon"),
    (r"textos?|parrafos?|frase", "text"),
    (r"zona (?:con scroll|desplazable)|area desplazable|caja con scroll", "scroll"),
    (r"modal|dialogo|ventana emergente", "modal"),
    (r"separador|divisor|linea divisoria|raya", "divider"),
]
COMPONENT_ES = {"button": "un botón", "button-group": "un grupo de botones", "topbar": "una barra superior",
                "sidebar": "una barra lateral", "tabs": "unas pestañas", "card": "una tarjeta", "list": "una lista",
                "table": "una tabla", "form": "un formulario", "field": "un campo", "image": "una imagen",
                "icon": "un icono", "text": "un texto", "scroll": "una zona con scroll", "modal": "un diálogo",
                "divider": "un separador"}
# Motion orders, in Spanish and English: (pattern, operation, what it now does). They are read before anything else, so
# «al hacer scroll» is not taken for a scroll area nor «flotar» for a pinned piece.
MOTION = [
    (r"\b(?:en cascada|un[oa]? (?:a un[oa]?|tras otr[oa]|detras de otr[oa]|despues de otr[oa])|por turnos|escalonad[oa]s?|stagger(?:ed)?|one by one|one after (?:another|the other))\b",
     {"value": "cascade"}, "lo de dentro entra pieza a pieza"),
    (r"\b(?:desde|entr\w+ por) la izquierda\b|\bfrom the left\b", {"value": "from-left"}, "entra desde la izquierda"),
    (r"\b(?:desde|entr\w+ por) la derecha\b|\bfrom the right\b", {"value": "from-right"}, "entra desde la derecha"),
    (r"\b(?:(?:entr\w+|aparezc\w+) )?(?:subiendo|desde abajo)\b|\b(?:rise|slide) (?:up|in)\b|\bfrom below\b", {"value": "rise"}, "entra subiendo"),
    (r"\b(?:(?:entr\w+|aparezc\w+) )?(?:acercandose|creciendo|con zoom)\b|\bzoom in\b", {"value": "zoom"}, "entra creciendo"),
    (r"\b(?:que )?(?:se )?(?:enfoque\w*|entre\w* (?:desenfocad[oa]s?|borros[oa]s?))\b|\bcome into focus\b", {"value": "focus"}, "entra enfocándose"),
    (r"\b(?:que )?se (?:destape\w*|descubra\w*|revele\w*)\b|\b(?:uncover|wipe in|reveal)\b", {"value": "wipe"}, "se destapa al entrar"),
    (r"\b(?:aparezc\w+|aparec(?:er|iendo)|fade in|appears?)\b", {"value": "fade"}, "aparece al entrar en pantalla"),
    (r"\b(?:levant\w+|elev[ae]\w*)\b|\blifts?\b", {"value": "lift"}, "se levanta al pasar el ratón"),
    (r"\b(?:inclin\w+|tilts?)\b(?: en 3d| in 3d)?", {"value": "tilt"}, "se inclina hacia el puntero"),
    (r"\b(?:(?:un )?brillo que (?:la |lo )?cruce|que (?:le |la |lo )?(?:cruce|pase) un brillo|shine on hover)\b|\bque brille(?= al pasar| con el raton)",
     {"value": "shine"}, "un brillo la cruza al pasar el ratón"),
    (r"\b(?:hund\w+)\b(?: al (?:pulsar\w*|hacer clic|clicar))?|\bsinks? (?:on|when) (?:press\w*|click\w*)\b", {"value": "press"}, "se hunde al pulsarla"),
    (r"\bsubrayado (?:que crezca|que crece|animado)\b|\b(?:se )?subray\w+(?= al pasar| con el raton)|\bunderline (?:grows?|on hover)\b",
     {"value": "underline"}, "el subrayado crece al pasar el ratón"),
    (r"\bflot(?:ar|ando|e|en)\b|\bfloat(?:s|ing)?\b", {"value": "float"}, "flota sin parar"),
    (r"\b(?:latido|(?:que|hazl[oa]s?) (?:lat[ae]n?|latir)|palpit\w+|latiendo|pulse|heartbeat)\b", {"value": "pulse"}, "late sin parar"),
    (r"\b(?:marquesina|carrusel continuo|marquee|ticker)\b", {"value": "marquee"}, "pasa en marquesina"),
    (r"\b(?:degradado (?:animado|vivo|que se mueva|en movimiento)|(?:mueve|anima) el degradado|(?:animated|moving) gradient)\b", {"value": "drift"}, "su degradado se desplaza"),
    (r"\b(?:paralaje|parallax)\b", {"value": "parallax"}, "tiene paralaje al bajar"),
    (r"\b(?:crezca\w*|crecer|grows?)(?= al (?:bajar|hacer scroll|entrar)| con el scroll| (?:on|with) scroll)", {"value": "grow"}, "crece al entrar en pantalla"),
    (r"\b(?:barra de (?:progreso|avance|lectura)|(?:reading )?progress bar)(?: de lectura| de la pagina)?\b", {"value": "progress"}, "se llena según baja la página"),
]
MOTION_WHEN = (r"\b(?:al|cuando (?:se |yo )?|con el|on|with|when|as you) ?(?:hac(?:er|es|emos) |haga\w* |the )?(?:scroll(?:ing)?|bajar|baje\w*|desplaz\w+|hover(?:ing|ed)?|load|"
               r"carg(?:ar|ue)(?: la pagina)?|entr(?:ar|e)(?: en (?:la )?pantalla)?|llegar a (?:ella|el|ello)|pas(?:ar|e|es|o)(?: por encima)?(?: con)?(?: el| the)?(?: raton| cursor| puntero| mouse)?(?: por encima| encima)?|pulsar\w*|press\w*)\b")
TEXT_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "span", "a", "label", "strong", "em", "small", "b", "i",
             "blockquote", "figcaption", "caption", "dt", "dd", "li"}
CONTAINERS = {"div", "section", "header", "footer", "nav", "aside", "main", "article", "form", "ul", "ol", "fieldset",
              "dialog", "menu", "body"}
NUMBERS = {"un": 1, "una": 1, "otro": 1, "otra": 1, "nuevo": 1, "nueva": 1, "dos": 2, "tres": 3, "cuatro": 4,
           "2": 2, "3": 3, "4": 4}
# Words that carry no instruction of their own: an order made only of these and recognised phrases is understood.
STOP = set("""
a al alli aqui ahi ahora algo bien cambia cambiale cambialo cambiala cambiar como con cosa cosas da dale de del deja dejalo
dejala el ella ellos en entero entera es esa esas ese eso esos esta estas este esto estos favor forma gustaria haz hazla
hazle hazlo hazme haga hagas la las le les lo los mas me mismo misma muy necesito nuevo nueva o otra otro para pieza
piezas poco poquito pon ponla ponle ponlo ponlos ponlas por porfa porfavor puedes podrias quiero que quede quedar se sea
seleccion seleccionado seleccionada seleccionados seleccionadas su sus tambien tamano todo toda un una uno unos unas y ya
elemento elementos bloque bloques caja cajas panel paneles seccion secciones componente contenedor zona parte material
estilo aspecto acabado tipo efecto modo vale ok venga gracias mete metele meter poner pongas pongamos usa usar aplica
aplicale aplicar convierte conviertelo conviertela convertir transforma igual tenga tener tiene the it this make please
boton botones tarjeta tarjetas cabecera imagen lista tabla ancho alto anchura altura esquinas esquina bordes borde lados
veces vez tambien diga ponga llame
""".split())


@dataclass
class Plan:
    """A recognised order: the batch of operations (or a custom row/relocate batch) and how to check and say it."""
    operations: list[dict] = field(default_factory=list)
    checks: list[tuple] = field(default_factory=list)   # (kind, detail)
    phrases: list[str] = field(default_factory=list)    # Spanish description of each step
    group: dict | None = None                           # {"mode": "row"|"column"|"move", "placement": ...}
    clarify: str | None = None
    needs: int = 1                                      # pieces that must be selected

    @property
    def handled(self):
        return bool(self.operations or self.group or self.clarify)


def _motion(t) -> list[tuple]:
    """Steps of the motion orders in the text, consuming the words that only say when it happens."""
    from .canvas_motion import EFFECTS
    steps = []

    def add(match, operation, check, phrase):
        steps.append((match.start(), {"op": "motion", **operation}, ("motion", check), phrase))

    nouns = r"(?:movimiento|animacion(?:es)?|efecto (?:de|al) \w+|motion|animations?)"
    for match in t.find(rf"\b(?:quita\w*|sin|elimina\w*|retira\w*|fuera|para|remove|no|stop|without)\b (?:(?:todo|toda|el|la|las|los|le|the|all|any|su|of) )*{nouns}\b"
                        r"|\b(?:que )?deje de moverse\b|\bstop moving\b"):
        add(match, {"value": "none"}, {}, "le quité el movimiento")
    for match in t.find(r"\b(?:que )?(?:no|deje de|stop) (?:flot\w+|lata|latir|float\w*|puls\w+)\b"):
        add(match, {"value": "none", "variant": "loop"}, {"loop": None}, "ya no se mueve sin parar")
    for pattern, operation, phrase in MOTION:
        for match in t.find(pattern):
            if re.search(r"\b(?:no|nunca|sin que|not|never|don t)(?: se| lo| la)? $", t.text[:match.start()]):
                t.used.remove(match.span())   # «que no aparezca» is another request: leave it to the agent
                continue
            name = operation["value"]
            add(match, dict(operation), {"cascade": True} if name == "cascade" else {EFFECTS[name]["family"]: name}, "ahora " + phrase)
            break
    for match in t.find(r"\b(?:mas (?:lent[oa]s?|despacio|pausad[oa]s?)|slower|more slowly)\b"):
        add(match, {"params": {"duration": "+35%"}}, None, "lo hice más lento")
    for match in t.find(r"\b(?:mas (?:rapid[oa]s?|deprisa|agil(?:es)?)|menos lent[oa]s?|faster|quicker)\b"):
        add(match, {"params": {"duration": "-25%"}}, None, "lo hice más rápido")
    for match in t.find(r"\b(?:mas (?:exagerad[oa]s?|marcad[oa]s?|intens[oa]s?|notable)|con mas (?:fuerza|movimiento)|mas movimiento|stronger|more intense)\b"):
        add(match, {"params": {"intensity": "+20"}}, None, "le di más intensidad al movimiento")
    for match in t.find(r"\b(?:mas (?:sutil(?:es)?|discret[oa]s?)|menos (?:exagerad[oa]s?|marcad[oa]s?|intens[oa]s?|movimiento)|movimiento mas suave|mas suave el movimiento|subtler|more subtle)\b"):
        add(match, {"params": {"intensity": "-20"}}, None, "le quité intensidad al movimiento")
    if steps:
        t.find(MOTION_WHEN)
        t.find(r"\b(?:entr(?:e|en|ar)|salg\w+|muev\w+|anima\w*|movimiento|animacion|efecto|raton|cards?|pieces?|button|title|image|section|and|fade|with|piece|them|they|move|animate|motion|animation|sin parar|hacia el (?:raton|puntero|cursor)|towards? the (?:pointer|cursor|mouse))\b")
    return steps


class _Text:
    def __init__(self, text):
        self.text = text
        self.used: list[tuple[int, int]] = []

    def find(self, pattern):
        """Every match of `pattern` that does not overlap an earlier recognised phrase, consuming it."""
        found = []
        for match in re.finditer(pattern, self.text):
            if any(match.start() < end and start < match.end() for start, end in self.used):
                continue
            self.used.append(match.span())
            found.append(match)
        return found

    def search(self, pattern):
        found = self.find(pattern)
        return found[0] if found else None

    def leftover(self):
        kept, cursor = [], 0
        for start, end in sorted(self.used):
            kept.append(self.text[cursor:start])
            cursor = max(cursor, end)
        kept.append(self.text[cursor:])
        words = " ".join(kept).split()
        return [w for w in words if len(w) > 2 and w not in STOP and not w.isdigit()
                and not re.fullmatch(r"\d+(?:px|%)?", w)]


def _edge(text, default="top"):
    if re.search(r"\barriba\b|superior|\btop\b", text):
        return "top"
    if re.search(r"\babajo\b|inferior|\bpie\b|bottom", text):
        return "bottom"
    if re.search(r"izquierd\w*|\bleft\b", text):
        return "left"
    if re.search(r"derech\w*|\bright\b", text):
        return "right"
    return default


def _label(raw: str):
    quoted = re.search(r"[«\"“'‘]([^»\"”'’]{1,80})[»\"”'’]", raw)
    if quoted:
        return quoted.group(1).strip(), quoted.span()
    said = re.search(r"\b(?:que (?:diga|ponga)|that (?:says|reads)|saying)\s+(.{1,60})$", raw, re.I)
    if said:
        return said.group(1).strip(), said.span()
    return None, None


BLOCK_WORDS = (r"precios|planes|testimonios|opiniones|preguntas frecuentes|faq|pie de pagina|footer|hero|portada|equipo|"
               r"galeria|logos|marcas|blog|newsletter|boletin|contacto|caracteristicas|funciones|estadisticas|cronologia|"
               r"calendario|inicio de sesion|registro|pricing|testimonials|team|contact|features|stats|timeline|login|"
               r"(?:formulario|tabla|tarjetas?|menu|lista) (?:de|para) (?!texto\b)[a-z]+")
BLOCK_ORDER = re.compile(
    r"^(?:quiero |necesito |me )?(?:anade\w*|agrega\w*|pon\w*|mete\w*|inserta\w*|coloca\w*|incluye|add|insert|put)\s+"
    r"(?:(?:me|aqui|here)\s+)?(?:(?:un|una|otro|otra|el|la|los|las|a|an|another|the)\s+)?"
    rf"(?:(?:bloque|seccion|apartado|block|section)\s+(?:de|con|para|of|for|with)\s+(?P<kind>.+?)|(?P<known>(?:{BLOCK_WORDS})(?:\s+de\s+\w+)?)"
    rf"|(?P<english>[a-z ]+?)\s+(?:block|section))"
    r"(?:\s+(?P<place>(?:al|en el) final(?: de la pagina)?|debajo(?: de (?:esto|este|esta))?|abajo|despues|a continuacion|aqui|ahi|"
    r"encima(?: de (?:esto|este|esta))?|arriba|antes(?: de (?:esto|este|esta))?|dentro|below|above|inside|here|at the end))?$")


def _block_order(text: str):
    """«Añade una sección de precios debajo»: a library block, chosen by its words when the order runs."""
    match = BLOCK_ORDER.match(text)
    if not match:
        return None
    words = (match["kind"] or match["known"] or match["english"] or "").strip()
    if not words or len(words) > 60 or re.search(r"\b(?:y|and|que|pero|sin)\b", words):
        return None
    place = match["place"] or ""
    plan = Plan()
    plan.operations = [{"op": "insert", "block_query": words,
                        "placement": "before" if re.match(r"encima|arriba|antes|above", place)
                        else "inside" if re.match(r"dentro|inside", place) else "end" if "final" in place or "end" in place
                        else "section"}]
    plan.checks = [("insert", "block")]
    plan.phrases = ["añadí el bloque"]
    return plan


def parse(raw: str) -> Plan:
    """Map one order to operations. An order with words it does not recognise returns an empty plan (the agent's)."""
    label, span = _label(raw)
    if span:
        raw = raw[:span[0]] + " " + raw[span[1]:]
    text = _norm(raw)
    if not text or len(text) > 220:
        return Plan()
    block = _block_order(text)
    if block:
        return block
    spanish = english.in_spanish(text)
    plan = _read(spanish, label) if spanish != text else Plan()
    return plan if plan.handled else _read(text, label)


def _read(text: str, label: str | None) -> Plan:
    t = _Text(text)
    plan = Plan()
    steps: list[tuple[int, dict, tuple, str]] = []   # (position, operation, check, phrase)
    motion = _motion(t)

    # Inserting a new piece: "añade un botón al lado", "mete una tarjeta dentro".
    comp = "|".join(f"(?:{pattern})" for pattern, _ in COMPONENTS)
    for match in t.find(rf"\b(?:anade\w*|agrega\w*|pon|ponle|mete|metele|inserta\w*|crea|coloca|incluye)\s+"
                        rf"(un|una|otro|otra|dos|tres|cuatro|[234])\s+(?:nuev[oa]s?\s+)?({comp})\b"):
        kind = next(name for pattern, name in COMPONENTS if re.fullmatch(pattern, match.group(2)))
        count = NUMBERS.get(match.group(1), 1)
        if kind == "button" and count > 1:
            kind, count = "button-group", 1
        place = t.search(r"\bdentro\b(?: de (?:esto|este|esta|ello))?")
        before = t.search(r"\b(?:antes|encima|delante|arriba|a la izquierda)\b(?: de (?:esto|este|esta))?")
        after = t.search(r"\b(?:al lado|despues|debajo|detras|abajo|a la derecha|a continuacion|junto)\b(?: de (?:esto|este|esta))?")
        placement = "inside" if place else "before" if before else "after"
        for index in range(count):
            operation = {"op": "insert", "component": kind, "placement": placement if index == 0 else "after"}
            if label:
                operation["label"] = label
            steps.append((match.start() + index, operation, ("insert", kind), "añadí " + COMPONENT_ES[kind]))

    # Rows, columns and moving pieces into or next to the last selected one.
    spreading = re.search(r"\b(?:distribu|reparte|espacia)", text)      # «repártelos en horizontal» names the axis, not a row
    row = None if spreading else t.search(r"\ben (?:una )?(?:fila|linea|horizontal)\b|\buno al lado del otro\b|\buna al lado de la otra\b|\ben paralelo\b")
    column = None if row or spreading else t.search(r"\ben (?:una )?(?:columna|vertical)\b|\buno debajo del otro\b|\buna debajo de la otra\b|\bapilad\w*")
    move = t.search(r"\b(?:pon|ponlos|ponlas|ponlo|ponla|mete|metelos|metelas|metelo|metela|mueve\w*|lleva\w*|coloca\w*|"
                    r"pasa(?:lo|la|los|las)?|junta\w*|agrupa\w*|pega(?:lo|la|los|las)?|reubica\w*)\b")
    inside = t.search(r"\bdentro\b(?: de (?:aquello|aquel|aquella|eso|ese|esa|lo ultimo|el ultimo|la ultima))?|"
                      r"\b(?:en|a) (?:aquello|aquel|aquella|el ultimo|la ultima|lo ultimo)\b")
    beside = t.search(r"\b(?:al lado|despues|debajo|detras|a la derecha|a continuacion)\b(?: de (?:aquello|aquel|aquella|eso|ese|esa|lo ultimo|el ultimo|la ultima))?")
    ahead = t.search(r"\b(?:antes|encima|delante|a la izquierda)\b(?: de (?:aquello|aquel|aquella|eso|ese|esa|lo ultimo|el ultimo|la ultima))?")
    heading = t.search(r"\b(?:de|del|al|la|el) (?:titulo|encabezado|rotulo)\b")
    beside = beside or (heading and t.search(r"\b(?:al lado|despues|debajo|a la derecha|junto)\b"))
    ahead = ahead or (heading and t.search(r"\b(?:antes|encima|delante|a la izquierda)\b"))
    here = t.search(r"\b(?:aqui|ahi|alli)\b")
    if (move or row or column) and not steps:
        destination = inside or beside or ahead or here or heading
        if destination or row or column:
            placement = "inside" if inside else "after" if beside else "before" if ahead else "auto"
            target = "heading" if heading else "last" if destination else None
            plan.group = {"mode": "row" if row else "column" if column else "move", "destination": target,
                          "placement": placement}
            plan.needs = 2 if target == "last" else 1
        elif move and not steps:
            t.used.remove(move.span())

    # Scrolling ("mete un scroll", "quita el scroll").
    for match in t.find(r"\b(?:quita\w*|sin|elimina\w*|retira\w*|fuera)\b[^.]{0,20}?\b(?:scroll|desplaz\w*|barra de desplazamiento)\w*"):
        steps.append((match.start(), {"op": "scroll", "value": "visible"}, ("scroll", "visible"), "quité el desplazamiento interno"))
    for match in t.find(r"\bscroll\b|desplazable|barra de desplazamiento|se pueda desplazar|que desplace|deslizable|con desplazamiento|desplazamiento interno"):
        steps.append((match.start(), {"op": "scroll", "value": "auto"}, ("scroll", "auto"),
                      "le puse desplazamiento interno (scroll)"))

    # Pinning ("fija esto aquí", "pégalo arriba", "que se quede arriba al bajar").
    for match in t.find(r"\b(?:desfija\w*|suelta\w*|quita\w* (?:lo )?fij\w*|que no (?:este|sea|se quede) fij\w*|deja de estar fij\w*)"):
        steps.append((match.start(), {"op": "position", "value": "static"}, ("position", "static"), "lo solté (ya no está fijo)"))
    fixed = t.search(r"(?:fij\w*|ancla\w*|pega\w*)? ?(?:a la ventana|a la pantalla|siempre visible)|\bflotante\b")
    for match in t.find(r"\b(?:fija\w*|fijo|fijar|pega(?:lo|la|los|las|do|da)?|ancla\w*|sticky|que se quede (?:arriba|abajo|fij\w*)|que no se mueva)\b") or ([fixed] if fixed else []):
        edge = _edge(text)
        t.find(r"\b(?:arriba|abajo|a la izquierda|a la derecha|del todo|en la parte (?:de )?(?:arriba|abajo|superior|inferior)|superior|inferior)\b")
        value = "fixed" if fixed else "sticky"
        words = {"top": "arriba", "bottom": "abajo", "left": "a la izquierda", "right": "a la derecha"}[edge]
        steps.append((match.start(), {"op": "position", "value": value, "edge": edge}, ("position", value),
                      f"lo fijé {words}" + (" en la ventana" if fixed else " (se queda pegado al desplazar)")))
        break

    # Material and shape.
    for match in t.find(r"\b(?:quita\w*|sin|elimina\w*|retira\w*)\b[^.]{0,12}?\bmaterial\w*"):
        steps.append((match.start(), {"op": "material", "value": "none"}, ("material", "none"), "quité el material"))
    # Pointer light and aurora come before glass, so "brillo" and "fondo" are not read as anything else.
    for match in t.find(r"\b(?:quita\w*|sin|apaga\w*|elimina\w*)\b (?:el |la )?(?:brillo|luz|reflejo)\w*"
                        r"(?: (?:que sigue|del|al) (?:raton|puntero|cursor))?"):
        steps.append((match.start(), {"op": "light", "value": "none"}, ("light", "none"), "quité el brillo que sigue al puntero"))
    for match in t.find(r"\b(?:brillo|luz|reflejo|destello)\w* (?:que )?(?:sig\w*|persig\w*) (?:al |el |a )?(?:raton|puntero|cursor)"
                        r"|\b(?:brillo|luz) (?:con|del|segun el) (?:raton|puntero|cursor)"):
        steps.append((match.start(), {"op": "light", "value": "pointer"}, ("light", "pointer"),
                      "le puse un brillo que sigue al puntero"))
    for match in t.find(r"(?:\bfondo |\bmaterial )?(?:de |tipo )?aurora\b|aurora boreal"):
        steps.append((match.start(), {"op": "material", "value": "aurora"}, ("material", "aurora"),
                      "le puse un fondo aurora animado"))
    for match in t.find(r"\b(?:mas|menos) (?:desenfoque|desenfocad[oa]|borros[oa]|difuminad[oa]|blur)\b|\b(?:desenfoca\w*|difumina\w*) mas\b"):
        less = match.group(0).startswith("menos")
        steps.append((match.start(), {"op": "material", "value": "glass", "params": {"blur": "-8" if less else "+8"}},
                      ("material", "glass"), "le quité desenfoque" if less else "le di más desenfoque"))
    for match in t.find(r"\b(?:mas|menos) (?:transparente|translucid[oa]|opac[oa])\b"):
        clearer = match.group(0) in {"mas transparente", "mas translucido", "mas translucida"} or match.group(0).startswith("menos opac")
        steps.append((match.start(), {"op": "material", "value": "glass", "params": {"opacity": "-15" if clearer else "+15"}},
                      ("material", "glass"), "lo hice más transparente" if clearer else "lo hice más opaco"))
    colours = "|".join(GLASS_TINTS)
    for match in t.find(rf"\b(?:tint\w*|tenid[oa]|tine\w*)(?: (?:de|en|con))?(?: color)? ({colours})\b|"
                        rf"\b(?:cristal|vidrio) ({colours})\b"):
        name = match.group(1) or match.group(2)
        steps.append((match.start(), {"op": "material", "value": "glass", "variant": "tinted",
                                      "params": {"tint": GLASS_TINTS[name]}}, ("material", "glass"),
                      f"le puse cristal tintado de {name}"))
    for pattern, variant in GLASS_VARIANTS:
        for match in t.find(pattern):
            steps.append((match.start(), {"op": "material", "value": "glass", "variant": variant}, ("material", "glass"),
                          "le puse cristal " + GLASS_VARIANT_ES[variant]))
            break
    for pattern, name in MATERIALS:
        for match in t.find(pattern):
            steps.append((match.start(), {"op": "material", "value": name}, ("material", name),
                          "le puse material " + MATERIAL_ES[name]))
            break
    for pattern, name in SHAPES:
        for match in t.find(pattern):
            steps.append((match.start(), {"op": "shape", "value": name}, ("shape", name),
                          "le di forma de " + SHAPE_ES[name]))
            break

    # Size.
    for match in t.find(r"todo el ancho|ancho completo|ancho total|(?:a )?todo lo ancho|ocup\w* todo(?: el espacio)?|que llene|llene todo|"
                        r"\b100 ?%|toda la anchura|de lado a lado|full width"):
        steps.append((match.start(), {"op": "resize", "width": "fill"}, ("width", "fill"), "ahora ocupa todo el ancho"))
        steps.append((match.start() + 0.5, {"op": "style", "styles": {"grid-column": "1 / -1", "justify-self": "stretch",
                                                                       "max-width": "none", "flex-basis": "100%"}},
                      ("noop", None), ""))
    for match in t.find(r"todo el alto|alto completo|toda la altura"):
        steps.append((match.start(), {"op": "resize", "height": "fill"}, ("height", "fill"), "ahora ocupa todo el alto"))
    for match in t.find(r"flexib\w*|que se adapte\w*|adaptable|elastic\w*|fluid[oa]"):
        axis = "height" if re.search(r"\balt(?:o|ura)\b", text) and not re.search(r"\bancho\b", text) else "width"
        steps.append((match.start(), {"op": "resize", axis: "flexible"}, (axis, "flexible"),
                      "su " + ("alto" if axis == "height" else "ancho") + " ahora es flexible (se adapta al espacio)"))
    for match in t.find(r"(?:ajusta\w*|ajuste\w*|adapta\w*) al (?:contenido|texto)|tamano del contenido|lo justo"):
        steps.append((match.start(), {"op": "resize", "width": "content"}, ("width", "content"), "se ajusta a su contenido"))
    for match in t.find(r"\b(\d{2,4}) ?(?:px|pixeles|pixels)?(?: de)? (ancho|alto)\b|\b(ancho|alto)(?: de)? (\d{2,4}) ?(?:px|pixeles|pixels)?\b"):
        number = float(match.group(1) or match.group(4))
        axis = "width" if (match.group(2) or match.group(3)) == "ancho" else "height"
        steps.append((match.start(), {"op": "resize", axis: number}, (axis, number),
                      f"{'ancho' if axis == 'width' else 'alto'} de {number:g} px"))
    relative = [
        (r"mas anch[oa]|ensancha\w*|ampli\w*|alarga\w*", "width", 1.25, "más ancho"),
        (r"mas estrech[oa]|estrecha\w*|menos anch[oa]|mas fin[oa]", "width", 0.8, "más estrecho"),
        (r"mas alt[oa]", "height", 1.25, "más alto"),
        (r"mas baj[oa]|menos alt[oa]", "height", 0.8, "más bajo"),
        (r"mas grande|agranda\w*|aumenta\w*(?: el)? tamano|mas gordo", "both", 1.2, "más grande"),
        (r"mas pequen[oa]|mas chic[oa]|achica\w*|reduce\w*|encoge\w*|disminu\w*", "both", 0.8, "más pequeño"),
    ]
    for pattern, axis, factor, words in relative:
        for match in t.find(pattern):
            steps.append((match.start(), {"op": "resize", "relative": (axis, factor)}, ("relative", (axis, factor)), "lo hice " + words))
            break
    vague = t.search(r"cambia\w* (?:el |de )?tamano|redimensiona\w*|otro tamano")
    if vague and not any(step[2][0] in {"width", "height", "relative"} for step in steps):
        plan.clarify = ("¿Qué tamaño quieres? Puedo hacerlo más ancho, más estrecho, más alto, más bajo, más grande o más "
                        "pequeño, que ocupe todo el ancho, que sea flexible o que se ajuste al contenido. También vale "
                        "un número, por ejemplo «300 px de ancho».")

    # Copies, removal and alignment.
    for match in t.find(r"\b(?:duplica\w*|clona\w*|haz (?:una|otra) copia|copia(?:lo|la|los|las)?)\b"):
        steps.append((match.start(), {"op": "duplicate"}, ("duplicate", None), "lo dupliqué"))
    for match in t.find(r"\b(?:alinea\w*)\b"):
        edge = "center-x" if re.search(r"centr\w*", text) else _edge(text, "left")
        t.find(r"\b(?:arriba|abajo|a la izquierda|a la derecha|por (?:arriba|abajo|la izquierda|la derecha)|al centro|centrad\w*)\b")
        steps.append((match.start(), {"op": "align", "edge": edge}, ("align", edge), "los alineé"))
        plan.needs = 2
    for match in t.find(r"\b(?:distribu\w*|reparte\w*|espacia\w*)\b"):
        axis = "y" if re.search(r"vertical\w*|\balto\b", text) else "x"
        t.find(r"\b(?:en )?(?:vertical|horizontal)\w*\b")
        steps.append((match.start(), {"op": "distribute", "axis": axis}, ("distribute", axis), "los repartí por igual"))
        plan.needs = 3
    deleting = t.search(r"\b(?:borra\w*|elimina\w*|suprime\w*|quita(?:lo|la|los|las)?)\b")
    if deleting and not steps and not plan.group:
        steps.append((deleting.start(), {"op": "delete"}, ("delete", None), "lo borré"))

    steps += motion
    if t.leftover():
        return Plan()
    if plan.clarify and not steps:
        return plan
    plan.clarify = None
    steps.sort(key=lambda step: step[0])
    plan.operations = [step[1] for step in steps]
    plan.checks = [step[2] for step in steps]
    plan.phrases += [step[3] for step in steps]   # one per operation ("" for helper steps)
    return plan


# ---------------------------------------------------------------- applying and checking an order

AUTHOR = {"kind": "person", "via": "conversation"}
ROW = "display:flex;flex-direction:row;align-items:center;gap:var(--space-3, .75rem);flex-wrap:wrap"
COLUMN = "display:flex;flex-direction:column;align-items:stretch;gap:var(--space-3, .75rem)"


def compact(item: dict) -> dict:
    """What the agent needs to know about one selected piece (no pixels, a short HTML excerpt)."""
    computed = item.get("computed") or {}
    return {
        "selector": item.get("selector"), "tag": item.get("tag"), "classes": (item.get("classes") or [])[:4],
        "text": (item.get("text") or "")[:80], "box": item.get("box"), "parent": item.get("parent"),
        "vsrc": item.get("vsrc"),
        "style": {key: computed.get(key) for key in ("display", "position", "overflowY", "width", "height",
                                                     "backgroundColor", "borderRadius") if computed.get(key)},
        **({"motion": item["motion"]} if item.get("motion") else {}),
        "html": (item.get("html") or "")[:600],
    }


def _live(services, project_id) -> dict:
    from .preview_inspector import read_selection
    try:
        return read_selection(services, project_id)
    except (LookupError, ValueError):
        return {"selection": [], "revision": None}


def selection_now(services, project_id, *, pin_it=True) -> dict:
    """At send time (`pin_it`): the live selection, pinned for the turn. Later: the live one, else the pinned one."""
    snapshot = _live(services, project_id)
    live = {"selection": [i for i in snapshot.get("selection", []) if not i.get("expired")],
            "revision": snapshot.get("revision")}
    if pin_it:
        pin(project_id, snapshot)
        return live
    return live if live["selection"] else pinned(project_id) or live


def turn_context(services, project_id) -> dict:
    found = selection_now(services, project_id)
    return {"revision": found.get("revision"), "selection": [compact(item) for item in found["selection"][:12]]}


def plan_order(services, project_id, text) -> dict:
    plan = parse(text)
    count = len(selection_now(services, project_id)["selection"])   # pins it for the agent's turn too
    words = next((op["block_query"] for op in plan.operations if "block_query" in op), None)
    return {"handled": any(_find_block(services, words)) if words else plan.handled, "count": count}


_KINDS = {**dict.fromkeys(("h1", "h2", "h3", "h4", "h5", "h6"), "el título"), **dict.fromkeys(("p", "span", "strong", "em", "small"), "el texto"),
          "a": "el enlace", "button": "el botón", "img": "la imagen", "svg": "el dibujo", "article": "la tarjeta", "section": "la sección",
          "header": "la cabecera", "footer": "el pie", "nav": "el menú", "main": "la página", "table": "la tabla", "ul": "la lista",
          "ol": "la lista", "li": "el elemento", "input": "el campo", "select": "el campo", "textarea": "el campo", "form": "el formulario",
          "label": "la etiqueta", "div": "el contenedor", "aside": "el panel", "figure": "la figura", "video": "el vídeo"}


def _name(item: dict, es=True) -> str:
    text = re.sub(r"\s+", " ", item.get("text") or "").strip()
    text = text[:32] + ("…" if len(text) > 32 else "")
    if es:
        kind = item.get("called") or _KINDS.get(item.get("tag"), "la pieza")
        return f"{kind} «{text}»" if text else kind
    kind = english.AROUND.get(item.get("around")) or english.PIECES.get(item.get("tag"), "the piece")
    return f"{kind} “{text}”" if text else kind


# «Esta tarjeta» said with its title selected means the card around the title.
_AROUND = (
    (r"tarjetas?|fichas?|cajas?|paneles|panel|cards?|panels?|box", "card", "la tarjeta"),
    (r"seccion|apartado|section", "section", "la sección"),
    (r"bloque|block", "block", "el bloque"),
    (r"boton|button", "button", "el botón"),
)
_CARD = re.compile(r"(^|[-_\s])(card|tarjeta|panel|tile|box|caja|ficha)([-_\s]|$)", re.I)
_SECTIONS = {"section", "header", "footer", "article", "aside", "form", "nav"}


def _around(services, project_id, item, revision, text):
    """The selected piece, or the container the order names when the selection is something inside it."""
    from .canvas_operations import ElementRef, SourcePage

    kind = next(((kind, called) for words, kind, called in _AROUND
                 if re.search(rf"\b(?:est[ae]|toda? (?:la|el)|la|el|al|this|the|whole) (?:{words})\b", _norm(text))), None)
    if kind is None:
        return None
    projects = services.app_projects
    current = projects.get(project_id)
    page = SourcePage(current["files"], lambda wanted: projects.get(project_id, wanted)["files"])
    node = page.bind(ElementRef.model_validate({**item, "revision": item.get("revision") or revision}))
    own = page.locate(node)
    chain = sorted((tag for tag in page.parse(node.file).tags if tag.end and tag.start < own.start and tag.end >= (own.end or own.start)
                    and tag.name not in {"html", "body", "main"}), key=lambda tag: -tag.start)

    def fits(tag):
        attrs = dict(tag.attrs)
        return {"card": tag.name == "article" or bool(_CARD.search(attrs.get("class") or "")), "section": tag.name in _SECTIONS,
                "block": "data-block" in attrs, "button": tag.name in {"button", "a"}}[kind[0]]
    if fits(own):
        return None
    found = next((tag for tag in chain if fits(tag)), None)
    if found is None and kind[0] == "card" and own.name not in CONTAINERS and chain:
        found = chain[0]
    if found is None:
        return None
    for attr in ("data-vid", "id"):
        value = dict(found.attrs).get(attr)
        if value and len(page.matching(attr, value, [node.file])) == 1:
            measured = services.app_projects.canvas.measure(project_id, [f'[{attr}="{value}"]'])
            items = measured["result"].get("selection", []) if measured.get("ok") else []
            return {**items[0], "called": kind[1], "around": kind[0]} if items else None
    return None


def _measure(services, project_id, selectors, revision, wait=8.0, reveal=False):
    canvas = services.app_projects.canvas
    if not selectors or not canvas.has_preview(project_id):
        return None
    canvas.wait_for_revision(project_id, revision, timeout=min(4.0, wait))
    deadline = time.monotonic() + wait
    while True:
        reply = canvas.measure(project_id, list(selectors), **({"reveal": True} if reveal else {}))
        if reply.get("ok"):
            items = reply["result"].get("selection", [])
            # A colour or shadow still on its way says nothing yet about where it ends.
            moving = time.monotonic() < deadline - 2 and any(item.get("moving") for item in items)
            fresh = bool(items) and not moving and all(item.get("revision") == revision for item in items)
            # Nothing measurable stays empty once the preview had time to load the new revision (a deleted piece).
            if fresh or (not items and time.monotonic() > deadline - 4):
                return {item["selector"]: item for item in items}
        if time.monotonic() > deadline:
            return None
        time.sleep(0.4)


_PAINT = re.compile(r"(?:-webkit-)?(?:color|background|border|box-shadow|filter|backdrop-filter|opacity|text-shadow|font|"
                    r"letter-spacing|line-height|text-transform|text-decoration)\b")


def _paints(op) -> bool:
    """The operation can only show in the piece's own paint or lettering, which is what `look` sums up."""
    return op.op == "material" or (op.op == "style" and bool(op.styles) and all(map(_PAINT.match, op.styles)))


def _unchanged_look(operations, before: list[dict], after: dict) -> list[str]:
    """Selectors that look exactly as before although the batch was about their look: a page rule (`!important`) beats
    the saved style, or the piece already looked like that."""
    if not any(map(_paints, operations)):
        return []
    old = {item.get("selector"): item.get("look") for item in before}
    order = [item.get("look") for item in before] if len(before) == len(after) else []
    return [selector for index, (selector, item) in enumerate(after.items())
            if item.get("look") and item["look"] == (old.get(selector) or (order[index] if order else None))]


def _px(value):
    return f"{round(value)} px"


def _verify(checks, before: dict, after: dict | None, removed: bool, es=True):
    """Facts measured in the preview and problems found (each a sentence)."""
    if after is None:
        return [], ["no pude medirlo en la vista previa (¿está abierta?), así que no lo he comprobado" if es
                    else "I could not measure it in the preview (is it open?), so it is not checked"]
    if removed:
        return ([], []) if not after else ([], ["la pieza sigue en la vista previa" if es else "the piece is still in the preview"])
    if not after:
        return [], ["la pieza ya no aparece en la vista previa" if es else "the piece is no longer in the preview"]
    first = next(iter(after.values()))
    old_box, new_box = (before.get("box") or {}), (first.get("box") or {})
    old, new = (before.get("computed") or {}), (first.get("computed") or {})
    facts, problems = [], []
    for kind, detail in checks:
        if kind in {"width", "relative", "height"}:
            axis = "h" if kind == "height" or (kind == "relative" and detail[0] == "height") else "w"
            label = ("alto" if axis == "h" else "ancho") if es else ("height" if axis == "h" else "width")
            o, n = old_box.get(axis), new_box.get(axis)
            if o is None or n is None:
                continue
            facts.append(f"{label} {_px(o)} → {_px(n)}")
            grow = detail == "fill" or (kind == "relative" and detail[1] > 1)
            shrink = kind == "relative" and detail[1] < 1
            if isinstance(detail, float) and abs(n - detail) > 2:
                problems.append(f"pedí {_px(detail)} de {label} pero mide {_px(n)}: su contenedor lo limita" if es
                                else f"its {label} is {_px(n)}, not {_px(detail)}: its container limits it")
            elif grow and n <= o + 1:
                problems.append(f"el {label} no ha crecido (sigue en {_px(n)}): su contenedor no le deja más sitio" if es
                                else f"its {label} has not grown (still {_px(n)}): its container leaves no more room")
            elif shrink and n >= o - 1:
                problems.append(f"el {label} no ha bajado (sigue en {_px(n)}): su contenido o su contenedor lo impide" if es
                                else f"its {label} has not shrunk (still {_px(n)}): its content or its container prevents it")
            if kind == "relative" and detail[0] == "both":
                facts.append(f"{'alto' if es else 'height'} {_px(old_box.get('h', 0))} → {_px(new_box.get('h', 0))}")
        elif kind == "scroll":
            value = new.get("overflowY")
            if detail == "auto" and value not in {"auto", "scroll"}:
                problems.append(f"el desplazamiento interno no se aplica (overflow sigue en {value})" if es
                                else f"the inner scrolling does not apply (overflow is still {value})")
            elif detail == "auto":
                facts.append(f"alto visible {_px(new_box.get('h', 0))}; desplaza por dentro si el contenido no cabe" if es
                             else f"visible height {_px(new_box.get('h', 0))}; it scrolls when the content does not fit")
        elif kind == "font":
            measured = re.match(r"([\d.]+)px", new.get("fontSize") or "")
            if measured and abs(float(measured.group(1)) - detail) > 1:
                problems.append(f"la letra mide {measured.group(1)} px y no {detail} px: una regla de la página la fija" if es
                                else f"the lettering is {measured.group(1)} px, not {detail} px: a page rule sets it")
        elif kind == "position":
            if new.get("position") != detail:
                problems.append(f"la posición sigue en {new.get('position')} y no en {detail}" if es
                                else f"its position is still {new.get('position')}, not {detail}")
            else:
                facts.append(f"posición {detail}" if es else f"position {detail}")
        elif kind == "motion" and detail is not None:
            now = first.get("motion") or {}
            if (not detail and now) or any(now.get(key) != value for key, value in detail.items()):
                problems.append("la pieza no muestra ese movimiento" if es else "the piece does not show that motion")
        elif kind == "shape":
            # Materials act on layers the card does not measure (blur, shadows, gradients); a shape shows in the radius.
            if old and old.get("borderRadius") == new.get("borderRadius"):
                problems.append(f"el radio de las esquinas sigue en {new.get('borderRadius')}: una regla de la página lo fija" if es
                                else f"the corner radius is still {new.get('borderRadius')}: a page rule sets it")
    return facts, problems


def _alias(page, file, tag):
    from .app_source_map import _attribute_edit
    attrs = dict(tag.attrs)
    for attr in ("data-vid", "id"):
        if attrs.get(attr) and len(page.matching(attr, attrs[attr], [file])) == 1:
            return attr, attrs[attr]
    value = "v-" + uuid.uuid4().hex[:12]
    page.files[file] = _attribute_edit(page.files[file], tag, {"kind": "attribute", "name": "data-vid", "value": value})
    return "data-vid", value


def _group(services, project_id, refs, group, lang):
    """Move pieces next to/into another one, or line them up in a new row or column, in one revision."""
    from .canvas_operations import Node, SourcePage
    projects = services.app_projects
    with projects.lock:
        current = projects.get(project_id)
        revisions = {current["revision"]: current["files"]}

        def baseline(revision):
            if revision not in revisions:
                revisions[revision] = projects.get(project_id, revision)["files"]
            return revisions[revision]

        page = SourcePage(current["files"], baseline)
        nodes = list(dict.fromkeys(page.bind(ref) for ref in refs))
        es = lang == "es"
        target, note = None, ""
        if group["destination"] == "last":
            nodes, target = nodes[:-1], nodes[-1]
        elif group["destination"] == "heading":
            first = min((page.locate(node) for node in nodes if node.file == nodes[0].file), key=lambda tag: tag.start)
            headings = [tag for tag in page.parse(nodes[0].file).tags
                        if tag.name in {"h1", "h2", "h3", "h4"} and tag.start < first.start]
            if not headings:
                raise ValueError("No encuentro ningún título antes de lo seleccionado: selecciona también el título (con Mayús)"
                                 " / There is no heading before the selection: select the heading too (with Shift)")
            heading = headings[-1]
            target = Node(nodes[0].file, *_alias(page, nodes[0].file, heading))
            title = re.sub(r"<[^>]+>", "", page.files[nodes[0].file][heading.start:heading.end or heading.start])
            title = re.sub(r"\s+", " ", title).strip()[:40]
            note = f" junto al título «{title}»" if es else f" next to the heading “{title}”"
            if target in nodes:
                nodes.remove(target)
        nodes = page.outermost(nodes)
        if not nodes:
            raise ValueError("Selecciona lo que quieres mover y, con Mayús, al final el sitio donde va"
                             " / Select what you want to move and, with Shift, the place it goes to last")
        nodes.sort(key=lambda node: (node.file, page.locate(node).start))
        # Containers the canvas inserted (data-vid="v-…") that only held the moved pieces are removed afterwards.
        emptied = []
        for node in nodes:
            inner = page.locate(node)
            around = [tag for tag in page.parse(node.file).tags
                      if tag.end and tag.start < inner.start < tag.end and tag is not inner]
            parent = max(around, key=lambda tag: tag.start, default=None)
            vid = dict(parent.attrs).get("data-vid", "") if parent else ""
            if vid.startswith("v-") and len(page.matching("data-vid", vid, [node.file])) == 1:
                emptied.append(Node(node.file, "data-vid", vid))
        placement = group["placement"]
        if group["mode"] == "move":
            if placement == "auto":
                placement = "inside" if page.locate(target).name in CONTAINERS else "after"
            nodes = page.relocate(nodes, target, placement)
            summary = {"inside": "dentro de", "after": "después de", "before": "antes de"}[placement]
            phrase = f"moví {len(nodes)} {'pieza' if len(nodes) == 1 else 'piezas'} {summary} la última seleccionada" if es \
                else f"moved {len(nodes)} {'piece' if len(nodes) == 1 else 'pieces'} {placement} the last selected one"
        else:
            style = ROW if group["mode"] == "row" else COLUMN
            wrapper = Node(nodes[0].file, "data-vid", "v-" + uuid.uuid4().hex[:12])
            markup = f'<div data-vid="{wrapper.value}" style="{style}"></div>'
            if group["destination"] == "heading":
                outer = Node(target.file, "data-vid", "v-" + uuid.uuid4().hex[:12])
                page.insert(target, "before", f'<div data-vid="{outer.value}" style="{ROW};justify-content:space-between"></div>')
                if placement == "before":
                    page.insert(outer, "inside", markup)
                    page.relocate([target], outer, "inside")
                else:
                    page.relocate([target], outer, "inside")
                    page.insert(outer, "inside", markup)
            elif target is not None:
                spot = placement if placement != "auto" else ("inside" if page.locate(target).name in CONTAINERS else "after")
                page.insert(target, spot, markup)
            else:
                page.insert(nodes[0], "before", markup)
            nodes = page.relocate(nodes, wrapper, "inside")
            many, way = len(nodes) != 1, group["mode"]
            phrase = (f"puse en {'fila' if way == 'row' else 'columna'} {len(nodes)} {'piezas' if many else 'pieza'}" if es
                      else f"set {len(nodes)} {'pieces' if many else 'piece'} in a {way}") + note
        for parent in dict.fromkeys(emptied):
            try:
                tag = page.locate(parent)
            except ValueError:
                continue
            source = page.files[parent.file]
            body = source[tag.start + len(tag.raw):tag.end]
            if tag.end and not re.sub(r"</[^>]+>\s*$", "", body).strip():
                page.remove(parent)
        files = {path: value for path, value in page.files.items() if current["files"][path] != value}
        if not files:
            return {"changed": False, "revision": current["revision"], "targets": [n.selector for n in nodes]}, phrase
        saved = projects.update(project_id, files, current["revision"], target={"selector": nodes[0].selector},
                                actor=None, author=AUTHOR, lang=lang)
        return {"changed": True, "revision": saved["revision"], "targets": [n.selector for n in nodes],
                "undo": saved.get("undo")}, phrase


def _find_block(services, words):
    """(the person's piece with that very name, library blocks that fit the words)"""
    from .canvas_blocks import BlockSource, browse

    source = BlockSource(services.config.data_dir)
    own = next((row for row in source.pieces.list() if _norm(row["name"]) == words), None)
    return own, [] if own else browse(source.catalog, words, limit=3)["blocks"]


def _insert_block(services, project_id, order, found, lang, started) -> dict:
    from .canvas_operations import ElementRef, Operation, OperationsBody, apply_operations
    from .hoard_link.agentkit import AppError

    es = lang == "es"
    own, options = _find_block(services, order["block_query"])
    if not own and not options:
        return {"ok": False, "handled": False}          # the agent can still write it
    title = "name" if es else "name_en"
    chosen = {"block": "mine:" + own["id"], "name": own["name"]} if own else {"block": options[0]["id"], "name": options[0][title]}
    placement = order["placement"]
    refs = [] if placement == "end" else [
        ElementRef.model_validate({**item, "revision": item.get("revision") or found.get("revision")})
        for item in found["selection"][:1]]
    body = OperationsBody(targets=refs, lang=lang, operations=[Operation(
        op="insert", block=chosen["block"], placement=placement if refs and placement != "end" else "section")])
    try:
        result = apply_operations(services.app_projects, project_id, body, actor=None, author=AUTHOR)
    except (ValueError, LookupError, AppError) as error:
        message = str(error).split(" / ")[0 if es else -1]
        return {"ok": False, "handled": True, "changed": False, "reply": (f"No lo he añadido: {message}" if es else f"Not added: {message}")}
    after = _measure(services, project_id, result["targets"][:1], result["revision"], reveal=True)
    others = ", ".join(f"«{row[title]}»" if es else f"“{row[title]}”" for row in options[1:])
    reply = (f"He añadido «{chosen['name']}» con los colores del proyecto." if es
             else f"Added “{chosen['name']}” in the project's colours.")
    if others:
        reply += f" También encajan {others}: están en Piezas." if es else f" {others} would fit too: see Pieces."
    return {"ok": True, "handled": True, "changed": True, "revision": result["revision"], "undo": result.get("undo"),
            "reply": reply, "verified": after is not None, "problems": [], "seconds": round(time.monotonic() - started, 2)}


def apply_order(services, project_id, text, lang="es") -> dict:
    """Run one recognised order on the pinned selection and say, in one or two sentences, what is now on the canvas."""
    from .canvas_operations import ElementRef, Operation, OperationsBody, apply_operations
    started = time.monotonic()
    es = lang == "es"
    plan = parse(text)
    if not plan.handled:
        return {"ok": False, "handled": False}
    if plan.clarify:
        return {"ok": True, "handled": True, "changed": False, "reply": plan.clarify if es else english.WHICH_SIZE}
    if not es:
        plan.phrases = [english.step(op) for op in plan.operations]
    found = selection_now(services, project_id, pin_it=False)
    selection = found["selection"]
    inserting = plan.operations and all(op["op"] == "insert" for op in plan.operations[:1])
    if inserting and "block_query" in plan.operations[0]:
        return _insert_block(services, project_id, plan.operations[0], found, lang, started)
    if len(selection) < plan.needs or (not selection and not inserting):
        if plan.needs >= 2 and selection:
            why = ("Para moverlo necesito saber adónde: selecciona lo que quieres mover y, con Mayús, al final la pieza "
                   "de destino. Luego repite la orden.") if plan.group else \
                  f"Para eso hacen falta al menos {plan.needs} piezas seleccionadas (usa Mayús para añadir)."
            if not es:
                why = ("To move it I need to know where: select what you want to move and, with Shift, the destination last. "
                       "Then repeat the order.") if plan.group else \
                      f"That needs at least {plan.needs} selected pieces (use Shift to add)."
        else:
            why = "No hay nada seleccionado en el lienzo. Pasa a Seleccionar, elige la pieza y repite la orden." if es \
                else "Nothing is selected on the canvas. Switch to Select, pick the piece and repeat the order."
        return {"ok": False, "handled": True, "changed": False, "reply": why}
    if len(selection) == 1 and not inserting and not plan.group:
        try:
            wider = _around(services, project_id, selection[0], found.get("revision"), text)
        except (ValueError, LookupError):
            wider = None
        selection = [wider] if wider else selection
    refs = [ElementRef.model_validate({**item, "revision": item.get("revision") or found.get("revision")})
            for item in selection]
    looks = _measured_now(services, project_id, [item["selector"] for item in selection[:4] if item.get("selector")]) \
        if any(op["op"] in {"material", "style"} for op in plan.operations) else []
    first = selection[0]
    extra = []
    scrolling = any(op["op"] == "scroll" and op.get("value") == "auto" for op in plan.operations)
    parent = (first.get("parent") or "").split("|", 1)
    if scrolling and len(selection) == 1 and first.get("tag") in {"table", "thead", "tbody", "tr", "td", "th"} \
            and len(parent) == 2 and parent[1]:
        # A table does not scroll by itself: its container does.
        refs = [ElementRef(selector="", vsrc=parent[1], tag=parent[0],
                           revision=first.get("revision") or found.get("revision"))]
        extra.append("se lo puse a su contenedor, porque una tabla no desplaza por sí sola" if es
                     else "set on its container, because a table does not scroll by itself")
    operations = []
    try:
        if plan.group:
            result, phrase = _group(services, project_id, refs, plan.group, lang)
            phrases = [phrase]
        else:
            box = first.get("box") or {}
            font = re.match(r"([\d.]+)px", (first.get("computed") or {}).get("fontSize") or "")
            for index, op in enumerate(plan.operations):
                if "relative" in op and op["relative"][0] == "both" and first.get("tag") in TEXT_TAGS and font:
                    # «Más grande / más pequeño» on a text means its lettering, not its box.
                    size = max(8, round(float(font.group(1)) * op["relative"][1]))
                    op = {"op": "style", "styles": {"font-size": f"{size}px"}}
                    plan.checks[index] = ("font", size)
                    plan.phrases[index] = f"la letra pasa de {round(float(font.group(1)))} px a {size} px" if es \
                        else f"lettering from {round(float(font.group(1)))} px to {size} px"
                elif "relative" in op:
                    axis, factor = op["relative"]
                    sized = {"op": "resize"}
                    if axis in {"width", "both"} and box.get("w"):
                        sized["width"] = round(box["w"] * factor)
                    if axis in {"height", "both"} and box.get("h"):
                        sized["height"] = round(box["h"] * factor)
                    op = sized
                operations.append(Operation.model_validate(op))
            body = OperationsBody(targets=refs, operations=operations, lang=lang)
            result = apply_operations(services.app_projects, project_id, body, actor=None, author=AUTHOR)
            phrases = plan.phrases + extra
    except (ValueError, LookupError) as error:
        message = str(error).split(" / ")[0 if es else -1]
        return {"ok": False, "handled": True, "changed": False,
                "reply": f"{'No lo he cambiado' if es else 'Not changed'}: {message[:1].lower() + message[1:]}."}
    target = _name(first, es)
    if not result.get("changed"):
        return {"ok": True, "handled": True, "changed": False, "revision": result.get("revision"),
                "reply": f"{target[:1].upper()}{target[1:]} " + ("ya estaba así; no he creado ninguna versión nueva." if es
                                                                  else "was already like that; no new version was made.")}
    removed = any(op["op"] == "delete" for op in plan.operations)
    selectors = [item["selector"] for item in selection if item.get("selector")] if removed else result["targets"][:4]
    after = _measure(services, project_id, selectors, result["revision"],
                     reveal=any(op["op"] in {"insert", "duplicate"} for op in plan.operations))
    facts, problems = _verify(plan.checks, first, after, removed, es)
    if after and not removed and (same := _unchanged_look(operations, looks, after)):
        one, count = len(after) == 1, f"{len(same)} {'de' if es else 'of'} {len(after)}"
        problems.append(("se ve igual que antes" if one else f"{count} piezas se ven igual que antes") +
                        ": ya tenía ese aspecto o una regla de la página lo fija" if es else
                        ("it looks the same as before" if one else f"{count} pieces look the same as before") +
                        ": it already looked like that or a page rule sets it")
    seconds = time.monotonic() - started
    sentence = "; ".join(phrase for phrase in phrases if phrase) or ("apliqué el cambio" if es else "applied the change")
    if not es:
        reply = f"Applied to {target} ({sentence}), but in the preview {problems[0]}. It is a new version: Ctrl+Z undoes it." \
            if problems else f"Done on {target}: {sentence}" + (f" ({', '.join(facts)})" if facts else "") + \
            ". It is a new version: carry on with the handles or undo it with Ctrl+Z."
    elif problems:
        reply = (f"Lo apliqué a {target} ({sentence}), pero al medirlo en la vista previa {problems[0]}. "
                 "Queda como versión nueva: Ctrl+Z la deshace.")
    else:
        reply = f"Hecho en {target}: {sentence}" + (f" ({', '.join(facts)})" if facts else "") + \
                ". Es una versión nueva: puedes seguir con las asas o deshacerla con Ctrl+Z."
    return {"ok": not problems, "handled": True, "changed": True, "revision": result["revision"],
            "undo": result.get("undo"), "reply": reply, "verified": after is not None, "problems": problems,
            "seconds": round(seconds, 2)}


def pieces_before(services, project_id, targets) -> list[dict]:
    """The pieces an agent's batch is about to change, as the preview shows them now (for `verified`)."""
    if not targets:
        from .canvas_operations import agent_selection

        selected = agent_selection(services, project_id)["selection"]
        return _measured_now(services, project_id, [item["selector"] for item in selected if item.get("selector")]) or selected
    selectors = [ref if isinstance(ref, str) else getattr(ref, "selector", "") for ref in targets]
    return _measured_now(services, project_id, [selector for selector in selectors if selector])


def _measured_now(services, project_id, selectors) -> list[dict]:
    canvas = services.app_projects.canvas
    if not selectors or not canvas.has_preview(project_id):
        return []
    reply = canvas.measure(project_id, selectors)
    return reply["result"].get("selection", []) if reply.get("ok") else []


def _image_measurement(after, edit):
    """Report observable fields only. An alt-only edit need not change any pixels."""
    if not after or len(after) != 1:
        return {"measured": False, "note": "Guardado. No se pudo medir la imagen en la vista previa."}
    item = next(iter(after.values()))
    actual = item.get("image") or {}
    css = item.get("computed") or {}
    observed = {"width": actual.get("width"), "height": actual.get("height"),
                "fit": css.get("objectFit"), "position": css.get("objectPosition"), "ratio": css.get("aspectRatio")}
    checks = {"loaded": bool(observed["width"] and observed["height"])}
    if edit.alt is not None:
        checks["alt"] = actual.get("alt") == edit.alt
    if edit.fit is not None:
        checks["fit"] = observed["fit"] == edit.fit
    if edit.x is not None:
        checks["position"] = observed["position"] == f"{edit.x}% {edit.y}%"
    if edit.ratio is not None:
        checks["ratio"] = (observed["ratio"] or "").replace(" ", "") == edit.ratio
    matched = all(checks.values())
    return {"measured": True, "matches": matched, "checks": checks, "image": observed,
            "note": "La imagen está cargada y las propiedades medidas coinciden. Para ver el encuadre usa app_project_render."
                    if matched else "Guardado. Revisa las propiedades que no se han podido confirmar en la vista previa."}


def agent_verification(services, project_id, operations, result, before: list[dict]) -> dict:
    """What the open preview shows after an agent's batch, so the agent does not say «done» on faith."""
    if not result.get("changed"):
        return {"measured": False, "note": "Nada cambió en la fuente: la pieza ya estaba así."}
    if any(getattr(op, "op", None) == "responsive" for op in operations):
        return {"measured": False, "note": "Guardado. Comprueba los anchos afectados y escritorio con app_project_render (isolated=true)."}
    removed = any(getattr(op, "op", None) == "delete" for op in operations)
    selectors = [item.get("selector") for item in before if item.get("selector")] if removed else result.get("targets", [])[:4]
    added = any(getattr(op, "op", None) in {"insert", "duplicate"} for op in operations)
    after = _measure(services, project_id, selectors, result["revision"], wait=6.0, reveal=added and not removed)
    if after is None:
        return {"measured": False, "note": "No hay vista previa abierta que medir; el cambio está guardado."}
    texture = next((op for op in reversed(operations) if op.op == "texture"), None)
    if texture and not removed:
        from .canvas_textures import texture_settings

        expected = None if texture.value == "none" else {
            **texture_settings(texture.value, texture.variant, texture.params), "active": True}
        matches = bool(selectors) and len(selectors) == len(result.get("targets", [])) and all(
            selector in after and after[selector].get("texture") == expected for selector in selectors)
        return {"measured": True, "matches": matches,
                "textures": {key: item.get("texture") for key, item in after.items()},
                "note": "La textura calculada coincide. Comprueba el contraste con app_project_render."
                        if matches else "No se ha podido confirmar la textura en todas las piezas."}
    moved = [op for op in operations if op.op == "motion"]
    if moved and not removed and len(moved) == len(operations):
        pieces = {key: item.get("motion") for key, item in after.items()}
        wanted = moved[-1].value
        ok = bool(pieces) and (wanted is None or all(
            (motion is None) if wanted == "none" and not moved[-1].variant else wanted == "none" or wanted in {
                *((motion or {}).get(k) for k in ("enter", "hover", "loop", "scroll")), "cascade" if (motion or {}).get("cascade") else None}
            for motion in pieces.values()))
        return {"measured": True, "matches": ok, "motion": pieces,
                "note": "El movimiento está en la pieza. En modo Seleccionar la página está quieta: se ve con «Reproducir» o navegando."
                        if ok else "No se ha podido confirmar el movimiento en todas las piezas."}
    if not removed and operations and operations[-1].op == "image":
        return _image_measurement(after, operations[-1].image)
    if removed:
        return {"measured": True, "note": "Borrado." if not after else "La pieza sigue apareciendo en la vista previa."}
    old = {item.get("selector"): item for item in before}
    pieces = []
    notes = [f"{selector} se ve igual que antes: el estilo está guardado, pero ya tenía ese aspecto o una regla de la "
             "página lo fija (por ejemplo con !important)." for selector in _unchanged_look(operations, before, after)]
    for selector, item in list(after.items())[:4]:
        prior = old.get(selector) or (before[0] if len(before) == 1 and len(after) == 1 else {})
        box, prior_box = item.get("box") or {}, prior.get("box") or {}
        computed, prior_computed = item.get("computed") or {}, prior.get("computed") or {}
        pieces.append({"selector": selector, "box_before": prior_box or None, "box_after": box,
                       "position": computed.get("position"), "overflowY": computed.get("overflowY")})
        for op in operations:
            kind = getattr(op, "op", None)
            if kind == "resize" and prior_box:
                for axis, key, name in (("width", "w", "ancho"), ("height", "h", "alto")):
                    wanted = getattr(op, axis, None)
                    if wanted is None or wanted in {"content", "flexible"}:
                        continue
                    if abs((box.get(key) or 0) - (prior_box.get(key) or 0)) < 1:
                        notes.append(f"El {name} de {selector} no cambió ({round(box.get(key) or 0)} px): su contenedor "
                                     "lo limita (por ejemplo, una rejilla; para todo el ancho añade "
                                     "style grid-column: 1 / -1).")
            elif kind == "scroll" and (op.value or "auto") in {"auto", "scroll"} and computed.get("overflowY") not in {"auto", "scroll"}:
                notes.append(f"{selector} no tiene desplazamiento interno (overflow {computed.get('overflowY')}).")
            elif kind == "position" and op.value and computed.get("position") != op.value:
                notes.append(f"{selector} sigue con position {computed.get('position')}.")
            elif kind == "shape" and prior_computed and prior_computed.get("borderRadius") == computed.get("borderRadius"):
                notes.append(f"{selector}: el radio sigue en {computed.get('borderRadius')}; una regla de la página lo fija.")
    return {"measured": True, "pieces": pieces, "changed_on_screen": not notes,
            "note": " ".join(notes) if notes else "Comprobado en la vista previa: el cambio se ve."}

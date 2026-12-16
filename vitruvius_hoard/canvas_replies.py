"""The canvas Conversation in English: what it answers (`step` and the names) and the orders it reads (`in_spanish`).

The orders module writes its replies in Spanish next to each pattern. Here every step is said from the operation it
became, so both languages describe the same edit, and an English order is read by the same patterns."""

import re

PIECES = {**dict.fromkeys(("h1", "h2", "h3", "h4", "h5", "h6"), "the heading"),
          **dict.fromkeys(("p", "span", "strong", "em", "small"), "the text"), "a": "the link", "button": "the button",
          "img": "the image", "svg": "the drawing", "article": "the card", "section": "the section", "header": "the header",
          "footer": "the footer", "nav": "the menu", "main": "the page", "table": "the table", **dict.fromkeys(("ul", "ol"), "the list"),
          "li": "the item", **dict.fromkeys(("input", "select", "textarea"), "the field"), "form": "the form", "label": "the label",
          "div": "the container", "aside": "the panel", "figure": "the figure", "video": "the video"}
AROUND = {"card": "the card", "section": "the section", "block": "the block", "button": "the button"}
MOTION = {
    "cascade": "what is inside comes in one by one", "from-left": "it comes in from the left", "from-right": "it comes in from the right",
    "rise": "it rises into place", "zoom": "it grows into place", "focus": "it comes into focus", "wipe": "it is uncovered as it enters",
    "fade": "it fades in", "lift": "it lifts under the pointer", "tilt": "it tilts towards the pointer",
    "shine": "a shine crosses it under the pointer", "press": "it sinks when pressed", "underline": "its underline grows under the pointer",
    "float": "it floats", "pulse": "it pulses", "marquee": "it runs as a marquee", "drift": "its gradient drifts",
    "parallax": "it moves with parallax on scroll", "grow": "it grows as it enters", "progress": "it fills as the page scrolls",
}
SHAPES = {"pill": "a pill shape", "circle": "a circle shape", "square": "square corners", "rounded": "rounded corners"}
GLASS = {"frosted": "frosted glass", "lens": "lens glass", "glare": "glass with glare", "clear": "clear glass", "tinted": "tinted glass"}
EDGES = {"top": "to the top", "bottom": "to the bottom", "left": "to the left", "right": "to the right"}
SIZES = {("width", True): "wider", ("width", False): "narrower", ("height", True): "taller", ("height", False): "shorter",
         ("both", True): "bigger", ("both", False): "smaller"}
WHICH_SIZE = ("What size would you like? I can make it wider, narrower, taller, shorter, bigger or smaller, fill the width, "
              "make it flexible or fit its content. A number works too, for example “300 px wide”.")


def step(op: dict) -> str:
    """One operation of an order, as the second half of “Done on …: …”. Helper steps say nothing."""
    kind, value, params = op["op"], op.get("value"), op.get("params") or {}
    if kind == "material":
        if value == "none":
            return "removed the material"
        if "blur" in params:
            return "less blur" if str(params["blur"]).startswith("-") else "more blur"
        if "opacity" in params:
            return "more see-through" if str(params["opacity"]).startswith("-") else "more opaque"
        return "now in " + (GLASS.get(op.get("variant"), "glass") if value == "glass" else
                            "a moving aurora" if value == "aurora" else f"{value} material")
    if kind == "light":
        return "removed the light that follows the pointer" if value == "none" else "a light now follows the pointer"
    if kind == "motion":
        if value == "none":
            return "it no longer moves by itself" if op.get("variant") == "loop" else "removed the motion"
        if value:
            return "now " + MOTION[value]
        key, amount = next(iter(params.items()))
        more = str(amount).startswith("+")
        return ("slower" if more else "faster") if key == "duration" else ("stronger motion" if more else "subtler motion")
    if kind == "shape":
        return "now with " + SHAPES[value]
    if kind == "scroll":
        return "removed its inner scrolling" if value == "visible" else "it now scrolls inside"
    if kind == "position":
        if value == "static":
            return "released (no longer pinned)"
        return f"pinned {EDGES[op['edge']]}" + (" of the window" if value == "fixed" else " (it sticks on scroll)")
    if kind == "resize":
        if "relative" in op:
            axis, factor = op["relative"]
            return "made " + SIZES[axis, factor > 1]
        axis = "width" if "width" in op else "height"
        size = op[axis]
        return {"fill": f"it now fills the {axis}", "flexible": f"its {axis} is now flexible",
                "content": "it fits its content"}.get(size) or f"{axis} {size:g} px"
    if kind == "insert":
        return f"added a piece ({(op.get('component') or 'block').replace('-', ' ')})"
    return {"duplicate": "duplicated", "delete": "deleted", "align": "aligned", "distribute": "spread evenly"}.get(kind, "")


# English orders are put in the words the patterns of `canvas_intents` read, in this order. A word left in English is one
# the order does not know, so the whole order goes to the agent.
_PLACES = r"(?: of)?(?: (?:it|this|these|them|the selection))?"
_COLOURS = {"green": "verde", "blue": "azul", "red": "rojo", "pink": "rosa", "purple": "morado", "violet": "violeta", "orange": "naranja",
            "yellow": "amarillo", "gold": "dorado", "grey": "gris", "gray": "gris", "black": "negro", "white": "blanco", "cyan": "cian",
            "turquoise": "turquesa", "teal": "turquesa"}
_COMPONENTS = (("button group|group of buttons", "grupo de botones"), ("buttons?", "boton"), ("top bar|nav(?:igation)? bar|navbar", "barra superior"),
               ("side ?bar|side panel", "barra lateral"), ("tabs", "pestanas"), ("cards?", "tarjeta"), ("lists?", "lista"), ("tables?", "tabla"),
               ("forms?", "formulario"), ("(?:text |input )?fields?|inputs?", "campo"), ("images?|pictures?|photos?", "imagen"),
               ("icons?", "icono"), ("texts?|paragraphs?", "texto"), ("scroll(?:ing)? area", "zona con scroll"),
               ("modal|dialog", "dialogo"), ("dividers?|separators?", "separador"))
_COUNTS = {"a": "un", "an": "un", "another": "otro", "one": "un", "two": "dos", "three": "tres", "four": "cuatro"}
_ADD = re.compile(r"\b(?:add|insert|put)(?: in)? (a|an|another|one|two|three|four)(?: new)? (" + "|".join(p for p, _ in _COMPONENTS) + r")\b")
_WORDS = [(re.compile(pattern), words) for pattern, words in (
    (r"^(?:please |can you |could you |i want (?:it )?(?:to be )?|i would like (?:it )?(?:to be )?)+| please$", ""),
    # Size
    (r"\b(?:a (?:bit|little)|slightly|much) (?=\w+er\b|more\b|less\b)", ""),
    (r"\b(\d{2,4}) ?(?:px|pixels?)? (?:wide|in width|width)\b|\bwidth (?:to |of )?(\d{2,4}) ?(?:px|pixels?)?", r"\1\2 px de ancho"),
    (r"\b(\d{2,4}) ?(?:px|pixels?)? (?:tall|high|in height|height)\b|\bheight (?:to |of )?(\d{2,4}) ?(?:px|pixels?)?", r"\1\2 px de alto"),
    (r"\b(?:full|whole|all the) width\b|\b(?:fill|take)s?(?: up)? the (?:full |whole )?width\b", "todo el ancho"),
    (r"\b(?:full|whole|all the) height\b|\b(?:fill|take)s?(?: up)? the (?:full |whole )?height\b", "todo el alto"),
    (r"\bfits? (?:(?:to )?its |(?:to )?the |to )?content\b", "ajusta al contenido"),
    (r"\b(?:the |its )?(?:size|width) (?:is )?(?:flexible|fluid)\b|\b(?:flexible|fluid)(?: (?:size|width))?\b", "flexible"),
    (r"\bwider\b", "mas ancho"), (r"\bnarrower\b", "mas estrecho"), (r"\btaller\b", "mas alto"), (r"\bshorter\b", "mas bajo"),
    (r"\b(?:bigger|larger)\b", "mas grande"), (r"\bsmaller\b", "mas pequeno"),
    # Material and shape
    (r"\b(?:remove|clear|no|without)(?: the| its| any)? material\b", "quita el material"),
    (r"\b(more|less) (?:blurred|blurry|blur)\b", lambda m: ("mas" if m[1] == "more" else "menos") + " desenfoque"),
    (r"\b(more|less) (?:transparent|translucent|see through)\b", lambda m: ("mas" if m[1] == "more" else "menos") + " transparente"),
    (r"\b(more|less) opaque\b", lambda m: ("mas" if m[1] == "more" else "menos") + " opaco"),
    (r"\b(?:frosted glass|glass frosted)\b", "cristal esmerilado"), (r"\b(?:lens|liquid) glass\b|\bglass lens\b", "cristal tipo lente"),
    (r"\bglass with (?:a )?(?:glare|reflections?)\b", "cristal con reflejos"), (r"\bclear glass\b", "cristal transparente"),
    (r"\btint(?:ed)?(?: (?:it|this|these|them))?(?: in)? (" + "|".join(_COLOURS) + r")\b|\b(" + "|".join(_COLOURS) + r")(?: tinted)? glass\b",
     lambda m: "cristal " + _COLOURS[m[1] or m[2]]),
    (r"\btinted glass\b", "cristal tintado"), (r"\bglass\b", "cristal"), (r"\baurora background\b", "fondo aurora"),
    (r"\b(?:remove|turn off|no)(?: the)? (?:light|glow|shine)\b", "quita el brillo"),
    (r"\b(?:a )?(?:light|glow|shine) (?:that )?follow(?:s|ing)?(?: the)? (?:pointer|mouse|cursor)\b", "brillo que sigue al raton"),
    (r"\b(?:round(?:ed)?(?: the| its)? corners|rounded)\b", "esquinas redondeadas"),
    (r"\b(?:square|sharp)(?: the| its)? corners\b", "esquinas rectas"), (r"\b(?:a )?circle\b", "circulo"),
    # Place
    (r"\b(?:remove|no|without)(?: the| its)?(?: inner)? (?:scroll(?:ing|bar)?)\b", "quita el scroll"),
    (r"\badd(?: an?)?(?: inner)? scroll(?:ing|bar)?\b|\b(?:make )?(?:it |this )?scrollable\b", "mete un scroll"),
    (r"\b(?:unpin|unstick|release)\b", "desfija"), (r"\b(?:pin|stick)\b", "fija"),
    (r"\b(?:to|in) the (?:window|screen|viewport)\b", "a la ventana"),
    (r"\b(?:inside|into|in) (?:that|the last one|the other one)\b", "dentro de aquello"),
    (r"\b(?:to the right|on the right|next|beside) (?:of |to )?the (?:title|heading)\b", "a la derecha del titulo"),
    (r"\b(?:below|under|after) the (?:title|heading)\b", "debajo del titulo"), (r"\b(?:above|before) the (?:title|heading)\b", "encima del titulo"),
    (r"\b(?:in|into|as) (?:a |one )?row\b|\bside by side\b", "en fila"), (r"\b(?:in|into|as) (?:a |one )?column\b|\bstack(?:ed)?\b", "en columna"),
    (rf"\binside{_PLACES}\b", "dentro"), (rf"\b(?:next to|beside|after){_PLACES}\b", "al lado"),
    (rf"\b(?:below|under|underneath){_PLACES}\b", "debajo"), (rf"\b(?:above|before){_PLACES}\b", "encima"), (r"\bhere\b", "aqui"),
    # Pieces
    (r"\b(?:duplicate|clone|copy)\b", "duplica"), (r"\b(?:cent(?:er|re)(?= (?:them|these))|align(?: \w+)?(?: to)?(?: the)? cent(?:er|re))\b", "alinea al centro"),
    (r"\balign\b", "alinea"), (r"\b(?:spread|distribute|space)(?= \w)", "reparte"), (r"\bevenly\b", ""),
    (r"\bvertically\b", "en vertical"), (r"\bhorizontally\b", "en horizontal"),
    (r"^(?:delete|remove)(?: (?:it|this|these|them|the (?:piece|selection)))?$", "borra"),
    (r"\b(?:(?:to|at|on|by) )?(?:the )?top\b", "arriba"), (r"\b(?:(?:to|at|on|by) )?(?:the )?bottom\b", "abajo"),
    (r"\b(?:(?:to|at|on|by) )?(?:the )?left\b", "a la izquierda"), (r"\b(?:(?:to|at|on|by) )?(?:the )?right\b", "a la derecha"),
    (r"^(?:put|move|place|add|give)\b", "pon"), (r"\b(?:these|those|them|its?|buttons?|cards?|pieces?|size|and|then|also)\b", ""),
)]


def in_spanish(text: str) -> str:
    """An order already normalised (lower case, no accents), with the English it knows in Spanish."""
    if re.search(r"\b(?:not|never|don t|dont)\b", text):
        return text
    text = _ADD.sub(lambda m: f"anade {_COUNTS[m[1]]} " + next(es for en, es in _COMPONENTS if re.fullmatch(en, m[2])), text)
    for pattern, words in _WORDS:
        text = pattern.sub(words, text)
    return re.sub(r"\s+", " ", text).strip()

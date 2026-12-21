"""Four whole screens in the family's look, to start an application from or to see the system at work.

Each one is a real composition of the theme (list and detail, editor with proposals, board of things, viewer of a piece) with its data
and its behaviour: search, selection with the arrows, filters, tabs, undo. Texts are written ``[[español||English]]``."""

from __future__ import annotations

import json
import re
from html import escape
from typing import Any

_WORDS = re.compile(r"\[\[(.*?)\|\|(.*?)\]\]", re.S)

SCREENS: list[dict[str, str]] = [
    {"id": "list", "es": "Lista y detalle", "en": "List and detail", "use_es": "Papeles, correo, pedidos, contactos", "use_en": "Documents, mail, orders, contacts"},
    {"id": "editor", "es": "Editor con propuestas", "en": "Editor with proposals", "use_es": "Textos, contratos, guiones", "use_en": "Texts, contracts, scripts"},
    {"id": "board", "es": "Tablero de cosas", "en": "Board of things", "use_es": "Lo reciente de varias clases, con su forma", "use_en": "Recent things of several kinds, each in its shape"},
    {"id": "viewer", "es": "Visor", "en": "Viewer", "use_es": "Una pieza, un plano, una foto con sus medidas", "use_en": "A part, a plan, a picture with its measures"},
]


def words(text: str, lang: str) -> str:
    return _WORDS.sub(lambda m: m.group(1 if lang == "es" else 2), text)


def _icon(path: str, size: int = 16) -> str:
    return f'<svg class="h-ic" viewBox="0 0 16 16" width="{size}" height="{size}" fill="none" stroke="currentColor" stroke-width="1.4" aria-hidden="true"><path d="{path}"/></svg>'


MENU, CLOSE, BACK, THEME = "M2 4h12M2 8h12M2 12h12", "M4 4l8 8M12 4l-8 8", "M10 3 5 8l5 5", "M8 2.5a5.5 5.5 0 1 0 5.5 5.5A4.4 4.4 0 0 1 8 2.5z"


def _top(extra: str = "", side: str = "") -> str:
    menu = f'<button type="button" class="h-btn h-btn-0 h-btn-i s-phone" data-show="lateral" aria-label="{side}">{_icon(MENU)}</button>' if side else ""
    return (f'<header class="h-barra h-arriba">{menu}<i class="h-canal"></i><b>{{{{name}}}}</b><span class="h-crece"></span>{extra}'
            f'<button type="button" class="h-btn h-btn-0 h-btn-i" data-scheme aria-label="[[Tema claro u oscuro||Light or dark theme]]">{_icon(THEME)}</button></header>')


# title, folder, due (iso), amount, state
_PAPERS = [
    ("Factura de la luz", "Electricity bill", "Casa", "2026-12-23", 86.42, "x"), ("ITV", "Vehicle inspection", "Coche", "2026-12-24", 43.10, "x"),
    ("Cuota de la comunidad", "Building fees", "Casa", "2026-12-31", 64.00, "d"), ("Seguro del coche", "Car insurance", "Coche", "2027-01-04", 312.75, ""),
    ("Alquiler del trastero", "Storage room rent", "Casa", "2027-01-05", 55.00, "d"), ("Revisión dental", "Dental check-up", "Salud", "2027-01-08", 60.00, ""),
    ("Factura del agua", "Water bill", "Casa", "2027-01-11", 31.88, ""), ("Gestoría, cuarto trimestre", "Accountant, fourth quarter", "Trabajo", "2027-01-15", 90.00, ""),
    ("IVA del trimestre", "Quarterly VAT", "Trabajo", "2027-01-20", 178.39, ""), ("Gas natural", "Natural gas", "Casa", "2027-01-22", 0, "r"),
    ("Contrato de alquiler", "Lease", "Casa", "2027-02-01", 0, "r"), ("Garantía de la lavadora", "Washing machine warranty", "Casa", "2027-02-14", 0, "g"),
    ("Factura del dominio", "Domain invoice", "Trabajo", "2026-12-02", 14.52, "p"), ("Impuesto de circulación", "Road tax", "Coche", "2026-11-30", 59.64, "p"),
    ("Análisis de sangre", "Blood test", "Salud", "2026-11-26", 0, "g"), ("Factura del taller", "Garage invoice", "Coche", "2026-11-18", 224.10, "p"),
    ("Internet y móvil", "Internet and phone", "Casa", "2026-11-15", 47.90, "p"), ("Recibo del gimnasio", "Gym receipt", "Salud", "2026-11-05", 32.00, "p"),
    ("Presupuesto de pintura", "Painting quote", "Casa", "2026-11-03", 640.00, "g"), ("Certificado de empadronamiento", "Residence certificate", "Casa", "2026-10-29", 0, "g"),
    ("Extracto de octubre", "October statement", "Banco", "2026-10-31", 0, "g"), ("Extracto de septiembre", "September statement", "Banco", "2026-09-30", 0, "g"),
    ("Póliza de hogar", "Home policy", "Casa", "2026-09-21", 143.20, "p"), ("Tasas del pasaporte", "Passport fee", "Trabajo", "2026-09-12", 30.00, "p"),
]
_FOLDER = {"Casa": "Home", "Coche": "Car", "Salud": "Health", "Trabajo": "Work", "Banco": "Bank"}
_STATE = {"x": ("h-ins h-ins-x", "Vence pronto", "Due soon"), "d": ("h-ins", "Domiciliado", "Direct debit"), "": ("", "", ""), "r": ("h-ins h-ins-on", "Por revisar", "To review"),
          "p": ("h-ins h-ins-ok", "Pagado", "Paid"), "g": ("", "Guardado", "Kept")}


def _list(lang: str) -> str:
    es = lang == "es"
    rows = []
    for i, (a, b, folder, due, amount, state) in enumerate(_PAPERS):
        cls, s_es, s_en = _STATE[state]
        label = s_es if es else s_en
        badge = f'<span class="{cls}">{label}</span>' if cls else f'<span class="h-sub">{label}</span>' if label else ""
        rows.append(f'<tr tabindex="{0 if i == 0 else -1}" aria-selected="{"true" if i == 0 else "false"}" data-folder="{folder}" data-due="{due}" data-amount="{amount}" data-state="{state}">'
                    f'<td>{escape(a if es else b)}</td><td class="s-wide">{folder if es else _FOLDER[folder]}</td><td><time datetime="{due}"></time></td>'
                    f'<td class="h-num"><data value="{amount}"></data></td><td class="s-wide">{badge}</td></tr>')
    folders = "".join(f'<button type="button" class="h-fila" aria-pressed="false" data-filter="folder:{f}"><span class="h-crece">{f if es else e}</span>'
                      f'<small>{sum(1 for p in _PAPERS if p[2] == f)}</small></button>' for f, e in _FOLDER.items())
    waiting = sum(1 for p in _PAPERS if p[5] in ("x", "d", "", "r"))
    return f"""<div class="h-app" data-screen="list" style="--hoard-der:340px">
{_top(side="[[Filtros||Filters]]")}
<aside class="h-lateral h-panel">
<button type="button" class="h-fila" aria-pressed="false" data-filter="waiting"><span class="h-crece">[[Pendientes||Pending]]</span><small>{waiting}</small></button>
<button type="button" class="h-fila" aria-pressed="true" data-filter=""><span class="h-crece">[[Todos||All]]</span><small>{len(_PAPERS)}</small></button>
<div class="s-group">[[Carpetas||Folders]]</div>{folders}
</aside>
<main class="h-centro">
<div class="h-herr"><input class="h-campo s-search" type="search" placeholder="[[Buscar papel||Find a document]]" aria-label="[[Buscar papel||Find a document]]"><span class="h-crece"></span>
<button type="button" class="h-btn h-btn-1" data-new>[[Añadir papel||Add a document]]</button></div>
<div class="h-rueda"><table class="h-tabla"><thead><tr><th>[[Papel||Document]]</th><th class="s-wide">[[Carpeta||Folder]]</th><th aria-sort="none">[[Plazo||Due]]</th><th class="h-num">[[Importe||Amount]]</th><th class="s-wide">[[Estado||State]]</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<div class="h-vacio" hidden><b></b><button type="button" class="h-btn" data-clear>[[Borrar la búsqueda||Clear the search]]</button></div></div>
</main>
<aside class="h-inspector h-panel" aria-label="[[Detalle||Details]]">
<div class="h-panel-cab"><button type="button" class="h-btn h-btn-0 h-btn-i s-phone" data-show="" aria-label="[[Volver||Back]]">{_icon(BACK)}</button><span class="h-crece" data-field="title"></span></div>
<div class="h-tabs" role="tablist"><button type="button" role="tab" aria-selected="true" data-tab="data">[[Datos||Details]]</button><button type="button" role="tab" aria-selected="false" data-tab="log">[[Historial||History]]</button></div>
<div class="h-rueda s-pad" data-panel="data">
<div class="s-paper" aria-hidden="true"><b data-field="title"></b><span data-field="folder"></span><i></i><i></i><i style="width:70%"></i><strong data-field="amount"></strong></div>
<label class="h-dato"><span>[[Carpeta||Folder]]</span><select class="h-sel" data-edit="folder">{"".join(f'<option value="{f}">{f if es else e}</option>' for f, e in _FOLDER.items())}</select></label>
<label class="h-dato"><span>[[Plazo||Due]]</span><input class="h-campo" type="date" data-edit="due"></label>
<label class="h-dato"><span>[[Importe||Amount]]</span><input class="h-campo" type="number" step="0.01" min="0" data-edit="amount"></label>
<div class="h-dato"><span>[[Avisar||Remind me]]</span><input type="checkbox" class="h-int" checked aria-label="[[Avisar antes del plazo||Remind me before it is due]]"></div>
<div class="s-actions"><button type="button" class="h-btn" data-paid>[[Marcar pagado||Mark as paid]]</button><button type="button" class="h-btn h-btn-0 h-btn-x" data-remove>[[Eliminar||Delete]]</button></div>
</div>
<div class="h-rueda s-pad" data-panel="log" hidden><div class="h-dato"><span data-field="due"></span><span>[[Plazo||Due]]</span></div><div class="h-dato"><span>[[2 dic||2 Dec]]</span><span>[[Llegó por correo||Arrived by mail]]</span></div></div>
</aside>
<footer class="h-estado h-barra h-abajo"><span data-count></span><span data-sum></span></footer>
</div>"""


_EDITS = [
    ("entregará el proyecto en el plazo pactado", "will deliver the project within the agreed term", "entregará el proyecto antes del 30 de enero de 2027", "will deliver the project before 30 January 2027",
     "Un plazo sin fecha no se puede exigir", "A term without a date cannot be enforced"),
    ("a la mayor brevedad posible", "as soon as possible", "en 15 días naturales", "within 15 calendar days", "Pone un límite al pago", "Puts a limit on the payment"),
    ("cualquier tipo de información de cualquier naturaleza", "any kind of information of any nature whatsoever", "la información marcada como confidencial", "the information marked as confidential",
     "Dice qué es confidencial", "Says what is confidential"),
]


def _editor(lang: str) -> str:
    at = 0 if lang == "es" else 1
    mark = [f'<span class="s-edit" data-n="{i + 1}" tabindex="0"><del>{e[at]}</del><ins>{e[2 + at]}</ins></span>' for i, e in enumerate(_EDITS)]
    notes = "".join(f'<article class="s-note" data-n="{i + 1}" tabindex="0"><b>{i + 1}</b><p>{e[4 + at]}</p><div><button type="button" class="h-btn h-btn-0 h-btn-s" data-drop>[[Descartar||Discard]] <kbd class="h-tecl">X</kbd></button>'
                    f'<button type="button" class="h-btn h-btn-s" data-keep>[[Conservar||Keep]] <kbd class="h-tecl">A</kbd></button></div></article>' for i, e in enumerate(_EDITS))
    return f"""<div class="h-app" data-screen="editor" data-sin="lateral" style="--hoard-der:300px">
{_top(f'<button type="button" class="h-btn h-btn-0 s-phone" data-show="inspector">[[Cambios||Changes]]</button>')}
<main class="h-centro">
<div class="h-aviso" data-pending><span class="h-crece" data-left></span><button type="button" class="h-btn h-btn-0 h-btn-s" data-drop-all>[[Descartar todo||Discard all]]</button><button type="button" class="h-btn h-btn-s" data-keep-all>[[Conservar todo||Keep all]]</button></div>
<div class="h-rueda s-desk"><article class="h-hoja h-lee s-sheet" contenteditable="true" spellcheck="false" aria-label="[[Documento||Document]]">
<h1>[[Contrato de servicios||Services agreement]]</h1>
<p>[[Entre Taller Arcilla, en adelante el Estudio, y la Cooperativa del Molino, en adelante el Cliente, se acuerda lo siguiente.||Taller Arcilla, the Studio, and the Molino Cooperative, the Client, agree as follows.]]</p>
<h2>[[1. Trabajo||1. Work]]</h2>
<p>[[El Estudio diseñará la vajilla de la sala y||The Studio will design the dining-room tableware and]] {mark[0]}. [[Incluye doce platos, doce cuencos y doce tazas, con dos rondas de muestras.||It covers twelve plates, twelve bowls and twelve cups, with two rounds of samples.]]</p>
<h2>[[2. Pago||2. Payment]]</h2>
<p>[[El Cliente abonará 1.840 € más IVA||The Client will pay €1,840 plus VAT]] {mark[1]} [[desde la entrega. Un tercio se paga al firmar.||from delivery. One third is paid on signing.]]</p>
<h2>[[3. Confidencialidad||3. Confidentiality]]</h2>
<p>[[Las partes no divulgarán||The parties will not disclose]] {mark[2]} [[durante la relación ni en los dos años siguientes.||during the relationship or in the two years after it.]]</p>
<p>[[Las muestras rotas en el horno se repiten sin coste. Los esmaltes pueden variar de tono entre hornadas.||Samples broken in the kiln are repeated at no cost. Glazes may vary in tone between firings.]]</p>
</article></div></main>
<aside class="h-inspector h-panel" aria-label="[[Cambios propuestos||Proposed changes]]"><div class="h-panel-cab"><button type="button" class="h-btn h-btn-0 h-btn-i s-phone" data-show="" aria-label="[[Volver||Back]]">{_icon(BACK)}</button>[[Cambios||Changes]]</div><div class="h-rueda s-notes">{notes}</div></aside>
<footer class="h-estado h-barra h-abajo"><span data-words></span><span class="h-crece"></span><span>[[J y K pasan de uno a otro||J and K move between them]]</span></footer>
</div>"""


def _wave(n: int = 64) -> str:
    import math
    bars = "".join(f'<rect x="{i * 3}" y="{round(20 - h, 1)}" width="1.6" height="{round(h * 2, 1)}"/>' for i in range(n)
                   for h in [2 + 15 * abs(math.sin(i * .37) * math.sin(i * .083 + .6))])
    return f'<svg viewBox="0 0 {n * 3} 40" fill="currentColor" aria-hidden="true">{bars}</svg>'


BRACKET = ('<svg viewBox="0 0 320 240" aria-hidden="true"><g stroke="rgba(0,0,0,.35)" stroke-width="1" stroke-linejoin="round">'
           '<path fill="#8d8f8c" d="M60 150 170 206 170 222 60 166z"/><path fill="#a5a7a3" d="M170 206 262 160 262 176 170 222z"/><path fill="#c9cac6" d="M60 150 152 104 262 160 170 206z"/>'
           '<path fill="#9b9d99" d="M152 24 262 80 262 160 152 104z"/><path fill="#c1c3be" d="M144 28 152 24 152 104 144 108z"/><path fill="#d8d9d5" d="M144 28 152 24 262 80 254 84z"/>'
           '<path fill="#b3b5b0" d="M200 118 200 158 176 146z" opacity=".9"/></g>'
           '<g fill="#5f615e"><ellipse cx="116" cy="146" rx="13" ry="7"/><ellipse cx="176" cy="177" rx="13" ry="7"/><ellipse cx="190" cy="78" rx="8" ry="11" transform="rotate(-18 190 78)"/><ellipse cx="232" cy="99" rx="8" ry="11" transform="rotate(-18 232 99)"/></g></svg>')


def _board(lang: str) -> str:
    table = "".join(f"<tr><td>{a if lang == 'es' else b}</td><td class='h-num'>{v}</td></tr>" for a, b, v in
                    [("Reparaciones", "Repairs", "1.240"), ("Encargos", "Commissions", "3.875"), ("Clases", "Classes", "960"), ("Tienda", "Shop", "2.130")])
    things = [  # id, days ago, width, picture, title, detail
        (0, 206, f'<div class="s-page"><b>[[Contrato de servicios||Services agreement]]</b><i></i><i></i><i style="width:82%"></i><i></i><i style="width:46%"></i></div>', "[[Contrato de servicios||Services agreement]]", "[[3 cambios por decidir||3 changes to decide]]"),
        (0, 268, f'<div class="s-part">{BRACKET}</div>', "[[Escuadra del estante||Shelf bracket]]", "61 g, 84 × 60 × 48 mm"),
        (0, 300, f'<div class="s-sound">{_wave()}<small>12:40</small></div>', "[[Reunión con la cooperativa||Meeting with the cooperative]]", "[[4 acuerdos||4 decisions]]"),
        (1, 232, f'<table class="h-tabla s-mini"><tbody>{table}</tbody></table>', "[[Ingresos de diciembre||December income]]", "8.205 €"),
        (1, 300, '<div class="s-photo"><svg viewBox="0 0 300 190" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><path fill="#cfc6b4" d="M0 0h300v190H0z"/><path fill="#b7ab95" d="M0 128h300v62H0z"/><ellipse cx="112" cy="146" rx="70" ry="9" fill="#8f836d"/><path fill="#2d5557" d="M46 92h132c-3 34-28 54-66 54S49 126 46 92z"/><ellipse cx="112" cy="92" rx="66" ry="11" fill="#1f3e40"/><path fill="#e9e0cc" d="M196 88h58l-5 52c-1 6-6 8-24 8s-23-2-24-8z"/><ellipse cx="225" cy="88" rx="29" ry="6" fill="#c9bda3"/><path fill="none" stroke="#e9e0cc" stroke-width="7" d="M253 99c18-4 20 27-4 26"/></svg></div>', "[[Muestras de esmalte||Glaze samples]]", "[[Foto del taller||Workshop photo]]"),
        (1, 150, '<div class="s-page"><b>[[Presupuesto||Quote]]</b><i></i><i style="width:70%"></i><i></i><strong>1.840 €</strong></div>', "[[Presupuesto de la vajilla||Tableware quote]]", "[[Enviado||Sent]]"),
        (2, 222, f'<div class="s-sound">{_wave(46)}<small>3:05</small></div>', "[[Nota de voz del horno||Voice note about the kiln]]", "[[Transcrita||Transcribed]]"),
        (2, 176, '<div class="s-page"><b>[[Receta del esmalte verde||Green glaze recipe]]</b><i></i><i></i><i style="width:64%"></i></div>', "[[Receta del esmalte verde||Green glaze recipe]]", "[[Tercera versión||Third version]]"),
    ]
    day = ["[[Hoy||Today]]", "[[Ayer||Yesterday]]", "[[Domingo||Sunday]]"]
    shelves = "".join(f'<section class="s-shelf"><h2>{day[d]}</h2><div>' + "".join(
        f'<button type="button" class="h-cosa" style="width:{w}px" aria-selected="{"true" if d == 0 and k == 1 else "false"}" data-title="{t}">{pic}<b>{t}</b><small>{sub}</small></button>'
        for k, (_, w, pic, t, sub) in enumerate([x for x in things if x[0] == d])) + "</div></section>" for d in range(3))
    rows = "".join(f'<button type="button" class="h-fila" aria-selected="false" data-title="{t}"><span class="h-crece">{t}</span><small>{sub}</small><small class="s-day">{day[d]}</small></button>' for d, _, _, t, sub in things)
    return f"""<div class="h-app" data-screen="board" data-sin="lateral inspector">
{_top()}
<main class="h-centro"><div class="h-herr"><input class="h-campo s-search" type="search" placeholder="[[Buscar||Find]]" aria-label="[[Buscar||Find]]"><span class="h-crece"></span>
<div class="h-seg" role="group" aria-label="[[Vista||View]]"><button type="button" aria-pressed="true" data-view="shelf">[[Balda||Shelf]]</button><button type="button" aria-pressed="false" data-view="rows">[[Lista||List]]</button></div></div>
<div class="h-rueda s-shelves" data-of="shelf">{shelves}</div><div class="h-rueda s-pad" data-of="rows" hidden>{rows}</div>
<div class="h-flot h-suelto s-float" role="toolbar" aria-label="[[Acciones||Actions]]"><b></b><button type="button" class="h-btn h-btn-0" data-open>[[Abrir||Open]] <kbd class="h-tecl">[[Intro||Enter]]</kbd></button><button type="button" class="h-btn h-btn-0" data-pin>[[Fijar||Pin]]</button><button type="button" class="h-btn h-btn-0 h-btn-i" data-close aria-label="[[Cerrar||Close]]">{_icon(CLOSE)}</button></div>
</main><footer class="h-estado h-barra h-abajo"><span data-count></span></footer></div>"""


def _viewer(lang: str) -> str:
    dims = ('<g class="s-dims" stroke="currentColor" fill="currentColor" stroke-width="1"><path d="M60 178 170 234M60 172v10M170 228v10M178 230 270 184M178 225v10M270 178v10M272 80v80M267 80h10M267 160h10"/>'
            '<text x="98" y="222" stroke="none">84</text><text x="230" y="222" stroke="none">60</text><text x="280" y="124" stroke="none">48</text></g>')
    part = BRACKET.replace("</svg>", dims + "</svg>").replace('viewBox="0 0 320 240"', 'viewBox="30 10 280 240"')
    data = [("[[Medidas||Size]]", "84 × 60 × 48 mm"), ("[[Volumen||Volume]]", "48,9 cm³" if lang == "es" else "48.9 cm³"), ("[[Material||Material]]", "PETG"), ("[[Peso||Weight]]", "61 g"), ("[[Impresión||Printing]]", "3 h 12 min"), ("[[Agujeros||Holes]]", "4 × 5 mm")]
    return f"""<div class="h-app" data-screen="viewer" data-sin="lateral" style="--hoard-der:260px">
{_top(f'<button type="button" class="h-btn h-btn-0 s-phone" data-show="inspector">[[Ficha||Details]]</button>')}
<main class="h-centro"><div class="h-herr"><b>[[Escuadra del estante||Shelf bracket]]</b><span class="h-crece"></span><button type="button" class="h-btn" aria-pressed="true" data-dims>[[Cotas||Dimensions]]</button><button type="button" class="h-btn h-btn-1" data-print>[[Imprimir||Print]]</button></div>
<div class="s-stage" data-view="iso">{part}<div class="h-seg s-views" role="group" aria-label="[[Vista||View]]"><button type="button" aria-pressed="true" data-turn="iso">[[Isométrica||Isometric]]</button><button type="button" aria-pressed="false" data-turn="top">[[Planta||Top]]</button><button type="button" aria-pressed="false" data-turn="front">[[Alzado||Front]]</button></div></div></main>
<aside class="h-inspector h-panel" aria-label="[[Ficha||Details]]"><div class="h-panel-cab"><button type="button" class="h-btn h-btn-0 h-btn-i s-phone" data-show="" aria-label="[[Volver||Back]]">{_icon(BACK)}</button>[[Ficha||Details]]</div><div class="h-rueda s-pad">
{"".join(f'<div class="h-dato"><span>{a}</span><span>{b}</span></div>' for a, b in data)}
<label class="h-dato"><span>[[Relleno||Infill]]</span><input type="range" class="h-des" min="10" max="100" step="5" value="35" data-infill aria-label="[[Relleno||Infill]]"></label>
<div class="h-dato"><span></span><span data-infill-value>35 %</span></div></div></aside>
<footer class="h-estado h-barra h-abajo"><span>[[Cama 256 × 256 mm||256 × 256 mm bed]]</span><span>[[Cabe sin soportes||Fits without supports]]</span></footer></div>"""


BODIES = {"list": _list, "editor": _editor, "board": _board, "viewer": _viewer}

CSS = """/* What the four starting screens add to the theme. */
body{margin:0}
[hidden]{display:none!important}
.s-search{max-width:300px}
.s-group{padding:12px 8px 3px;color:var(--hoard-tinta-3);font-size:var(--hoard-f0)}
.s-pad{padding:10px 12px 20px}
.s-phone{display:none}
.s-actions{display:flex;gap:8px;margin-top:14px}
.s-paper{display:grid;gap:7px;width:150px;height:196px;margin:4px auto 16px;padding:14px 13px;align-content:start;border-radius:2px;background:var(--hoard-papel-2);color:var(--hoard-papel-tinta);box-shadow:var(--hoard-s2);font-size:11.5px;line-height:14px}
.s-paper span{color:#55554f}.s-paper i,.s-page i{height:3px;border-radius:1px;background:rgba(0,0,0,.16)}.s-paper strong{margin-top:8px;justify-self:end;font-size:13px}
.h-tabla td:first-child{max-width:0;width:44%}
.s-desk{padding:26px 24px 60px;background:var(--hoard-pozo)}
.s-sheet{max-width:600px;margin:0 auto;padding:44px 52px 60px;border-radius:2px;background:var(--hoard-papel-2);color:var(--hoard-papel-tinta);box-shadow:var(--hoard-s2);font:400 15.5px/26px var(--hoard-serif)}
.s-sheet h1{margin:0 0 20px;font-size:22px;line-height:28px;font-weight:600}.s-sheet h2{margin:20px 0 4px;font-size:15.5px;line-height:26px;font-weight:600}.s-sheet p{margin:0 0 10px}
.s-edit{border-radius:2px;cursor:pointer}.s-edit del{color:#8a4437;text-decoration-thickness:1px}.s-edit ins{margin-left:4px;text-decoration:none;background:rgba(214,146,14,.24);box-shadow:0 0 0 2px rgba(214,146,14,.24)}
.s-edit[aria-current=true] ins{background:rgba(214,146,14,.45);box-shadow:0 0 0 2px rgba(214,146,14,.45)}.s-edit[data-done] del{display:none}.s-edit[data-done] ins{margin:0;background:none;box-shadow:none;transition:background-color .5s}
.s-edit[data-done=drop] del{display:inline;color:inherit;text-decoration:none}.s-edit[data-done=drop] ins{display:none}
.s-note{display:grid;grid-template-columns:18px 1fr;gap:2px 6px;padding:10px 12px;border-bottom:1px solid var(--hoard-linea-suave)}.s-note>b{font-weight:500;color:var(--hoard-tinta-3)}.s-note p{margin:0}.s-note div{grid-column:2;display:flex;gap:6px;margin-top:4px}
.s-note[aria-current=true]{background:var(--hoard-elegido);box-shadow:inset 2px 0 0 var(--hoard-acento)}
.s-shelves{padding:6px 20px 80px}.s-shelf h2{margin:14px 0 0;font-size:var(--hoard-f1);font-weight:500;color:var(--hoard-tinta-3)}
.s-shelf>div{display:flex;flex-wrap:wrap;align-items:flex-end;gap:14px 26px}
.s-page{display:grid;gap:8px;align-content:start;min-height:170px;padding:16px 15px;background:var(--hoard-papel-2);color:var(--hoard-papel-tinta);line-height:16px}.s-page b{font:600 13px/17px var(--hoard-serif);margin-bottom:4px}.s-page strong{justify-self:end}
.s-part{background:var(--hoard-pozo);height:180px;display:grid;place-items:center}.s-part svg{height:160px}
.s-sound{display:grid;gap:6px;padding:14px 12px 8px;background:var(--hoard-pozo);color:var(--hoard-tinta-2)}.s-sound small{color:var(--hoard-tinta-3);font-size:var(--hoard-f0)}
.s-photo svg{display:block;width:100%;height:190px}
.s-mini td{background:var(--hoard-alza)}
.s-float{position:absolute;left:50%;bottom:16px;transform:translateX(-50%)}
.h-fila>.s-day{min-width:64px;text-align:right}
.s-stage{position:relative;flex:1;min-height:0;display:grid;place-items:center;background:radial-gradient(90% 80% at 50% 40%,var(--hoard-alza),var(--hoard-pozo))}
.s-stage>svg{height:min(68vh,100%);max-width:92%;transition:transform var(--hoard-t3) var(--hoard-curva)}.s-stage[data-view=top]>svg{transform:scaleY(.72) rotate(27deg)}.s-stage[data-view=front]>svg{transform:skewY(-27deg) scale(.92)}
.s-dims{color:var(--hoard-acento-tinta);font:500 9px var(--hoard-sans)}.s-stage[data-plain] .s-dims,.s-stage:not([data-view=iso]) .s-dims{display:none}
.s-views{position:absolute;right:14px;bottom:14px}
.s-toast{position:fixed;left:50%;bottom:40px;transform:translateX(-50%);z-index:90}
@media (max-width:760px){.s-phone{display:inline-flex}.s-wide{display:none!important}.s-search{max-width:none;flex:1}.h-herr .h-crece{display:none}.s-desk{padding:0}.s-sheet{padding:24px 18px 60px;border-radius:0}.s-shelves{padding:6px 12px 90px}.h-tabla td:first-child{width:auto}.s-note .h-btn-s{height:40px}}
"""

JS = """(() => {
  const app = document.querySelector('.h-app'); if (!app) return;
  const $ = (s, r = app) => r.querySelector(s), $$ = (s, r = app) => [...r.querySelectorAll(s)];
  const root = document.documentElement, es = root.lang !== 'en', L = (a, b) => es ? a : b, tag = es ? 'es-ES' : 'en-GB';
  const money = (v) => Number(v) ? new Intl.NumberFormat(tag, { style: 'currency', currency: 'EUR', useGrouping: 'always' }).format(v) : '';
  const day = (iso) => iso ? new Intl.DateTimeFormat(tag, { weekday: 'short', day: 'numeric', month: 'short' }).format(new Date(iso + 'T12:00')).replace(/[.,]/g, '') : '';
  let timer; const toast = (text, undo) => { document.querySelector('.s-toast')?.remove(); const t = document.createElement('div'); t.className = 'h-toast h-suelto s-toast'; t.setAttribute('role', 'status'); t.textContent = text;
    if (undo) { const b = document.createElement('button'); b.type = 'button'; b.className = 'h-btn h-btn-0 h-btn-s'; b.textContent = L('Deshacer', 'Undo'); b.onclick = () => { undo(); t.remove(); }; t.append(b); }
    document.body.append(t); clearTimeout(timer); timer = setTimeout(() => t.remove(), 5000); };
  addEventListener('pointermove', (e) => { const b = e.target.closest?.('.h-btn'); if (b) b.style.setProperty('--x', e.clientX - b.getBoundingClientRect().x + 'px'); }, { passive: true });
  $$('[data-show]').forEach((b) => b.onclick = () => { if (b.dataset.show) app.dataset.ve = b.dataset.show; else delete app.dataset.ve; });
  $('[data-scheme]').onclick = () => { if (root.dataset.theme === 'light') delete root.dataset.theme; else root.dataset.theme = 'light'; };
  $$('[data-tab]').forEach((b) => b.onclick = () => { $$('[data-tab]').forEach((x) => x.setAttribute('aria-selected', x === b)); $$('[data-panel]').forEach((p) => p.hidden = p.dataset.panel !== b.dataset.tab); });

  if (app.dataset.screen === 'list') {
    let filter = '', chosen = $('tbody tr');
    const rows = () => $$('tbody tr'), shown = () => rows().filter((r) => !r.hidden);
    const write = (r) => { r.querySelector('time').textContent = day(r.dataset.due); r.querySelector('data').textContent = money(r.dataset.amount); };
    const pick = (r, focus) => { if (!r) return; chosen = r; rows().forEach((x) => { x.setAttribute('aria-selected', x === r); x.tabIndex = x === r ? 0 : -1; }); if (focus) { r.focus(); r.scrollIntoView({ block: 'nearest' }); }
      const v = { title: r.cells[0].textContent, folder: r.cells[1].textContent, due: day(r.dataset.due), amount: money(r.dataset.amount) };
      $$('[data-field]').forEach((f) => f.textContent = v[f.dataset.field]); $$('[data-edit]').forEach((f) => f.value = r.dataset[f.dataset.edit]); $('[data-paid]').disabled = r.dataset.state === 'p' || !Number(r.dataset.amount); };
    const draw = () => { const q = $('.s-search').value.trim().toLowerCase();
      rows().forEach((r) => r.hidden = !((!q || r.textContent.toLowerCase().includes(q)) && (!filter || (filter === 'waiting' ? 'xdr'.includes(r.dataset.state) || !r.dataset.state : r.dataset.folder === filter.slice(7)))));
      const s = shown(); $('.h-vacio').hidden = !!s.length; $('.h-vacio b').textContent = q ? L(`Ningún papel con «${q}»`, `No document with “${q}”`) : L('Nada en esta carpeta', 'Nothing in this folder'); $('.h-tabla').hidden = !s.length;
      $('[data-count]').textContent = `${s.length} ${s.length === 1 ? L('papel', 'document') : L('papeles', 'documents')}`;
      const due = s.filter((r) => r.dataset.state !== 'p').reduce((n, r) => n + Number(r.dataset.amount), 0); $('[data-sum]').textContent = due ? `${money(due)} ${L('por pagar', 'to pay')}` : '';
      if (s.length && !s.includes(chosen)) pick(s[0]); };
    const mark = (r, state, html) => { r.dataset.state = state; r.cells[4].innerHTML = html; };
    rows().forEach(write); pick(chosen); draw();
    $('tbody').onclick = (e) => { const r = e.target.closest('tr'); if (r) { pick(r, true); if (matchMedia('(max-width:760px)').matches) app.dataset.ve = 'inspector'; } };
    $('tbody').onkeydown = (e) => { const s = shown(), i = s.indexOf(chosen), to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: s.length - 1 }[e.key]; if (to !== undefined) { e.preventDefault(); pick(s[Math.max(0, Math.min(s.length - 1, to))], true); } };
    $('.s-search').oninput = draw; $('[data-clear]').onclick = () => { $('.s-search').value = ''; draw(); };
    $$('[data-filter]').forEach((b) => b.onclick = () => { filter = b.dataset.filter; $$('[data-filter]').forEach((x) => x.setAttribute('aria-pressed', x === b)); delete app.dataset.ve; draw(); });
    $$('[data-edit]').forEach((f) => f.onchange = () => { chosen.dataset[f.dataset.edit] = f.value; if (f.dataset.edit === 'folder') chosen.cells[1].textContent = f.selectedOptions[0].textContent; write(chosen); pick(chosen); draw(); });
    $('[data-paid]').onclick = () => { const r = chosen, was = [r.dataset.state, r.cells[4].innerHTML]; mark(r, 'p', `<span class="h-ins h-ins-ok">${L('Pagado', 'Paid')}</span>`); pick(r); draw(); toast(L('Marcado como pagado', 'Marked as paid'), () => { mark(r, ...was); pick(r); draw(); }); };
    $('[data-remove]').onclick = () => { const r = chosen, next = r.nextElementSibling; r.remove(); pick(shown()[0]); draw(); toast(L('Eliminado', 'Deleted'), () => { $('tbody').insertBefore(r, next); pick(r); draw(); }); };
    $('[data-new]').onclick = () => { const r = chosen.cloneNode(true); r.cells[0].textContent = L('Papel sin nombre', 'Untitled document'); r.dataset.amount = 0; mark(r, 'r', `<span class="h-ins h-ins-on">${L('Por revisar', 'To review')}</span>`); $('tbody').prepend(r); write(r); pick(r, true); draw(); };
    addEventListener('keydown', (e) => { if (e.key === '/' && !e.target.closest('input,select,textarea')) { e.preventDefault(); $('.s-search').focus(); } });
  }
  if (app.dataset.screen === 'editor') {
    const notes = () => $$('.s-note'), of = (n) => $(`.s-edit[data-n="${n}"]`); let at = notes()[0];
    const go = (note) => { if (!note) return; at = note; $$('[data-n]').forEach((x) => x.setAttribute('aria-current', x.dataset.n === note.dataset.n)); of(note.dataset.n)?.scrollIntoView({ block: 'nearest' }); };
    const count = () => { const n = notes().length; $('[data-pending]').hidden = !n; $('[data-left]').textContent = n === 1 ? L('1 cambio por decidir', '1 change to decide') : L(`${n} cambios por decidir`, `${n} changes to decide`); $('[data-words]').textContent = `${$('.s-sheet').innerText.trim().split(/\\s+/).length} ${L('palabras', 'words')}`; };
    const decide = (note, how) => { if (!note) return; const list = notes(), next = list[list.indexOf(note) + 1] || list[list.indexOf(note) - 1]; const e = of(note.dataset.n), after = note.nextSibling; e.dataset.done = how; note.remove(); go(next); count();
      toast(how === 'keep' ? L('Conservado', 'Kept') : L('Descartado', 'Discarded'), () => { delete e.dataset.done; $('.s-notes').insertBefore(note, after?.isConnected ? after : null); go(note); count(); }); };
    app.addEventListener('click', (e) => { const n = e.target.closest('.s-note'), k = e.target.closest('.s-edit'); if (e.target.closest('[data-keep]')) decide(n, 'keep'); else if (e.target.closest('[data-drop]')) decide(n, 'drop'); else if (n) go(n); else if (k && !k.dataset.done) go(notes().find((x) => x.dataset.n === k.dataset.n)); });
    const all = (how) => notes().forEach((n) => { of(n.dataset.n).dataset.done = how; n.remove(); }); $('[data-keep-all]').onclick = () => { all('keep'); count(); }; $('[data-drop-all]').onclick = () => { all('drop'); count(); };
    $('.s-sheet').addEventListener('input', count);
    addEventListener('keydown', (e) => { if (e.target.closest('[contenteditable],input') || e.ctrlKey || e.metaKey) return; const l = notes(), i = l.indexOf(at), k = e.key.toLowerCase(); if (k === 'j') go(l[i + 1]); else if (k === 'k') go(l[i - 1]); else if (k === 'a') decide(at, 'keep'); else if (k === 'x') decide(at, 'drop'); });
    go(at); count();
  }
  if (app.dataset.screen === 'board') {
    const all = () => $$('[data-title]'), bar = $('.s-float');
    const pick = (t) => { all().forEach((x) => x.setAttribute('aria-selected', !!t && x.dataset.title === t)); bar.hidden = !t; bar.style.display = t ? '' : 'none'; $('b', bar).textContent = t || ''; };
    const draw = () => { const q = $('.s-search').value.trim().toLowerCase(); all().forEach((x) => x.hidden = q && !x.textContent.toLowerCase().includes(q)); $$('.s-shelf').forEach((s) => s.hidden = !$$('.h-cosa', s).some((x) => !x.hidden)); const n = $$('.h-cosa').filter((x) => !x.hidden).length; $('[data-count]').textContent = `${n} ${n === 1 ? L('cosa', 'thing') : L('cosas', 'things')}`; };
    app.addEventListener('click', (e) => { const t = e.target.closest('[data-title]'); if (t) pick(t.dataset.title); });
    app.addEventListener('dblclick', (e) => { const t = e.target.closest('[data-title]'); if (t) toast(L(`Abierto: ${t.dataset.title}`, `Opened: ${t.dataset.title}`)); });
    $$('[data-view]').forEach((b) => b.onclick = () => { $$('[data-view]').forEach((x) => x.setAttribute('aria-pressed', x === b)); $$('[data-of]').forEach((x) => x.hidden = x.dataset.of !== b.dataset.view); });
    $('.s-search').oninput = draw; $('[data-close]').onclick = () => pick(''); $('[data-open]').onclick = () => toast(L('Abierto', 'Opened')); $('[data-pin]').onclick = () => toast(L('Fijado', 'Pinned'));
    pick($('[data-title][aria-selected=true]').dataset.title); draw();
  }
  if (app.dataset.screen === 'viewer') {
    const stage = $('.s-stage'), d = $('[data-dims]');
    d.onclick = () => { const on = d.getAttribute('aria-pressed') !== 'true'; d.setAttribute('aria-pressed', on); stage.toggleAttribute('data-plain', !on); };
    $$('[data-turn]').forEach((b) => b.onclick = () => { $$('[data-turn]').forEach((x) => x.setAttribute('aria-pressed', x === b)); stage.dataset.view = b.dataset.turn; });
    $('[data-infill]').oninput = (e) => $('[data-infill-value]').textContent = e.target.value + ' %'; $('[data-print]').onclick = () => toast(L('En cola para imprimir', 'Queued for printing'));
  }
})();
"""


def body(screen: str, lang: str = "es") -> str:
    if screen not in BODIES:
        raise LookupError(f"Unknown screen '{screen}'. Use one of: {', '.join(BODIES)}.")
    return words(BODIES[screen](lang), lang)


def listing(lang: str = "es") -> list[dict[str, Any]]:
    k = "es" if lang == "es" else "en"
    return [{"id": s["id"], "name": s[k], "use": s[f"use_{k}"]} for s in SCREENS]


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)

"""Three scroll page grammars that keep a design standard: a pinned story, a horizontal gallery and stacked chapters.

Each grammar is a working page (CSS scroll-driven animation where the engine has it, a plain readable layout where it does not),
the decisions behind it and the checks a page built on it must pass. No scroll listeners: progress comes from the scroll timeline or
from one IntersectionObserver.
"""
from __future__ import annotations

import html

from . import pages

STANDARD = [
    {"id": "scroll.readable-without-motion", "es": "Todo el texto se lee sin animación: con movimiento reducido o en un motor sin línea de tiempo de scroll la página queda como un documento normal."},
    {"id": "scroll.no-listeners", "es": "Nada de escuchar el evento scroll: el avance sale de animation-timeline (scroll() o view()) o de un IntersectionObserver."},
    {"id": "scroll.one-idea-per-screen", "es": "Una idea por pantalla: cada paso, panel o capítulo cabe entero a 390 px sin recortar el titular."},
    {"id": "scroll.honest-length", "es": "La longitud del scroll es la del contenido: nada de pantallas vacías para estirar una animación."},
    {"id": "scroll.keyboard", "es": "Tab y las flechas llegan a todo; el contenido fijado no tapa el foco."},
    {"id": "scroll.mobile-native", "es": "En móvil se usa el gesto propio del medio (deslizar en horizontal es un carrusel con imán, no un scroll vertical secuestrado)."},
]

GRAMMARS: list[dict] = [
    {"id": "pinned-story", "title": "Pinned story", "title_es": "Relato fijado",
     "summary": "A stage stays pinned while short steps scroll past it; each step changes the stage.",
     "summary_es": "Un escenario se queda fijo mientras pasan pasos cortos; cada paso cambia el escenario.",
     "tags": ["scroll", "sticky", "pinned", "story", "steps", "scrollytelling", "relato", "pasos", "fijado", "proceso"],
     "use_when": "A process or an argument in three to six steps where one picture changes as the reader advances.",
     "avoid_when": "Steps that need their own images side by side, or more than six steps.",
     "decisions": {"structure": "Two columns: the stage (numeral, colour field, one shape) pinned at the left, the steps at the right with 80vh each. Below 700 px the stage becomes a pinned band on top.",
                   "interaction": "One IntersectionObserver with a band at the middle of the viewport marks the active step; the stage changes colour, numeral and shape in 600 ms.",
                   "why": "The reader keeps one fixed picture in mind while the words change: the comparison is the point.",
                   "standard": "Without JavaScript every step is fully visible; the progress line uses scroll() and disappears where unsupported."},
     "default_items": [{"title": "Masa madre", "text": "Harina, agua y tiempo. La levadura salvaje hace en doce horas lo que el sobre hace en una."},
                       {"title": "Autólisis", "text": "Mezclar y esperar. El gluten se forma solo si se le deja quieto cuarenta minutos."},
                       {"title": "Pliegues", "text": "Cuatro series cada media hora. La masa pasa de charco a almohada."},
                       {"title": "Frío", "text": "Una noche en la nevera da acidez, corteza y burbujas grandes."},
                       {"title": "Horno", "text": "Olla de hierro a 250 grados: veinte minutos tapada, veinte destapada."}]},
    {"id": "horizontal-gallery", "title": "Horizontal gallery", "title_es": "Galería horizontal",
     "summary": "Vertical scroll moves a strip of large panels sideways while the section is pinned; on phones it is a snapping carousel.",
     "summary_es": "El scroll vertical desplaza en horizontal una tira de paneles grandes con la sección fijada; en el móvil es un carrusel con imán.",
     "tags": ["scroll", "horizontal", "gallery", "carousel", "panels", "portfolio", "galeria", "carrusel", "paneles", "obras"],
     "use_when": "A set of four to eight works of equal weight that read better in sequence than in a grid.",
     "avoid_when": "Long captions, or works that must be compared at once.",
     "decisions": {"structure": "A section as tall as its panels with a pinned viewport inside; the track is a flex row translated by a view() timeline over the section.",
                   "interaction": "No JavaScript. In engines without scroll timelines, and always below 700 px, the track is a native horizontal scroller with scroll-snap.",
                   "why": "Turning vertical motion into lateral travel gives a walk past the works without a carousel's arrows.",
                   "standard": "The section height is computed from the number of panels (no dead scroll); each panel has a real heading in order."},
     "default_items": [{"title": "Casa del acantilado", "text": "Hormigón blanco y una sola ventana al norte."},
                       {"title": "Refugio de pinos", "text": "Madera quemada, techo a dos aguas."},
                       {"title": "Patio de cal", "text": "Cuatro estancias alrededor de un limonero."},
                       {"title": "Torre de agua", "text": "Un depósito de 1930 convertido en estudio."},
                       {"title": "Pabellón de vidrio", "text": "Una caja transparente entre robles."}]},
    {"id": "stacked-chapters", "title": "Stacked chapters", "title_es": "Capítulos apilados",
     "summary": "Full-screen chapters stick and the next one slides over the last, which recedes and darkens.",
     "summary_es": "Capítulos a pantalla completa que se quedan pegados y el siguiente se desliza encima del anterior, que retrocede y se oscurece.",
     "tags": ["scroll", "stack", "cards", "chapters", "report", "sticky", "capitulos", "apilados", "informe", "tarjetas"],
     "use_when": "A report or a pitch in three to five chapters, each with one number or one statement.",
     "avoid_when": "Chapters with more text than fits a screen at 390 px.",
     "decisions": {"structure": "Every chapter is position: sticky at the top of the same section, so each new one covers the last.",
                   "interaction": "The covered chapter scales to 92 % and dims, driven by the view() timeline of the chapter that covers it (named timelines in one timeline-scope).",
                   "why": "The stack shows that the story has a sequence and a weight: what was said stays underneath.",
                   "standard": "Where timelines are missing the chapters still stack; nothing is hidden behind an animation that might not run."},
     "default_items": [{"title": "1.240", "text": "Piezas hechas a mano este año, el doble que el anterior."},
                       {"title": "38", "text": "Talleres abiertos al público, con lista de espera en todos."},
                       {"title": "6", "text": "Personas en el equipo. Ninguna jornada pasó de las siete horas."},
                       {"title": "1", "text": "Horno nuevo. Lo demás se repara."}]},
]


def by_id(grammar_id: str) -> dict:
    for g in GRAMMARS:
        if g["id"] == grammar_id:
            return g
    raise LookupError("Unknown scroll grammar: " + grammar_id)


def _items(g: dict, params: dict) -> list[dict]:
    items = params.get("items")
    if isinstance(items, list) and items:
        out = [{"title": str(i.get("title") or "")[:80], "text": str(i.get("text") or "")[:400]} for i in items[:8] if isinstance(i, dict)]
        if out:
            return out
    return g["default_items"]


def _e(text: str) -> str:
    return html.escape(text, quote=True)


_PROGRESS = ("@supports (animation-timeline: scroll()){.progress{position:fixed;inset:0 0 auto 0;height:3px;z-index:9;background:var(--ink,#14181c);"
             "transform-origin:0 50%;animation:progress linear both;animation-timeline:scroll(root)}@keyframes progress{from{transform:scaleX(0)}}}"
             ".progress{display:none}@supports (animation-timeline: scroll()){.progress{display:block}}")


def _intro(title: str, lead: str, hint: str) -> str:
    return (f'<header class="intro"><p class="kicker">Gramática de scroll</p><h1>{_e(title)}</h1><p class="lead">{_e(lead)}</p>'
            f'<p class="hint" aria-hidden="true">{_e(hint)} ↓</p></header>')


INTRO_CSS = (".intro{min-height:88svh;display:grid;align-content:end;gap:18px;padding:clamp(24px,7vw,110px)}"
             ".intro h1{font-size:clamp(56px,11vw,168px);max-width:12ch}.intro .lead{max-width:46ch;font-size:clamp(18px,1.7vw,23px);margin:0}"
             ".kicker{font-size:13px;letter-spacing:.14em;text-transform:uppercase;margin:0;opacity:.75}.hint{margin:24px 0 0;font-size:14px;opacity:.7}"
             ".outro{padding:clamp(48px,10vw,140px) clamp(24px,7vw,110px);font-size:clamp(18px,1.6vw,22px);max-width:60ch}")


def _pinned(g: dict, items: list[dict], title: str) -> dict:
    hues = [28, 200, 140, 265, 12, 320, 90, 180]
    steps = "".join(f'<article class="step" data-i="{i}" aria-labelledby="s{i}"><p class="k">Paso {i + 1} de {len(items)}</p>'
                    f'<h2 id="s{i}">{_e(it["title"])}</h2><p>{_e(it["text"])}</p></article>' for i, it in enumerate(items))
    css = (_PROGRESS + INTRO_CSS +
           "body{background:#f3efe7;color:#1d1a16;--ink:#1d1a16}"
           ".story{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr)}"
           ".stage{position:sticky;top:0;height:100svh;overflow:hidden;display:grid;place-items:center;color:#f6f1e7;"
           "background:hsl(var(--h,28) 32% 17%);transition:background .6s ease}"
           ".stage .num{font-family:'Instrument Serif',Georgia,serif;font-size:clamp(150px,26vw,380px);line-height:.8;position:relative;z-index:2;"
           "font-variant-numeric:tabular-nums;transition:opacity .3s}"
           ".stage .cap{position:absolute;left:clamp(20px,4vw,56px);bottom:clamp(20px,4vw,48px);z-index:2;font-size:15px;letter-spacing:.08em;text-transform:uppercase;opacity:.85}"
           ".stage .shape{position:absolute;width:62%;aspect-ratio:1;border-radius:var(--rad,50%);background:radial-gradient(circle at 30% 30%,hsl(var(--h,28) 70% 62%),hsl(var(--h,28) 60% 34%));"
           "transform:rotate(var(--rot,0deg)) scale(var(--sc,1));transition:transform .6s cubic-bezier(.2,.7,.2,1),border-radius .6s,background .6s;opacity:.9}"
           ".stage::after{content:'';position:absolute;inset:0;background-image:radial-gradient(#0000 0,#0003 100%),url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence baseFrequency='.9'/%3E%3C/filter%3E%3Crect width='160' height='160' filter='url(%23n)' opacity='.18'/%3E%3C/svg%3E\");pointer-events:none}"
           ".steps{padding:24vh clamp(24px,5vw,80px) 30vh}"
           ".step{min-height:78vh;display:flex;flex-direction:column;justify-content:center;max-width:34ch}"
           ".step h2{font-size:clamp(40px,5vw,76px);margin:6px 0 14px}.step p{font-size:clamp(18px,1.5vw,21px);margin:0}.step .k{font-size:13px;letter-spacing:.12em;text-transform:uppercase;opacity:.7}"
           ".js .step{opacity:.28;transition:opacity .45s}.js .step.on{opacity:1}"
           "@media(max-width:700px){.story{grid-template-columns:1fr}.stage{height:44svh;z-index:3}.steps{padding:6vh 22px 30vh}.step{min-height:62vh}}"
           "@media(prefers-reduced-motion:reduce){.js .step{opacity:1}}")
    shapes = [("50%", "0deg", "1"), ("18%", "45deg", ".9"), ("50% 50% 8% 50%", "-20deg", "1.05"), ("6%", "12deg", ".8"), ("50% 8%", "90deg", "1"),
              ("30%", "-35deg", ".95"), ("50% 50% 50% 8%", "60deg", "1.1"), ("12%", "180deg", ".85")]
    data = [{"h": hues[i % len(hues)], "r": shapes[i % len(shapes)][0], "rot": shapes[i % len(shapes)][1], "sc": shapes[i % len(shapes)][2],
             "cap": it["title"]} for i, it in enumerate(items)]
    import json as _json
    body = (f'<div class="progress" aria-hidden="true"></div>'
            + _intro(title or "Pan de masa madre", "Cinco pasos con un escenario que no se mueve: cambia de color y de forma a medida que lees.", "Baja para empezar")
            + f'<section class="story" aria-label="Relato"><div class="stage" aria-hidden="true"><div class="shape"></div><span class="num">1</span><span class="cap">{_e(items[0]["title"])}</span></div>'
            f'<div class="steps">{steps}</div></section>'
            '<p class="outro">Un escenario fijo, pasos cortos y un único observador. Sin JavaScript todo el texto queda visible.</p>')
    script = ("document.documentElement.classList.add('js');var D=" + _json.dumps(data, ensure_ascii=False) + ",st=document.querySelector('.stage'),num=st.querySelector('.num'),cap=st.querySelector('.cap'),steps=[].slice.call(document.querySelectorAll('.step'));"
              "function show(i){var d=D[i];steps.forEach(function(s,n){s.classList.toggle('on',n===i)});st.style.setProperty('--h',d.h);st.style.setProperty('--rad',d.r);st.style.setProperty('--rot',d.rot);st.style.setProperty('--sc',d.sc);num.textContent=i+1;cap.textContent=d.cap}"
              "show(0);var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting)show(+e.target.dataset.i)})},{rootMargin:matchMedia('(max-width:700px)').matches?'-68% 0px -24% 0px':'-45% 0px -45% 0px'});steps.forEach(function(s){io.observe(s)})")
    return pages.document(title or g["title_es"], css, body, script, description=g["summary_es"])


_SILHOUETTES = [
    "polygon(8% 100%,8% 52%,46% 52%,46% 30%,70% 30%,70% 100%)",
    "polygon(14% 100%,14% 58%,40% 34%,66% 58%,66% 100%)",
    "polygon(6% 100%,6% 60%,30% 60%,30% 46%,62% 46%,62% 60%,84% 60%,84% 100%)",
    "polygon(36% 100%,36% 22%,58% 22%,58% 100%)",
    "polygon(10% 100%,10% 56%,88% 56%,88% 100%)",
    "polygon(20% 100%,20% 40%,50% 26%,80% 40%,80% 100%)",
    "polygon(4% 100%,4% 64%,52% 64%,52% 38%,74% 38%,74% 100%)",
    "polygon(26% 100%,26% 48%,44% 30%,62% 48%,62% 100%)",
]


def _horizontal(g: dict, items: list[dict], title: str) -> dict:
    n = len(items)
    hues = [205, 32, 160, 18, 260, 120, 340, 190]
    panels = "".join(
        f'<article class="panel" style="--h:{hues[i % len(hues)]};--shape:{_SILHOUETTES[i % len(_SILHOUETTES)]}" aria-labelledby="p{i}">'
        f'<div class="art" aria-hidden="true"><span class="sun"></span></div><div class="cap"><p class="k">{i + 1:02d} / {n:02d}</p>'
        f'<h2 id="p{i}">{_e(it["title"])}</h2><p>{_e(it["text"])}</p></div></article>' for i, it in enumerate(items))
    css = (_PROGRESS + INTRO_CSS +
           "body{background:#11161b;color:#eef1f3;--ink:#eef1f3}"
           f".hs{{--n:{n}}}.pin{{display:flex;flex-direction:column;justify-content:center;gap:18px;padding:4vh 0}}"
           ".pin>h2{padding:0 clamp(22px,6vw,96px);font-size:clamp(30px,3.4vw,52px)}"
           ".track{display:flex;gap:clamp(16px,3vw,44px);padding:0 clamp(22px,6vw,96px);overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:thin}"
           ".panel{flex:0 0 min(84vw,880px);scroll-snap-align:center;display:grid;grid-template-rows:1fr auto;height:min(68svh,620px);border-radius:14px;overflow:hidden;background:#1b232b}"
           ".art{position:relative;background:linear-gradient(180deg,hsl(var(--h) 55% 82%) 0%,hsl(var(--h) 40% 64%) 62%,hsl(var(--h) 35% 30%) 62.2%,hsl(var(--h) 45% 20%) 100%)}"
           ".art::after{content:'';position:absolute;inset:0;background:linear-gradient(180deg,hsl(var(--h) 15% 96%),hsl(var(--h) 12% 80%));clip-path:var(--shape);filter:drop-shadow(0 0 0 #000)}"
           ".art::before{content:'';position:absolute;left:0;right:0;top:62%;height:10%;background:repeating-linear-gradient(90deg,#fff3 0 18px,#0000 18px 46px);opacity:.5}"
           ".sun{position:absolute;width:13%;aspect-ratio:1;border-radius:50%;right:12%;top:12%;background:hsl(calc(var(--h) + 180) 80% 70%);box-shadow:0 0 60px hsl(calc(var(--h) + 180) 80% 70%)}"
           ".cap{padding:18px 22px 22px}.cap h2{font-size:clamp(28px,2.6vw,40px);margin:4px 0 6px}.cap p{margin:0;opacity:.85}.cap .k{font-size:13px;letter-spacing:.12em;opacity:.65;font-variant-numeric:tabular-nums}"
           "@supports (animation-timeline: view()){@media (min-width:701px) and (prefers-reduced-motion:no-preference){"
           ".hs{height:calc(var(--n) * 70vh + 100svh);view-timeline:--hs block}.pin{position:sticky;top:0;height:100svh;overflow:hidden}"
           ".track{overflow:visible;width:max-content;scroll-snap-type:none;animation:hs-slide linear both;animation-timeline:--hs;animation-range:contain 0% contain 100%}"
           ".panel{flex-basis:min(62vw,880px)}@keyframes hs-slide{to{transform:translateX(calc(-100% + 100vw))}}}}")
    body = ('<div class="progress" aria-hidden="true"></div>'
            + _intro(title or "Cinco casas junto al mar", "Baja y la tira avanza de lado. En el móvil se desliza con el dedo, con imán en cada casa.", "Baja para recorrerla")
            + f'<section class="hs" aria-label="Galería"><div class="pin"><h2>Obras</h2><div class="track" tabindex="0" aria-label="Paneles de la galería">{panels}</div></div></section>'
            '<p class="outro">La sección mide lo que mide su tira: sin pantallas vacías. Sin línea de tiempo de scroll queda un carrusel nativo con imán.</p>')
    return pages.document(title or g["title_es"], css, body, "", description=g["summary_es"])


def _stacked(g: dict, items: list[dict], title: str) -> dict:
    n = len(items)
    tones = [("#f2e8d5", "#1f1a14"), ("#1f3b34", "#eef3ef"), ("#b8442c", "#fff6ee"), ("#20243a", "#eef0fa"), ("#e8d36a", "#1d1a0e"),
             ("#3a2a4a", "#f2ecf8"), ("#d9e4ea", "#13202a"), ("#2b2b2b", "#f2f2f2")]
    scope = ",".join(f"--c{i}" for i in range(1, n))
    cards = []
    for i, it in enumerate(items):
        bg, fg = tones[i % len(tones)]
        own = f"view-timeline-name:--c{i};" if i else ""
        nxt = f"--next:--c{i + 1};" if i + 1 < n else ""
        cards.append(f'<article class="ch" style="{own}--bg:{bg};--fg:{fg};z-index:{i + 1}" aria-labelledby="c{i}">'
                     f'<div class="in" style="{nxt}"><p class="k">Capítulo {i + 1}</p><h2 id="c{i}">{_e(it["title"])}</h2><p class="t">{_e(it["text"])}</p></div></article>')
    css = (_PROGRESS + INTRO_CSS +
           "body{background:#0f0f10;color:#f2f2f2;--ink:#f2f2f2}"
           f".stack{{timeline-scope:{scope or 'none'}}}"
           ".ch{position:sticky;top:0;height:100svh;padding:clamp(10px,2vw,24px)}"
           ".ch .in{height:100%;border-radius:22px;background:var(--bg);color:var(--fg);display:grid;align-content:end;gap:10px;padding:clamp(24px,6vw,96px);"
           "box-shadow:0 -24px 60px #0006;transform-origin:50% 0}"
           ".ch h2{font-size:clamp(96px,20vw,300px);line-height:.82;font-variant-numeric:tabular-nums}.ch .t{max-width:30ch;font-size:clamp(19px,2vw,28px);margin:0}"
           ".ch .k{font-size:13px;letter-spacing:.14em;text-transform:uppercase;margin:0;opacity:.75}"
           "@supports (animation-timeline: view()){@media (prefers-reduced-motion:no-preference){"
           ".ch .in[style*='--next']{animation:recede linear both;animation-range:entry 0% entry 100%}"
           + "".join(f".ch:nth-child({i + 1}) .in{{animation-timeline:--c{i + 1}}}" for i in range(n - 1)) +
           "@keyframes recede{to{transform:scale(.92);filter:brightness(.5)}}}}")
    body = ('<div class="progress" aria-hidden="true"></div>'
            + _intro(title or "El año del taller", "Cuatro capítulos que se apilan: cada número tapa el anterior, que retrocede sin desaparecer.", "Baja para leer el informe")
            + f'<section class="stack" aria-label="Capítulos">{"".join(cards)}</section>'
            '<p class="outro">Capítulos pegajosos en una misma sección; el retroceso lo mueve la línea de tiempo del capítulo que llega. Sin ella, siguen apilándose.</p>')
    return pages.document(title or g["title_es"], css, body, "", description=g["summary_es"])


def page(grammar_id: str, params: dict | None = None) -> dict:
    params = params or {}
    g = by_id(grammar_id)
    items = _items(g, params)
    title = str(params.get("title") or "")[:120]
    build = {"pinned-story": _pinned, "horizontal-gallery": _horizontal, "stacked-chapters": _stacked}[g["id"]]
    return build(g, items, title)


def read(grammar_id: str) -> dict:
    g = by_id(grammar_id)
    return {**{k: v for k, v in g.items() if k != "default_items"}, "standard": STANDARD, "params": ["title", "items"],
            "items_example": g["default_items"], "reference_url": f"/craft/scroll/{g['id']}/index.html"}

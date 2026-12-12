"""An editable, self-contained field journal for the static page starter."""
from base64 import b64encode
from hashlib import sha256
from html import escape
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from .cover_landscapes import landscape


class CoverOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scene: Literal["coast", "peaks"] = "coast"
    seed: int = Field(1, strict=True, ge=1, le=9999)


class CoverDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cover: CoverOptions = Field(default_factory=CoverOptions)
    lang: Literal["en", "es"] = "en"
    name: str = Field("", max_length=160)
    description: str = Field("", max_length=2000)
    include_html: StrictBool = Field(False, description="Include sandbox-ready HTML with embedded artwork.")


# Heading, introduction, region, image description and two stops.
_COPY = {
    ("coast", "es"): (
        "Marea baja", "Al retirarse el agua, un camino de arena une el puerto con la isla. Tenemos dos horas para recorrerlo.",
        "Costa atlántica", "Dos veleros entre acantilados frente al sol.",
        "El muelle", "Las marcas de sal en los pilotes señalan hasta dónde subirá el agua.",
        "La isla", "Al otro lado del banco de arena, las pozas guardan un trozo de cielo."),
    ("coast", "en"): (
        "Low tide", "As the water recedes, a strip of sand joins the harbour to the island. We have two hours to walk it.",
        "Atlantic coast", "Two sailboats between the cliffs under a low sun.",
        "The pier", "Salt lines on the wooden posts mark the reach of the tide.",
        "The island", "Across the sandbank, each rock pool holds a piece of sky."),
    ("peaks", "es"): (
        "Luz alpina", "La primera luz alcanza la cresta. En el fondo del valle aún se oye el deshielo bajo las piedras.",
        "Alta montaña", "Un río serpentea entre pinos bajo cumbres nevadas.",
        "El bosque", "Las huellas se pierden en una alfombra de agujas de pino.",
        "El collado", "La última curva del sendero descubre el río entero, dorado por el sol."),
    ("peaks", "en"): (
        "Alpine light", "First light touches the ridge. Down in the valley, meltwater still murmurs under the stones.",
        "High country", "A river winds between pines beneath snowy peaks.",
        "The forest", "A carpet of pine needles swallows the tracks.",
        "The pass", "A final bend reveals the whole river, turned gold by the sun."),
}

_LAYOUT = """<!doctype html>
<html lang="LANG"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{name}}</title>
<meta name="description" content="{{description}}">
<link rel="stylesheet" href="/assets/style.css">
</head><body>{{content}}</body></html>
"""

_STYLE = """* { box-sizing: border-box; }
body { margin: 0; background: var(--surface); color: var(--ink); font: 1rem/1.5 system-ui, sans-serif; }
main { display: grid; grid-template-columns: 1fr 1.06fr; min-height: 100svh; overflow-wrap: anywhere; }
header, article, details { grid-column: 1; margin-inline: clamp(24px, 5vw, 128px); }
header, summary { display: flex; align-items: center; justify-content: space-between; gap: .75rem; }
header { padding: clamp(20px, 4vh, 60px) 0; align-self: start; border-bottom: 1px solid; }
header, .region, h2 { font: 650 .77rem/1.4 system-ui, sans-serif; letter-spacing: .14em; text-transform: uppercase; }
header span:first-child { display: flex; align-items: center; gap: .8rem; }
header span:first-child::before { content: ""; flex: none; width: 1.9rem; height: 1.9rem;
  background: var(--accent); clip-path: polygon(50% 0,58% 34%,86% 14%,66% 42%,100% 50%,66% 58%,86% 86%,58% 66%,50% 100%,42% 66%,14% 86%,34% 58%,0 50%,34% 42%,14% 14%,42% 34%); }
figure { margin: 0; grid-area: 1 / 2 / span 3; min-width: 0; }
img { display: block; width: 100%; height: 100svh; position: sticky; top: 0; object-fit: cover; }
article { align-self: center; padding-block: clamp(36px, 7vh, 120px); }
p, h1, h2 { margin: 0; }
.region { color: var(--accent); display: flex; align-items: center; gap: 1em; }
.region::before { content: ""; width: 2.4em; height: 2px; background: currentColor; }
h1 { margin: .2em 0 .28em -.04em; font: 400 clamp(4rem, 9.5vw, 13rem)/1 Georgia, "Times New Roman", serif;
  letter-spacing: -.045em; text-wrap: balance; }
.intro { max-width: 38ch; font-size: clamp(1.05rem, 1.45vw, 1.5rem); line-height: 1.55; text-wrap: pretty; }
details { align-self: end; border-top: 1px solid; margin-bottom: clamp(14px, 3vh, 48px); }
summary { padding: 1.25rem 0; list-style: none; cursor: pointer; font-weight: 600; }
summary::-webkit-details-marker { display: none; }
summary::after { content: "+"; color: var(--accent); font: 400 2rem/1 system-ui; }
details[open] summary::after { content: "−"; }
summary:hover { color: var(--accent); }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 4px; }
h2 { color: var(--accent); margin: .6rem 0; }
details p { margin-bottom: 1.6rem; max-width: 46ch; }
@media (max-width: 760px) {
  main { display: block; }
  header { border: 0; padding-block: 1rem; font-size: .68rem; }
  img { position: static; height: clamp(max(240px, 65vw), 85vw, 54svh); object-position: 50% 44%; }
  h1 { font-size: clamp(3.35rem, 15vw, 6.5rem); }
  article { padding-block: 2rem; }
}
"""


def cover_files(cover, lang):
    coast = cover.scene == "coast"
    ink, accent = ("#133f43", "#a13d1d") if coast else ("#302840", "#9d3e2f")
    _, _, region, alt, first, note, second, end = _COPY[cover.scene, lang]
    journal, read = ("Cuaderno de campo", "Ver el recorrido") if lang == "es" else ("Field journal", "Explore the route")
    page = f"""<main data-cover="{cover.scene}" data-seed="{cover.seed}">
  <header><span>{journal}</span><span>{'01' if coast else '02'}</span></header>
  <figure><img src="/assets/cover.svg" alt="{alt}" width="900" height="1080"></figure>
  <article>
    <p class="region">{region}</p>
    <h1>{{{{name}}}}</h1>
    <p class="intro">{{{{description}}}}</p>
  </article>
  <details>
    <summary>{read}</summary>
    <h2>01 / {first}</h2><p>{note}</p>
    <h2>02 / {second}</h2><p>{end}</p>
  </details>
</main>
"""
    tokens = f":root {{ --surface: #fcf6e8; --ink: {ink}; --accent: {accent}; }}\n"
    return {"layout.html": _LAYOUT.replace("LANG", lang), "pages/index.html": page,
            "assets/style.css": tokens + _STYLE, "assets/cover.svg": landscape(cover.scene, cover.seed)}


def preview_cover(draft: CoverDraft):
    """No project, preview process or file is created. Only embed our own source."""
    cover, lang = draft.cover, draft.lang
    title, intro, _, alt, *_ = _COPY[cover.scene, lang]
    create = {"template": "static-page", "name": draft.name.strip() or title,
              "description": draft.description.strip() or intro, "lang": lang, "cover": cover.model_dump()}
    files = cover_files(cover, lang)
    image = files["assets/cover.svg"].encode()
    result = {"create": create, "alt": alt, "art_sha256": sha256(image).hexdigest()}
    if draft.include_html:
        page = files["pages/index.html"].replace("/assets/cover.svg", "data:image/svg+xml;base64," + b64encode(image).decode())
        source = files["layout.html"].replace('<link rel="stylesheet" href="/assets/style.css">',
                                              "<style>" + files["assets/style.css"] + "</style>")
        # Single pass, even if a title itself contains template markers.
        result["html"] = re.sub(r"\{\{(name|description)\}\}", lambda m: escape(create[m[1]]),
                                source.replace("{{content}}", page))
    return result

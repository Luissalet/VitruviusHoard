"""Standalone reference pages: the texture board, the hero layouts and the calm dashboard. Each is one HTML document."""
from __future__ import annotations

import hashlib
import html
import json
from pathlib import Path

from . import textures as tx

FONTS = ("@font-face{font-family:'Instrument Serif';src:url('/showcase/assets/InstrumentSerif.ttf') format('truetype');font-display:swap}"
         "@font-face{font-family:'Barlow';src:url('/showcase/assets/Barlow.ttf') format('truetype');font-weight:100 900;font-display:swap}")
BASE = ("*{box-sizing:border-box}html{color-scheme:light}body{margin:0;font:400 16px/1.55 Barlow,system-ui,sans-serif;color:#14181c;background:#eceff1}"
        "h1,h2,h3{font-family:'Instrument Serif',Georgia,serif;font-weight:400;line-height:1.02;margin:0;text-wrap:balance}"
        "a{color:inherit}button,input,select{font:inherit}"
        ":focus-visible{outline:3px solid #0b6fb3;outline-offset:3px}"
        "@media(prefers-reduced-motion:reduce){*,*::before,*::after{animation:none!important;transition:none!important}}")


def document(title: str, css: str, body: str, script: str = "", lang: str = "es", description: str = "") -> dict:
    source = (f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
              f'<title>{html.escape(title)}</title><meta name="description" content="{html.escape(description or title, quote=True)}"><style>{FONTS}{BASE}{css}</style></head><body>{body}'
              + (f"<script>{script}</script>" if script else "") + "</body></html>")
    return {"html": source, "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(), "title": title}


def both(es: str, en: str = "", tag: str = "span") -> str:
    """The same text in both languages; the page shows the one of its ``lang``."""
    return f'<{tag} lang="es">{html.escape(es)}</{tag}><{tag} lang="en">{html.escape(en or es)}</{tag}>'


def board_document(title: tuple[str, str], css: str, body: str, script: str = "", standalone: bool = False) -> dict:
    """A board of the library with the family's look: inside the frame of the workshop, or as one file that carries its styles."""
    from ..hoard_link import family
    web = Path(__file__).resolve().parents[1] / "software" / "web"
    own = ':root[lang="es"] body [lang="en"],:root[lang="en"] body [lang="es"]{display:none!important}.board{padding:14px 20px 48px}@media(max-width:767px){.bar h1{display:block}.board{padding-inline:12px}}.board>h2{margin:28px 0 8px;font-size:var(--hoard-f4);line-height:26px;font-weight:600}' + css
    head = (f'<!doctype html><html lang="es" data-hoard-app="vitruvius"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title[0])}</title>')
    if standalone:
        theme = (Path(family.__file__).parent / "ui" / "hoard-theme.css").read_text(encoding="utf-8")
        styles = f"<style>{theme}\n{(web / 'workspace.css').read_text(encoding='utf-8')}\n{(web / 'references.css').read_text(encoding='utf-8')}\n{own}</style>"
        source = f'{head}{styles}</head><body class="h"><main id="work"><header class="bar"><h1>{both(*title)}</h1></header><div class="board">{body}</div></main>'
    else:
        source = (f'{head}<link rel="icon" href="/icon.png"><link rel="stylesheet" href="/theme/hoard-theme.css"><link rel="stylesheet" href="/workbench/workspace.css"><link rel="stylesheet" href="/workbench/references.css"><style>{own}</style>'
                  '<script>try{if(localStorage.getItem("vitruvius-theme")==="light")document.documentElement.dataset.theme="light";const l=localStorage.getItem("vitruvius-lang");if(l)document.documentElement.lang=l}catch{}</script></head>'
                  '<body class="h"><div class="frame"><aside class="side" id="side"></aside><main id="work"><header class="bar">'
                  f'<a class="h-btn h-btn-0" href="/craft/">{both("Referencias", "References")}</a><h1>{both(*title)}</h1></header><div class="board">{body}</div></main></div>'
                  '<script type="module">import{frame}from"/workbench/frame.js";if(top===self)frame({current:"/craft/",words:{es:{},en:{}}});else document.querySelector(".side").remove(),document.querySelector(".bar").remove(),document.querySelector(".frame").classList.remove("frame")</script>')
    source += (f"<script>{script}</script>" if script else "") + "</body></html>"
    return {"html": source, "sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(), "title": title[0]}


def all_texture_css() -> str:
    return "\n".join(t["css"] for t in tx.TEXTURES)


def _controls(texture: dict) -> str:
    return "".join(f'<label><span>{html.escape(c["label"])}</span><input class="h-des" type="range" data-var="{c["key"]}" min="{c["min"]}" max="{c["max"]}" step="{c["step"]}" value="{c["default"]}">'
                   f'<output>{c["default"]}</output></label>' for c in texture["controls"])


def textures_page() -> dict:
    cards = "".join(f'<section class="card" id="{t["id"]}" aria-labelledby="h-{t["id"]}"><div class="sample" data-look="content">{tx.example_html(t)}</div>'
                    f'<h2 id="h-{t["id"]}">{both(t["title_es"], t["title"])}</h2><p data-look="content">{both(t["summary_es"], t["summary"])}</p><div class="knobs">{_controls(t)}</div></section>' for t in tx.TEXTURES)
    css = (all_texture_css() + ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,440px),1fr));gap:28px 20px}.sample{overflow:hidden;border-radius:var(--hoard-r2);font-family:Barlow,system-ui,sans-serif}"
           ".card h2{margin-top:10px;font-size:var(--hoard-f3);line-height:22px;font-weight:600}.card p{color:var(--hoard-tinta-2)}.card .knobs{grid-template-columns:1fr;margin-top:6px}")
    script = ("document.querySelectorAll('.knobs input').forEach(function(input){var target=input.closest('.card').querySelector('[class*=tx-]');"
              "var out=input.parentElement.querySelector('output');function apply(){target.style.setProperty(input.dataset.var,input.value);out.textContent=input.value}"
              "input.addEventListener('input',apply);apply()})")
    return board_document(("Texturas", "Textures"), css, f'<div class="grid">{cards}</div>', script)


def texture_page(texture_id: str, params: dict | None = None, title: str = "", subtitle: str = "") -> dict:
    """A full-bleed page that uses one texture as its ground and carries a real headline: the quickest way to try a recipe in a critique."""
    t = tx.by_id(texture_id)
    params = params or {}
    style = ";".join(f"{c['key']}:{params.get(c['key'].lstrip('-'), params.get(c['key'], c['default']))}" for c in t["controls"])
    inner = tx.landscape_svg(int(params.get("seed", 7))) if texture_id == "landscape" else ""
    dark = texture_id in {"thermal", "blueprint", "graphite", "grass"}
    ink = "#f6f7f8" if dark else "#14181c"
    en = params.get("lang") == "en"
    name = html.escape(title or t["title" if en else "title_es"])
    css = (all_texture_css() + f".stage{{min-height:100svh;display:grid;align-content:end;padding:clamp(24px,6vw,96px);color:{ink}}}"
           ".stage h1{font-size:clamp(56px,11vw,176px);max-width:12ch;text-wrap:balance}.stage p{max-width:44ch;font-size:clamp(17px,1.6vw,21px);margin:20px 0 28px}"
           f".stage a{{display:inline-flex;align-items:center;min-height:48px;padding:0 24px;border:1.5px solid currentColor;text-decoration:none;font-weight:600;width:max-content}}"
           ".stage a:hover{background:currentColor}.stage a:hover span{color:#14181c;mix-blend-mode:difference}")
    body = (f'<header class="stage tx-{texture_id}" style="{style}">{inner}<h1>{name}</h1><p>{html.escape(subtitle or t["summary" if en else "summary_es"])}</p>'
            f'<a href="#detalle"><span>{"See the recipe" if en else "Ver la receta"}</span></a></header><main id="detalle" style="padding:56px clamp(24px,6vw,96px);max-width:1100px">'
            f'<h2 style="font-size:44px">{"When to use it" if en else "Cuándo usarla"}</h2><p style="max-width:62ch">{html.escape(t["use_when"])}</p></main>')
    return document(f"{t['title_es']} — receta", css, body, description=t["summary_es"])

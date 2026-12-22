"""Editable, deterministic motion compositions. No model, cloud or remote assets."""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Layer(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    kind: Literal["text", "rect", "circle", "line"] = "text"
    text: str = Field("", max_length=1000)
    x: float = Field(0.5, ge=0, le=1)
    y: float = Field(0.5, ge=0, le=1)
    width: float = Field(0.8, gt=0, le=1)
    height: float = Field(0.15, gt=0, le=1)
    size: int = Field(56, ge=8, le=300)
    color: str = Field("#f5f0df", pattern=r"^#[0-9a-fA-F]{6}$")
    effect: Literal["none", "fade", "rise", "slide", "scale", "reveal"] = "rise"
    font: Literal["sans", "serif", "mono"] = Field("serif", description="Typeface of a text.")
    delay: float = Field(0, ge=0, le=59)
    enter: float = Field(0.6, gt=0, le=10)


class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    name: str = Field(..., min_length=1, max_length=120)
    duration: float = Field(3, ge=0.2, le=30)
    background: str = Field("#0b1130", pattern=r"^#[0-9a-fA-F]{6}$")
    layers: list[Layer] = Field(..., min_length=1, max_length=40)

    @model_validator(mode="after")
    def timing(self):
        if any(layer.delay >= self.duration for layer in self.layers):
            raise ValueError("Every layer must start before its scene ends")
        return self


# The roles of a film's sound kit (the shared vocabulary of cue kinds) and its presets. Kept here as plain data so that a composition
# validates without the optional sound engine; sound.py checks them against the installed bank.
SOUND_ROLES = ("tick", "tick.crisp", "tock", "hit", "land", "land.light", "pop", "whoosh.short", "whoosh.long", "suck", "riser", "drop",
               "key", "key.space", "key.return", "click", "click.confirm", "snap", "swell", "bell", "text")
SOUND_PRESETS = ("calm", "crisp", "minimal", "launch")


class SoundEvent(BaseModel):
    """One sound at a moment of the picture: ``t`` seconds from the start and the role (``rol``) of the kit to sound there."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    t: float = Field(..., ge=0, le=60)
    rol: Literal[SOUND_ROLES]  # type: ignore[valid-type]
    gain_db: float | None = Field(None, ge=-24, le=6, description="Added to the role's own level; default 0.")


class Sound(BaseModel):
    """Sound design of a composition. Off by default (an MP4 stays silent). With ``auto`` the cues of the scenes and layers (a scene change,
    a text arriving, a shape popping in) get a sound too; ``events`` are always sounded. The mix is set to -14 LUFS at export."""
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    enabled: bool = False
    preset: Literal[SOUND_PRESETS] = "crisp"  # type: ignore[valid-type]
    auto: bool = True
    events: list[SoundEvent] = Field(default_factory=list, max_length=200)


class Composition(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    title: str = Field(..., min_length=1, max_length=120)
    width: int = Field(1280, ge=256, le=1920, multiple_of=2)
    height: int = Field(720, ge=256, le=1920, multiple_of=2)
    fps: int = Field(24, ge=1, le=30)
    scenes: list[Scene] = Field(..., min_length=1, max_length=30)
    sound: Sound = Field(default_factory=Sound)

    @model_validator(mode="after")
    def bounded(self):
        total = sum(s.duration for s in self.scenes)
        if total > 60:
            raise ValueError("A composition can last at most 60 seconds")
        late = [e.t for e in self.sound.events if e.t >= total]
        if late:
            raise ValueError(f"Every sound event must happen before the composition ends ({total:g} s); got {late[0]:g} s")
        return self


class MotionStore:
    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.path = data_dir / "motion.sqlite3"
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS compositions (id TEXT, revision INTEGER, body TEXT NOT NULL, PRIMARY KEY(id,revision))")

    def connect(self):
        return sqlite3.connect(self.path, timeout=15)

    def get(self, id: str, revision: int | None = None) -> dict:
        if not re.fullmatch(r"[0-9a-f]{32}", id):
            raise ValueError("Invalid composition id")
        with self.connect() as db:
            row = db.execute("SELECT revision,body FROM compositions WHERE id=? AND (? IS NULL OR revision=?) ORDER BY revision DESC LIMIT 1", (id, revision, revision)).fetchone()
        if not row:
            raise LookupError("Composition or revision not found")
        return {"id": id, "revision": row[0], "composition": json.loads(row[1])}

    def save(self, composition: Composition, id: str | None = None, expected_revision: int | None = None):
        id = id or uuid.uuid4().hex
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute("SELECT MAX(revision) FROM compositions WHERE id=?", (id,)).fetchone()[0]
            if current is not None and current != expected_revision:
                raise ValueError(f"Revision conflict: current revision is {current}; read it before saving")
            if current is None and expected_revision is not None:
                raise LookupError("Composition not found")
            revision = (current or 0) + 1
            db.execute("INSERT INTO compositions VALUES (?,?,?)", (id, revision, composition.model_dump_json()))
        return self.get(id)

    def discard_initial(self, id: str, composition: dict) -> bool:
        """Discard an unchanged seeded composition. Later edits preserve all its revisions."""
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT revision, body FROM compositions WHERE id = ?", (id,)).fetchall()
            if len(rows) != 1 or rows[0][0] != 1 or json.loads(rows[0][1]) != composition:
                return False
            return bool(db.execute("DELETE FROM compositions WHERE id = ? AND revision = 1", (id,)).rowcount)

    def list(self):
        with self.connect() as db:
            rows = db.execute("SELECT id,MAX(revision) FROM compositions GROUP BY id ORDER BY rowid DESC LIMIT 100").fetchall()
        return [{"id": id, "revision": revision, "title": self.get(id)["composition"]["title"]} for id, revision in rows]


def templates() -> dict:
    """Original scene recipes, usable by any Hoard through the same tool."""
    paper, ink, blue = "#f3f3f1", "#17181a", "#2456c8"

    def words(text: str, size: int = 64, color: str = ink, **more: object) -> dict:
        return {"text": text, "size": size, "color": color, "font": "sans", **more}

    return {
        "launch": {"title": "Nuevo proyecto", "scenes": [
            {"name": "Presentación", "duration": 3, "background": paper, "layers": [words("Una idea toma forma", 70)]},
            {"name": "Propuesta", "duration": 4, "background": paper, "layers": [{"kind": "rect", "color": blue, "height": 0.4, "width": 0.7, "effect": "scale"}, words("Diseña. Revisa. Crea.", 60, "#ffffff", delay=0.5)]},
            {"name": "Cierre", "duration": 3, "background": ink, "layers": [words("Hazlo tuyo", color="#ffffff", effect="reveal")]}]},
        "caption": {"title": "Una frase", "width": 720, "height": 1280, "scenes": [
            {"name": "Texto", "duration": 4, "background": ink, "layers": [words("Escribe tu mensaje", 56, "#ffffff")]}]},
        "comparison": {"title": "Antes y después", "scenes": [
            {"name": "Comparación", "duration": 5, "background": paper, "layers": [words("Antes", x=0.25, width=0.4, effect="fade"), words("Después", color=blue, x=0.75, width=0.4, delay=1, effect="reveal")]}]},
    }


_FAMILIES = {"sans": "Inter, system-ui, 'Segoe UI', sans-serif", "serif": "Georgia, serif", "mono": "ui-monospace, Consolas, monospace"}


def stills(composition: Composition) -> list[str]:
    """Every scene as it ends, with all its layers in place: one SVG each, drawn as the player draws them."""
    from html import escape
    width, height, out = composition.width, composition.height, []
    for scene in composition.scenes:
        parts = [f'<rect width="{width}" height="{height}" fill="{scene.background}"/>']
        for layer in scene.layers:
            x, y, w, h = layer.x * width, layer.y * height, layer.width * width, layer.height * height
            if layer.kind == "text":
                lines = layer.text.split("\n")
                spans = "".join(f'<tspan x="{x:g}" dy="{-(len(lines) - 1) * layer.size * 0.6 if i == 0 else layer.size * 1.2:g}">{escape(line)}</tspan>' for i, line in enumerate(lines))
                weight = 600 if layer.font == "sans" else 400
                parts.append(f'<text x="{x:g}" y="{y:g}" fill="{layer.color}" font-size="{layer.size}" font-weight="{weight}" '
                             f'font-family="{escape(_FAMILIES[layer.font])}" text-anchor="middle" dominant-baseline="middle">{spans}</text>')
            elif layer.kind == "circle":
                parts.append(f'<ellipse cx="{x:g}" cy="{y:g}" rx="{w / 2:g}" ry="{h / 2:g}" fill="{layer.color}"/>')
            elif layer.kind == "line":
                parts.append(f'<line x1="{x - w / 2:g}" x2="{x + w / 2:g}" y1="{y:g}" y2="{y:g}" stroke="{layer.color}" stroke-width="4"/>')
            else:
                parts.append(f'<rect x="{x - w / 2:g}" y="{y - h / 2:g}" width="{w:g}" height="{h:g}" rx="12" fill="{layer.color}"/>')
        out.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">{"".join(parts)}</svg>')
    return out


def page(composition: Composition, *, at: float = 0, lang: str = "es") -> str:
    body = composition.model_dump_json().replace("<", "\\u003c").replace("&", "\\u0026")
    words = _WORDS["en" if lang == "en" else "es"]
    html = re.sub(r"__W_(\w+?)__", lambda m: words[m.group(1)], _PAGE)
    return html.replace("__AT__", json.dumps(at)).replace("__COMPOSITION__", body)


def export_frames(browser, composition: Composition, output: Path, audio: Path | None = None) -> dict:
    """Called only in the existing browser worker; every frame seeks the same scene clock."""
    import math
    from .hoard_link.media.ffmpeg import FFmpeg

    output.mkdir(parents=True, exist_ok=True)
    frames = output / "frames"
    frames.mkdir()
    context = browser.new_context(viewport={"width": composition.width, "height": composition.height}, reduced_motion="no-preference")
    context.route("**/*", lambda route: route.abort())
    count = math.ceil(sum(s.duration for s in composition.scenes) * composition.fps)
    try:
        tab = context.new_page()
        tab.set_content(page(composition), wait_until="load")
        tab.evaluate("document.querySelector('main').style.padding='0'; for(const el of document.querySelectorAll('h1,nav,p')) el.style.display='none'; document.querySelector('svg').style.maxHeight='none'")
        for frame in range(count):
            tab.evaluate("t => window.motionSeek(t)", frame / composition.fps)
            tab.locator("#stage").screenshot(path=str(frames / f"{frame:06d}.png"), animations="disabled")
        ffmpeg = FFmpeg()
        movie = output / "motion.mp4"
        if audio is not None and Path(audio).is_file():
            # The soundtrack was mixed to the exact length of the picture; the video is the master clock, so nothing is stretched.
            ffmpeg.run(["-framerate", str(composition.fps), "-i", frames / "%06d.png", "-i", audio, "-map", "0:v:0", "-map", "1:a:0",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", f"{count / composition.fps:.6f}",
                        "-movflags", "+faststart", movie], timeout=180)
        else:
            ffmpeg.run(["-framerate", str(composition.fps), "-i", frames / "%06d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", movie], timeout=120)
        # PNG evidence remains alongside the MP4; no live recording or guessed timestamps.
        result = {"frames": count, "fps": composition.fps, "duration": count / composition.fps, "file": str(movie), "audio": False}
        if audio is not None and Path(audio).is_file():
            info = ffmpeg.summarize(ffmpeg.probe(movie))
            measured = ffmpeg.loudness(movie)
            result.update(audio=bool(info.get("has_audio")), audio_codec=info.get("audio_codec"), sample_rate=info.get("sample_rate"),
                          channels=info.get("channels"), integrated_lufs=measured.get("integrated_lufs"), true_peak_dbfs=measured.get("true_peak_dbfs"))
        return result
    finally:
        context.close()


_WORDS = {
    "es": {"LANG": "es", "PLAY": "Reproducir", "PAUSE": "Pausar", "TIME": "Tiempo", "STAGE": "Composición", "HTML": "Guardar HTML", "JSON": "Guardar proyecto"},
    "en": {"LANG": "en", "PLAY": "Play", "PAUSE": "Pause", "TIME": "Time", "STAGE": "Composition", "HTML": "Save HTML", "JSON": "Save project"},
}

_PAGE = '''<!doctype html><html lang="__W_LANG__"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Motion</title>
<style>:root{color-scheme:dark}*{box-sizing:border-box}html,body{height:100%}body{margin:0;background:#101113;color:#e8e8e6;font:13px/1.4 system-ui,sans-serif}main{height:100%;display:flex;flex-direction:column;gap:10px;padding:12px}h1{font-size:16px;font-weight:600;margin:0}.inside h1{display:none}svg#stage{display:block;flex:1;min-height:0;width:100%}nav{display:flex;gap:10px;align-items:center;flex-wrap:wrap}button{font:inherit;height:28px;padding:0 10px;border:1px solid #34373c;background:#1d1f22;color:inherit;border-radius:4px;cursor:pointer}button:hover{background:#282b2f}:focus-visible{outline:2px solid #ecb84f;outline-offset:2px}#play{min-width:88px}input{accent-color:#ecb84f;flex:1;min-width:120px}output{font-variant-numeric:tabular-nums}p{margin:0;color:#a9abb0;min-width:0}@media(pointer:coarse){button{height:36px}}@media(max-width:480px){.inside p{display:none}#seek{min-width:60px}#download,#json{flex:1}}</style>
<main><h1 id="title"></h1><svg id="stage" role="img" aria-label="__W_STAGE__"></svg>
<nav><button id="play">__W_PLAY__</button><input id="seek" type="range" min="0" step="0.01" aria-label="__W_TIME__"><output id="clock"></output><p id="scene" aria-live="polite"></p><button id="download">__W_HTML__</button><button id="json">__W_JSON__</button></nav></main>
<script>
const c=__COMPOSITION__, initial=__AT__, total=c.scenes.reduce((n,s)=>n+s.duration,0), NS='http://www.w3.org/2000/svg';
const stage=document.querySelector('#stage'),seek=document.querySelector('#seek'),clock=document.querySelector('#clock'),play=document.querySelector('#play');
document.querySelector('#title').textContent=document.title=c.title;if(parent!==window)document.documentElement.classList.add('inside');
const FONTS={sans:'"Inter",system-ui,"Segoe UI",sans-serif',serif:'Georgia,serif',mono:'ui-monospace,Consolas,monospace'},tell=()=>{if(parent!==window)parent.postMessage({motionTime:time},'*');};
stage.setAttribute('viewBox',`0 0 ${c.width} ${c.height}`);seek.max=total;
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;let time=0,playing=false,prev;
function node(name,attrs,text){const n=document.createElementNS(NS,name);for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);if(text!==undefined)n.textContent=text;return n;}
function draw(t){time=Math.max(0,Math.min(total,Number(t)));let offset=0,scene=c.scenes[c.scenes.length-1];for(let i=0;i<c.scenes.length;i++){const s=c.scenes[i];scene=s;if(time<offset+s.duration||i===c.scenes.length-1)break;offset+=s.duration;}const local=Math.min(scene.duration,time-offset);stage.replaceChildren(node('rect',{width:c.width,height:c.height,fill:scene.background}));
for(const l of scene.layers){const raw=Math.max(0,Math.min(1,(local-l.delay)/l.enter)),p=reduced?(local>=l.delay?1:0):1-Math.pow(1-raw,4);if(raw<=0)continue;const x=l.x*c.width,y=l.y*c.height,w=l.width*c.width,h=l.height*c.height;const g=node('g',{opacity:l.effect==='none'?1:p});if(l.effect==='rise')g.setAttribute('transform',`translate(0 ${(1-p)*h*.5})`);if(l.effect==='slide')g.setAttribute('transform',`translate(${(p-1)*w*.3} 0)`);if(l.effect==='scale')g.setAttribute('transform',`translate(${x} ${y}) scale(${.8+.2*p}) translate(${-x} ${-y})`);
if(l.kind==='text'){const text=node('text',{x,y,fill:l.color,'font-size':l.size,'font-family':FONTS[l.font]||FONTS.serif,'font-weight':l.font==='sans'?600:400,'text-anchor':'middle','dominant-baseline':'middle'});const lines=l.text.split('\\n');lines.forEach((line,i)=>text.appendChild(node('tspan',{x,dy:i===0?-(lines.length-1)*l.size*.6:l.size*1.2},line)));g.appendChild(text);}else if(l.kind==='circle')g.appendChild(node('ellipse',{cx:x,cy:y,rx:w/2,ry:h/2,fill:l.color}));else if(l.kind==='line')g.appendChild(node('line',{x1:x-w/2,x2:x+w/2,y1:y,y2:y,stroke:l.color,'stroke-width':4}));else g.appendChild(node('rect',{x:x-w/2,y:y-h/2,width:w,height:h,fill:l.color,rx:12}));
if(l.effect==='reveal'){const clip=node('clipPath',{id:'clip'+stage.children.length});clip.appendChild(node('rect',{x:x-w/2,y:y-h/2,width:w*p,height:h}));stage.appendChild(clip);g.setAttribute('clip-path',`url(#${clip.id})`);}stage.appendChild(g);}
seek.value=time;clock.textContent=`${time.toFixed(2)} / ${total.toFixed(2)} s`;document.querySelector('#scene').textContent=scene.name;tell();return time;}
window.motionSeek=draw;window.motionComposition=c;window.motionDuration=total;
function frame(now){if(playing){if(prev!==undefined)draw(time+(now-prev)/1000);if(time>=total){playing=false;play.textContent='__W_PLAY__';}prev=now;requestAnimationFrame(frame);}}
play.onclick=()=>{playing=!playing;if(playing){if(time>=total)draw(0);prev=undefined;requestAnimationFrame(frame);}play.textContent=playing?'__W_PAUSE__':'__W_PLAY__';};seek.oninput=()=>{playing=false;play.textContent='__W_PLAY__';draw(seek.value);};
addEventListener('message',e=>{if(e.source===parent&&typeof e.data?.motionSeek==='number'){playing=false;play.textContent='__W_PLAY__';draw(e.data.motionSeek);}});
function save(name,type,value){const u=URL.createObjectURL(new Blob([value],{type}));const a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}
document.querySelector('#json').onclick=()=>save('motion.json','application/json',JSON.stringify(c,null,2));document.querySelector('#download').onclick=()=>save('motion.html','text/html','<!doctype html>'+document.documentElement.outerHTML);
draw(initial);
</script></html>'''

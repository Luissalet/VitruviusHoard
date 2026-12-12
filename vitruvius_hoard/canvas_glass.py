"""Glass variants, lens refraction maps and the two light effects (pointer light, aurora) of canvas materials.

Everything here becomes plain HTML/CSS inside the project: an inline style block, an inline SVG filter next to a
lens piece and, for the effects, one small style/script pair in the page head. The editor is not needed to show it.
"""

from __future__ import annotations

import base64
import hashlib
import math
import re
import struct
import zlib

import tinycss2

ACCENT = "var(--vt-primary, var(--accent, #4f7cff))"
VARIANTS = ("frosted", "clear", "lens", "glare", "tinted")
PARAMS = ("blur", "opacity", "refraction", "glare", "angle")
LIMITS = {"blur": (0, 40), "opacity": (0, 95), "refraction": (0, 100), "glare": (0, 100), "angle": (0, 360)}
DEFAULTS = {
    "frosted": {"blur": 18, "opacity": 55, "refraction": 0, "glare": 25, "angle": 125},
    "clear": {"blur": 1, "opacity": 4, "refraction": 0, "glare": 35, "angle": 125},
    "lens": {"blur": 1, "opacity": 8, "refraction": 60, "glare": 55, "angle": 125},
    "glare": {"blur": 6, "opacity": 18, "refraction": 0, "glare": 75, "angle": 120},
    "tinted": {"blur": 14, "opacity": 50, "refraction": 0, "glare": 30, "angle": 125},
}
_COLOR = re.compile(r"^(?:#[0-9a-fA-F]{3,8}|[a-zA-Z]{3,24}|(?:rgba?|hsla?|oklch|oklab|color-mix|var)\([#\w(). ,%/-]{1,120}\))$")


def grain(alpha):
    """Fine noise as an image layer; `alpha` sets how much it shows."""
    return ("url('data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%22160%22 height=%22160%22%3E"
            "%3Cfilter id=%22n%22%3E%3CfeTurbulence type=%22fractalNoise%22 baseFrequency=%22.85%22 numOctaves=%222%22 "
            "stitchTiles=%22stitch%22/%3E%3CfeColorMatrix values=%220 0 0 0 .5 0 0 0 0 .5 0 0 0 0 .5 0 0 0 "
            + str(alpha) + " 0%22/%3E"
            "%3C/filter%3E%3Crect width=%22100%25%22 height=%22100%25%22 filter=%22url(%23n)%22/%3E%3C/svg%3E')")


GRAIN = grain(.55)
HAIRLINE = "0 0 0 1px rgb(15 23 42 / .14)"


def safe_color(value):
    value = (value or "").strip()
    if not value or value.lower() in {"transparent", "rgba(0, 0, 0, 0)", "none", "initial", "inherit"}:
        return None
    return value if _COLOR.match(value) and value.count("(") == value.count(")") else None


def declarations(css):
    return {d.lower_name: tinycss2.serialize(d.value).strip()
            for d in tinycss2.parse_declaration_list(css or "", skip_comments=True, skip_whitespace=True)
            if d.type == "declaration"}


def authored_fill(css):
    """The piece's own colour written in its style attribute, when it is a colour and not an image."""
    values = declarations(css)
    for name in ("background-color", "background"):
        value = re.sub(r"\s*!important$", "", values.get(name, ""))
        if value and "url(" not in value and "gradient(" not in value:
            colour = safe_color(value)
            if colour:
                return colour
    return None


def resolve_params(variant, previous, previous_variant, changes):
    """Defaults for the variant, the earlier values when the variant stays, then the requested changes.

    A change can be a number, or a string starting with + or - that moves the current value."""
    params = dict(DEFAULTS[variant])
    if previous_variant == variant:
        for name in PARAMS:
            if name in previous:
                try:
                    params[name] = float(previous[name])
                except ValueError:
                    pass
    for name, value in (changes or {}).items():
        if name not in LIMITS:
            continue
        if isinstance(value, str) and value[:1] in "+-" and value[1:].replace(".", "", 1).isdigit():
            number = params[name] + float(value)
        else:
            number = float(value)
        if not math.isfinite(number):
            raise ValueError("Indica un valor finito / Supply a finite value")
        low, high = LIMITS[name]
        params[name] = min(high, max(low, number))
    return {name: round(value, 1) if value % 1 else int(value) for name, value in params.items()}


def _a(value):
    return f"{max(0.0, min(1.0, value)):.2f}".rstrip("0").rstrip(".") or "0"

def _neutral(colour):
    """A white, black or grey colour (the tint then comes from the project accent instead)."""
    value = colour.strip().lower()
    if value in {"white", "black", "gray", "grey", "silver"}:
        return True
    rgb = None
    if re.fullmatch(r"#[0-9a-f]{3}|#[0-9a-f]{6}", value):
        digits = value[1:] if len(value) == 7 else "".join(c * 2 for c in value[1:])
        rgb = [int(digits[i:i + 2], 16) for i in (0, 2, 4)]
    elif found := re.fullmatch(r"rgba?\((\d+)[ ,]+(\d+)[ ,]+(\d+).*\)", value):
        rgb = [int(found.group(i)) for i in (1, 2, 3)]
    return rgb is not None and max(rgb) - min(rgb) < 40


def glass_styles(variant, params, base, tint, lens_ready):
    """Inline declarations for one glass variant. `base` is the piece's own colour; the tint starts from it."""
    blur, opacity, glare, angle = params["blur"], params["opacity"], params["glare"] / 100, params["angle"]
    fill = tint or base if variant == "tinted" else base
    if variant == "tinted" and not tint and _neutral(base):
        fill = ACCENT
    color = f"color-mix(in srgb, {fill} {opacity}%, transparent)"
    sheen = f"linear-gradient(180deg, rgb(255 255 255 / {_a(.08 + .32 * glare)}), transparent 46%)"
    layers = [sheen]
    if variant == "frosted":
        layers.append(grain(.18))
        backdrop = f"blur({blur}px) saturate(160%) brightness(1.08)"
        border = "1px solid rgb(255 255 255 / .5)"
        shadow = f"inset 0 1px 0 rgb(255 255 255 / .6), {HAIRLINE}, 0 10px 30px -8px rgb(15 23 42 / .35)"
    elif variant == "clear":
        backdrop = f"blur({blur}px) saturate(115%)"
        border = "1px solid rgb(255 255 255 / .9)"
        shadow = (f"inset 0 1px 0 rgb(255 255 255 / .95), inset 0 0 0 1px rgb(255 255 255 / .22), "
                  f"0 0 0 1px rgb(15 23 42 / .22), 0 4px 14px -6px rgb(15 23 42 / .25)")
    elif variant == "lens":
        layers.insert(0, f"radial-gradient(120% 90% at 18% 0%, rgb(255 255 255 / {_a(.45 * glare)}), transparent 55%)")
        fallback = f"blur({max(blur, 14)}px) saturate(150%)"
        backdrop = f"var(--canvas-lens, {fallback})" if lens_ready else fallback
        border = "1px solid rgb(255 255 255 / .55)"
        shadow = ("inset 2px 2px 1px -1px rgb(255 255 255 / .95), inset -2px -2px 1px -1px rgb(255 255 255 / .6), "
                  "inset 0 0 16px rgb(255 255 255 / .35), inset 0 -12px 20px -14px rgb(0 0 0 / .3), "
                  f"{HAIRLINE}, 0 14px 30px -12px rgb(15 23 42 / .45)")
    elif variant == "glare":
        layers.insert(0, f"linear-gradient({angle}deg, transparent 20%, rgb(255 255 255 / {_a(.95 * glare)}) 31%, "
                         f"transparent 42%, transparent 54%, rgb(255 255 255 / {_a(.6 * glare)}) 59%, transparent 65%)")
        backdrop = f"blur({blur}px) saturate(140%) brightness(.9)"
        border = "1px solid rgb(255 255 255 / .75)"
        shadow = ("inset 0 1px 0 #fff, inset 1px 0 0 rgb(255 255 255 / .7), inset 0 -1px 0 rgb(0 0 0 / .15), "
                  f"{HAIRLINE}, 0 10px 26px -10px rgb(15 23 42 / .4)")
    else:  # tinted
        backdrop = f"blur({blur}px) saturate(185%)"
        border = f"1px solid color-mix(in srgb, {fill} 45%, white)"
        shadow = (f"inset 0 1px 0 color-mix(in srgb, {fill} 25%, white), "
                  f"0 0 0 1px color-mix(in srgb, {fill} 70%, black), "
                  f"0 12px 28px -10px color-mix(in srgb, {fill} 70%, transparent)")
    return {
        "background": ", ".join(layers) + ", " + color,
        "border": border,
        "box-shadow": shadow,
        "-webkit-backdrop-filter": backdrop if variant != "lens" else f"blur({max(blur, 14)}px) saturate(150%)",
        "backdrop-filter": backdrop,
    }


def aurora_styles(base):
    blobs = (f"radial-gradient(55% 75% at 12% 18%, color-mix(in srgb, {ACCENT} 80%, transparent), transparent 70%), "
             "radial-gradient(45% 65% at 88% 22%, rgb(168 85 247 / .62), transparent 70%), "
             "radial-gradient(70% 60% at 50% 105%, rgb(45 212 191 / .58), transparent 70%)")
    return {
        "background": f"{blobs}, {base}",
        "background-size": "200% 200%",
        "animation": "canvas-aurora 20s ease-in-out infinite alternate",
    }


def _png(width, height, rows):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
            + chunk(b"IEND", b""))


def lens_map(width, height, radius):
    """Displacement map for a rounded rectangle: neutral in the middle, pulling inward near the rim like a lens.

    Red holds the horizontal shift and green the vertical one (128 = none). Drawn at up to 200 px and stretched."""
    scale = min(1.0, 200 / max(width, height, 1))
    w, h = max(8, round(width * scale)), max(8, round(height * scale))
    r = min(radius * scale, w / 2, h / 2)
    bezel = max(5.0, min(min(width, height) * .24, 52) * scale)
    hx, hy = w / 2, h / 2
    rows = []
    for j in range(h):
        py = j + .5 - hy
        row = bytearray(b"\x00")
        for i in range(w):
            px = i + .5 - hx
            qx, qy = abs(px) - (hx - r), abs(py) - (hy - r)
            if qx > 0 and qy > 0 and r > 0:
                length = math.hypot(qx, qy)
                inside, nx, ny = r - length, qx / length, qy / length
            elif qx > qy:
                inside, nx, ny = -(qx - r) if r > 0 else hx - abs(px), 1.0, 0.0
            else:
                inside, nx, ny = -(qy - r) if r > 0 else hy - abs(py), 0.0, 1.0
            strength = 0.0 if inside >= bezel else 1.0 if inside <= 0 else (1 - inside / bezel) ** 2
            dx = -math.copysign(nx, px) * strength
            dy = -math.copysign(ny, py) * strength
            row += bytes((max(0, min(255, round(128 + dx * 127))), max(0, min(255, round(128 + dy * 127))), 128))
        rows.append(bytes(row))
    return "data:image/png;base64," + base64.b64encode(_png(w, h, rows)).decode()


def lens_filter_id(key):
    return "canvas-lens-" + hashlib.sha256(key.encode()).hexdigest()[:10]


def lens_markup(selector, key, width, height, radius, params):
    """The SVG filter that bends what is behind the piece, scoped to it; only Chromium engines draw it.

    The map is drawn for the piece's size when the lens is applied; `LENS_SCRIPT` in the page head redraws it when the
    piece is later resized, so the rim keeps its thickness and its rounded corners."""
    fid = lens_filter_id(key)
    width, height = max(16, round(width)), max(16, round(height))
    scale = round(params["refraction"] * 1.4, 1)
    chain = f"url(#{fid}) blur({params['blur']}px) saturate(150%) brightness(1.05)"
    return (
        f'<svg data-canvas-lens="{key}" aria-hidden="true" focusable="false" width="0" height="0" '
        f'style="position:absolute;width:0;height:0;overflow:hidden;pointer-events:none">'
        f'<filter id="{fid}" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">'
        f'<feImage href="{lens_map(width, height, radius)}" x="0" y="0" width="{width}" height="{height}" '
        f'preserveAspectRatio="none" result="map"/>'
        f'<feDisplacementMap in="SourceGraphic" in2="map" scale="{scale}" xChannelSelector="R" yChannelSelector="G"/>'
        f'</filter><style>@supports (backdrop-filter: url(#{fid})) and (not (font: -apple-system-body)) '
        f'and (not (-moz-appearance: none)) {{ {selector} {{ --canvas-lens: {chain}; }} }}</style></svg>'
    )


EFFECTS_STYLE = (
    "@keyframes canvas-aurora{0%{background-position:0% 0%}50%{background-position:100% 40%}"
    "100%{background-position:40% 100%}}"
    ":where([data-canvas-light]){position:relative}"
    "[data-canvas-light]::after{content:\"\";position:absolute;inset:0;border-radius:inherit;pointer-events:none;"
    "opacity:0;transition:opacity .3s;background:radial-gradient(circle 11rem at var(--canvas-light-x,-50vw) "
    "var(--canvas-light-y,-50vh),rgb(255 255 255/.9),color-mix(in srgb,var(--vt-primary,#7dd3fc) 35%,transparent) 45%,"
    "transparent 72%) fixed;mix-blend-mode:overlay}"
    "[data-canvas-light]:hover::after{opacity:1}"
    "@media (prefers-reduced-motion: reduce){[style*=\"canvas-aurora\"]{animation:none!important}"
    "[data-canvas-light]::after{background:radial-gradient(120% 90% at 20% 0%,rgb(255 255 255/.45),transparent 60%);"
    "opacity:.7;transition:none}}"
)
EFFECTS_SCRIPT = (
    "(()=>{if(window.__canvasEffects)return;window.__canvasEffects=1;const root=document.documentElement;"
    "addEventListener('pointermove',e=>{if(!e.target.closest||!e.target.closest('[data-canvas-light]'))return;"
    "root.style.setProperty('--canvas-light-x',e.clientX+'px');"
    "root.style.setProperty('--canvas-light-y',e.clientY+'px')},{passive:true})})();"
)


# Redraws a lens map when its piece changes size (a resize handle, a wider window, more text): the same drawing as
# lens_map(), so a 320 px card that grows to 900 px keeps a rim of the same thickness instead of a stretched one.
LENS_SCRIPT = (
    "(()=>{if(window.__canvasLens)return;window.__canvasLens=1;"
    "const draw=(w,h,radius)=>{const s=Math.min(1,200/Math.max(w,h,1)),W=Math.max(8,Math.round(w*s)),"
    "H=Math.max(8,Math.round(h*s)),r=Math.min(radius*s,W/2,H/2),bezel=Math.max(5,Math.min(Math.min(w,h)*.24,52)*s),"
    "hx=W/2,hy=H/2,c=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d');if(!g)return null;"
    "const d=g.createImageData(W,H),v=d.data;for(let j=0;j<H;j++){const py=j+.5-hy;for(let i=0;i<W;i++){"
    "const px=i+.5-hx,qx=Math.abs(px)-(hx-r),qy=Math.abs(py)-(hy-r);let a,nx,ny;"
    "if(qx>0&&qy>0&&r>0){const l=Math.hypot(qx,qy);a=r-l;nx=qx/l;ny=qy/l}"
    "else if(qx>qy){a=r>0?-(qx-r):hx-Math.abs(px);nx=1;ny=0}else{a=r>0?-(qy-r):hy-Math.abs(py);nx=0;ny=1}"
    "const t=a>=bezel?0:a<=0?1:(1-a/bezel)**2,k=(j*W+i)*4,sx=px<0?-1:1,sy=py<0?-1:1;"
    "v[k]=Math.max(0,Math.min(255,Math.round(128-sx*nx*t*127)));v[k+1]=Math.max(0,Math.min(255,Math.round(128-sy*ny*t*127)));"
    "v[k+2]=128;v[k+3]=255}}g.putImageData(d,0,0);return c.toDataURL()};"
    "const seen=new WeakSet(),ro=new ResizeObserver(es=>{for(const e of es){const p=e.target,svg=p.__canvasLens,"
    "im=svg&&svg.isConnected&&svg.querySelector('feImage');if(!im)continue;const w=Math.round(p.offsetWidth),"
    "h=Math.round(p.offsetHeight),w0=+im.getAttribute('width'),h0=+im.getAttribute('height');"
    "if(w<16||h<16||(Math.abs(w-w0)<=Math.max(6,w0*.06)&&Math.abs(h-h0)<=Math.max(6,h0*.06)))continue;"
    "const url=draw(w,h,parseFloat(getComputedStyle(p).borderTopLeftRadius)||0);if(!url)continue;"
    "im.setAttribute('href',url);im.setAttribute('width',w);im.setAttribute('height',h)}});"
    "const scan=()=>{for(const svg of document.querySelectorAll('svg[data-canvas-lens]')){if(seen.has(svg))continue;"
    "const k=svg.getAttribute('data-canvas-lens'),q=CSS.escape(k),"
    "p=document.querySelector('[data-vid=\"'+q+'\"]')||document.getElementById(k);if(!p)continue;"
    "seen.add(svg);p.__canvasLens=svg;ro.observe(p)}};"
    "let queued=0;const later=()=>{if(!queued)queued=requestAnimationFrame(()=>{queued=0;scan()})};"
    "const start=()=>{scan();new MutationObserver(later).observe(document.body,{childList:true,subtree:true})};"
    "document.body?start():addEventListener('DOMContentLoaded',start)})();"
)


def lens_head():
    return f"<script data-canvas-lens-runtime>{LENS_SCRIPT}</script>"


def effects_head():
    return (f"<style data-canvas-effects>{EFFECTS_STYLE}</style>"
            f"<script data-canvas-effects>{EFFECTS_SCRIPT}</script>")

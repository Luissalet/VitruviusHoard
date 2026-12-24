"""What the shared theme does not say by itself, for a page that wears it: the job of each colour under one short name, the light
scheme worked out from each app's palette, and the ready pieces (``h-*``) drawn with the theme's surfaces, borders and accent."""

from __future__ import annotations

import re

from .tokens import contrast_ratio, hex_to_oklch, oklch_to_hex

JOBS = """/* The job each colour of the theme has, by one name. */
:root{
--hoard-base:var(--hoard-deep);--hoard-alza:var(--hoard-surface);--hoard-pozo:var(--hoard-sunken);--hoard-campo:var(--hoard-sunken);
--hoard-tecla:var(--hoard-elevated);--hoard-tecla-alta:var(--hoard-hover);--hoard-pasar:var(--hoard-elevated);--hoard-elegido:var(--hoard-accent-soft);--hoard-velo:rgba(0,0,0,.55);
--hoard-tinta:var(--hoard-text);--hoard-tinta-2:var(--hoard-text-muted);--hoard-tinta-3:var(--hoard-text-dim);--hoard-tinta-off:var(--hoard-border-hover);
--hoard-linea:var(--hoard-border);--hoard-linea-suave:var(--hoard-border);--hoard-borde:var(--hoard-border);
--hoard-acento:var(--hoard-accent);--hoard-acento-alto:var(--hoard-accent-strong);--hoard-acento-tinta:var(--hoard-accent);--hoard-sobre-acento:var(--hoard-accent-ink);--hoard-acento-velo:var(--hoard-accent-soft);
--hoard-peligro:var(--hoard-danger);--hoard-peligro-tinta:#e88a80;--hoard-peligro-velo:rgba(196,70,58,.16);--hoard-bien:#74c496;--hoard-quitado:#c98f86;
--hoard-papel-2:#f7f3ea;--hoard-papel-tinta:#2a2620;--hoard-s2:0 2px 10px rgba(0,0,0,.28);--hoard-s3:var(--hoard-shadow);
--hoard-r1:6px;--hoard-r2:8px;--hoard-r3:10px;--hoard-r4:10px;--hoard-alto:36px;--hoard-fila:40px;
--hoard-f0:12px;--hoard-f1:13px;--hoard-f2:14px;--hoard-f3:16px;--hoard-f4:22px;
--hoard-t1:120ms;--hoard-t2:150ms;--hoard-t3:200ms;--hoard-curva:ease;
--hoard-display:var(--hoard-font-serif);--hoard-sans:var(--hoard-font-sans);--hoard-mono:var(--hoard-font-mono);--hoard-serif:'Iowan Old Style',Charter,Georgia,'Liberation Serif','Noto Serif','Times New Roman',serif}
@media (pointer:coarse),(max-width:760px){:root{--hoard-alto:44px;--hoard-fila:46px}}
@media (prefers-reduced-motion:reduce){:root{--hoard-t1:1ms;--hoard-t2:1ms;--hoard-t3:1ms}}
"""

PIECES = """/* Ready pieces */
.h{font:400 var(--hoard-f2)/1.45 var(--hoard-sans);color:var(--hoard-tinta)}
:where(.h,.h *),:where(.h,.h *)::before,:where(.h,.h *)::after{box-sizing:border-box}
:where(.h) :where(button,input,select,textarea,kbd){font:inherit;color:inherit}
.h-crece{flex:1;min-width:0}
.h-ic{flex:none}
.h-num{text-align:right!important;font-variant-numeric:tabular-nums}
.h-sub{font-size:var(--hoard-f0);color:var(--hoard-tinta-3)}

.h-btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;height:var(--hoard-alto);padding:0 14px;border:1px solid var(--hoard-borde);border-radius:var(--hoard-r2);background:transparent;color:var(--hoard-tinta);font-weight:500;line-height:1;white-space:nowrap;text-decoration:none;cursor:pointer;transition:background-color var(--hoard-t2),border-color var(--hoard-t2)}
.h-btn:hover{background:var(--hoard-tecla);border-color:var(--hoard-border-hover)}
.h-btn[aria-pressed=true]{background:var(--hoard-acento-velo);border-color:var(--hoard-accent-line);color:var(--hoard-acento-tinta)}
.h-btn-1{background:var(--hoard-acento);border-color:var(--hoard-acento);color:var(--hoard-sobre-acento);font-weight:600}
.h-btn-1:hover{background:var(--hoard-acento-alto);border-color:var(--hoard-acento-alto)}
.h-btn-0{border-color:transparent;padding:0 10px;color:var(--hoard-tinta-2)}
.h-btn-0:hover{border-color:transparent;color:var(--hoard-tinta)}
.h-btn-i{width:var(--hoard-alto);padding:0}
.h-btn-s{height:30px;padding:0 10px;font-size:var(--hoard-f1);border-radius:var(--hoard-r1)}
.h-btn-x{color:var(--hoard-peligro-tinta)}
.h-btn-x.h-lleno{background:var(--hoard-peligro);border-color:var(--hoard-peligro);color:#fff}
.h-btn[disabled]{opacity:.55;cursor:default;background:transparent;border-color:var(--hoard-borde);color:var(--hoard-tinta-2)}

.h-seg{display:inline-flex;height:var(--hoard-alto);padding:3px;gap:2px;border:1px solid var(--hoard-borde);border-radius:var(--hoard-r2);background:var(--hoard-pozo)}
.h-seg>button{border:0;border-radius:var(--hoard-r1);background:none;padding:0 12px;color:var(--hoard-tinta-2);font-weight:500;cursor:pointer}
.h-seg>button:hover{color:var(--hoard-tinta)}
.h-seg>button[aria-pressed=true],.h-seg>button[aria-selected=true]{background:var(--hoard-acento-velo);color:var(--hoard-acento-tinta)}

.h-campo,.h-sel{width:100%;height:var(--hoard-alto);padding:0 12px;border:1px solid var(--hoard-linea);border-radius:var(--hoard-r2);background:var(--hoard-campo);color:var(--hoard-tinta)}
textarea.h-campo{height:auto;padding:9px 12px;line-height:1.45;resize:vertical;display:block}
.h-campo:hover,.h-sel:hover{border-color:var(--hoard-border-hover)}
.h-campo:focus,.h-sel:focus{outline:none;border-color:var(--hoard-acento)}
.h-campo::placeholder{color:var(--hoard-tinta-3)}
.h-campo[aria-invalid=true]{border-color:var(--hoard-peligro)}
.h-sel option{background:var(--hoard-alza);color:var(--hoard-tinta)}
.h-dato{display:grid;grid-template-columns:104px 1fr;align-items:center;gap:8px;min-height:46px}
.h-dato>:first-child{color:var(--hoard-tinta-3);font-size:var(--hoard-f1)}
.h-int{appearance:none;position:relative;flex:none;width:36px;height:20px;margin:0;border:1px solid var(--hoard-border-hover);border-radius:10px;background:var(--hoard-pozo);cursor:pointer}
.h-int::after{content:"";position:absolute;top:2px;left:2px;width:14px;height:14px;border-radius:50%;background:var(--hoard-tinta-2);transition:transform var(--hoard-t2)}
.h-int:checked{background:var(--hoard-acento);border-color:var(--hoard-acento)}
.h-int:checked::after{transform:translateX(16px);background:var(--hoard-sobre-acento)}
.h-cas{width:16px;height:16px;margin:0;flex:none;accent-color:var(--hoard-acento);cursor:pointer}
.h-des{width:100%;margin:0;accent-color:var(--hoard-acento);cursor:pointer}

.h-tabs{display:flex;gap:4px;height:44px;padding:0 12px;border-bottom:1px solid var(--hoard-linea);flex:none}
.h-tabs>button{position:relative;border:0;background:none;padding:0 10px;color:var(--hoard-tinta-2);font-weight:500;cursor:pointer}
.h-tabs>button:hover{color:var(--hoard-tinta)}
.h-tabs>button[aria-selected=true]{color:var(--hoard-acento-tinta)}
.h-tabs>button[aria-selected=true]::after{content:"";position:absolute;left:10px;right:10px;bottom:-1px;height:2px;background:var(--hoard-acento)}

.h-fila{display:flex;align-items:center;gap:10px;width:100%;min-height:var(--hoard-fila);padding:0 12px;border:0;border-radius:var(--hoard-r2);background:none;color:var(--hoard-tinta-2);text-align:left;cursor:pointer}
.h-fila:hover{background:var(--hoard-pasar);color:var(--hoard-tinta)}
.h-fila:is([aria-selected=true],[aria-current=true],[aria-pressed=true]){background:var(--hoard-elegido);color:var(--hoard-acento-tinta)}
.h-fila>.h-crece{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.h-fila>small{font-size:var(--hoard-f0);color:var(--hoard-tinta-3)}
.h-canal{display:inline-block;flex:none;width:8px;height:8px;border-radius:50%;background:var(--hoard-acento)}

.h-tabla{width:100%;border-collapse:separate;border-spacing:0;font:inherit;color:inherit}
.h-tabla th{position:sticky;top:0;z-index:1;height:38px;padding:0 12px;text-align:left;font-weight:600;font-size:var(--hoard-f1);color:var(--hoard-tinta-3);background:var(--hoard-alza);border-bottom:1px solid var(--hoard-linea);white-space:nowrap}
.h-tabla td{height:var(--hoard-fila);padding:0 12px;border-bottom:1px solid var(--hoard-linea-suave);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.h-tabla tbody tr:hover{background:var(--hoard-pasar)}
.h-tabla tbody tr[aria-selected=true]{background:var(--hoard-elegido)}

.h-ins{display:inline-flex;align-items:center;height:22px;padding:0 8px;border:1px solid var(--hoard-borde);border-radius:var(--hoard-r1);font-size:var(--hoard-f0);font-weight:500;line-height:1;color:var(--hoard-tinta-2)}
.h-ins-on{color:var(--hoard-acento-tinta);background:var(--hoard-acento-velo);border-color:var(--hoard-accent-line)}
.h-ins-x{color:var(--hoard-peligro-tinta);background:var(--hoard-peligro-velo);border-color:transparent}
.h-ins-ok{color:var(--hoard-bien)}
.h-tecl{display:inline-flex;align-items:center;justify-content:center;min-width:20px;height:20px;padding:0 5px;border:1px solid var(--hoard-borde);border-radius:var(--hoard-r1);font-size:var(--hoard-f0);line-height:1;color:var(--hoard-tinta-2)}
.h-btn-1 .h-tecl{color:inherit;border-color:currentColor}
.h-prog{--v:0;position:relative;height:6px;border-radius:3px;overflow:hidden;background:var(--hoard-tecla)}
.h-prog::before{content:"";position:absolute;inset:0;background:var(--hoard-acento);transform-origin:0 50%;transform:scaleX(var(--v));transition:transform var(--hoard-t3)}

.h-aviso{display:flex;align-items:center;gap:10px;min-height:46px;padding:6px 8px 6px 14px;border-bottom:1px solid var(--hoard-linea);background:var(--hoard-acento-velo);flex:none}
.h-vacio{display:flex;flex-direction:column;align-items:flex-start;gap:12px;padding:28px 24px;color:var(--hoard-tinta-2)}
.h-vacio b{color:var(--hoard-tinta);font-weight:600}
.h-panel{background:var(--hoard-alza)}
.h-panel-cab{display:flex;align-items:center;gap:8px;min-height:52px;padding:0 16px;font:700 var(--hoard-f3)/1.3 var(--hoard-display);flex:none}
.h-suelto{background:var(--hoard-alza);border:1px solid var(--hoard-borde);border-radius:var(--hoard-r3);box-shadow:var(--hoard-s3)}
.h-toast{display:flex;align-items:center;gap:10px;min-height:44px;padding:6px 8px 6px 16px}
.h-menu{position:fixed;z-index:80;min-width:196px;max-height:70vh;overflow:auto;padding:6px}
.h-menu .h-fila{color:var(--hoard-tinta)}
.h-menu hr{border:0;height:1px;margin:6px 0;background:var(--hoard-linea-suave)}
.h-dialogo{position:fixed;z-index:61;left:50%;top:50%;transform:translate(-50%,-50%);width:min(440px,calc(100vw - 24px));padding:20px}
.h-dialogo h2{margin:0 0 12px;font:700 var(--hoard-f3)/1.3 var(--hoard-display)}
.h-pie{display:flex;justify-content:flex-end;gap:8px;margin-top:20px}
.h-flot{display:flex;align-items:center;gap:4px;min-height:48px;padding:0 8px 0 16px;max-width:calc(100% - 24px)}
.h-flot>b{font-weight:600;max-width:200px;margin-right:8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

/* An application: bar on top, state below and up to three columns */
.h-app{position:fixed;inset:0;display:grid;background:var(--hoard-base);grid-template:"b b b" var(--hoard-header-h) "l c i" minmax(0,1fr) "e e e" 32px/var(--hoard-izq,var(--hoard-sidebar-w)) minmax(0,1fr) var(--hoard-der,316px)}
.h-app[data-sin~=lateral]{--hoard-izq:0px}.h-app[data-sin~=inspector]{--hoard-der:0px}
.h-app[data-sin~=lateral]>.h-lateral,.h-app[data-sin~=inspector]>.h-inspector{display:none}
.h-barra{background:var(--hoard-alza)}
.h-app>.h-arriba{grid-area:b;display:flex;align-items:center;gap:8px;padding:0 14px 0 20px;border-bottom:1px solid var(--hoard-linea)}
.h-arriba>b{font:700 18px/1.2 var(--hoard-display);color:var(--hoard-acento-tinta);letter-spacing:.01em}
.h-app>.h-lateral{grid-area:l;border-right:1px solid var(--hoard-linea);overflow:auto;padding:14px 10px}
.h-app>.h-centro{grid-area:c;background:var(--hoard-base);display:flex;flex-direction:column;min-width:0;min-height:0;position:relative}
.h-app>.h-inspector{grid-area:i;border-left:1px solid var(--hoard-linea);display:flex;flex-direction:column;min-height:0}
.h-app>.h-estado{grid-area:e;display:flex;align-items:center;gap:14px;padding:0 20px;font-size:var(--hoard-f0);color:var(--hoard-tinta-2);border-top:1px solid var(--hoard-linea)}
.h-herr{display:flex;align-items:center;gap:10px;min-height:60px;padding:0 20px;border-bottom:1px solid var(--hoard-linea);flex:none}
.h-herr>b{font:700 var(--hoard-f3)/1.3 var(--hoard-display)}
.h-rueda{flex:1;min-height:0;overflow:auto}
.h-cosa{display:grid;gap:4px;padding:8px;border:1px solid transparent;border-radius:var(--hoard-r3);background:none;text-align:left;cursor:pointer}
.h-cosa:hover{background:var(--hoard-alza);border-color:var(--hoard-borde)}
.h-cosa[aria-selected=true]{background:var(--hoard-elegido);border-color:var(--hoard-accent-line)}
.h-cosa>b{margin-top:4px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.h-cosa>small{color:var(--hoard-tinta-3);font-size:var(--hoard-f0)}
.h-hoja{background:var(--hoard-papel-2);color:var(--hoard-papel-tinta)}
.h-lee{font-family:var(--hoard-serif)}
@media (max-width:760px){
.h-app{grid-template:"b" 56px "c" minmax(0,1fr)/minmax(0,1fr)}
.h-app>.h-lateral,.h-app>.h-inspector,.h-app>.h-estado{display:none}
.h-app[data-ve=lateral]>.h-lateral,.h-app[data-ve=inspector]>.h-inspector{display:flex;flex-direction:column;grid-area:c;border:0;z-index:2;background:var(--hoard-base)}
.h-app>.h-arriba{padding:0 10px 0 14px}.h-herr{padding:0 14px}.h-btn-s{height:40px}.h-tecl{display:none}
.h-tabla :is(td,th):first-child{padding-left:14px}.h-tabla :is(td,th):last-child{padding-right:14px}
}
"""

#: What the light scheme takes from the palette of the app: ``(variable, lightness, how much of its colour)``.
_LIGHT = (("deep", .968, .55), ("sunken", .945, .7), ("surface", .992, .35), ("elevated", .948, .7), ("hover", .925, .8), ("border", .872, .9), ("border-hover", .72, 1.0),
          ("text", .245, 1.0), ("text-muted", .42, 1.1), ("text-dim", .49, 1.1))


def _accent(accent: str, paper: str) -> str:
    """The accent of the app, as dark as it takes to be read on the light paper."""
    light, chroma, hue = hex_to_oklch(accent)
    light = min(light, .62)
    while light > .2 and contrast_ratio(oklch_to_hex(light, min(chroma, .16), hue), paper) < 4.6:
        light -= .01
    return oklch_to_hex(light, min(chroma, .16), hue)


def light(palette: dict[str, str]) -> dict[str, str]:
    """The palette of an app said in light: its own hue in paper and ink, its accent dark enough to be read."""
    _, chroma, hue = hex_to_oklch(palette["deep"])
    out = {name: oklch_to_hex(at, min(chroma, .016) * much, hue) for name, at, much in _LIGHT}
    accent = _accent(palette["accent"], out["sunken"])
    at, much, tint = hex_to_oklch(accent)
    rgb = ", ".join(str(int(accent[i:i + 2], 16)) for i in (1, 3, 5))
    return {**out, "accent": accent, "accent-strong": oklch_to_hex(max(.2, at - .06), much, tint), "accent-dim": oklch_to_hex(min(.8, at + .08), much, tint), "accent-ink": "#ffffff",
            "accent-rgb": rgb, "accent-soft": f"rgba({rgb}, 0.12)", "accent-line": f"rgba({rgb}, 0.4)"}


_LIGHT_JOBS = "--hoard-peligro-tinta:#a5332a;--hoard-peligro-velo:rgba(196,70,58,.12);--hoard-bien:#2f7347;--hoard-quitado:#a2584d;--hoard-velo:rgba(60,56,48,.35);--hoard-shadow:0 8px 28px rgba(60,50,30,.18)"


def layer(theme: str) -> str:
    """The sheet that goes after the theme: jobs, light scheme and pieces."""
    values = lambda block: dict(re.findall(r"--hoard-([\w-]+)\s*:\s*([^;]+);", block))  # noqa: E731
    root = {k: v for block in re.findall(r"(?m)^:root\s*\{([^}]*)\}", theme) for k, v in values(block).items()}
    apps = {app: values(block) for app, block in re.findall(r'html\[data-hoard-app="([\w-]+)"\]\s*\{([^}]*)\}', theme)}
    said = lambda palette: ";".join(f"--hoard-{k}:{v}" for k, v in light(palette).items())  # noqa: E731
    rows = [f":root[data-theme=light],:root[data-hub-theme=light]{{color-scheme:light;{said(root)};{_LIGHT_JOBS}}}"]
    rows += [f'html[data-hoard-app="{app}"]:is([data-theme=light],[data-hub-theme=light]){{{said(palette)}}}' for app, palette in apps.items() if palette.get("deep") and palette.get("accent")]
    return JOBS + "\n".join(["/* Light */", *rows]) + "\n" + PIECES
